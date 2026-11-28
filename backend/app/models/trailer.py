import enum
from datetime import date

from sqlalchemy import Boolean, Date, Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, TimestampMixin


class TrailerType(str, enum.Enum):
    DRY_VAN = "dry_van"
    REEFER = "reefer"
    FLATBED = "flatbed"
    STEP_DECK = "step_deck"
    TANKER = "tanker"
    LOWBOY = "lowboy"


class TrailerStatus(str, enum.Enum):
    AVAILABLE = "available"
    IN_USE = "in_use"
    MAINTENANCE = "maintenance"
    OUT_OF_SERVICE = "out_of_service"


class Trailer(IdMixin, TimestampMixin, Base):
    __tablename__ = "trailers"

    trailer_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    trailer_type: Mapped[TrailerType] = mapped_column(Enum(TrailerType, name="trailertype"), nullable=False)
    length_ft: Mapped[int] = mapped_column(Integer, nullable=False, default=53)
    capacity_lbs: Mapped[int] = mapped_column(Integer, nullable=False, default=44000)
    # NOTE: has its own enum type — previously this reused "truckstatus",
    # which collided with the Truck enum in PostgreSQL.
    status: Mapped[TrailerStatus] = mapped_column(
        Enum(TrailerStatus, name="trailerstatus"), nullable=False, default=TrailerStatus.AVAILABLE
    )
    assigned_driver_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    assigned_truck_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    current_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_inspection_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_inspection_due: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
