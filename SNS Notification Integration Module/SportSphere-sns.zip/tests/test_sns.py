"""SNS module tests: check what would be sent, without calling AWS."""
import pytest

from app import sns_service


class FakeSns:
    def __init__(self):
        self.published, self.subscribed = [], []

    def publish(self, **kwargs):
        self.published.append(kwargs)

    def subscribe(self, **kwargs):
        self.subscribed.append(kwargs)


@pytest.fixture
def sns(app, monkeypatch):
    fake = FakeSns()
    app.config["SNS_TOPIC_ARN"] = "arn:aws:sns:ap-south-1:123456789012:Test"
    monkeypatch.setattr(sns_service, "_enabled", lambda: True)
    monkeypatch.setattr(sns_service, "_client", lambda: fake)
    return fake


def test_booking_sends_email_and_sms(api, client, sns):
    organizer = api.register("org@test.com", role="organizer")
    event = api.create_event(organizer)
    res = client.post("/api/auth/register", json={
        "name": "Asha", "email": "asha@test.com", "password": "Passw0rd1",
        "role": "attendee", "phone": "98765 43210"})
    token = res.get_json()["token"]
    sns.published.clear()

    assert api.book({"Authorization": "Bearer " + token}, event["id"]).status_code == 201

    assert [m["PhoneNumber"] for m in sns.published if "PhoneNumber" in m] == ["+919876543210"]
    recipients = [m["MessageAttributes"]["recipient"]["StringValue"]
                  for m in sns.published if "TopicArn" in m]
    assert recipients == ["asha@test.com", "org@test.com"]
    assert sns.subscribed[-1]["Endpoint"] == "asha@test.com"


def test_bad_phone_number_is_rejected(client):
    res = client.post("/api/auth/register", json={
        "name": "Asha", "email": "a@test.com", "password": "Passw0rd1",
        "role": "attendee", "phone": "12345"})
    assert res.status_code == 422
