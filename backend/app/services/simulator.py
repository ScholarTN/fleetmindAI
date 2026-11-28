"""
Live fleet simulator. Advances in-transit loads along their great-circle
route, burns fuel and HOS, and broadcasts positions over WebSockets — giving
the dashboard a realistic real-time feed without telematics hardware.
"""
import asyncio
import random
import time
from datetime import UTC, datetime

from sqlalchemy import select

from app.core import geo
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.events import manager
from app.core.logging import logger
from app.models import Driver, DriverStatus, FuelLog, Load, LoadStatus, Truck
from app.services.loads import LoadService

AVG_SPEED_MPH = 55.0
REST_HOURS = 10.0
_resting_until: dict[str, float] = {}  # driver_id -> monotonic time the 10-hour break ends


async def tick() -> list[dict]:
    hours = settings.SIMULATION_INTERVAL_SECONDS * settings.SIMULATION_SPEED_MULTIPLIER / 3600
    updates, delivered = [], []
    async with AsyncSessionLocal() as db:
        loads = (await db.execute(select(Load).where(Load.status == LoadStatus.IN_TRANSIT))).scalars().all()
        for load in loads:
            a = geo.lookup_city(load.origin_city, load.origin_state)
            b = geo.lookup_city(load.dest_city, load.dest_state)
            if not a or not b or not load.estimated_miles:
                continue
            driver = await db.get(Driver, load.assigned_driver_id) if load.assigned_driver_id else None
            truck = await db.get(Truck, load.assigned_truck_id) if load.assigned_truck_id else None
            if driver and (driver.hos_drive_remaining <= 0 or driver.hos_duty_remaining <= 0):
                # Mandatory 10-hour off-duty break (simulated time), then clocks reset.
                ends = _resting_until.setdefault(
                    driver.id, time.monotonic() + REST_HOURS * 3600 / settings.SIMULATION_SPEED_MULTIPLIER)
                driver.status = DriverStatus.SLEEPER
                if time.monotonic() < ends:
                    continue
                _resting_until.pop(driver.id, None)
                driver.hos_drive_remaining, driver.hos_duty_remaining = 11.0, 14.0
                driver.hos_last_reset = datetime.now(UTC)
                driver.status = DriverStatus.DRIVING
            miles = AVG_SPEED_MPH * hours * random.uniform(0.85, 1.1)
            load.progress_pct = min(100.0, load.progress_pct + miles / load.estimated_miles * 100)
            lat, lon = geo.interpolate(a, b, load.progress_pct / 100)
            if truck:
                truck.current_lat, truck.current_lon = lat, lon
                truck.current_location = f"Near {geo.nearest_city((lat, lon))}"
                truck.mileage += int(round(miles))
                truck.fuel_level = max(5.0, truck.fuel_level - miles / 6.8 / truck.tank_capacity_gal * 100)
                if truck.fuel_level < 15:  # stop at the next in-network fuel stop
                    gallons = round((95 - truck.fuel_level) / 100 * truck.tank_capacity_gal, 1)
                    price = round(random.uniform(3.6, 4.1), 3)
                    db.add(FuelLog(truck_id=truck.id, driver_id=load.assigned_driver_id, gallons=gallons,
                                   price_per_gallon=price, total_cost=round(gallons * price, 2),
                                   odometer=truck.mileage, location=truck.current_location))
                    truck.fuel_level = 95.0
            if driver:
                driver.current_lat, driver.current_lon = lat, lon
                driver.current_location = truck.current_location if truck else driver.current_location
                driver.hos_drive_remaining = round(max(0.0, driver.hos_drive_remaining - hours), 2)
                driver.hos_duty_remaining = round(max(0.0, driver.hos_duty_remaining - hours), 2)
                driver.hos_cycle_remaining = round(max(0.0, driver.hos_cycle_remaining - hours), 2)
            updates.append({"load_id": load.id, "load_number": load.load_number,
                            "truck_id": truck.id if truck else None, "lat": lat, "lon": lon,
                            "progress_pct": round(load.progress_pct, 1)})
            if load.progress_pct >= 100:
                delivered.append(load.id)
        await db.commit()
        for load_id in delivered:
            await LoadService(db).change_status(load_id, LoadStatus.AT_DELIVERY)
            await LoadService(db).change_status(load_id, LoadStatus.DELIVERED)
            await db.commit()
    if updates:
        await manager.broadcast("positions", updates)
    for load_id in delivered:
        await manager.broadcast("load_delivered", {"load_id": load_id})
    return updates


async def run_forever() -> None:
    logger.info("Fleet simulator started (every %.0fs, x%.0f speed)",
                settings.SIMULATION_INTERVAL_SECONDS, settings.SIMULATION_SPEED_MULTIPLIER)
    while True:
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # keep the loop alive
            logger.warning("Simulator tick failed: %s", exc)
        await asyncio.sleep(settings.SIMULATION_INTERVAL_SECONDS)
