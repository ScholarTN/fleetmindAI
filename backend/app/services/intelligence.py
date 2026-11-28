"""
FleetMind decision engines. These are transparent, explainable models
(weighted scoring + operations-research heuristics) so every recommendation
can be justified to a dispatcher — and they work without an LLM.
"""
import math
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import geo
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.models import (
    ACTIVE_LOAD_STATUSES,
    Driver,
    DriverAvailability,
    Incident,
    IncidentType,
    Load,
    LoadStatus,
    Trailer,
    TrailerStatus,
    Truck,
    TruckStatus,
)

AVG_SPEED_MPH = 55.0
DIESEL_PRICE = 3.85
DEFAULT_MPG = 6.8
CO2_KG_PER_GAL = 10.18
INCIDENT_DELAY_HOURS = {
    IncidentType.BREAKDOWN: 4.0, IncidentType.ACCIDENT: 6.0, IncidentType.WEATHER_DELAY: 3.0,
    IncidentType.TRAFFIC_DELAY: 1.5, IncidentType.FLAT_TIRE: 2.0, IncidentType.ROAD_CLOSURE: 2.0,
    IncidentType.DOT_INSPECTION: 1.0, IncidentType.CUSTOMER_DELAY: 3.0, IncidentType.DETENTION: 2.0,
    IncidentType.FUEL_ISSUE: 1.0, IncidentType.DRIVER_ILLNESS: 8.0, IncidentType.CARGO_ISSUE: 2.0,
}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def drive_plan(miles: float, drive_left: float = 11.0, duty_left: float = 14.0) -> dict:
    """Total elapsed hours for a trip, inserting FMCSA-required breaks/rests."""
    drive_hours = miles / AVG_SPEED_MPH
    remaining, elapsed, rests, breaks = drive_hours, 0.0, 0, 0
    window = max(0.0, min(drive_left, duty_left))
    since_break = 0.0
    while remaining > 1e-6:
        if window <= 1e-6:
            elapsed += 10.0  # 10 consecutive hours off duty resets 11/14 clocks
            rests += 1
            window, since_break = 11.0, 0.0
            continue
        chunk = min(remaining, window, 8.0 - since_break)
        elapsed += chunk
        remaining -= chunk
        window -= chunk
        since_break += chunk
        if since_break >= 8.0 - 1e-6 and remaining > 1e-6:
            elapsed += 0.5  # 30-minute break after 8 cumulative driving hours
            breaks += 1
            since_break = 0.0
    return {"drive_hours": round(drive_hours, 2), "elapsed_hours": round(elapsed, 2),
            "rest_periods": rests, "breaks": breaks}


class IntelligenceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── ETA prediction ──────────────────────────────────────────────────────
    async def predict_eta(self, load_id: str) -> dict:
        load = await self.db.get(Load, load_id)
        if not load:
            raise NotFoundError("Load not found.")
        driver = await self.db.get(Driver, load.assigned_driver_id) if load.assigned_driver_id else None
        now = datetime.now(UTC)
        if load.status == LoadStatus.DELIVERED:
            return {"load_id": load.id, "load_number": load.load_number, "status": "delivered",
                    "eta": load.delivery_actual, "on_time_probability": 1.0 if load.delivery_actual
                    and _aware(load.delivery_actual) <= _aware(load.delivery_appointment) else 0.0,
                    "factors": ["Load already delivered."]}

        started = load.status in (LoadStatus.IN_TRANSIT, LoadStatus.AT_DELIVERY)
        remaining_miles = load.estimated_miles * (1 - (load.progress_pct or 0) / 100) if started else load.estimated_miles
        departure = now if started else max(now, _aware(load.pickup_appointment)) + timedelta(hours=1.5)
        plan = drive_plan(
            remaining_miles,
            driver.hos_drive_remaining if driver else 11.0,
            driver.hos_duty_remaining if driver else 14.0,
        )
        open_incidents = (await self.db.execute(
            select(Incident).where(Incident.load_id == load.id, Incident.is_resolved.is_(False))
        )).scalars().all()
        incident_delay = sum(INCIDENT_DELAY_HOURS.get(i.incident_type, 1.0) for i in open_incidents)
        # Metro congestion buffer at both ends + a small proportional traffic factor
        traffic_buffer = 0.5 + plan["drive_hours"] * 0.04
        total_hours = plan["elapsed_hours"] + incident_delay + traffic_buffer
        eta = departure + timedelta(hours=total_hours)
        slack = (_aware(load.delivery_appointment) - eta).total_seconds() / 3600
        # Logistic curve: ~50% at zero slack, ~90% with 4h of buffer
        on_time = 1 / (1 + math.exp(-0.55 * slack))
        factors = [f"{remaining_miles:,.0f} mi remaining at {AVG_SPEED_MPH:.0f} mph avg ({plan['drive_hours']} h driving)"]
        if plan["rest_periods"]:
            factors.append(f"{plan['rest_periods']} × 10-hour HOS rest required")
        if plan["breaks"]:
            factors.append(f"{plan['breaks']} × 30-minute break (8-hour rule)")
        if incident_delay:
            factors.append(f"+{incident_delay:.1f} h from {len(open_incidents)} open incident(s)")
        factors.append(f"+{traffic_buffer:.1f} h traffic / terminal buffer")
        load.predicted_eta = eta
        await self.db.flush()
        return {
            "load_id": load.id, "load_number": load.load_number, "status": load.status.value,
            "eta": eta, "delivery_appointment": load.delivery_appointment,
            "slack_hours": round(slack, 1), "on_time_probability": round(on_time, 3),
            "risk": "high" if on_time < 0.5 else "medium" if on_time < 0.8 else "low",
            "remaining_miles": round(remaining_miles), "total_hours": round(total_hours, 1),
            "factors": factors,
        }

    # ── Predictive maintenance ──────────────────────────────────────────────
    async def maintenance_risk(self, truck: Truck, breakdowns_90d: int = 0) -> dict:
        today = date.today()
        mileage_ratio = truck.miles_since_service / max(truck.service_interval_miles, 1)
        days_since = (today - truck.last_service_date).days if truck.last_service_date else 180
        age = max(0, today.year - truck.year)
        components = {
            "miles_since_service": min(mileage_ratio, 1.5) / 1.5 * 40,
            "days_since_service": min(days_since / 120, 1.0) * 20,
            "vehicle_age": min(age / 12, 1.0) * 15,
            "lifetime_mileage": min(truck.mileage / 900_000, 1.0) * 10,
            "recent_breakdowns": min(breakdowns_90d / 3, 1.0) * 15,
        }
        score = round(sum(components.values()), 1)
        daily_miles = 450
        miles_left = truck.service_interval_miles - truck.miles_since_service
        days_to_service = max(0, int(miles_left / daily_miles))
        if truck.next_service_date:
            days_to_service = min(days_to_service, max(0, (truck.next_service_date - today).days))
        level = "critical" if score >= 70 else "high" if score >= 50 else "medium" if score >= 30 else "low"
        factors = []
        if mileage_ratio >= 1:
            factors.append(f"Overdue: {truck.miles_since_service:,} mi since last service (interval {truck.service_interval_miles:,})")
        elif mileage_ratio >= 0.8:
            factors.append(f"{mileage_ratio:.0%} of service interval used")
        if days_since > 90:
            factors.append(f"{days_since} days since last service")
        if age >= 6:
            factors.append(f"{age}-year-old tractor")
        if breakdowns_90d:
            factors.append(f"{breakdowns_90d} breakdown/tire incident(s) in last 90 days")
        if truck.mileage > 600_000:
            factors.append(f"High lifetime mileage ({truck.mileage:,} mi)")
        action = {
            "critical": "Pull from dispatch and schedule preventive maintenance within 48 hours.",
            "high": "Schedule service this week; avoid long-haul assignments.",
            "medium": "Plan service at the next home-terminal visit.",
            "low": "No action needed — continue routine monitoring.",
        }[level]
        return {
            "truck_id": truck.id, "truck_number": truck.truck_number, "make": truck.make, "model": truck.model,
            "status": truck.status.value, "risk_score": score, "risk_level": level,
            "failure_probability_30d": round(min(0.95, (score / 100) ** 1.6), 3),
            "days_to_service": days_to_service, "miles_since_service": truck.miles_since_service,
            "components": {k: round(v, 1) for k, v in components.items()},
            "factors": factors or ["Within normal operating parameters"], "recommended_action": action,
        }

    async def fleet_maintenance_forecast(self) -> list[dict]:
        trucks = (await self.db.execute(select(Truck).where(Truck.is_active.is_(True)))).scalars().all()
        since = datetime.now(UTC) - timedelta(days=90)
        rows = await self.db.execute(
            select(Incident.truck_id, func.count(Incident.id))
            .where(Incident.truck_id.is_not(None), Incident.occurred_at >= since,
                   Incident.incident_type.in_([IncidentType.BREAKDOWN, IncidentType.FLAT_TIRE]))
            .group_by(Incident.truck_id)
        )
        breakdowns = dict(rows.all())
        results = [await self.maintenance_risk(t, breakdowns.get(t.id, 0)) for t in trucks]
        return sorted(results, key=lambda r: r["risk_score"], reverse=True)

    # ── AI dispatch recommendations ─────────────────────────────────────────
    async def recommend_drivers(self, load_id: str, limit: int = 5) -> dict:
        load = await self.db.get(Load, load_id)
        if not load:
            raise NotFoundError("Load not found.")
        if load.status not in (LoadStatus.PENDING, LoadStatus.ASSIGNED):
            raise BusinessRuleError(f"Load is {load.status.value}; recommendations apply to pending loads.")
        origin = geo.lookup_city(load.origin_city, load.origin_state)
        trip = drive_plan(load.estimated_miles)
        needed_today = min(trip["drive_hours"], 11.0)

        drivers = (await self.db.execute(
            select(Driver).where(
                Driver.is_active.is_(True),
                Driver.current_load_id.is_(None),
                Driver.availability.in_([DriverAvailability.AVAILABLE, DriverAvailability.LIMITED]),
            )
        )).scalars().all()
        trucks = (await self.db.execute(
            select(Truck).where(Truck.is_active.is_(True), Truck.status == TruckStatus.AVAILABLE)
        )).scalars().all()
        trailers = (await self.db.execute(
            select(Trailer).where(
                Trailer.is_active.is_(True), Trailer.status == TrailerStatus.AVAILABLE,
                Trailer.trailer_type == load.trailer_type_required, Trailer.capacity_lbs >= load.weight_lbs,
            )
        )).scalars().all()

        def dist(a_loc, a_lat=None, a_lon=None) -> float | None:
            point = (a_lat, a_lon) if a_lat is not None and a_lon is not None else geo.lookup(a_loc)
            return geo.road_miles(point, origin) if point and origin else None

        trailer = min(trailers, key=lambda t: dist(t.current_location) or 9e9, default=None)
        candidates = []
        for d in drivers:
            deadhead = dist(d.current_location, d.current_lat, d.current_lon)
            deadhead_val = deadhead if deadhead is not None else 500
            truck = next((t for t in trucks if t.id == d.assigned_truck_id), None) or min(
                (t for t in trucks if not t.assigned_driver_id or t.assigned_driver_id == d.id),
                key=lambda t: geo.road_miles(
                    (t.current_lat, t.current_lon), (d.current_lat, d.current_lon)
                ) if t.current_lat and d.current_lat else 9e9,
                default=None,
            )
            hours_to_pickup = deadhead_val / AVG_SPEED_MPH
            pickup_in = (_aware(load.pickup_appointment) - datetime.now(UTC)).total_seconds() / 3600
            scores = {
                "proximity": max(0.0, 1 - deadhead_val / 600) * 35,
                "hos": min(1.0, d.hos_drive_remaining / max(needed_today + hours_to_pickup, 1)) * 25,
                "safety": d.safety_score / 100 * 20,
                "on_time": d.on_time_delivery_rate * 15,
                "cycle": min(1.0, d.hos_cycle_remaining / 40) * 5,
            }
            score = round(sum(scores.values()), 1)
            reasons, warnings = [], []
            reasons.append(f"{deadhead_val:,.0f} mi deadhead from {d.current_location or d.home_base}")
            reasons.append(f"{d.hos_drive_remaining:.1f} h drive time left ({hours_to_pickup:.1f} h to reach pickup)")
            if d.safety_score >= 92:
                reasons.append(f"Excellent safety score ({d.safety_score:.0f})")
            if d.on_time_delivery_rate >= 0.95:
                reasons.append(f"{d.on_time_delivery_rate:.0%} on-time delivery")
            if d.hos_drive_remaining < needed_today + hours_to_pickup:
                warnings.append("Will need a 10-hour reset before completing the first leg")
            if hours_to_pickup > pickup_in > 0:
                warnings.append("May miss the pickup appointment")
            if d.cdl_expiry and d.cdl_expiry < date.today() + timedelta(days=30):
                warnings.append("CDL expires within 30 days")
            if not truck:
                warnings.append("No available tractor nearby")
            if not trailer:
                warnings.append(f"No available {load.trailer_type_required.value.replace('_', ' ')} trailer")
            candidates.append({
                "driver_id": d.id, "driver_name": d.full_name, "location": d.current_location,
                "score": score, "score_breakdown": {k: round(v, 1) for k, v in scores.items()},
                "deadhead_miles": round(deadhead_val), "hos_drive_remaining": d.hos_drive_remaining,
                "safety_score": d.safety_score, "on_time_rate": d.on_time_delivery_rate,
                "suggested_truck_id": truck.id if truck else None,
                "suggested_truck_number": truck.truck_number if truck else None,
                "suggested_trailer_id": trailer.id if trailer else None,
                "suggested_trailer_number": trailer.trailer_number if trailer else None,
                "reasons": reasons, "warnings": warnings,
            })
        candidates.sort(key=lambda c: c["score"], reverse=True)
        return {
            "load_id": load.id, "load_number": load.load_number,
            "lane": f"{load.origin} → {load.destination}", "miles": load.estimated_miles,
            "trip_plan": trip, "recommendations": candidates[:limit],
            "candidates_evaluated": len(candidates),
        }

    # ── Route optimisation ──────────────────────────────────────────────────
    @staticmethod
    def optimize_route(start: str, stops: list[str], return_to_start: bool = False, mpg: float = DEFAULT_MPG) -> dict:
        start_pt = geo.lookup(start)
        if not start_pt:
            raise BusinessRuleError(f"Unknown start location '{start}'.")
        points = []
        for s in stops:
            p = geo.lookup(s)
            if not p:
                raise BusinessRuleError(f"Unknown stop '{s}'. Use 'City, ST' from the supported hub list.")
            points.append((s, p))
        if not points:
            raise BusinessRuleError("Provide at least one stop.")

        def leg(a, b) -> float:
            return geo.road_miles(a, b)

        def tour_len(order: list[int]) -> float:
            seq = [start_pt] + [points[i][1] for i in order] + ([start_pt] if return_to_start else [])
            return sum(leg(seq[i], seq[i + 1]) for i in range(len(seq) - 1))

        original = list(range(len(points)))
        # Nearest-neighbour construction …
        remaining, order, cur = set(original), [], start_pt
        while remaining:
            nxt = min(remaining, key=lambda i: leg(cur, points[i][1]))
            order.append(nxt)
            remaining.remove(nxt)
            cur = points[nxt][1]
        # … improved with 2-opt local search
        improved = True
        while improved:
            improved = False
            for i in range(len(order) - 1):
                for j in range(i + 1, len(order)):
                    candidate = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                    if tour_len(candidate) + 1e-6 < tour_len(order):
                        order, improved = candidate, True

        seq = [(start, start_pt)] + [points[i] for i in order] + ([(start, start_pt)] if return_to_start else [])
        legs = []
        for i in range(len(seq) - 1):
            miles = leg(seq[i][1], seq[i + 1][1])
            legs.append({"from": seq[i][0], "to": seq[i + 1][0], "miles": round(miles),
                         "drive_hours": round(miles / AVG_SPEED_MPH, 1)})
        total = sum(l["miles"] for l in legs)
        original_total = tour_len(original)
        plan = drive_plan(total)
        gallons = total / mpg
        return {
            "start": start, "optimized_stops": [points[i][0] for i in order], "legs": legs,
            "total_miles": round(total), "original_miles": round(original_total),
            "miles_saved": round(max(0, original_total - total)),
            "savings_pct": round(max(0, (original_total - total) / original_total * 100), 1) if original_total else 0,
            "drive_hours": plan["drive_hours"], "elapsed_hours": plan["elapsed_hours"],
            "rest_periods": plan["rest_periods"], "breaks": plan["breaks"],
            "fuel_gallons": round(gallons, 1), "fuel_cost": round(gallons * DIESEL_PRICE, 2),
            "co2_kg": round(gallons * CO2_KG_PER_GAL),
            "path": [{"name": name, "lat": p[0], "lon": p[1]} for name, p in seq],
            "algorithm": "nearest-neighbour + 2-opt",
        }

    # ── Driver performance insights ─────────────────────────────────────────
    @staticmethod
    def driver_insight(d: Driver) -> dict:
        hos_compliance = max(0.0, 1 - d.hos_violations / 5)
        detention_eff = max(0.0, 1 - d.detention_hours_mtd / 30)
        utilisation = min(1.0, d.total_miles_ytd / 110_000)
        components = {
            "safety": d.safety_score / 100 * 35,
            "on_time": d.on_time_delivery_rate * 30,
            "hos_compliance": hos_compliance * 15,
            "productivity": utilisation * 15,
            "detention": detention_eff * 5,
        }
        score = round(sum(components.values()), 1)
        tier = "Elite" if score >= 88 else "Strong" if score >= 78 else "Developing" if score >= 65 else "At risk"
        strengths, improve = [], []
        (strengths if d.safety_score >= 90 else improve if d.safety_score < 80 else []).append(
            f"Safety score {d.safety_score:.0f}")
        (strengths if d.on_time_delivery_rate >= 0.95 else improve if d.on_time_delivery_rate < 0.88 else []).append(
            f"On-time rate {d.on_time_delivery_rate:.0%}")
        if d.hos_violations:
            improve.append(f"{d.hos_violations} HOS violation(s) — schedule ELD refresher training")
        else:
            strengths.append("Zero HOS violations")
        if d.total_miles_ytd >= 95_000:
            strengths.append(f"High productivity ({d.total_miles_ytd:,} mi YTD)")
        if d.detention_hours_mtd > 12:
            improve.append(f"{d.detention_hours_mtd:.0f} h detention this month — review facility assignments")
        return {
            "driver_id": d.id, "driver_name": d.full_name, "score": score, "tier": tier,
            "components": {k: round(v, 1) for k, v in components.items()},
            "strengths": strengths, "improvements": improve,
            "safety_score": d.safety_score, "on_time_rate": d.on_time_delivery_rate,
            "miles_ytd": d.total_miles_ytd, "hos_violations": d.hos_violations,
        }

    async def driver_leaderboard(self) -> list[dict]:
        drivers = (await self.db.execute(select(Driver).where(Driver.is_active.is_(True)))).scalars().all()
        return sorted((self.driver_insight(d) for d in drivers), key=lambda r: r["score"], reverse=True)

    async def at_risk_loads(self) -> list[dict]:
        loads = (await self.db.execute(select(Load).where(Load.status.in_(ACTIVE_LOAD_STATUSES)))).scalars().all()
        results = []
        for load in loads:
            eta = await self.predict_eta(load.id)
            if eta.get("risk") in ("high", "medium"):
                results.append(eta)
        return sorted(results, key=lambda r: r["on_time_probability"])
