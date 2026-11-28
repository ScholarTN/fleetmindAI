import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, TimestampMixin
from app.models.trailer import TrailerType


class LoadStatus(str, enum.Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    AT_PICKUP = "at_pickup"
    LOADED = "loaded"
    IN_TRANSIT = "in_transit"
    AT_DELIVERY = "at_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


ACTIVE_LOAD_STATUSES = (
    LoadStatus.ASSIGNED,
    LoadStatus.AT_PICKUP,
    LoadStatus.LOADED,
    LoadStatus.IN_TRANSIT,
    LoadStatus.AT_DELIVERY,
)

# Allowed lifecycle transitions
LOAD_TRANSITIONS: dict[LoadStatus, set[LoadStatus]] = {
    LoadStatus.PENDING: {LoadStatus.ASSIGNED, LoadStatus.CANCELLED},
    LoadStatus.ASSIGNED: {LoadStatus.AT_PICKUP, LoadStatus.IN_TRANSIT, LoadStatus.PENDING, LoadStatus.CANCELLED},
    LoadStatus.AT_PICKUP: {LoadStatus.LOADED, LoadStatus.CANCELLED},
    LoadStatus.LOADED: {LoadStatus.IN_TRANSIT},
    LoadStatus.IN_TRANSIT: {LoadStatus.AT_DELIVERY, LoadStatus.DELIVERED},
    LoadStatus.AT_DELIVERY: {LoadStatus.DELIVERED},
    LoadStatus.DELIVERED: set(),
    LoadStatus.CANCELLED: set(),
}


class LoadPriority(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class Load(IdMixin, TimestampMixin, Base):
    __tablename__ = "loads"

    load_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    origin_city: Mapped[str] = mapped_column(String(100), nullable=False)
    origin_state: Mapped[str] = mapped_column(String(2), nullable=False)
    origin_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dest_city: Mapped[str] = mapped_column(String(100), nullable=False)
    dest_state: Mapped[str] = mapped_column(String(2), nullable=False)
    dest_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    estimated_miles: Mapped[int] = mapped_column(Integer, default=0)
    pickup_appointment: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivery_appointment: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_actual: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_actual: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commodity: Mapped[str] = mapped_column(String(100), nullable=False)
    weight_lbs: Mapped[int] = mapped_column(Integer, default=0)
    trailer_type_required: Mapped[TrailerType] = mapped_column(
        Enum(TrailerType, name="trailertype"), default=TrailerType.DRY_VAN
    )
    status: Mapped[LoadStatus] = mapped_column(Enum(LoadStatus, name="loadstatus"), default=LoadStatus.PENDING, index=True)
    priority: Mapped[LoadPriority] = mapped_column(Enum(LoadPriority, name="loadpriority"), default=LoadPriority.NORMAL)
    assigned_driver_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    assigned_truck_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    assigned_trailer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    customer_reference: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rate_usd: Mapped[float] = mapped_column(Float, default=0.0)

    # Live tracking (driven by the simulator or telematics)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0)
    predicted_eta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def origin(self) -> str:
        return f"{self.origin_city}, {self.origin_state}"

    @property
    def destination(self) -> str:
        return f"{self.dest_city}, {self.dest_state}"

    @property
    def rate_per_mile(self) -> float:
        return round(self.rate_usd / self.estimated_miles, 2) if self.estimated_miles else 0.0
