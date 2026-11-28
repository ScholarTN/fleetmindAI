async def _assign(client, headers, **body):
    return await client.post("/dispatch/assign", json=body, headers=headers)


async def test_full_load_lifecycle(client, dispatcher, fleet):
    load_id = fleet["loads"]["FM-200001"]
    ana, truck, trailer = fleet["drivers"]["Ana"], fleet["trucks"][0], fleet["trailers"]["TR-DV"]
    r = await _assign(client, dispatcher, load_id=load_id, driver_id=ana, truck_id=truck, trailer_id=trailer)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "assigned"

    driver = (await client.get(f"/drivers/{ana}", headers=dispatcher)).json()
    assert driver["current_load_id"] == load_id and driver["availability"] == "unavailable"
    assert (await client.get(f"/trucks/{truck}", headers=dispatcher)).json()["status"] == "assigned"

    for status in ("at_pickup", "loaded", "in_transit"):
        r = await client.post(f"/loads/{load_id}/status", json={"status": status}, headers=dispatcher)
        assert r.json()["status"] == status
    assert (await client.get(f"/trucks/{truck}", headers=dispatcher)).json()["status"] == "in_transit"

    eta = (await client.get(f"/loads/{load_id}/eta", headers=dispatcher)).json()
    assert 0 <= eta["on_time_probability"] <= 1 and eta["factors"]

    r = await client.post(f"/loads/{load_id}/status", json={"status": "delivered"}, headers=dispatcher)
    assert r.json()["delivery_actual"] and r.json()["progress_pct"] == 100
    driver = (await client.get(f"/drivers/{ana}", headers=dispatcher)).json()
    assert driver["current_load_id"] is None and driver["current_location"] == "Atlanta, GA"
    truck_after = (await client.get(f"/trucks/{truck}", headers=dispatcher)).json()
    assert truck_after["status"] == "available" and truck_after["mileage"] == 200_720
    trailer_after = (await client.get(f"/trailers/{trailer}", headers=dispatcher)).json()
    assert trailer_after["status"] == "available"


async def test_dispatch_business_rules(client, dispatcher, fleet):
    load_id = fleet["loads"]["FM-200001"]
    # wrong trailer type
    r = await _assign(client, dispatcher, load_id=load_id, driver_id=fleet["drivers"]["Ana"],
                      trailer_id=fleet["trailers"]["TR-RF"])
    assert r.status_code == 422 and "dry van" in r.json()["detail"]
    # trailer too small for the weight
    r = await _assign(client, dispatcher, load_id=load_id, driver_id=fleet["drivers"]["Ana"],
                      trailer_id=fleet["trailers"]["TR-SM"])
    assert r.status_code == 422 and "rated for" in r.json()["detail"]
    # driver out of hours
    r = await _assign(client, dispatcher, load_id=load_id, driver_id=fleet["drivers"]["Cara"])
    assert r.status_code == 422
    # successful, then the same driver cannot take a second load
    assert (await _assign(client, dispatcher, load_id=load_id, driver_id=fleet["drivers"]["Ana"])).status_code == 200
    r = await _assign(client, dispatcher, load_id=fleet["loads"]["FM-200002"], driver_id=fleet["drivers"]["Ana"])
    assert r.status_code == 422 and "already on another load" in r.json()["detail"]
    # illegal transition
    r = await client.post(f"/loads/{load_id}/status", json={"status": "delivered"}, headers=dispatcher)
    assert r.status_code == 422


async def test_unassign_releases_resources(client, dispatcher, fleet):
    load_id, ana, truck = fleet["loads"]["FM-200001"], fleet["drivers"]["Ana"], fleet["trucks"][1]
    await _assign(client, dispatcher, load_id=load_id, driver_id=ana, truck_id=truck)
    r = await client.post(f"/dispatch/unassign/{load_id}", headers=dispatcher)
    assert r.json()["status"] == "pending" and r.json()["assigned_driver_id"] is None
    assert (await client.get(f"/drivers/{ana}", headers=dispatcher)).json()["availability"] == "available"
    assert (await client.get(f"/trucks/{truck}", headers=dispatcher)).json()["status"] == "available"


async def test_ai_recommendations_rank_nearby_safe_driver_first(client, dispatcher, fleet):
    rec = (await client.get(f"/dispatch/recommendations/{fleet['loads']['FM-200001']}", headers=dispatcher)).json()
    names = [r["driver_name"] for r in rec["recommendations"]]
    assert names[0] == "Ana Lopez"  # in Chicago, high safety, plenty of HOS
    assert "Cara Singh" not in names  # out of hours → not a candidate
    assert rec["recommendations"][0]["suggested_trailer_number"] == "TR-DV"


async def test_board(client, dispatcher, fleet):
    board = (await client.get("/dispatch/board", headers=dispatcher)).json()
    assert len(board["pending"]) == 2 and board["in_transit"] == []
