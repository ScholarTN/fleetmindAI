import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.ai.knowledge import knowledge_base
from app.core.cache import cache
from app.core.exceptions import BusinessRuleError
from app.models import (
    Driver,
    DriverAvailability,
    Incident,
    IncidentSeverity,
    IncidentType,
    Truck,
    TruckStatus,
)
from app.repositories import IncidentRepository
from app.services.base import CRUDService

PLAYBOOKS: dict[IncidentType, list[str]] = {
    IncidentType.BREAKDOWN: [
        "Confirm the driver is safely off the roadway with hazards and warning triangles deployed.",
        "Collect fault codes and dispatch the nearest in-network roadside service.",
        "If the repair ETA exceeds 4 hours, line up a relay driver or recovery tractor.",
        "Notify the customer of the revised ETA and log the event for maintenance review.",
    ],
    IncidentType.ACCIDENT: [
        "Confirm driver safety first; call 911 if there are any injuries.",
        "Instruct the driver not to admit fault, to photograph the scene and to collect witness details.",
        "Notify the safety manager and insurance carrier within 1 hour.",
        "Arrange a post-accident drug & alcohol test if required (49 CFR 382.303).",
        "Assess the load and arrange a recovery or reassignment plan.",
    ],
    IncidentType.WEATHER_DELAY: [
        "Advise the driver to park at the nearest safe location until conditions improve.",
        "The adverse driving conditions exception allows up to 2 extra driving hours — use only when safe.",
        "Re-plan the route around closures and update the customer with a revised ETA.",
    ],
    IncidentType.TRAFFIC_DELAY: [
        "Check for an alternate route that avoids the closure.",
        "Recalculate the ETA against the driver's remaining HOS clocks.",
        "Proactively notify the receiver if the delivery window is at risk.",
    ],
    IncidentType.FLAT_TIRE: [
        "Ensure the driver is parked safely and has deployed warning triangles.",
        "Dispatch mobile tire service; confirm tire size and position with the driver.",
        "Inspect remaining tires and log the replacement against the truck's maintenance record.",
    ],
    IncidentType.FUEL_ISSUE: [
        "Verify the fuel card status and limits with the fuel card provider.",
        "Issue a one-time authorization or a Comchek as a backup.",
        "Route the driver to the nearest in-network fuel stop.",
    ],
    IncidentType.DOT_INSPECTION: [
        "Ensure the driver has the ELD records, registration, insurance and medical card ready.",
        "Record the inspection level and any violations in the safety file.",
        "If placed out of service, arrange repairs before the truck moves.",
    ],
    IncidentType.CUSTOMER_DELAY: [
        "Confirm the new appointment time in writing with the customer.",
        "Check the driver's HOS to see if the new window is achievable.",
        "Start detention billing after 2 hours of free time per the rate confirmation.",
    ],
    IncidentType.DETENTION: [
        "Document arrival, check-in and wait times for detention billing.",
        "Escalate to the customer's shipping office after 2 hours.",
        "Monitor the driver's 14-hour window and plan relief if it will expire.",
    ],
    IncidentType.ROAD_CLOSURE: [
        "Re-route via the nearest truck-legal alternative (check bridge heights and weight limits).",
        "Update the ETA and inform the customer.",
    ],
    IncidentType.DRIVER_ILLNESS: [
        "Advise the driver to stop driving immediately (49 CFR 392.3 — ill or fatigued operator).",
        "Arrange medical help if needed and mark the driver unavailable.",
        "Reassign the load to the best available driver using AI dispatch recommendations.",
    ],
    IncidentType.CARGO_ISSUE: [
        "Have the driver photograph the cargo and seal; do not break the seal without authorization.",
        "Notify the shipper and receiver and open a cargo claim if goods are damaged.",
        "Check securement (49 CFR 393 Subpart I) before the truck continues.",
    ],
    IncidentType.OTHER: [
        "Gather full details from the driver and assess safety impact.",
        "Escalate to the operations manager if the load or schedule is affected.",
    ],
}


def recommend_action(incident_type: IncidentType, severity: IncidentSeverity, text: str = "") -> str:
    steps = list(PLAYBOOKS.get(incident_type, PLAYBOOKS[IncidentType.OTHER]))
    if severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL):
        steps.insert(0, f"{severity.value.upper()} severity: escalate to the on-call operations manager now.")
    lines = [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    hits = knowledge_base.search(f"{incident_type.value.replace('_', ' ')} {text}", k=1)
    if hits:
        lines.append(f"\nPolicy reference: {hits[0]['title']} — {hits[0]['source']}")
    return "\n".join(lines)


class IncidentService(CRUDService[Incident]):
    repository_cls = IncidentRepository
    entity_name = "Incident"

    async def create(self, payload) -> Incident:
        data = payload.model_dump()
        if not data.get("occurred_at"):
            data["occurred_at"] = datetime.now(UTC)
        data["incident_number"] = f"INC-{uuid.uuid4().hex[:8].upper()}"
        data["ai_recommended_action"] = recommend_action(
            data["incident_type"], data["severity"], f"{data['title']} {data['description']}"
        )
        incident = await super().create(data)
        await self._apply_operational_effects(incident)
        return incident

    async def _apply_operational_effects(self, incident: Incident) -> None:
        """Keep fleet state consistent with what just happened."""
        if incident.incident_type == IncidentType.DRIVER_ILLNESS and incident.driver_id:
            driver = await self.db.get(Driver, incident.driver_id)
            if driver:
                driver.availability = DriverAvailability.UNAVAILABLE
        if (
            incident.incident_type in (IncidentType.BREAKDOWN, IncidentType.ACCIDENT)
            and incident.severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL)
            and incident.truck_id
        ):
            truck = await self.db.get(Truck, incident.truck_id)
            if truck and not truck.current_load_id:
                truck.status = TruckStatus.MAINTENANCE
        await self.db.flush()

    async def resolve(self, incident_id: str, notes: str) -> Incident:
        incident = await self.get(incident_id)
        if incident.is_resolved:
            raise BusinessRuleError("Incident is already resolved.")
        incident.is_resolved = True
        incident.resolved_at = datetime.now(UTC)
        incident.resolution_notes = notes
        await self.db.flush()
        await self.db.refresh(incident)
        await cache.invalidate("analytics:")
        return incident

    async def stats(self) -> dict:
        open_q = select(func.count(Incident.id)).where(Incident.is_resolved.is_(False))
        by_sev = {
            s.value: await self.db.scalar(open_q.where(Incident.severity == s)) or 0 for s in IncidentSeverity
        }
        rows = await self.db.execute(
            select(Incident.incident_type, func.count(Incident.id)).group_by(Incident.incident_type)
        )
        total = await self.db.scalar(select(func.count(Incident.id))) or 0
        return {
            "total": total,
            "open": sum(by_sev.values()),
            "resolved": total - sum(by_sev.values()),
            "open_by_severity": by_sev,
            "by_type": {t.value: c for t, c in rows.all()},
        }
