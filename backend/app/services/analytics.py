from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache
from app.models import (
    ACTIVE_LOAD_STATUSES,
    Driver,
    FuelLog,
    Incident,
    IncidentSeverity,
    Load,
    LoadStatus,
    MaintenanceRecord,
    Truck,
)
from app.services.drivers import DriverService
from app.services.fleet import TrailerService, TruckService
from app.services.incidents import IncidentService
from app.services.loads import LoadService


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class AnalyticsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def dashboard(self) -> dict:
        cached = await cache.get("analytics:dashboard")
        if cached:
            return {**cached, "cached": True}
        data = await self._build_dashboard()
        await cache.set("analytics:dashboard", data, ttl=15)
        return {**data, "cached": False}

    async def _build_dashboard(self) -> dict:
        now = datetime.now(UTC)
        loads = list((await self.db.execute(select(Load))).scalars().all())
        drivers = await DriverService(self.db).stats()
        trucks = await TruckService(self.db).stats()
        trailers = await TrailerService(self.db).stats()
        incidents = await IncidentService(self.db).stats()
        load_stats = await LoadService(self.db).stats()

        delivered = [l for l in loads if l.status == LoadStatus.DELIVERED and l.delivery_actual]
        delivered_30 = [l for l in delivered if _aware(l.delivery_actual) >= now - timedelta(days=30)]
        on_time = [l for l in delivered_30 if _aware(l.delivery_actual) <= _aware(l.delivery_appointment)]
        revenue_30 = sum(l.rate_usd for l in delivered_30)
        miles_30 = sum(l.estimated_miles for l in delivered_30)
        active = [l for l in loads if l.status in ACTIVE_LOAD_STATUSES]

        # Revenue + volume trend (last 14 complete days, by delivery date)
        trend = {(now - timedelta(days=i)).date().isoformat(): {"revenue": 0.0, "loads": 0, "miles": 0}
                 for i in range(14, 0, -1)}
        for l in delivered:
            key = _aware(l.delivery_actual).date().isoformat()
            if key in trend:
                trend[key]["revenue"] += l.rate_usd
                trend[key]["loads"] += 1
                trend[key]["miles"] += l.estimated_miles

        customers: dict[str, float] = defaultdict(float)
        lanes: dict[str, dict] = defaultdict(lambda: {"loads": 0, "revenue": 0.0, "miles": 0})
        for l in loads:
            if l.status == LoadStatus.CANCELLED:
                continue
            customers[l.customer_name] += l.rate_usd
            lane = f"{l.origin_state} → {l.dest_state}"
            lanes[lane]["loads"] += 1
            lanes[lane]["revenue"] += l.rate_usd
            lanes[lane]["miles"] += l.estimated_miles

        fuel_30 = await self.db.scalar(
            select(func.sum(FuelLog.total_cost)).where(FuelLog.fueled_at >= now - timedelta(days=30))
        ) or 0
        maint_30 = await self.db.scalar(
            select(func.sum(MaintenanceRecord.cost_usd)).where(MaintenanceRecord.completed_date >= date.today() - timedelta(days=30))
        ) or 0

        return {
            "generated_at": now.isoformat(),
            "kpis": {
                "active_loads": len(active),
                "in_transit": load_stats["in_transit"],
                "pending_loads": load_stats["pending"],
                "delivered_30d": len(delivered_30),
                "revenue_30d": round(revenue_30, 2),
                "rate_per_mile_30d": round(revenue_30 / miles_30, 2) if miles_30 else 0,
                "on_time_rate_30d": round(len(on_time) / len(delivered_30), 3) if delivered_30 else None,
                "fleet_utilization": trucks["utilization_rate"],
                "available_drivers": drivers["available"],
                "available_trucks": trucks["available"],
                "open_incidents": incidents["open"],
                "critical_incidents": incidents["open_by_severity"]["critical"] + incidents["open_by_severity"]["high"],
                "fuel_cost_30d": round(fuel_30, 2),
                "maintenance_cost_30d": round(maint_30, 2),
                "operating_ratio_30d": round((fuel_30 + maint_30) / revenue_30, 3) if revenue_30 else None,
            },
            "drivers": drivers,
            "trucks": trucks,
            "trailers": trailers,
            "incidents": incidents,
            "loads": load_stats,
            "trend": [{"date": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in trend.items()],
            "top_customers": [{"customer": c, "revenue": round(r, 2)}
                              for c, r in sorted(customers.items(), key=lambda x: -x[1])[:6]],
            "top_lanes": [{"lane": k, **{kk: round(vv, 2) for kk, vv in v.items()}}
                          for k, v in sorted(lanes.items(), key=lambda x: -x[1]["revenue"])[:6]],
            "alerts": await self._alerts(),
        }

    async def _alerts(self) -> list[dict]:
        alerts: list[dict] = []
        incidents = (await self.db.execute(
            select(Incident).where(
                Incident.is_resolved.is_(False),
                Incident.severity.in_([IncidentSeverity.CRITICAL, IncidentSeverity.HIGH]),
            ).order_by(Incident.occurred_at.desc()).limit(5)
        )).scalars().all()
        for i in incidents:
            alerts.append({"level": "critical" if i.severity == IncidentSeverity.CRITICAL else "warning",
                           "category": "incident", "title": i.title, "detail": i.location or "",
                           "entity_id": i.id})
        drivers = (await self.db.execute(
            select(Driver).where(Driver.is_active.is_(True), Driver.current_load_id.is_not(None),
                                 Driver.hos_drive_remaining < 2)
        )).scalars().all()
        for d in drivers:
            alerts.append({"level": "warning", "category": "hos",
                           "title": f"{d.full_name} has {d.hos_drive_remaining:.1f} h drive time left",
                           "detail": "Plan a 10-hour reset or relay", "entity_id": d.id})
        trucks = (await self.db.execute(
            select(Truck).where(Truck.is_active.is_(True), Truck.next_service_date < date.today())
        )).scalars().all()
        for t in trucks[:5]:
            alerts.append({"level": "warning", "category": "maintenance",
                           "title": f"{t.truck_number} service overdue",
                           "detail": f"Due {t.next_service_date.isoformat()}", "entity_id": t.id})
        low_fuel = (await self.db.execute(
            select(Truck).where(Truck.is_active.is_(True), Truck.fuel_level < 20)
        )).scalars().all()
        for t in low_fuel[:3]:
            alerts.append({"level": "info", "category": "fuel", "title": f"{t.truck_number} fuel at {t.fuel_level:.0f}%",
                           "detail": t.current_location or "", "entity_id": t.id})
        cdl = (await self.db.execute(
            select(Driver).where(Driver.is_active.is_(True), Driver.cdl_expiry <= date.today() + timedelta(days=45))
        )).scalars().all()
        for d in cdl[:3]:
            alerts.append({"level": "info", "category": "compliance",
                           "title": f"{d.full_name}'s CDL expires {d.cdl_expiry.isoformat()}",
                           "detail": "Renewal required", "entity_id": d.id})
        return alerts

    async def live_positions(self) -> list[dict]:
        trucks = (await self.db.execute(
            select(Truck).where(Truck.is_active.is_(True), Truck.current_lat.is_not(None))
        )).scalars().all()
        loads = {l.id: l for l in (await self.db.execute(
            select(Load).where(Load.status.in_(ACTIVE_LOAD_STATUSES))
        )).scalars().all()}
        drivers = {d.id: d for d in (await self.db.execute(select(Driver))).scalars().all()}
        out = []
        for t in trucks:
            load = loads.get(t.current_load_id) if t.current_load_id else None
            driver = drivers.get(t.assigned_driver_id) if t.assigned_driver_id else None
            out.append({
                "truck_id": t.id, "truck_number": t.truck_number, "status": t.status.value,
                "lat": t.current_lat, "lon": t.current_lon, "location": t.current_location,
                "fuel_level": round(t.fuel_level, 1), "driver_name": driver.full_name if driver else None,
                "load_number": load.load_number if load else None,
                "load_id": load.id if load else None,
                "origin": load.origin if load else None, "destination": load.destination if load else None,
                "progress_pct": round(load.progress_pct, 1) if load else None,
            })
        return out
