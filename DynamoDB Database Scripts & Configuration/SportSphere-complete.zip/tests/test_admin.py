def test_admin_routes_blocked_for_other_roles(api, client):
    att = api.register("a@test.com")
    org = api.register("o@test.com", "organizer")
    for headers in (att, org):
        assert client.get("/api/admin/users", headers=headers).status_code == 403
        assert client.get("/api/admin/bookings", headers=headers).status_code == 403
    assert client.get("/api/admin/users").status_code == 401


def test_admin_can_change_role_and_it_applies_immediately(api, client, db):
    admin = api.make_admin()
    att = api.register("a@test.com")
    user_id = str(db.users.find_one({"email": "a@test.com"})["_id"])

    assert client.post("/api/events", json=api.event_payload(), headers=att).status_code == 403
    res = client.patch(f"/api/admin/users/{user_id}", headers=admin, json={"role": "organizer"})
    assert res.status_code == 200
    # Same token, new permissions
    assert client.post("/api/events", json=api.event_payload(), headers=att).status_code == 201
    assert client.patch(f"/api/admin/users/{user_id}", headers=admin,
                        json={"role": "superuser"}).status_code == 422


def test_admin_cannot_delete_or_demote_self(api, client, db):
    admin = api.make_admin()
    admin_id = str(db.users.find_one({"email": "admin@test.com"})["_id"])
    assert client.delete(f"/api/admin/users/{admin_id}", headers=admin).status_code == 400
    assert client.patch(f"/api/admin/users/{admin_id}", headers=admin,
                        json={"role": "attendee"}).status_code == 400


def test_delete_user(api, client, db):
    admin = api.make_admin()
    att = api.register("a@test.com")
    user_id = str(db.users.find_one({"email": "a@test.com"})["_id"])
    assert client.delete(f"/api/admin/users/{user_id}", headers=admin).status_code == 200
    # Deleted user's token stops working
    assert client.get("/api/auth/me", headers=att).status_code == 401


def test_notifications_are_private(api, client, db):
    a = api.register("a@test.com")
    b = api.register("b@test.com")
    note = client.get("/api/notifications", headers=a).get_json()["notifications"][0]
    assert client.post(f"/api/notifications/{note['id']}/read", headers=b).status_code == 404
    assert client.post(f"/api/notifications/{note['id']}/read", headers=a).status_code == 200
    assert client.get("/api/notifications", headers=a).get_json()["unread"] == 0
