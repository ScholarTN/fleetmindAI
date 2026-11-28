import enum
from datetime import date

from sqlalchemy import Date, Enum, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, TimestampMixin


class MaintenanceType(str, enum.Enum):
    PREVENTIVE = "preventive"
    OIL_CHANGE = "oil_change"
    TIRES = "tires"
    BRAKES = "brakes"
    ENGINE = "engine"
    TRANSMISSION = "transmission"
    ELECTRICAL = "electrical"
    INSPECTION = "inspection"
    REPAIR = "repair"


class MaintenanceStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class MaintenanceRecord(IdMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_records"

    truck_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    maintenance_type: Mapped[MaintenanceType] = mapped_column(
        Enum(MaintenanceType, name="maintenancetype"), nullable=False
    )
    status: Mapped[MaintenanceStatus] = mapped_column(
        Enum(MaintenanceStatus, name="maintenancestatus"), default=MaintenanceStatus.SCHEDULED, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    odometer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    vendor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
