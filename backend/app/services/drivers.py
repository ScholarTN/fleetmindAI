from datetime import UTC, date, datetime

from sqlalchemy import func, select

from app.core import geo
from app.models import Driver, DriverAvailability, DriverStatus
from app.repositories import DriverRepository
from app.schemas.driver import HOSUpdate
from app.services.base import CRUDService


class DriverService(CRUDService[Driver]):
    repository_cls = DriverRepository
    entity_name = "Driver"
    unique_fields = ("email", "cdl_number")

    async def create(self, payload) -> Driver:
        data = payload.model_dump()
        data["email"] = data["email"].lower()
        data.setdefault("current_location", None)
        data["current_location"] = data["current_location"] or data["home_base"]
        coords = geo.lookup(data["current_location"])
        if coords:
            data["current_lat"], data["current_lon"] = coords
        return await super().create(data)

    async def update(self, obj_id: str, payload) -> Driver:
        data = payload.model_dump(exclude_unset=True)
        if data.get("current_location"):
            coords = geo.lookup(data["current_location"])
            if coords:
                data["current_lat"], data["current_lon"] = coords
        driver = await super().update(obj_id, data)
        if any(k.startswith("hos_") for k in data) and "availability" not in data:
            driver.refresh_availability()
        return driver

    async def log_hos(self, driver_id: str, payload: HOSUpdate) -> Driver:
        """Apply duty time to the driver's HOS clocks (49 CFR 395.3)."""
        driver = await self.get(driver_id)
        if payload.cycle_restart:
            driver.hos_cycle_remaining = 70.0
        if payload.reset or payload.cycle_restart:
            driver.hos_drive_remaining = 11.0
            driver.hos_duty_remaining = 14.0
            driver.hos_last_reset = datetime.now(UTC)
        on_duty = max(payload.on_duty_hours, payload.driving_hours)
        if payload.driving_hours > driver.hos_drive_remaining or on_duty > driver.hos_duty_remaining:
            driver.hos_violations += 1  # drove past the 11-hour or 14-hour limit
        driver.hos_drive_remaining = round(max(0.0, driver.hos_drive_remaining - payload.driving_hours), 2)
        driver.hos_duty_remaining = round(max(0.0, driver.hos_duty_remaining - on_duty), 2)
        driver.hos_cycle_remaining = round(max(0.0, driver.hos_cycle_remaining - on_duty), 2)
        driver.refresh_availability()
        await self.db.flush()
        return driver

    async def stats(self) -> dict:
        base = select(func.count(Driver.id)).where(Driver.is_active.is_(True))
        total = await self.db.scalar(base) or 0
        by_availability = {
            a.value: await self.db.scalar(base.where(Driver.availability == a)) or 0 for a in DriverAvailability
        }
        driving = await self.db.scalar(base.where(Driver.status == DriverStatus.DRIVING)) or 0
        avg_safety = await self.db.scalar(select(func.avg(Driver.safety_score)).where(Driver.is_active.is_(True)))
        avg_on_time = await self.db.scalar(
            select(func.avg(Driver.on_time_delivery_rate)).where(Driver.is_active.is_(True))
        )
        cdl_expiring = await self.db.scalar(
            base.where(Driver.cdl_expiry <= date.fromordinal(date.today().toordinal() + 60))
        ) or 0
        low_hos = await self.db.scalar(base.where(Driver.hos_drive_remaining < 2)) or 0
        return {
            "total": total,
            "available": by_availability["available"],
            "by_availability": by_availability,
            "driving": driving,
            "avg_safety_score": round(avg_safety or 0, 1),
            "avg_on_time_rate": round(avg_on_time or 0, 3),
            "cdl_expiring_60d": cdl_expiring,
            "low_hos": low_hos,
        }
