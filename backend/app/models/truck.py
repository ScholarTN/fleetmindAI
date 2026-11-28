import enum
from datetime import date

from sqlalchemy import Boolean, Date, Enum, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, TimestampMixin


class TruckStatus(str, enum.Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    IN_TRANSIT = "in_transit"
    MAINTENANCE = "maintenance"
    OUT_OF_SERVICE = "out_of_service"


class FuelType(str, enum.Enum):
    DIESEL = "diesel"
    ELECTRIC = "electric"
    HYBRID = "hybrid"


class Truck(IdMixin, TimestampMixin, Base):
    __tablename__ = "trucks"

    truck_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    vin: Mapped[str] = mapped_column(String(17), unique=True, nullable=False)
    license_plate: Mapped[str] = mapped_column(String(25), unique=True, nullable=False)
    make: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    fuel_type: Mapped[FuelType] = mapped_column(Enum(FuelType, name="fueltype"), default=FuelType.DIESEL)

    status: Mapped[TruckStatus] = mapped_column(Enum(TruckStatus, name="truckstatus"), default=TruckStatus.AVAILABLE)
    mileage: Mapped[int] = mapped_column(Integer, default=0)
    fuel_level: Mapped[float] = mapped_column(Float, default=100.0)  # percent of tank
    tank_capacity_gal: Mapped[float] = mapped_column(Float, default=150.0)
    current_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    current_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_lon: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Maintenance
    last_service_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_service_mileage: Mapped[int] = mapped_column(Integer, default=0)
    service_interval_miles: Mapped[int] = mapped_column(Integer, default=25000)
    next_service_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    assigned_driver_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    assigned_trailer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    current_load_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    @property
    def miles_since_service(self) -> int:
        return max(0, (self.mileage or 0) - (self.last_service_mileage or 0))

    def __repr__(self) -> str:
        return f"<Truck {self.truck_number}>"
