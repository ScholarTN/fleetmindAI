import os
import tempfile
from datetime import UTC, date, datetime, timedelta

# Configure the app for tests *before* it is imported.
_tmp = tempfile.mkdtemp(prefix="fleetmind-tests-")
os.environ["ENVIRONMENT"] = "testing"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite+aiosqlite:///{_tmp}/test.db")
os.environ["LLM_PROVIDER"] = "offline"
os.environ["SIMULATION_ENABLED"] = "false"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.core.database import AsyncSessionLocal, Base, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Driver,
    Load,
    LoadPriority,
    LoadStatus,
    Trailer,
    TrailerType,
    Truck,
    User,
    UserRole,
)

PASSWORD = "password123"
NOW = datetime.now(UTC)


@pytest.fixture(autouse=True)
async def database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db():
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1") as c:
        yield c


async def _make_user(email: str, role: UserRole) -> None:
    async with AsyncSessionLocal() as s:
        s.add(User(email=email, full_name=email.split("@")[0].title(), role=role,
                   hashed_password=hash_password(PASSWORD)))
        await s.commit()


async def _token(client: AsyncClient, email: str) -> dict:
    r = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
async def admin(client) -> dict:
    await _make_user("admin@test.io", UserRole.ADMIN)
    return await _token(client, "admin@test.io")


@pytest.fixture
async def dispatcher(client) -> dict:
    await _make_user("dispatch@test.io", UserRole.DISPATCHER)
    return await _token(client, "dispatch@test.io")


@pytest.fixture
async def fleet():
    """A small consistent fleet: 3 drivers, 3 trucks, 3 trailers, 2 pending loads."""
    async with AsyncSessionLocal() as s:
        drivers = [
            Driver(first_name="Ana", last_name="Lopez", email="ana@d.io", phone="1", cdl_number="CDL1",
                   cdl_expiry=date.today() + timedelta(days=400), date_of_hire=date(2020, 1, 1),
                   home_base="Chicago, IL", current_location="Chicago, IL", current_lat=41.8781, current_lon=-87.6298,
                   hos_drive_remaining=10.5, safety_score=97, on_time_delivery_rate=0.98),
            Driver(first_name="Ben", last_name="Okafor", email="ben@d.io", phone="2", cdl_number="CDL2",
                   cdl_expiry=date.today() + timedelta(days=400), date_of_hire=date(2021, 1, 1),
                   home_base="Dallas, TX", current_location="Dallas, TX", current_lat=32.7767, current_lon=-96.797,
                   hos_drive_remaining=9.0, safety_score=85, on_time_delivery_rate=0.9),
            Driver(first_name="Cara", last_name="Singh", email="cara@d.io", phone="3", cdl_number="CDL3",
                   cdl_expiry=date.today() + timedelta(days=400), date_of_hire=date(2022, 1, 1),
                   home_base="Chicago, IL", current_location="Chicago, IL", current_lat=41.8781, current_lon=-87.6298,
                   hos_drive_remaining=0.5, hos_duty_remaining=1.0, safety_score=99),
        ]
        drivers[2].refresh_availability()
        trucks = [Truck(truck_number=f"T-{i}", vin=f"VIN{i:014d}", license_plate=f"P-{i}", make="Volvo",
                        model="VNL", year=2022, mileage=200_000, last_service_mileage=190_000,
                        current_location="Chicago, IL", current_lat=41.8781, current_lon=-87.6298)
                  for i in range(3)]
        trailers = [
            Trailer(trailer_number="TR-DV", trailer_type=TrailerType.DRY_VAN, capacity_lbs=45_000, current_location="Chicago, IL"),
            Trailer(trailer_number="TR-RF", trailer_type=TrailerType.REEFER, capacity_lbs=44_000, current_location="Chicago, IL"),
            Trailer(trailer_number="TR-SM", trailer_type=TrailerType.DRY_VAN, capacity_lbs=20_000, current_location="Chicago, IL"),
        ]
        loads = [
            Load(load_number="FM-200001", origin_city="Chicago", origin_state="IL", dest_city="Atlanta",
                 dest_state="GA", estimated_miles=720, pickup_appointment=NOW + timedelta(hours=4),
                 delivery_appointment=NOW + timedelta(hours=30), commodity="Paper", weight_lbs=30_000,
                 trailer_type_required=TrailerType.DRY_VAN, priority=LoadPriority.HIGH, customer_name="Acme",
                 rate_usd=2100, status=LoadStatus.PENDING),
            Load(load_number="FM-200002", origin_city="Dallas", origin_state="TX", dest_city="Denver",
                 dest_state="CO", estimated_miles=790, pickup_appointment=NOW + timedelta(hours=6),
                 delivery_appointment=NOW + timedelta(hours=36), commodity="Produce", weight_lbs=40_000,
                 trailer_type_required=TrailerType.REEFER, customer_name="FreshCo", rate_usd=2600,
                 status=LoadStatus.PENDING),
        ]
        s.add_all(drivers + trucks + trailers + loads)
        await s.commit()
        return {
            "drivers": {d.first_name: d.id for d in drivers},
            "trucks": [t.id for t in trucks],
            "trailers": {t.trailer_number: t.id for t in trailers},
            "loads": {l.load_number: l.id for l in loads},
        }
