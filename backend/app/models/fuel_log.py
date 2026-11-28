from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import IdMixin, utcnow


class FuelLog(IdMixin, Base):
    __tablename__ = "fuel_logs"

    truck_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    driver_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    gallons: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_gallon: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False)
    odometer: Mapped[int] = mapped_column(Integer, nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    fueled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
