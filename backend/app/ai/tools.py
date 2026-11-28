"""
Tools the copilot can call. Each tool has an OpenAI-style JSON schema and an
async implementation that returns compact, JSON-serialisable data.
"""
import json
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.knowledge import knowledge_base
from app.models import (
    ACTIVE_LOAD_STATUSES,
    Driver,
    DriverAvailability,
    Incident,
    Load,
    LoadStatus,
    Trailer,
    TrailerStatus,
    Truck,
)
from app.services.analytics import AnalyticsService
from app.services.fuel import FuelService
from app.services.intelligence import IntelligenceService


def _load_brief(l: Load) -> dict:
    return {"load_number": l.load_number, "lane": f"{l.origin} → {l.destination}", "miles": l.estimated_miles,
            "status": l.status.value, "priority": l.priority.value, "customer": l.customer_name,
            "commodity": l.commodity, "weight_lbs": l.weight_lbs, "trailer": l.trailer_type_required.value,
            "pickup": l.pickup_appointment.isoformat(), "delivery": l.delivery_appointment.isoformat(),
            "rate_usd": l.rate_usd, "progress_pct": round(l.progress_pct, 1)}


def _driver_brief(d: Driver) -> dict:
    return {"name": d.full_name, "location": d.current_location, "status": d.status.value,
            "availability": d.availability.value, "hos_drive_h": d.hos_drive_remaining,
            "hos_duty_h": d.hos_duty_remaining, "hos_cycle_h": d.hos_cycle_remaining,
            "safety_score": d.safety_score, "on_time_rate": d.on_time_delivery_rate,
            "hos_violations": d.hos_violations, "cdl_expiry": d.cdl_expiry.isoformat(),
            "on_load": bool(d.current_load_id)}


class FleetTools:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.intel = IntelligenceService(db)

    # ── lookups ─────────────────────────────────────────────────────────────
    async def find_load(self, ref: str) -> Load | None:
        ref = ref.strip()
        return (await self.db.execute(
            select(Load).where(or_(Load.id == ref, func.upper(Load.load_number) == ref.upper())).limit(1)
        )).scalar_one_or_none()

    async def find_driver(self, name: str) -> Driver | None:
        name = name.strip()
        parts = name.split()
        q = select(Driver).where(Driver.is_active.is_(True))
        if len(parts) >= 2:
            q = q.where(Driver.first_name.ilike(parts[0]), Driver.last_name.ilike(parts[-1]))
        else:
            q = q.where(or_(Driver.first_name.ilike(name), Driver.last_name.ilike(name), Driver.id == name))
        return (await self.db.execute(q.limit(1))).scalar_one_or_none()

    # ── tools ───────────────────────────────────────────────────────────────
    async def fleet_summary(self) -> dict:
        dash = await AnalyticsService(self.db).dashboard()
        return {"kpis": dash["kpis"], "drivers": dash["drivers"]["by_availability"],
                "trucks": dash["trucks"]["by_status"], "loads": dash["loads"]["by_status"],
                "alerts": dash["alerts"][:6]}

    async def list_available_drivers(self, limit: int = 10) -> dict:
        rows = (await self.db.execute(
            select(Driver).where(
                Driver.is_active.is_(True), Driver.current_load_id.is_(None),
                Driver.availability.in_([DriverAvailability.AVAILABLE, DriverAvailability.LIMITED]),
            ).order_by(Driver.hos_drive_remaining.desc()).limit(limit)
        )).scalars().all()
        return {"count": len(rows), "drivers": [_driver_brief(d) for d in rows]}

    async def get_driver(self, name: str) -> dict:
        d = await self.find_driver(name)
        if not d:
            return {"error": f"No driver named '{name}'."}
        insight = IntelligenceService.driver_insight(d)
        load = await self.db.get(Load, d.current_load_id) if d.current_load_id else None
        return {**_driver_brief(d), "home_base": d.home_base, "miles_ytd": d.total_miles_ytd,
                "performance": {k: insight[k] for k in ("score", "tier", "strengths", "improvements")},
                "current_load": _load_brief(load) if load else None}

    async def list_loads(self, status: str | None = None, limit: int = 10) -> dict:
        q = select(Load)
        if status == "active":
            q = q.where(Load.status.in_(ACTIVE_LOAD_STATUSES))
        elif status:
            q = q.where(Load.status == LoadStatus(status))
        rows = (await self.db.execute(q.order_by(Load.pickup_appointment).limit(limit))).scalars().all()
        return {"count": len(rows), "loads": [_load_brief(l) for l in rows]}

    async def get_load(self, load_number: str) -> dict:
        l = await self.find_load(load_number)
        if not l:
            return {"error": f"Load '{load_number}' not found."}
        driver = await self.db.get(Driver, l.assigned_driver_id) if l.assigned_driver_id else None
        truck = await self.db.get(Truck, l.assigned_truck_id) if l.assigned_truck_id else None
        return {**_load_brief(l), "driver": driver.full_name if driver else None,
                "truck": truck.truck_number if truck else None, "notes": l.notes}

    async def recommend_drivers_for_load(self, load_number: str) -> dict:
        l = await self.find_load(load_number)
        if not l:
            return {"error": f"Load '{load_number}' not found."}
        try:
            rec = await self.intel.recommend_drivers(l.id, limit=3)
        except Exception as exc:
            return {"error": str(getattr(exc, "detail", exc))}
        for r in rec["recommendations"]:
            for k in ("driver_id", "suggested_truck_id", "suggested_trailer_id"):
                r.pop(k, None)
        return rec

    async def predict_eta(self, load_number: str) -> dict:
        l = await self.find_load(load_number)
        if not l:
            return {"error": f"Load '{load_number}' not found."}
        return await self.intel.predict_eta(l.id)

    async def at_risk_loads(self) -> dict:
        rows = await self.intel.at_risk_loads()
        return {"count": len(rows), "loads": rows[:8]}

    async def maintenance_forecast(self, limit: int = 6) -> dict:
        rows = await self.intel.fleet_maintenance_forecast()
        return {"trucks": [{k: r[k] for k in ("truck_number", "risk_score", "risk_level", "failure_probability_30d",
                                              "days_to_service", "factors", "recommended_action")}
                           for r in rows[:limit]]}

    async def recent_incidents(self, only_open: bool = True, limit: int = 8) -> dict:
        q = select(Incident)
        if only_open:
            q = q.where(Incident.is_resolved.is_(False))
        rows = (await self.db.execute(q.order_by(Incident.occurred_at.desc()).limit(limit))).scalars().all()
        return {"count": len(rows), "incidents": [
            {"number": i.incident_number, "type": i.incident_type.value, "severity": i.severity.value,
             "title": i.title, "location": i.location, "resolved": i.is_resolved,
             "occurred_at": i.occurred_at.isoformat()} for i in rows]}

    async def fuel_analytics(self) -> dict:
        data = await FuelService(self.db).analytics(days=60)
        data["per_truck"] = data["per_truck"][:5]
        data.pop("weekly", None)
        return data

    async def driver_leaderboard(self, limit: int = 5) -> dict:
        rows = await self.intel.driver_leaderboard()
        trim = lambda r: {k: r[k] for k in ("driver_name", "score", "tier", "strengths", "improvements")}
        return {"top": [trim(r) for r in rows[:limit]], "bottom": [trim(r) for r in rows[-3:]]}

    async def optimize_route(self, start: str, stops: list[str], return_to_start: bool = False) -> dict:
        try:
            result = IntelligenceService.optimize_route(start, stops, return_to_start)
        except Exception as exc:
            return {"error": str(getattr(exc, "detail", exc))}
        result.pop("path", None)
        return result

    async def available_equipment(self, trailer_type: str | None = None) -> dict:
        q = select(Trailer).where(Trailer.is_active.is_(True), Trailer.status == TrailerStatus.AVAILABLE)
        if trailer_type:
            q = q.where(Trailer.trailer_type == trailer_type)
        trailers = (await self.db.execute(q.limit(15))).scalars().all()
        return {"trailers": [{"number": t.trailer_number, "type": t.trailer_type.value,
                              "capacity_lbs": t.capacity_lbs, "location": t.current_location} for t in trailers]}

    async def search_knowledge_base(self, query: str) -> dict:
        return {"results": knowledge_base.search(query, k=4)}


ToolFn = Callable[..., Awaitable[dict]]

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {"name": "fleet_summary", "description": "Live KPIs, availability counts and active alerts for the whole fleet.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "list_available_drivers", "description": "Drivers free for dispatch, sorted by remaining HOS drive time.",
     "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "get_driver", "description": "Profile, HOS clocks, performance and current load for one driver by name.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "list_loads", "description": "List loads filtered by status (pending, assigned, in_transit, delivered, cancelled, or 'active').",
     "parameters": {"type": "object", "properties": {"status": {"type": "string"}, "limit": {"type": "integer"}}}},
    {"name": "get_load", "description": "Details for one load by load number, e.g. FM-100012.",
     "parameters": {"type": "object", "properties": {"load_number": {"type": "string"}}, "required": ["load_number"]}},
    {"name": "recommend_drivers_for_load", "description": "AI dispatch: rank the best drivers (plus truck & trailer) for a pending load.",
     "parameters": {"type": "object", "properties": {"load_number": {"type": "string"}}, "required": ["load_number"]}},
    {"name": "predict_eta", "description": "Predict ETA and on-time probability for a load, accounting for HOS rests, breaks and open incidents.",
     "parameters": {"type": "object", "properties": {"load_number": {"type": "string"}}, "required": ["load_number"]}},
    {"name": "at_risk_loads", "description": "Active loads at risk of arriving late.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "maintenance_forecast", "description": "Predictive maintenance: trucks ranked by breakdown risk with recommended actions.",
     "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "recent_incidents", "description": "Recent incidents (open only by default).",
     "parameters": {"type": "object", "properties": {"only_open": {"type": "boolean"}, "limit": {"type": "integer"}}}},
    {"name": "fuel_analytics", "description": "Fuel spend, fleet MPG, worst-performing trucks and savings insights.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "driver_leaderboard", "description": "Driver performance scores, tiers, strengths and coaching areas.",
     "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "optimize_route", "description": "Optimise a multi-stop route. Locations are 'City, ST' strings.",
     "parameters": {"type": "object", "properties": {
         "start": {"type": "string"}, "stops": {"type": "array", "items": {"type": "string"}},
         "return_to_start": {"type": "boolean"}}, "required": ["start", "stops"]}},
    {"name": "available_equipment", "description": "Available trailers, optionally filtered by type (dry_van, reefer, flatbed, step_deck, tanker, lowboy).",
     "parameters": {"type": "object", "properties": {"trailer_type": {"type": "string"}}}},
    {"name": "search_knowledge_base", "description": "Search company policies, SOPs and FMCSA regulations.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
]


def openai_tools() -> list[dict]:
    return [{"type": "function", "function": s} for s in TOOL_SCHEMAS]


async def run_tool(tools: FleetTools, name: str, arguments: str | dict | None) -> dict:
    fn: ToolFn | None = getattr(tools, name, None) if name in {s["name"] for s in TOOL_SCHEMAS} else None
    if fn is None:
        return {"error": f"Unknown tool '{name}'."}
    try:
        args = json.loads(arguments) if isinstance(arguments, str) and arguments else (arguments or {})
        return await fn(**args)
    except TypeError as exc:
        return {"error": f"Bad arguments for {name}: {exc}"}
