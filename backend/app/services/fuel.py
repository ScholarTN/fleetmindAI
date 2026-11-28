from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.exceptions import BusinessRuleError
from app.models import FuelLog, Truck
from app.repositories import FuelLogRepository
from app.services.base import CRUDService

CO2_KG_PER_GALLON_DIESEL = 10.18  # EPA emission factor


class FuelService(CRUDService[FuelLog]):
    repository_cls = FuelLogRepository
    entity_name = "Fuel log"

    async def create(self, payload) -> FuelLog:
        truck = await self.db.get(Truck, payload.truck_id)
        if not truck or not truck.is_active:
            raise BusinessRuleError("Truck not found.")
        data = payload.model_dump()
        data["fueled_at"] = data.get("fueled_at") or datetime.now(UTC)
        data["total_cost"] = round(data["gallons"] * data["price_per_gallon"], 2)
        log = await super().create(data)
        if payload.odometer > truck.mileage:
            truck.mileage = payload.odometer
        truck.fuel_level = min(100.0, truck.fuel_level + payload.gallons / truck.tank_capacity_gal * 100)
        await self.db.flush()
        return log

    async def analytics(self, days: int = 90) -> dict:
        since = datetime.now(UTC) - timedelta(days=days)
        logs = list((await self.db.execute(
            select(FuelLog).where(FuelLog.fueled_at >= since).order_by(FuelLog.truck_id, FuelLog.odometer)
        )).scalars().all())
        trucks = {t.id: t for t in (await self.db.execute(select(Truck))).scalars().all()}

        per_truck: dict[str, dict] = defaultdict(lambda: {"gallons": 0.0, "cost": 0.0, "miles": 0, "fills": 0})
        weekly: dict[str, dict] = defaultdict(lambda: {"gallons": 0.0, "cost": 0.0})
        last_odo: dict[str, int] = {}
        for log in logs:
            t = per_truck[log.truck_id]
            t["fills"] += 1
            t["cost"] += log.total_cost
            fueled_at = log.fueled_at if log.fueled_at.tzinfo else log.fueled_at.replace(tzinfo=UTC)
            week = (fueled_at - timedelta(days=fueled_at.weekday())).date().isoformat()
            weekly[week]["gallons"] += log.gallons
            weekly[week]["cost"] += log.total_cost
            # MPG needs a previous fill-up to measure the miles burned on these gallons.
            if log.truck_id in last_odo and log.odometer > last_odo[log.truck_id]:
                t["miles"] += log.odometer - last_odo[log.truck_id]
                t["gallons"] += log.gallons
            last_odo[log.truck_id] = log.odometer

        rows = []
        for truck_id, t in per_truck.items():
            truck = trucks.get(truck_id)
            mpg = t["miles"] / t["gallons"] if t["gallons"] else None
            rows.append({
                "truck_id": truck_id,
                "truck_number": truck.truck_number if truck else truck_id[:8],
                "fills": t["fills"],
                "total_cost": round(t["cost"], 2),
                "miles": t["miles"],
                "mpg": round(mpg, 2) if mpg else None,
                "cost_per_mile": round(t["cost"] / t["miles"], 3) if t["miles"] else None,
            })
        with_mpg = [r for r in rows if r["mpg"]]
        fleet_avg = sum(r["mpg"] for r in with_mpg) / len(with_mpg) if with_mpg else None
        for r in rows:
            r["vs_fleet_pct"] = round((r["mpg"] / fleet_avg - 1) * 100, 1) if r["mpg"] and fleet_avg else None
        rows.sort(key=lambda r: (r["mpg"] is None, r["mpg"] or 0))

        total_gallons = sum(l.gallons for l in logs)
        total_cost = sum(l.total_cost for l in logs)
        insights = []
        if fleet_avg:
            worst = [r for r in with_mpg if r["vs_fleet_pct"] is not None and r["vs_fleet_pct"] < -8]
            for r in worst[:3]:
                insights.append(
                    f"{r['truck_number']} runs {abs(r['vs_fleet_pct'])}% below fleet MPG — check tire pressure, "
                    "idle time and injector health."
                )
            potential = sum(
                (r["miles"] / r["mpg"] - r["miles"] / fleet_avg) for r in with_mpg if r["mpg"] < fleet_avg
            )
            avg_price = total_cost / total_gallons if total_gallons else 0
            if potential > 0:
                insights.append(
                    f"Bringing below-average trucks up to the fleet mean would save ≈{potential:,.0f} gal "
                    f"(${potential * avg_price:,.0f}) over {days} days."
                )
        return {
            "period_days": days,
            "total_gallons": round(total_gallons, 1),
            "total_cost": round(total_cost, 2),
            "avg_price_per_gallon": round(total_cost / total_gallons, 3) if total_gallons else 0,
            "fleet_avg_mpg": round(fleet_avg, 2) if fleet_avg else None,
            "co2_tonnes": round(total_gallons * CO2_KG_PER_GALLON_DIESEL / 1000, 2),
            "per_truck": rows,
            "weekly": [{"week": k, "gallons": round(v["gallons"], 1), "cost": round(v["cost"], 2)}
                       for k, v in sorted(weekly.items())],
            "insights": insights,
        }
