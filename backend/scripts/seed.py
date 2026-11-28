"""
FleetMind AI — demo data seeder.

    python -m scripts.seed          # seed an empty database
    python -m scripts.seed --reset  # wipe all rows and reseed

Generates a realistic, internally consistent fleet: drivers and tractors at
real freight hubs, 30 days of delivered history, loads moving on the road
right now, 90 days of fuel purchases, maintenance history and incidents.
"""
import asyncio
import random
import sys
import uuid
from datetime import UTC, date, datetime, timedelta

from faker import Faker
from sqlalchemy import delete, func, select

from app.ai.knowledge import knowledge_base
from app.core import geo
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import (
    Driver,
    DriverAvailability,
    DriverStatus,
    FuelLog,
    FuelType,
    Incident,
    IncidentSeverity,
    IncidentType,
    Load,
    LoadPriority,
    LoadStatus,
    MaintenanceRecord,
    MaintenanceStatus,
    MaintenanceType,
    Trailer,
    TrailerStatus,
    TrailerType,
    Truck,
    TruckStatus,
    User,
    UserRole,
)
from app.services.incidents import recommend_action
from app.services.intelligence import drive_plan

SEED = 42
random.seed(SEED)
fake = Faker("en_US")
Faker.seed(SEED)
NOW = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
TODAY = date.today()
DEMO_PASSWORD = "password123"
HISTORY_LOADS = 230

HUBS = [
    "Chicago, IL", "Dallas, TX", "Atlanta, GA", "Los Angeles, CA", "Memphis, TN", "Houston, TX", "Phoenix, AZ",
    "Denver, CO", "Nashville, TN", "Charlotte, NC", "Kansas City, MO", "Columbus, OH", "Indianapolis, IN",
    "Louisville, KY", "St. Louis, MO", "Detroit, MI", "Minneapolis, MN", "Seattle, WA", "Portland, OR",
    "Salt Lake City, UT", "El Paso, TX", "Oklahoma City, OK", "Jacksonville, FL", "Savannah, GA", "Laredo, TX",
    "Newark, NJ", "Pittsburgh, PA", "Omaha, NE", "San Antonio, TX", "Sacramento, CA",
]
TRUCK_MAKES = {
    "Freightliner": ["Cascadia", "Cascadia Evolution"], "Peterbilt": ["579", "389"],
    "Kenworth": ["T680", "W990"], "Volvo": ["VNL 860", "VNL 760"], "International": ["LT Series"],
    "Mack": ["Anthem"],
}
COMMODITIES = {
    TrailerType.DRY_VAN: ["General Freight", "Auto Parts", "Electronics", "Paper Products", "Retail Goods",
                          "Beverages", "Household Goods", "Plastics"],
    TrailerType.REEFER: ["Fresh Produce", "Frozen Foods", "Dairy", "Pharmaceuticals", "Meat & Poultry"],
    TrailerType.FLATBED: ["Steel Coils", "Lumber", "Building Materials", "Machinery", "Pipe"],
    TrailerType.STEP_DECK: ["Industrial Equipment", "Construction Machinery"],
}
CUSTOMERS = ["Northwind Retail", "Contoso Foods", "Fabrikam Manufacturing", "Tailspin Toys", "Wide World Importers",
             "Litware Electronics", "Adventure Works", "Proseware Pharma", "Alpine Building Supply",
             "Lakeshore Produce Co.", "Summit Steel", "BlueRiver Beverages"]
INCIDENTS = [
    (IncidentType.FLAT_TIRE, IncidentSeverity.MEDIUM, "Blowout on rear drive axle",
     "Driver reported a blowout on the rear drive axle on I-40 westbound. Pulled onto the shoulder safely."),
    (IncidentType.BREAKDOWN, IncidentSeverity.HIGH, "Engine fault — loss of power",
     "Check-engine light with derate. Driver reports reduced power climbing grade; stopped at truck stop."),
    (IncidentType.WEATHER_DELAY, IncidentSeverity.MEDIUM, "Winter storm on I-80",
     "Heavy snow and ice; state DOT restricting commercial traffic. Driver parked at rest area."),
    (IncidentType.DOT_INSPECTION, IncidentSeverity.LOW, "Level 1 DOT inspection — no violations",
     "Random inspection at weigh station. Clean inspection, no violations recorded."),
    (IncidentType.DETENTION, IncidentSeverity.LOW, "Detained at shipper 3+ hours",
     "Shipper not ready to load. Driver waiting since appointment time."),
    (IncidentType.ACCIDENT, IncidentSeverity.CRITICAL, "Low-speed collision in truck stop",
     "Driver clipped a parked trailer while backing. No injuries; minor damage to fairing."),
    (IncidentType.CUSTOMER_DELAY, IncidentSeverity.MEDIUM, "Receiver pushed appointment 6 hours",
     "Customer rescheduled delivery. Driver holding at nearby truck stop."),
    (IncidentType.TRAFFIC_DELAY, IncidentSeverity.LOW, "Multi-vehicle crash blocking I-95",
     "All lanes blocked; state police estimate two-hour delay."),
    (IncidentType.DRIVER_ILLNESS, IncidentSeverity.HIGH, "Driver reported illness",
     "Driver feels unwell and cannot continue safely. Load requires reassignment."),
    (IncidentType.FUEL_ISSUE, IncidentSeverity.MEDIUM, "Fuel card declined",
     "Driver unable to fuel at in-network stop; card authorization failure."),
    (IncidentType.CARGO_ISSUE, IncidentSeverity.MEDIUM, "Reefer temperature alarm",
     "Reefer unit reporting temperature 6°F above setpoint. Driver checking unit."),
    (IncidentType.ROAD_CLOSURE, IncidentSeverity.LOW, "Bridge closure on US-64",
     "Bridge closed for emergency repairs; detour adds 40 miles."),
    (IncidentType.BREAKDOWN, IncidentSeverity.MEDIUM, "Air leak — brake chamber",
     "Driver heard an air leak during pre-trip inspection. Brake chamber suspected."),
    (IncidentType.FLAT_TIRE, IncidentSeverity.LOW, "Trailer tire low pressure",
     "TPMS alert on trailer axle 2. Driver stopped to inspect."),
]


def coords(city: str) -> tuple[float, float]:
    return geo.CITY_COORDS[city]


def miles(a: str, b: str) -> int:
    return round(geo.road_miles(coords(a), coords(b)))


def trip_hours(m: int) -> float:
    drive = m / 55
    return drive + (drive // 11) * 10 + (drive // 8) * 0.5 + 2


async def wipe(db) -> None:
    for model in (FuelLog, MaintenanceRecord, Incident, Load, Trailer, Truck, Driver, User):
        await db.execute(delete(model))
    await db.commit()


def make_users() -> list[User]:
    rows = [
        ("admin@fleetmind.ai", "Alex Morgan", UserRole.ADMIN),
        ("dispatcher@fleetmind.ai", "Sarah Mitchell", UserRole.DISPATCHER),
        ("dispatcher2@fleetmind.ai", "Marcus Johnson", UserRole.DISPATCHER),
        ("fleet@fleetmind.ai", "Linda Torres", UserRole.FLEET_MANAGER),
        ("safety@fleetmind.ai", "Robert Chen", UserRole.SAFETY_MANAGER),
        ("drivers@fleetmind.ai", "James Cooper", UserRole.DRIVER_MANAGER),
    ]
    hashed = hash_password(DEMO_PASSWORD)
    return [User(email=e, full_name=n, role=r, hashed_password=hashed) for e, n, r in rows]


def make_drivers(n: int = 32) -> list[Driver]:
    drivers = []
    for i in range(n):
        first, last = fake.first_name(), fake.last_name()
        home = HUBS[i % len(HUBS)]
        loc = home if random.random() < 0.6 else random.choice(HUBS)
        lat, lon = coords(loc)
        drive = round(random.uniform(5.0, 11.0), 1)
        d = Driver(
            id=str(uuid.uuid4()), first_name=first, last_name=last,
            email=f"{first.lower()}.{last.lower()}{i}@drivers.fleetmind.ai",
            phone=fake.numerify("(###) ###-####"), cdl_number=f"CDL{fake.bothify('########')}",
            cdl_expiry=TODAY + timedelta(days=random.choice([25, 40, 120, 400, 700, 900, 1200])),
            date_of_hire=TODAY - timedelta(days=random.randint(120, 3600)),
            home_base=home, current_location=loc, current_lat=lat, current_lon=lon,
            status=random.choice([DriverStatus.OFF_DUTY, DriverStatus.AVAILABLE, DriverStatus.ON_DUTY]),
            hos_drive_remaining=drive, hos_duty_remaining=round(min(14, drive + random.uniform(1, 3)), 1),
            hos_cycle_remaining=round(random.uniform(25, 70), 1),
            hos_last_reset=NOW - timedelta(hours=random.randint(4, 30)),
            hos_violations=random.choices([0, 0, 0, 1, 2, 3], k=1)[0],
            on_time_delivery_rate=round(random.uniform(0.84, 0.995), 3),
            total_miles_ytd=random.randint(45_000, 125_000),
            safety_score=round(min(100, random.gauss(89, 6)), 1),
            detention_hours_mtd=round(random.uniform(0, 20), 1),
            loads_completed=random.randint(40, 260),
        )
        if i in (5, 17):
            d.hos_drive_remaining, d.hos_duty_remaining = 0.4, 1.2  # out of hours
        if i in (9, 23):
            d.hos_drive_remaining = 2.6
        if i == 29:
            d.availability = DriverAvailability.HOME_TIME
            d.status = DriverStatus.OFF_DUTY
        d.refresh_availability()
        drivers.append(d)
    return drivers


def make_trucks(n: int = 30) -> list[Truck]:
    trucks = []
    for i in range(n):
        make = random.choice(list(TRUCK_MAKES))
        loc = random.choice(HUBS)
        lat, lon = coords(loc)
        year = random.choice([2016, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025])
        mileage = int((2026 - year) * random.uniform(95_000, 125_000)) + random.randint(5_000, 30_000)
        since = random.choice([2_000, 5_000, 8_000, 11_000, 14_000, 17_000, 19_000, 21_500, 23_500])
        last_service = TODAY - timedelta(days=int(since / 420) + random.randint(0, 20))
        trucks.append(Truck(
            id=str(uuid.uuid4()), truck_number=f"T-{1001 + i}", vin=fake.bothify("1FU?????#?#######").upper()[:17],
            license_plate=fake.bothify("??-####").upper(), make=make, model=random.choice(TRUCK_MAKES[make]),
            year=year, fuel_type=FuelType.DIESEL if i % 9 else FuelType.HYBRID, status=TruckStatus.AVAILABLE,
            mileage=mileage, last_service_mileage=mileage - since, service_interval_miles=25_000,
            fuel_level=round(random.uniform(18, 98), 1), tank_capacity_gal=random.choice([150, 200, 240]),
            current_location=loc, current_lat=lat, current_lon=lon,
            last_service_date=last_service, next_service_date=last_service + timedelta(days=90),
        ))
    return trucks


def make_trailers(n: int = 34) -> list[Trailer]:
    types = [TrailerType.DRY_VAN] * 16 + [TrailerType.REEFER] * 9 + [TrailerType.FLATBED] * 6 + \
            [TrailerType.STEP_DECK] * 2 + [TrailerType.TANKER]
    trailers = []
    for i in range(n):
        t = types[i % len(types)]
        trailers.append(Trailer(
            id=str(uuid.uuid4()), trailer_number=f"TR-{2001 + i}", trailer_type=t,
            length_ft=48 if t == TrailerType.STEP_DECK else 53,
            capacity_lbs=48_000 if t in (TrailerType.FLATBED, TrailerType.STEP_DECK) else random.choice([44_000, 45_000]),
            status=TrailerStatus.MAINTENANCE if i in (7, 21) else TrailerStatus.AVAILABLE,
            current_location=random.choice(HUBS),
            last_inspection_date=TODAY - timedelta(days=random.randint(10, 300)),
            next_inspection_due=TODAY + timedelta(days=random.randint(5, 330)),
        ))
    return trailers


def new_load(number: int, origin: str, dest: str, pickup: datetime, status: LoadStatus) -> Load:
    ttype = random.choices(list(COMMODITIES), weights=[60, 25, 12, 3])[0]
    m = miles(origin, dest)
    rpm = random.uniform(2.05, 3.35) + (0.25 if ttype == TrailerType.REEFER else 0)
    oc, os_ = origin.split(", ")
    dc, ds = dest.split(", ")
    return Load(
        id=str(uuid.uuid4()), load_number=f"FM-{100000 + number}", origin_city=oc, origin_state=os_,
        origin_address=fake.street_address(), dest_city=dc, dest_state=ds, dest_address=fake.street_address(),
        estimated_miles=m, pickup_appointment=pickup,
        delivery_appointment=pickup + timedelta(hours=trip_hours(m) + random.choice([2, 4, 6, 10])),
        commodity=random.choice(COMMODITIES[ttype]), weight_lbs=random.randint(12_000, 43_500),
        trailer_type_required=ttype, status=status,
        priority=random.choices(list(LoadPriority), weights=[10, 60, 22, 8])[0],
        customer_name=random.choice(CUSTOMERS), customer_reference=f"PO-{fake.numerify('######')}",
        rate_usd=round(max(450, m * rpm), 2),
    )


def pick_trailer(trailers: list[Trailer], ttype: TrailerType, busy: set) -> Trailer | None:
    return next((t for t in trailers if t.trailer_type == ttype and t.status == TrailerStatus.AVAILABLE
                 and t.id not in busy), None)


async def main(reset: bool) -> None:
    async with AsyncSessionLocal() as db:
        if (await db.scalar(select(func.count(User.id)))) and not reset:
            print("Database already seeded — skipping (use --reset to reseed).")
            return
        if reset:
            print("Wiping existing data…")
            await wipe(db)

        users, drivers, trucks, trailers = make_users(), make_drivers(), make_trucks(), make_trailers()
        db.add_all(users + drivers + trucks + trailers)

        # Pair most drivers with a tractor (slip-seat for the rest)
        for d, t in zip(drivers[:26], trucks[:26], strict=False):
            d.assigned_truck_id, t.assigned_driver_id = t.id, d.id
            t.current_location, t.current_lat, t.current_lon = d.current_location, d.current_lat, d.current_lon

        # Workshop: a few tractors are in maintenance / out of service
        for t in trucks[26:29]:
            t.status = TruckStatus.MAINTENANCE
        trucks[29].status = TruckStatus.OUT_OF_SERVICE
        # Make a couple of tractors clearly overdue for predictive-maintenance demos
        for t in (trucks[3], trucks[11]):
            t.last_service_mileage = t.mileage - 29_500
            t.last_service_date = TODAY - timedelta(days=104)
            t.next_service_date = TODAY - timedelta(days=14)

        loads: list[Load] = []
        n = 0
        # ── 30 days of delivered history ──
        for _ in range(HISTORY_LOADS):
            o, d = random.sample(HUBS, 2)
            delivered_at = NOW - timedelta(hours=random.randint(6, 30 * 24))
            m = miles(o, d)
            pickup = delivered_at - timedelta(hours=trip_hours(m))
            load = new_load(n, o, d, pickup, LoadStatus.DELIVERED)
            late = random.random() < 0.08
            load.delivery_appointment = delivered_at + timedelta(hours=-random.uniform(1, 3) if late else random.uniform(0.5, 5))
            load.pickup_actual, load.delivery_actual, load.progress_pct = pickup, delivered_at, 100.0
            drv = random.choice(drivers)
            load.assigned_driver_id, load.assigned_truck_id = drv.id, drv.assigned_truck_id
            loads.append(load)
            n += 1

        busy_trailers: set[str] = set()
        free_pairs = [(d, t) for d, t in zip(drivers[:26], trucks[:26], strict=False)
                      if d.availability != DriverAvailability.HOME_TIME and d.hos_drive_remaining >= 4]
        random.shuffle(free_pairs)

        # ── Loads on the road right now ──
        for d, t in free_pairs[:10]:
            dest = random.choice([h for h in HUBS if h != d.current_location and miles(d.current_location, h) > 350])
            m = miles(d.current_location, dest)
            progress = random.uniform(8, 82)
            pickup = NOW - timedelta(hours=trip_hours(m) * progress / 100 + 1)
            load = new_load(n, d.current_location, dest, pickup, LoadStatus.IN_TRANSIT)
            n += 1
            trailer = pick_trailer(trailers, load.trailer_type_required, busy_trailers)
            if trailer and trailer.capacity_lbs < load.weight_lbs:
                load.weight_lbs = trailer.capacity_lbs - 2_000
            load.pickup_actual, load.progress_pct = pickup, round(progress, 1)
            plan = drive_plan(m * (1 - progress / 100), d.hos_drive_remaining, d.hos_duty_remaining)
            remaining_h = plan["elapsed_hours"] + 0.5 + plan["drive_hours"] * 0.04
            # most loads comfortably on time; a couple deliberately tight for "at-risk" demos
            buffer = random.uniform(-3.5, -1.5) if n % 5 == 0 else random.uniform(3, 9)
            load.delivery_appointment = NOW + timedelta(hours=remaining_h + buffer)
            lat, lon = geo.interpolate(coords(load.origin), coords(dest), progress / 100)
            load.assigned_driver_id, load.assigned_truck_id = d.id, t.id
            d.current_load_id, d.status, d.availability = load.id, DriverStatus.DRIVING, DriverAvailability.UNAVAILABLE
            t.current_load_id, t.status = load.id, TruckStatus.IN_TRANSIT
            for obj in (d, t):
                obj.current_lat, obj.current_lon = lat, lon
                obj.current_location = f"Near {geo.nearest_city((lat, lon))}"
            if trailer:
                load.assigned_trailer_id = trailer.id
                trailer.status, trailer.assigned_truck_id, trailer.assigned_driver_id = TrailerStatus.IN_USE, t.id, d.id
                busy_trailers.add(trailer.id)
                d.assigned_trailer_id = t.assigned_trailer_id = trailer.id
            loads.append(load)

        # ── Assigned, waiting for pickup ──
        for d, t in free_pairs[10:14]:
            dest = random.choice([h for h in HUBS if h != d.current_location])
            load = new_load(n, d.current_location, dest, NOW + timedelta(hours=random.randint(2, 10)), LoadStatus.ASSIGNED)
            n += 1
            load.assigned_driver_id, load.assigned_truck_id = d.id, t.id
            d.current_load_id, d.status, d.availability = load.id, DriverStatus.ON_DUTY, DriverAvailability.UNAVAILABLE
            t.current_load_id, t.status = load.id, TruckStatus.ASSIGNED
            trailer = pick_trailer(trailers, load.trailer_type_required, busy_trailers)
            if trailer:
                load.assigned_trailer_id = trailer.id
                trailer.status, trailer.assigned_truck_id = TrailerStatus.IN_USE, t.id
                busy_trailers.add(trailer.id)
            loads.append(load)

        # ── Pending loads for the dispatch board ──
        for _ in range(16):
            o, d = random.sample(HUBS, 2)
            loads.append(new_load(n, o, d, NOW + timedelta(hours=random.randint(3, 72)), LoadStatus.PENDING))
            n += 1
        for _ in range(2):
            o, d = random.sample(HUBS, 2)
            loads.append(new_load(n, o, d, NOW - timedelta(days=random.randint(1, 6)), LoadStatus.CANCELLED))
            n += 1
        db.add_all(loads)

        # ── Fuel history (90 days) with a per-truck efficiency fingerprint ──
        fuel_logs = []
        for t in trucks:
            mpg = random.uniform(6.2, 7.6) if t not in (trucks[3], trucks[11], trucks[19]) else random.uniform(5.4, 5.9)
            odo = t.mileage - random.randint(28_000, 36_000)
            when = NOW - timedelta(days=90)
            driver_id = t.assigned_driver_id
            while when < NOW - timedelta(hours=12) and odo < t.mileage:
                leg = random.randint(700, 1300)
                odo = min(t.mileage, odo + leg)
                when += timedelta(hours=random.uniform(40, 80))
                gallons = round(leg / (mpg * random.uniform(0.95, 1.05)), 1)
                price = round(random.uniform(3.55, 4.25), 3)
                fuel_logs.append(FuelLog(truck_id=t.id, driver_id=driver_id, gallons=gallons, price_per_gallon=price,
                                         total_cost=round(gallons * price, 2), odometer=odo,
                                         location=random.choice(HUBS), fueled_at=min(when, NOW)))
        db.add_all(fuel_logs)

        # ── Maintenance history and schedule ──
        records = []
        for t in trucks:
            records.append(MaintenanceRecord(
                truck_id=t.id, maintenance_type=MaintenanceType.PREVENTIVE, status=MaintenanceStatus.COMPLETED,
                description="PM-A service: oil, filters, lube and inspection", scheduled_date=t.last_service_date,
                completed_date=t.last_service_date, odometer=t.last_service_mileage,
                cost_usd=round(random.uniform(420, 780), 2), vendor=random.choice(["Rush Truck Centers", "TA Truck Service", "In-house shop", "Love's Truck Care"]),
            ))
            if random.random() < 0.35:
                records.append(MaintenanceRecord(
                    truck_id=t.id, maintenance_type=random.choice([MaintenanceType.TIRES, MaintenanceType.BRAKES, MaintenanceType.ELECTRICAL]),
                    status=MaintenanceStatus.COMPLETED, description="Unscheduled repair",
                    scheduled_date=TODAY - timedelta(days=random.randint(5, 25)),
                    completed_date=TODAY - timedelta(days=random.randint(1, 4)),
                    odometer=t.mileage - random.randint(500, 4000), cost_usd=round(random.uniform(350, 2400), 2),
                    vendor="TA Truck Service"))
        for t in trucks[26:29]:
            records.append(MaintenanceRecord(
                truck_id=t.id, maintenance_type=random.choice([MaintenanceType.ENGINE, MaintenanceType.TRANSMISSION, MaintenanceType.BRAKES]),
                status=MaintenanceStatus.IN_PROGRESS, description="Diagnostics and repair in progress",
                scheduled_date=TODAY - timedelta(days=1), odometer=t.mileage, cost_usd=0, vendor="In-house shop"))
        for t in random.sample(trucks[:26], 6):
            records.append(MaintenanceRecord(
                truck_id=t.id, maintenance_type=MaintenanceType.PREVENTIVE, status=MaintenanceStatus.SCHEDULED,
                description="PM-A service", scheduled_date=TODAY + timedelta(days=random.randint(2, 21)),
                cost_usd=550, vendor="In-house shop"))
        db.add_all(records)

        # ── Incidents ──
        knowledge_base.load()
        active_loads = [l for l in loads if l.status in (LoadStatus.IN_TRANSIT, LoadStatus.ASSIGNED)]
        for i, (itype, sev, title, desc) in enumerate(INCIDENTS):
            is_open = i < 7
            load = random.choice(active_loads if is_open else loads[:HISTORY_LOADS])
            drv = next((d for d in drivers if d.id == load.assigned_driver_id), random.choice(drivers))
            occurred = NOW - timedelta(hours=random.randint(1, 20) if is_open else random.randint(30, 28 * 24))
            truck_id = load.assigned_truck_id
            db.add(Incident(
                incident_number=f"INC-{uuid.uuid4().hex[:8].upper()}", incident_type=itype, severity=sev,
                title=title, description=desc, location=random.choice(HUBS), driver_id=drv.id,
                load_id=load.id, truck_id=truck_id, is_resolved=not is_open,
                resolved_at=occurred + timedelta(hours=random.randint(1, 8)) if not is_open else None,
                resolution_notes=None if is_open else "Resolved by operations team; customer notified.",
                ai_recommended_action=recommend_action(itype, sev, f"{title} {desc}"), occurred_at=occurred,
            ))
        await db.commit()

        print("✅ Seed complete")
        print(f"   {len(users)} users · {len(drivers)} drivers · {len(trucks)} trucks · {len(trailers)} trailers")
        print(f"   {len(loads)} loads · {len(fuel_logs)} fuel logs · {len(records)} maintenance records · {len(INCIDENTS)} incidents")
        print(f"\n   Sign in with admin@fleetmind.ai / {DEMO_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(main(reset="--reset" in sys.argv))
