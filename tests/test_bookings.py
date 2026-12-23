from datetime import timedelta

from app.db import now


def setup(api, seats=5, price=500):
    org = api.register("o@test.com", "organizer")
    att = api.register("a@test.com")
    return org, att, api.create_event(org, total_seats=seats, price=price)


def test_booking_reduces_seats_and_charges_price_times_quantity(api, client):
    org, att, event = setup(api, seats=5, price=500)
    res = api.book(att, event["id"], 3)
    assert res.status_code == 201
    booking = res.get_json()["booking"]
    assert booking["total_price"] == 1500
    assert booking["reference"].startswith("SS-")
    assert client.get(f"/api/events/{event['id']}").get_json()["event"]["available_seats"] == 2


def test_cannot_book_more_than_available(api, client):
    org, att, event = setup(api, seats=3)
    assert api.book(att, event["id"], 2).status_code == 201
    res = api.book(att, event["id"], 2)
    assert res.status_code == 409
    assert client.get(f"/api/events/{event['id']}").get_json()["event"]["available_seats"] == 1
    assert api.book(att, event["id"], 1).status_code == 201
    assert api.book(att, event["id"], 1).status_code == 409  # sold out


def test_quantity_limits(api):
    org, att, event = setup(api, seats=50)
    for bad in (0, -1, 11, "2", 1.5, None, True):
        assert api.book(att, event["id"], bad).status_code == 422
    assert api.book(att, event["id"], 10).status_code == 201


def test_booking_requires_login_and_attendee_role(api, client):
    org, att, event = setup(api)
    res = client.post("/api/bookings", json={"event_id": event["id"], "quantity": 1})
    assert res.status_code == 401
    assert api.book(org, event["id"], 1).status_code == 403


def test_cannot_book_cancelled_or_past_event(api, client, db):
    org, att, event = setup(api)
    client.put(f"/api/events/{event['id']}", headers=org, json={"status": "cancelled"})
    assert api.book(att, event["id"], 1).status_code == 409

    past = api.create_event(org, title="Past game")
    db.events.update_one({"title": "Past game"}, {"$set": {"date": now() - timedelta(hours=1)}})
    assert api.book(att, past["id"], 1).status_code == 409


def test_cancel_booking_returns_seats_once(api, client):
    org, att, event = setup(api, seats=5)
    booking = api.book(att, event["id"], 2).get_json()["booking"]
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=att).status_code == 200
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=att).status_code == 409
    assert client.get(f"/api/events/{event['id']}").get_json()["event"]["available_seats"] == 5


def test_users_cannot_see_or_cancel_others_bookings(api, client):
    org, att, event = setup(api)
    other = api.register("b@test.com")
    booking = api.book(att, event["id"], 1).get_json()["booking"]
    assert client.get(f"/api/bookings/{booking['id']}", headers=other).status_code == 404
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=other).status_code == 404
    assert client.get("/api/bookings", headers=other).get_json()["bookings"] == []
    # The event's organizer can view it but not cancel it
    assert client.get(f"/api/bookings/{booking['id']}", headers=org).status_code == 200
    assert client.post(f"/api/bookings/{booking['id']}/cancel", headers=org).status_code == 404


def test_organizer_sees_bookings_for_their_event(api, client):
    org, att, event = setup(api)
    api.book(att, event["id"], 2)
    res = client.get(f"/api/events/{event['id']}/bookings", headers=org)
    assert res.status_code == 200 and len(res.get_json()["bookings"]) == 1


def test_dashboard_numbers(api, client):
    org, att, event = setup(api, price=200)
    api.book(att, event["id"], 3)
    stats = {s["label"]: s["value"] for s in
             client.get("/api/dashboard", headers=org).get_json()["stats"]}
    assert stats["Tickets sold"] == 3 and stats["Revenue"] == 600
    stats = {s["label"]: s["value"] for s in
             client.get("/api/dashboard", headers=att).get_json()["stats"]}
    assert stats["Tickets held"] == 3 and stats["Total spent"] == 600
