from datetime import date, timedelta

import pytest

from app.core import geo
from app.core.exceptions import BusinessRuleError
from app.models import Truck, TruckStatus
from app.services.intelligence import IntelligenceService, drive_plan


def test_drive_plan_applies_fmcsa_rules():
    short = drive_plan(55 * 5)  # 5 hours
    assert short == {"drive_hours": 5.0, "elapsed_hours": 5.0, "rest_periods": 0, "breaks": 0}
    medium = drive_plan(55 * 10)  # 10 hours → one 30-min break, no rest
    assert medium["breaks"] == 1 and medium["rest_periods"] == 0 and medium["elapsed_hours"] == 10.5
    long = drive_plan(55 * 20)  # 20 hours → needs a 10-hour reset
    assert long["rest_periods"] == 1
    assert long["elapsed_hours"] >= 30
    tired = drive_plan(55 * 3, drive_left=1.0)  # only 1h left today
    assert tired["rest_periods"] == 1


def test_geo_helpers():
    chi, dal = geo.CITY_COORDS["Chicago, IL"], geo.CITY_COORDS["Dallas, TX"]
    assert 790 < geo.haversine_miles(chi, dal) < 810
    mid = geo.interpolate(chi, dal, 0.5)
    assert min(chi[0], dal[0]) < mid[0] < max(chi[0], dal[0])
    assert geo.lookup("dallas") == dal


def test_route_optimization_beats_naive_order():
    result = IntelligenceService.optimize_route("Chicago, IL", ["Los Angeles, CA", "Indianapolis, IN", "Denver, CO", "Columbus, OH"])
    assert result["total_miles"] <= result["original_miles"]
    assert result["optimized_stops"][0] in ("Indianapolis, IN", "Columbus, OH")
    assert result["path"][0]["name"] == "Chicago, IL"
    with pytest.raises(BusinessRuleError):
        IntelligenceService.optimize_route("Atlantis", ["Dallas, TX"])


async def test_maintenance_risk_prefers_overdue_trucks(db):
    intel = IntelligenceService(db)
    fresh = Truck(truck_number="A", vin="A" * 17, license_plate="A", make="x", model="y", year=date.today().year, status=TruckStatus.AVAILABLE,
                  mileage=50_000, last_service_mileage=48_000, service_interval_miles=25_000,
                  last_service_date=date.today() - timedelta(days=10))
    worn = Truck(truck_number="B", vin="B" * 17, license_plate="B", make="x", model="y", year=2014, status=TruckStatus.AVAILABLE,
                 mileage=880_000, last_service_mileage=850_000, service_interval_miles=25_000,
                 last_service_date=date.today() - timedelta(days=130))
    low = await intel.maintenance_risk(fresh)
    high = await intel.maintenance_risk(worn, breakdowns_90d=2)
    assert low["risk_level"] == "low" and high["risk_level"] == "critical"
    assert high["failure_probability_30d"] > low["failure_probability_30d"]
    assert any("Overdue" in f for f in high["factors"])
