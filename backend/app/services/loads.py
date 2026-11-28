import random
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.core import geo
from app.core.cache import cache
from app.core.exceptions import BusinessRuleError
from app.models import (
    ACTIVE_LOAD_STATUSES,
    Driver,
    DriverStatus,
    Load,
    LoadStatus,
    Trailer,
    TrailerStatus,
    Truck,
    TruckStatus,
)
from app.models.load import LOAD_TRANSITIONS
from app.repositories import LoadRepository
from app.services.base import CRUDService


class LoadService(CRUDService[Load]):
    repository_cls = LoadRepository
    entity_name = "Load"
    unique_fields = ("load_number",)

    async def _next_load_number(self) -> str:
        for _ in range(20):
            number = f"FM-{random.randint(100000, 999999)}"
            if not await self.repo.get_by(load_number=number):
                return number
        raise BusinessRuleError("Could not allocate a load number.")

    async def create(self, payload) -> Load:
        data = payload.model_dump()
        data["load_number"] = (data.get("load_number") or await self._next_load_number()).upper()
        if not data.get("estimated_miles"):
            a = geo.lookup_city(data["origin_city"], data["origin_state"])
            b = geo.lookup_city(data["dest_city"], data["dest_state"])
            data["estimated_miles"] = round(geo.road_miles(a, b)) if a and b else 0
        return await super().create(data)

    async def update(self, obj_id: str, payload) -> Load:
        load = await self.get(obj_id)
        if load.status in (LoadStatus.DELIVERED, LoadStatus.CANCELLED):
            raise BusinessRuleError(f"A {load.status.value} load can no longer be edited.")
        return await super().update(obj_id, payload)

    async def delete(self, obj_id: str) -> None:
        load = await self.get(obj_id)
        if load.status in ACTIVE_LOAD_STATUSES:
            raise BusinessRuleError("Unassign the load before deleting it.")
        await super().delete(obj_id)

    async def change_status(self, load_id: str, new_status: LoadStatus) -> Load:
        load = await self.get(load_id)
        if new_status == load.status:
            return load
        if new_status not in LOAD_TRANSITIONS[load.status]:
            raise BusinessRuleError(f"Cannot move a load from '{load.status.value}' to '{new_status.value}'.")
        if new_status == LoadStatus.PENDING:
            from app.services.dispatch import DispatchService
            return await DispatchService(self.db).unassign(load_id)

        now = datetime.now(UTC)
        driver = await self.db.get(Driver, load.assigned_driver_id) if load.assigned_driver_id else None
        truck = await self.db.get(Truck, load.assigned_truck_id) if load.assigned_truck_id else None
        trailer = await self.db.get(Trailer, load.assigned_trailer_id) if load.assigned_trailer_id else None

        if new_status in (LoadStatus.AT_PICKUP, LoadStatus.LOADED, LoadStatus.IN_TRANSIT):
            if new_status == LoadStatus.IN_TRANSIT and not load.pickup_actual:
                load.pickup_actual = now
            if driver:
                driver.status = DriverStatus.DRIVING if new_status == LoadStatus.IN_TRANSIT else DriverStatus.ON_DUTY
            if truck:
                truck.status = TruckStatus.IN_TRANSIT if new_status == LoadStatus.IN_TRANSIT else TruckStatus.ASSIGNED
        elif new_status == LoadStatus.AT_DELIVERY:
            load.progress_pct = max(load.progress_pct, 99.0)
            if driver:
                driver.status = DriverStatus.ON_DUTY
        elif new_status in (LoadStatus.DELIVERED, LoadStatus.CANCELLED):
            await self._release_resources(load, driver, truck, trailer, delivered=new_status == LoadStatus.DELIVERED)

        load.status = new_status
        await self.db.flush()
        await self.db.refresh(load)
        await cache.invalidate("analytics:")
        return load

    async def _release_resources(self, load: Load, driver, truck, trailer, delivered: bool) -> None:
        now = datetime.now(UTC)
        dest = geo.lookup_city(load.dest_city, load.dest_state)
        if delivered:
            load.delivery_actual = now
            load.progress_pct = 100.0
        if driver:
            driver.current_load_id = None
            driver.status = DriverStatus.ON_DUTY if delivered else DriverStatus.OFF_DUTY
            if delivered:
                appt = load.delivery_appointment
                if appt.tzinfo is None:
                    appt = appt.replace(tzinfo=UTC)
                on_time = 1.0 if now <= appt else 0.0
                n = driver.loads_completed or 0
                driver.on_time_delivery_rate = round((driver.on_time_delivery_rate * max(n, 10) + on_time) / (max(n, 10) + 1), 4)
                driver.loads_completed = n + 1
                driver.total_miles_ytd = (driver.total_miles_ytd or 0) + load.estimated_miles
                driver.current_location = load.destination
                if dest:
                    driver.current_lat, driver.current_lon = dest
            driver.refresh_availability()
        if truck:
            truck.current_load_id = None
            truck.status = TruckStatus.AVAILABLE if truck.status != TruckStatus.MAINTENANCE else truck.status
            if delivered:
                truck.mileage = (truck.mileage or 0) + load.estimated_miles
                truck.current_location = load.destination
                if dest:
                    truck.current_lat, truck.current_lon = dest
        if trailer:
            trailer.status = TrailerStatus.AVAILABLE
            trailer.assigned_truck_id = None
            if delivered:
                trailer.current_location = load.destination

    async def stats(self) -> dict:
        rows = await self.db.execute(select(Load.status, func.count(Load.id)).group_by(Load.status))
        by_status = {s.value: 0 for s in LoadStatus}
        by_status.update({s.value: c for s, c in rows.all()})
        revenue = await self.db.scalar(
            select(func.sum(Load.rate_usd)).where(Load.status != LoadStatus.CANCELLED)
        )
        unassigned = await self.db.scalar(
            select(func.count(Load.id)).where(Load.status == LoadStatus.PENDING, Load.assigned_driver_id.is_(None))
        )
        return {
            "total": sum(by_status.values()),
            "pending": by_status["pending"],
            "in_transit": by_status["in_transit"],
            "delivered": by_status["delivered"],
            "unassigned": unassigned or 0,
            "by_status": by_status,
            "booked_revenue": round(revenue or 0, 2),
        }
