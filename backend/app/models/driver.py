import enum
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, TimestampMixin


class DriverStatus(str, enum.Enum):
    AVAILABLE = "available"
    ON_DUTY = "on_duty"
    DRIVING = "driving"
    OFF_DUTY = "off_duty"
    SLEEPER = "sleeper"
    YARD_MOVE = "yard_move"
    PERSONAL_CONVEYANCE = "personal_conveyance"


class DriverAvailability(str, enum.Enum):
    AVAILABLE = "available"
    LIMITED = "limited"  # < 4 hours of driving time left
    UNAVAILABLE = "unavailable"
    HOME_TIME = "home_time"


class Driver(IdMixin, TimestampMixin, Base):
    __tablename__ = "drivers"

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    cdl_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    cdl_expiry: Mapped[date] = mapped_column(Date, nullable=False)
    date_of_hire: Mapped[date] = mapped_column(Date, nullable=False)

    home_base: Mapped[str] = mapped_column(String(100), nullable=False)
    current_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    current_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_lon: Mapped[float | None] = mapped_column(Float, nullable=True)

    status: Mapped[DriverStatus] = mapped_column(Enum(DriverStatus, name="driverstatus"), default=DriverStatus.OFF_DUTY)
    availability: Mapped[DriverAvailability] = mapped_column(
        Enum(DriverAvailability, name="driveravailability"), default=DriverAvailability.AVAILABLE
    )

    # Hours of Service — FMCSA property-carrying rules (49 CFR 395)
    hos_drive_remaining: Mapped[float] = mapped_column(Float, default=11.0)
    hos_duty_remaining: Mapped[float] = mapped_column(Float, default=14.0)
    hos_cycle_remaining: Mapped[float] = mapped_column(Float, default=70.0)
    hos_last_reset: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hos_violations: Mapped[int] = mapped_column(Integer, default=0)

    # Performance
    on_time_delivery_rate: Mapped[float] = mapped_column(Float, default=0.95)
    total_miles_ytd: Mapped[int] = mapped_column(Integer, default=0)
    safety_score: Mapped[float] = mapped_column(Float, default=100.0)
    detention_hours_mtd: Mapped[float] = mapped_column(Float, default=0.0)
    loads_completed: Mapped[int] = mapped_column(Integer, default=0)

    assigned_truck_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    assigned_trailer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    current_load_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def refresh_availability(self) -> None:
        """Derive availability from HOS clocks (keeps home time untouched)."""
        if self.availability == DriverAvailability.HOME_TIME:
            return
        if self.current_load_id:
            self.availability = DriverAvailability.UNAVAILABLE
        elif self.hos_drive_remaining < 1 or self.hos_duty_remaining < 1 or self.hos_cycle_remaining < 1:
            self.availability = DriverAvailability.UNAVAILABLE
        elif self.hos_drive_remaining < 4:
            self.availability = DriverAvailability.LIMITED
        else:
            self.availability = DriverAvailability.AVAILABLE

    def __repr__(self) -> str:
        return f"<Driver {self.full_name} [{self.status}]>"
