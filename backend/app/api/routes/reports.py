import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.core.database import get_db
from app.models import Driver, FuelLog, Incident, Load, MaintenanceRecord, Trailer, Truck
from app.services.intelligence import IntelligenceService

router = APIRouter(prefix="/reports", tags=["Reports"], dependencies=[Depends(get_current_user)])

REPORTS = {
    "loads": (Load, ["load_number", "status", "priority", "customer_name", "origin_city", "origin_state",
                     "dest_city", "dest_state", "estimated_miles", "rate_usd", "rate_per_mile", "commodity",
                     "weight_lbs", "pickup_appointment", "delivery_appointment", "delivery_actual"]),
    "drivers": (Driver, ["first_name", "last_name", "email", "phone", "home_base", "current_location", "status",
                         "availability", "hos_drive_remaining", "hos_duty_remaining", "hos_cycle_remaining",
                         "safety_score", "on_time_delivery_rate", "total_miles_ytd", "hos_violations", "cdl_expiry"]),
    "trucks": (Truck, ["truck_number", "make", "model", "year", "status", "mileage", "miles_since_service",
                       "fuel_level", "current_location", "last_service_date", "next_service_date"]),
    "trailers": (Trailer, ["trailer_number", "trailer_type", "status", "length_ft", "capacity_lbs",
                           "current_location", "next_inspection_due"]),
    "incidents": (Incident, ["incident_number", "incident_type", "severity", "title", "location", "is_resolved",
                             "occurred_at", "resolved_at", "resolution_notes"]),
    "maintenance": (MaintenanceRecord, ["truck_id", "maintenance_type", "status", "description", "scheduled_date",
                                        "completed_date", "cost_usd", "vendor"]),
    "fuel": (FuelLog, ["truck_id", "gallons", "price_per_gallon", "total_cost", "odometer", "location", "fueled_at"]),
}


def _value(v):
    return v.value if hasattr(v, "value") else v


@router.get("", summary="Available CSV reports")
async def list_reports():
    return [{"name": k, "columns": len(v[1])} for k, v in REPORTS.items()] + [
        {"name": "driver_performance", "columns": 8}, {"name": "maintenance_forecast", "columns": 7}]


@router.get("/{name}.csv", summary="Download a CSV report")
async def export(name: str, db: AsyncSession = Depends(get_db)):
    buf = io.StringIO()
    writer = csv.writer(buf)
    if name == "driver_performance":
        rows = await IntelligenceService(db).driver_leaderboard()
        cols = ["driver_name", "score", "tier", "safety_score", "on_time_rate", "miles_ytd", "hos_violations", "improvements"]
        writer.writerow(cols)
        for r in rows:
            writer.writerow([("; ".join(r[c]) if isinstance(r[c], list) else r[c]) for c in cols])
    elif name == "maintenance_forecast":
        rows = await IntelligenceService(db).fleet_maintenance_forecast()
        cols = ["truck_number", "risk_score", "risk_level", "failure_probability_30d", "days_to_service",
                "miles_since_service", "recommended_action"]
        writer.writerow(cols)
        for r in rows:
            writer.writerow([r[c] for c in cols])
    elif name in REPORTS:
        model, cols = REPORTS[name]
        writer.writerow(cols)
        for obj in (await db.execute(select(model))).scalars().all():
            if getattr(obj, "is_active", True) is False:
                continue
            writer.writerow([_value(getattr(obj, c)) for c in cols])
    else:
        raise HTTPException(404, f"Unknown report '{name}'.")
    buf.seek(0)
    filename = f"fleetmind_{name}_{date.today().isoformat()}.csv"
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})
