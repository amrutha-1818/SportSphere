from datetime import timedelta

from app.db import now


def test_attendee_cannot_create_event(api, client):
    headers = api.register("a@test.com")
    res = client.post("/api/events", json=api.event_payload(), headers=headers)
    assert res.status_code == 403


def test_organizer_event_crud(api, client):
    org = api.register("o@test.com", "organizer")
    event = api.create_event(org)
    assert event["available_seats"] == 5 and event["status"] == "upcoming"

    res = client.get("/api/events")
    assert [e["id"] for e in res.get_json()["events"]] == [event["id"]]

    res = client.put(f"/api/events/{event['id']}", headers=org, json={"title": "Renamed"})
    assert res.status_code == 200 and res.get_json()["event"]["title"] == "Renamed"

    assert client.delete(f"/api/events/{event['id']}", headers=org).status_code == 200
    assert client.get(f"/api/events/{event['id']}").status_code == 404


def test_event_validation(api, client):
    org = api.register("o@test.com", "organizer")
    bad = api.event_payload(title="x", sport="Chess", price=-1, total_seats=0,
                            date=(now() - timedelta(days=1)).isoformat())
    res = client.post("/api/events", json=bad, headers=org)
    assert res.status_code == 422
    assert set(res.get_json()["fields"]) == {"title", "sport", "price", "total_seats", "date"}


def test_organizer_cannot_edit_another_organizers_event(api, client):
    org1 = api.register("o1@test.com", "organizer")
    org2 = api.register("o2@test.com", "organizer")
    event = api.create_event(org1)
    assert client.put(f"/api/events/{event['id']}", headers=org2,
                      json={"title": "Hijacked"}).status_code == 403
    assert client.delete(f"/api/events/{event['id']}", headers=org2).status_code == 403
    assert client.get(f"/api/events/{event['id']}/bookings", headers=org2).status_code == 403


def test_admin_can_edit_any_event(api, client):
    org = api.register("o@test.com", "organizer")
    admin = api.make_admin()
    event = api.create_event(org)
    assert client.put(f"/api/events/{event['id']}", headers=admin,
                      json={"title": "Admin edit"}).status_code == 200


def test_search_and_invalid_id(api, client):
    org = api.register("o@test.com", "organizer")
    api.create_event(org, title="Cricket Final", city="Mumbai")
    api.create_event(org, title="Football Derby", sport="Football", city="Goa")
    assert len(client.get("/api/events?q=derby").get_json()["events"]) == 1
    assert len(client.get("/api/events?sport=Cricket").get_json()["events"]) == 1
    assert client.get("/api/events/not-an-id").status_code == 400


def test_cannot_reduce_seats_below_sold(api, client):
    org = api.register("o@test.com", "organizer")
    att = api.register("a@test.com")
    event = api.create_event(org, total_seats=5)
    assert api.book(att, event["id"], 3).status_code == 201

    res = client.put(f"/api/events/{event['id']}", headers=org, json={"total_seats": 2})
    assert res.status_code == 409
    res = client.put(f"/api/events/{event['id']}", headers=org, json={"total_seats": 4})
    assert res.status_code == 200
    assert res.get_json()["event"]["available_seats"] == 1


def test_cannot_delete_event_with_active_bookings(api, client):
    org = api.register("o@test.com", "organizer")
    att = api.register("a@test.com")
    event = api.create_event(org)
    api.book(att, event["id"], 1)
    assert client.delete(f"/api/events/{event['id']}", headers=org).status_code == 409


def test_cancelling_event_cancels_bookings_and_notifies(api, client):
    org = api.register("o@test.com", "organizer")
    att = api.register("a@test.com")
    event = api.create_event(org)
    api.book(att, event["id"], 2)

    res = client.put(f"/api/events/{event['id']}", headers=org, json={"status": "cancelled"})
    assert res.status_code == 200
    assert res.get_json()["event"]["available_seats"] == 5

    bookings = client.get("/api/bookings", headers=att).get_json()["bookings"]
    assert bookings[0]["status"] == "cancelled"
    titles = [n["title"] for n in
              client.get("/api/notifications", headers=att).get_json()["notifications"]]
    assert "Event cancelled" in titles
