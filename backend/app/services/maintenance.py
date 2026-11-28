from datetime import date, timedelta

from app.core.exceptions import BusinessRuleError
from app.models import MaintenanceRecord, MaintenanceStatus, Truck, TruckStatus
from app.repositories import MaintenanceRepository
from app.services.base import CRUDService


class MaintenanceService(CRUDService[MaintenanceRecord]):
    repository_cls = MaintenanceRepository
    entity_name = "Maintenance record"

    async def _truck(self, truck_id: str) -> Truck:
        truck = await self.db.get(Truck, truck_id)
        if not truck or not truck.is_active:
            raise BusinessRuleError("Truck not found.")
        return truck

    async def create(self, payload) -> MaintenanceRecord:
        truck = await self._truck(payload.truck_id)
        record = await super().create(payload)
        if not truck.next_service_date or record.scheduled_date < truck.next_service_date:
            truck.next_service_date = record.scheduled_date
        await self.db.flush()
        return record

    async def start(self, record_id: str) -> MaintenanceRecord:
        record = await self.get(record_id)
        if record.status != MaintenanceStatus.SCHEDULED:
            raise BusinessRuleError("Only scheduled work can be started.")
        truck = await self._truck(record.truck_id)
        if truck.current_load_id:
            raise BusinessRuleError(f"Truck {truck.truck_number} is on an active load.")
        record.status = MaintenanceStatus.IN_PROGRESS
        truck.status = TruckStatus.MAINTENANCE
        await self.db.flush()
        return record

    async def complete(self, record_id: str, cost: float | None, odometer: int | None,
                       notes: str | None) -> MaintenanceRecord:
        record = await self.get(record_id)
        if record.status in (MaintenanceStatus.COMPLETED, MaintenanceStatus.CANCELLED):
            raise BusinessRuleError(f"Record is already {record.status.value}.")
        truck = await self._truck(record.truck_id)
        record.status = MaintenanceStatus.COMPLETED
        record.completed_date = date.today()
        record.odometer = odometer or truck.mileage
        if cost is not None:
            record.cost_usd = cost
        if notes:
            record.notes = notes
        truck.last_service_date = date.today()
        truck.last_service_mileage = record.odometer
        truck.next_service_date = date.today() + timedelta(days=90)
        if odometer and odometer > truck.mileage:
            truck.mileage = odometer
        if truck.status == TruckStatus.MAINTENANCE:
            truck.status = TruckStatus.AVAILABLE
        await self.db.flush()
        await self.db.refresh(record)
        return record
