def test_register_and_login(api, client):
    api.register("a@test.com")
    res = client.post("/api/auth/login", json={"email": "A@Test.com", "password": "Passw0rd1"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["user"]["email"] == "a@test.com"
    assert "password_hash" not in body["user"]


def test_duplicate_email_rejected(api, client):
    api.register("a@test.com")
    res = client.post("/api/auth/register", json={
        "name": "Other", "email": "a@test.com", "password": "Passw0rd1"})
    assert res.status_code == 409


def test_registration_validation(client):
    res = client.post("/api/auth/register", json={
        "name": "", "email": "not-an-email", "password": "short"})
    assert res.status_code == 422
    assert set(res.get_json()["fields"]) == {"name", "email", "password"}


def test_cannot_register_as_admin(client):
    res = client.post("/api/auth/register", json={
        "name": "Sneaky", "email": "s@test.com", "password": "Passw0rd1", "role": "admin"})
    assert res.status_code == 422


def test_wrong_password(api, client):
    api.register("a@test.com")
    res = client.post("/api/auth/login", json={"email": "a@test.com", "password": "Wrong1234"})
    assert res.status_code == 401


def test_me_requires_login(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_change_password_needs_current_password(api, client):
    headers = api.register("a@test.com")
    res = client.put("/api/auth/me", headers=headers, json={
        "current_password": "nope", "new_password": "NewPassw0rd"})
    assert res.status_code == 422
    res = client.put("/api/auth/me", headers=headers, json={
        "current_password": "Passw0rd1", "new_password": "NewPassw0rd"})
    assert res.status_code == 200
    res = client.post("/api/auth/login", json={"email": "a@test.com", "password": "NewPassw0rd"})
    assert res.status_code == 200
