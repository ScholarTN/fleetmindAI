from datetime import date, timedelta

from sqlalchemy import func, select

from app.core import geo
from app.core.exceptions import BusinessRuleError
from app.models import Driver, Trailer, TrailerStatus, Truck, TruckStatus
from app.repositories import DriverRepository, TrailerRepository, TruckRepository
from app.services.base import CRUDService


class TruckService(CRUDService[Truck]):
    repository_cls = TruckRepository
    entity_name = "Truck"
    unique_fields = ("truck_number", "vin", "license_plate")

    @staticmethod
    def _with_coords(data: dict) -> dict:
        if data.get("current_location") and "current_lat" not in data:
            coords = geo.lookup(data["current_location"])
            if coords:
                data["current_lat"], data["current_lon"] = coords
        return data

    async def create(self, payload) -> Truck:
        data = self._with_coords(payload.model_dump())
        data["last_service_mileage"] = data.get("mileage", 0)
        if data.get("last_service_date") and not data.get("next_service_date"):
            data["next_service_date"] = data["last_service_date"] + timedelta(days=90)
        return await super().create(data)

    async def update(self, obj_id: str, payload) -> Truck:
        return await super().update(obj_id, self._with_coords(payload.model_dump(exclude_unset=True)))

    async def assign_driver(self, truck_id: str, driver_id: str | None) -> Truck:
        truck = await self.get(truck_id)
        drivers = DriverRepository(self.db)
        if truck.assigned_driver_id and truck.assigned_driver_id != driver_id:
            previous = await drivers.get(truck.assigned_driver_id)
            if previous:
                previous.assigned_truck_id = None
        if driver_id:
            driver = await drivers.get(driver_id)
            if not driver or not driver.is_active:
                raise BusinessRuleError("Driver not found.")
            if truck.status == TruckStatus.OUT_OF_SERVICE:
                raise BusinessRuleError(f"Truck {truck.truck_number} is out of service.")
            if driver.assigned_truck_id and driver.assigned_truck_id != truck_id:
                old_truck = await self.repo.get(driver.assigned_truck_id)
                if old_truck:
                    old_truck.assigned_driver_id = None
            driver.assigned_truck_id = truck.id
        truck.assigned_driver_id = driver_id
        await self.db.flush()
        await self.db.refresh(truck)
        return truck

    async def stats(self) -> dict:
        base = select(func.count(Truck.id)).where(Truck.is_active.is_(True))
        by_status = {s.value: await self.db.scalar(base.where(Truck.status == s)) or 0 for s in TruckStatus}
        total = sum(by_status.values())
        service_due = await self.db.scalar(
            base.where(Truck.next_service_date <= date.today() + timedelta(days=14))
        ) or 0
        low_fuel = await self.db.scalar(base.where(Truck.fuel_level < 25)) or 0
        avg_mileage = await self.db.scalar(select(func.avg(Truck.mileage)).where(Truck.is_active.is_(True)))
        utilization = (by_status["assigned"] + by_status["in_transit"]) / total if total else 0
        return {
            "total": total,
            "available": by_status["available"],
            "in_maintenance": by_status["maintenance"],
            "by_status": by_status,
            "service_due_14d": service_due,
            "low_fuel": low_fuel,
            "avg_mileage": int(avg_mileage or 0),
            "utilization_rate": round(utilization, 3),
        }


class TrailerService(CRUDService[Trailer]):
    repository_cls = TrailerRepository
    entity_name = "Trailer"
    unique_fields = ("trailer_number",)

    async def stats(self) -> dict:
        base = select(func.count(Trailer.id)).where(Trailer.is_active.is_(True))
        by_status = {s.value: await self.db.scalar(base.where(Trailer.status == s)) or 0 for s in TrailerStatus}
        rows = await self.db.execute(
            select(Trailer.trailer_type, func.count(Trailer.id))
            .where(Trailer.is_active.is_(True))
            .group_by(Trailer.trailer_type)
        )
        return {
            "total": sum(by_status.values()),
            "available": by_status["available"],
            "by_status": by_status,
            "by_type": {t.value: c for t, c in rows.all()},
        }


__all__ = ["TruckService", "TrailerService", "Driver"]
