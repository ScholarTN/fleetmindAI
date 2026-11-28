DRIVER = {"first_name": "Dee", "last_name": "Ray", "email": "dee@ray.io", "phone": "555", "cdl_number": "CDL-99",
          "cdl_expiry": "2030-01-01", "date_of_hire": "2022-05-01", "home_base": "Denver, CO"}


async def test_driver_crud_search_and_hos(client, admin):
    r = await client.post("/drivers", json=DRIVER, headers=admin)
    assert r.status_code == 201
    driver = r.json()
    assert driver["current_lat"] is not None  # geocoded from home base
    assert (await client.post("/drivers", json=DRIVER, headers=admin)).status_code == 409

    found = (await client.get("/drivers", params={"search": "ray"}, headers=admin)).json()
    assert found["total"] == 1

    r = await client.post(f"/drivers/{driver['id']}/hos", json={"driving_hours": 8.5, "on_duty_hours": 10}, headers=admin)
    hos = r.json()
    assert hos["hos_drive_remaining"] == 2.5 and hos["hos_duty_remaining"] == 4.0
    assert hos["availability"] == "limited"

    r = await client.post(f"/drivers/{driver['id']}/hos", json={"reset": True}, headers=admin)
    assert r.json()["hos_drive_remaining"] == 11.0

    assert (await client.delete(f"/drivers/{driver['id']}", headers=admin)).status_code == 204
    assert (await client.get(f"/drivers/{driver['id']}", headers=admin)).status_code == 404


async def test_truck_and_trailer_crud(client, admin):
    truck = {"truck_number": "t-500", "vin": "1fujgldr9clbp8834", "license_plate": "ab-1", "make": "Kenworth",
             "model": "T680", "year": 2021, "mileage": 120000, "current_location": "Memphis, TN"}
    r = await client.post("/trucks", json=truck, headers=admin)
    assert r.status_code == 201
    t = r.json()
    assert t["truck_number"] == "T-500" and t["miles_since_service"] == 0

    r = await client.patch(f"/trucks/{t['id']}", json={"mileage": 140000}, headers=admin)
    assert r.json()["miles_since_service"] == 20000
    risk = (await client.get(f"/trucks/{t['id']}/maintenance-risk", headers=admin)).json()
    assert 0 <= risk["risk_score"] <= 100

    r = await client.post("/trailers", json={"trailer_number": "tr-9", "trailer_type": "reefer"}, headers=admin)
    assert r.status_code == 201 and r.json()["trailer_number"] == "TR-9"
    stats = (await client.get("/trailers/stats", headers=admin)).json()
    assert stats["by_type"]["reefer"] == 1


async def test_load_create_autocalculates(client, dispatcher):
    payload = {"origin_city": "Chicago", "origin_state": "il", "dest_city": "Dallas", "dest_state": "TX",
               "pickup_appointment": "2030-01-01T08:00:00Z", "delivery_appointment": "2030-01-02T20:00:00Z",
               "commodity": "Steel", "weight_lbs": 30000, "customer_name": "Acme", "rate_usd": 2500}
    r = await client.post("/loads", json=payload, headers=dispatcher)
    assert r.status_code == 201, r.text
    load = r.json()
    assert load["load_number"].startswith("FM-")
    assert 850 < load["estimated_miles"] < 1100  # Chicago → Dallas road miles
    bad = {**payload, "delivery_appointment": "2029-12-31T08:00:00Z"}
    assert (await client.post("/loads", json=bad, headers=dispatcher)).status_code == 422


async def test_maintenance_lifecycle(client, admin, fleet):
    truck_id = fleet["trucks"][0]
    r = await client.post("/maintenance", json={"truck_id": truck_id, "maintenance_type": "brakes",
                                                "description": "Replace pads", "scheduled_date": "2030-01-05"},
                          headers=admin)
    record = r.json()
    await client.post(f"/maintenance/{record['id']}/start", headers=admin)
    assert (await client.get(f"/trucks/{truck_id}", headers=admin)).json()["status"] == "maintenance"
    r = await client.post(f"/maintenance/{record['id']}/complete", json={"cost_usd": 800, "odometer": 205000}, headers=admin)
    assert r.json()["status"] == "completed"
    truck = (await client.get(f"/trucks/{truck_id}", headers=admin)).json()
    assert truck["status"] == "available" and truck["miles_since_service"] == 0 and truck["mileage"] == 205000


async def test_fuel_logging_and_analytics(client, dispatcher, fleet):
    truck_id = fleet["trucks"][0]
    for odo, gallons in ((200_000, 100), (200_700, 100), (201_400, 100)):
        r = await client.post("/fuel", json={"truck_id": truck_id, "gallons": gallons, "price_per_gallon": 4.0,
                                             "odometer": odo}, headers=dispatcher)
        assert r.status_code == 201 and r.json()["total_cost"] == gallons * 4.0
    data = (await client.get("/fuel/analytics", headers=dispatcher)).json()
    assert data["total_gallons"] == 300
    assert data["fleet_avg_mpg"] == 7.0  # 1,400 mi on the 200 gal burned after the first fill


async def test_incident_gets_ai_playbook_and_resolves(client, dispatcher, fleet):
    r = await client.post("/incidents", json={"incident_type": "driver_illness", "severity": "high",
                                              "title": "Driver sick", "description": "Fever",
                                              "driver_id": fleet["drivers"]["Ana"]}, headers=dispatcher)
    inc = r.json()
    assert "escalate" in inc["ai_recommended_action"].lower()
    driver = (await client.get(f"/drivers/{fleet['drivers']['Ana']}", headers=dispatcher)).json()
    assert driver["availability"] == "unavailable"
    r = await client.post(f"/incidents/{inc['id']}/resolve", json={"resolution_notes": "Relief driver sent"}, headers=dispatcher)
    assert r.json()["is_resolved"] is True
    assert (await client.post(f"/incidents/{inc['id']}/resolve", json={"resolution_notes": "again"}, headers=dispatcher)).status_code == 422
