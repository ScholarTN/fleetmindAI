from sqlalchemy import select

from app.core.cache import cache
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.models import (
    Driver,
    DriverAvailability,
    DriverStatus,
    Load,
    LoadStatus,
    Trailer,
    TrailerStatus,
    Truck,
    TruckStatus,
)
from app.services.intelligence import drive_plan


class DispatchService:
    def __init__(self, db) -> None:
        self.db = db

    async def _get(self, model, obj_id: str, label: str):
        obj = await self.db.get(model, obj_id)
        if not obj or getattr(obj, "is_active", True) is False:
            raise NotFoundError(f"{label} not found.")
        return obj

    async def assign(self, load_id: str, driver_id: str, truck_id: str | None = None,
                     trailer_id: str | None = None) -> Load:
        load = await self._get(Load, load_id, "Load")
        if load.status != LoadStatus.PENDING:
            raise BusinessRuleError(f"Only pending loads can be dispatched (load is {load.status.value}).")

        driver = await self._get(Driver, driver_id, "Driver")
        if driver.current_load_id:
            raise BusinessRuleError(f"{driver.full_name} is already on another load.")
        if driver.availability in (DriverAvailability.UNAVAILABLE, DriverAvailability.HOME_TIME):
            raise BusinessRuleError(f"{driver.full_name} is {driver.availability.value.replace('_', ' ')}.")
        if driver.hos_drive_remaining < 1.0 or driver.hos_duty_remaining < 1.0:
            raise BusinessRuleError(f"{driver.full_name} has insufficient Hours of Service remaining.")
        if driver.hos_cycle_remaining < min(drive_plan(load.estimated_miles)["drive_hours"], 11):
            raise BusinessRuleError(f"{driver.full_name} does not have enough 70-hour cycle time for this trip.")

        truck_id = truck_id or driver.assigned_truck_id
        truck = None
        if truck_id:
            truck = await self._get(Truck, truck_id, "Truck")
            if truck.status != TruckStatus.AVAILABLE:
                raise BusinessRuleError(f"Truck {truck.truck_number} is {truck.status.value.replace('_', ' ')}.")
            if truck.current_load_id:
                raise BusinessRuleError(f"Truck {truck.truck_number} is already on a load.")

        trailer = None
        if trailer_id:
            trailer = await self._get(Trailer, trailer_id, "Trailer")
            if trailer.status != TrailerStatus.AVAILABLE:
                raise BusinessRuleError(f"Trailer {trailer.trailer_number} is {trailer.status.value.replace('_', ' ')}.")
            if trailer.trailer_type != load.trailer_type_required:
                raise BusinessRuleError(
                    f"Load requires a {load.trailer_type_required.value.replace('_', ' ')} trailer; "
                    f"{trailer.trailer_number} is a {trailer.trailer_type.value.replace('_', ' ')}."
                )
            if trailer.capacity_lbs < load.weight_lbs:
                raise BusinessRuleError(
                    f"Load weighs {load.weight_lbs:,} lbs; trailer {trailer.trailer_number} is rated for {trailer.capacity_lbs:,} lbs."
                )

        load.assigned_driver_id = driver.id
        load.assigned_truck_id = truck.id if truck else None
        load.assigned_trailer_id = trailer.id if trailer else None
        load.status = LoadStatus.ASSIGNED
        load.progress_pct = 0.0

        driver.current_load_id = load.id
        driver.status = DriverStatus.ON_DUTY
        driver.availability = DriverAvailability.UNAVAILABLE
        if truck:
            truck.status = TruckStatus.ASSIGNED
            truck.current_load_id = load.id
            truck.assigned_driver_id = driver.id
            driver.assigned_truck_id = truck.id
        if trailer:
            trailer.status = TrailerStatus.IN_USE
            trailer.assigned_truck_id = truck.id if truck else None
            trailer.assigned_driver_id = driver.id
            driver.assigned_trailer_id = trailer.id
            if truck:
                truck.assigned_trailer_id = trailer.id

        await self.db.flush()
        await self.db.refresh(load)
        await cache.invalidate("analytics:")
        return load

    async def unassign(self, load_id: str) -> Load:
        load = await self._get(Load, load_id, "Load")
        if load.status not in (LoadStatus.ASSIGNED, LoadStatus.AT_PICKUP):
            raise BusinessRuleError(f"Cannot unassign a load that is {load.status.value.replace('_', ' ')}.")
        if load.assigned_driver_id and (driver := await self.db.get(Driver, load.assigned_driver_id)):
            driver.current_load_id = None
            driver.assigned_trailer_id = None
            driver.status = DriverStatus.OFF_DUTY
            driver.refresh_availability()
        if load.assigned_truck_id and (truck := await self.db.get(Truck, load.assigned_truck_id)):
            truck.current_load_id = None
            truck.assigned_trailer_id = None
            if truck.status in (TruckStatus.ASSIGNED, TruckStatus.IN_TRANSIT):
                truck.status = TruckStatus.AVAILABLE
        if load.assigned_trailer_id and (trailer := await self.db.get(Trailer, load.assigned_trailer_id)):
            trailer.status = TrailerStatus.AVAILABLE
            trailer.assigned_truck_id = None
            trailer.assigned_driver_id = None
        load.assigned_driver_id = load.assigned_truck_id = load.assigned_trailer_id = None
        load.status = LoadStatus.PENDING
        load.progress_pct = 0.0
        await self.db.flush()
        await self.db.refresh(load)
        await cache.invalidate("analytics:")
        return load

    async def available_drivers(self) -> list[Driver]:
        return list((await self.db.execute(
            select(Driver).where(
                Driver.is_active.is_(True),
                Driver.current_load_id.is_(None),
                Driver.availability.in_([DriverAvailability.AVAILABLE, DriverAvailability.LIMITED]),
                Driver.hos_drive_remaining >= 1.0,
            ).order_by(Driver.hos_drive_remaining.desc())
        )).scalars().all())

    async def unassigned_loads(self) -> list[Load]:
        return list((await self.db.execute(
            select(Load).where(Load.status == LoadStatus.PENDING).order_by(Load.pickup_appointment)
        )).scalars().all())

    async def board(self) -> dict:
        """Kanban-style snapshot used by the dispatch board."""
        loads = (await self.db.execute(
            select(Load).where(Load.status.not_in([LoadStatus.CANCELLED])).order_by(Load.pickup_appointment)
        )).scalars().all()
        columns: dict[str, list] = {"pending": [], "assigned": [], "in_transit": [], "delivered": []}
        for l in loads:
            key = {
                LoadStatus.PENDING: "pending", LoadStatus.ASSIGNED: "assigned", LoadStatus.AT_PICKUP: "assigned",
                LoadStatus.LOADED: "in_transit", LoadStatus.IN_TRANSIT: "in_transit",
                LoadStatus.AT_DELIVERY: "in_transit", LoadStatus.DELIVERED: "delivered",
            }[l.status]
            columns[key].append(l)
        columns["delivered"] = columns["delivered"][-15:]
        return columns
