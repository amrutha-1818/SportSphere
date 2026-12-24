"""Test setup: each test gets a fresh app backed by an in-memory MongoDB (mongomock),
so the tests run without a real MongoDB server."""
import os
import sys
from datetime import timedelta

import mongomock
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.db import now  # noqa: E402
from config import Config  # noqa: E402


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-for-automated-tests-only"
    SECRET_KEY_IS_TEMPORARY = False
    MONGO_DB_NAME = "sportsphere_test"


@pytest.fixture
def app():
    return create_app(TestConfig, mongo_client=mongomock.MongoClient(tz_aware=True))


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    return app.extensions["mongo_db"]


class Api:
    """Small helper around the Flask test client."""

    def __init__(self, client, db):
        self.client = client
        self.db = db

    def register(self, email, role="attendee", name="Test User", password="Passw0rd1"):
        res = self.client.post("/api/auth/register", json={
            "name": name, "email": email, "password": password, "role": role})
        assert res.status_code == 201, res.get_json()
        return {"Authorization": "Bearer " + res.get_json()["token"]}

    def make_admin(self, email="admin@test.com"):
        headers = self.register(email)
        self.db.users.update_one({"email": email}, {"$set": {"role": "admin"}})
        return headers

    def event_payload(self, **overrides):
        payload = {
            "title": "Test Match", "sport": "Cricket", "description": "A test event",
            "venue": "Test Stadium", "city": "Hyderabad",
            "date": (now() + timedelta(days=7)).isoformat(),
            "price": 500, "total_seats": 5,
        }
        payload.update(overrides)
        return payload

    def create_event(self, headers, **overrides):
        res = self.client.post("/api/events", json=self.event_payload(**overrides),
                               headers=headers)
        assert res.status_code == 201, res.get_json()
        return res.get_json()["event"]

    def book(self, headers, event_id, quantity=1):
        return self.client.post("/api/bookings", headers=headers,
                                json={"event_id": event_id, "quantity": quantity})


@pytest.fixture
def api(client, db):
    return Api(client, db)
