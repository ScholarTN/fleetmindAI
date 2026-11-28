async def test_register_login_me_refresh(client):
    r = await client.post("/auth/register", json={"email": "New@Test.io", "full_name": "New User", "password": "supersecret"})
    assert r.status_code == 201
    assert r.json()["email"] == "new@test.io"

    r = await client.post("/auth/login", json={"email": "new@test.io", "password": "supersecret"})
    assert r.status_code == 200
    tokens = r.json()
    assert tokens["user"]["role"] == "dispatcher"

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.json()["full_name"] == "New User"

    r = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200 and r.json()["access_token"]
    # an access token cannot be used as a refresh token
    r = await client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert r.status_code == 401


async def test_bad_credentials_and_duplicate(client):
    await client.post("/auth/register", json={"email": "a@test.io", "full_name": "Aa", "password": "password1"})
    assert (await client.post("/auth/login", json={"email": "a@test.io", "password": "wrong"})).status_code == 401
    dup = await client.post("/auth/register", json={"email": "a@test.io", "full_name": "Aa", "password": "password1"})
    assert dup.status_code == 409


async def test_first_user_may_be_admin_but_later_users_cannot(client):
    first = await client.post("/auth/register", json={"email": "boss@test.io", "full_name": "Boss", "password": "password1", "role": "admin"})
    assert first.json()["role"] == "admin"
    second = await client.post("/auth/register", json={"email": "sneaky@test.io", "full_name": "Sneaky", "password": "password1", "role": "admin"})
    assert second.json()["role"] == "dispatcher"


async def test_protected_endpoints_require_auth(client):
    for path in ("/drivers", "/trucks", "/loads", "/analytics/dashboard"):
        assert (await client.get(path)).status_code == 401
    assert (await client.post("/ai/chat", json={"message": "hi"})).status_code == 401


async def test_role_based_access(client, dispatcher, admin):
    truck = {"truck_number": "T-77", "vin": "1FUJGLDR9CLBP8834", "license_plate": "X-1", "make": "Mack", "model": "Anthem", "year": 2023}
    assert (await client.post("/trucks", json=truck, headers=dispatcher)).status_code == 403
    assert (await client.post("/trucks", json=truck, headers=admin)).status_code == 201
    assert (await client.get("/users", headers=dispatcher)).status_code == 403
    assert (await client.get("/users", headers=admin)).status_code == 200


async def test_login_rate_limit(client):
    from app.core.config import settings
    await client.post("/auth/register", json={"email": "rl@test.io", "full_name": "Rate Limit", "password": "password1"})
    for _ in range(settings.LOGIN_MAX_ATTEMPTS):
        assert (await client.post("/auth/login", json={"email": "rl@test.io", "password": "nope"})).status_code == 401
    r = await client.post("/auth/login", json={"email": "rl@test.io", "password": "password1"})
    assert r.status_code == 429


def test_production_config_rejects_defaults():
    import pytest

    from app.core.config import Settings
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="production").validate_for_production()
    Settings(ENVIRONMENT="production", SECRET_KEY="x" * 40,
             DATABASE_URL="postgresql+asyncpg://u:strong@db/fm").validate_for_production()


async def test_security_headers(client):
    r = await client.get("/auth/me")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_database_url_accepts_plain_postgres_scheme():
    from app.core.config import Settings
    assert Settings(DATABASE_URL="postgres://u:p@h/db").DATABASE_URL == "postgresql+asyncpg://u:p@h/db"
    assert Settings(DATABASE_URL="postgresql://u:p@h/db").DATABASE_URL == "postgresql+asyncpg://u:p@h/db"
