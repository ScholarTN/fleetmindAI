from sqlalchemy import desc

from app.models import Driver, FuelLog, Incident, Load, MaintenanceRecord, Trailer, Truck, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User
    search_fields = ("email", "full_name")
    default_order = ("full_name",)


class DriverRepository(BaseRepository[Driver]):
    model = Driver
    search_fields = ("first_name", "last_name", "current_location", "home_base", "cdl_number")
    default_order = ("last_name", "first_name")
    soft_delete = True


class TruckRepository(BaseRepository[Truck]):
    model = Truck
    search_fields = ("truck_number", "make", "model", "vin", "license_plate", "current_location")
    default_order = ("truck_number",)
    soft_delete = True


class TrailerRepository(BaseRepository[Trailer]):
    model = Trailer
    search_fields = ("trailer_number", "current_location")
    default_order = ("trailer_number",)
    soft_delete = True


class LoadRepository(BaseRepository[Load]):
    model = Load
    search_fields = ("load_number", "customer_name", "origin_city", "dest_city", "commodity")
    default_order = ("pickup_appointment",)


class IncidentRepository(BaseRepository[Incident]):
    model = Incident
    search_fields = ("incident_number", "title", "description", "location")

    async def list(self, *args, **kwargs):
        kwargs.setdefault("order_by", [desc(Incident.occurred_at)])
        return await super().list(*args, **kwargs)


class MaintenanceRepository(BaseRepository[MaintenanceRecord]):
    model = MaintenanceRecord
    search_fields = ("description", "vendor")

    async def list(self, *args, **kwargs):
        kwargs.setdefault("order_by", [desc(MaintenanceRecord.scheduled_date)])
        return await super().list(*args, **kwargs)


class FuelLogRepository(BaseRepository[FuelLog]):
    model = FuelLog
    search_fields = ("location",)

    async def list(self, *args, **kwargs):
        kwargs.setdefault("order_by", [desc(FuelLog.fueled_at)])
        return await super().list(*args, **kwargs)


__all__ = [
    "BaseRepository", "UserRepository", "DriverRepository", "TruckRepository", "TrailerRepository",
    "LoadRepository", "IncidentRepository", "MaintenanceRepository", "FuelLogRepository",
]
