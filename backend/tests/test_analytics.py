async def test_dashboard_and_live(client, admin, fleet):
    dash = (await client.get("/analytics/dashboard", headers=admin)).json()
    assert dash["kpis"]["pending_loads"] == 2
    assert len(dash["trend"]) == 14
    assert {"drivers", "trucks", "alerts", "top_customers"} <= dash.keys()
    live = (await client.get("/analytics/live", headers=admin)).json()
    assert len(live) == 3 and live[0]["lat"]


async def test_route_endpoint(client, admin):
    r = await client.post("/routes/optimize", json={"start": "Denver, CO", "stops": ["Phoenix, AZ", "Salt Lake City, UT"]}, headers=admin)
    assert r.status_code == 200 and r.json()["legs"]
    assert len((await client.get("/routes/locations", headers=admin)).json()) >= 40


async def test_csv_reports(client, admin, fleet):
    r = await client.get("/reports/loads.csv", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("load_number") and len(lines) == 3
    assert (await client.get("/reports/driver_performance.csv", headers=admin)).status_code == 200
    assert (await client.get("/reports/nope.csv", headers=admin)).status_code == 404


async def test_health(client):
    from httpx import ASGITransport, AsyncClient

    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        assert (await c.get("/health")).json()["status"] == "healthy"
