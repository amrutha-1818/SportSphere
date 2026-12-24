"""Ticket booking APIs."""
import secrets

from flask import Blueprint, current_app, g, jsonify

from ..auth import login_required, roles_required
from ..db import as_utc, get_db, now, serialize, to_object_id
from ..errors import ApiError
from ..notify import notify
from ..sns_service import send_sms
from ..validators import json_body, validate_quantity

bookings_bp = Blueprint("bookings", __name__)


def _new_reference():
    return "SS-" + secrets.token_hex(4).upper()


@bookings_bp.post("")
@roles_required("attendee")
def create_booking():
    db = get_db()
    data = json_body()
    event_id = to_object_id(data.get("event_id"), "event id")
    quantity = validate_quantity(data, current_app.config["MAX_TICKETS_PER_BOOKING"])

    # Reserve the seats in one atomic step: the update only succeeds if the
    # event is still open AND enough seats are left. Two people booking the
    # last seat at the same time can therefore never both succeed.
    event = db.events.find_one_and_update(
        {
            "_id": event_id,
            "status": "upcoming",
            "date": {"$gt": now()},
            "available_seats": {"$gte": quantity},
        },
        {"$inc": {"available_seats": -quantity}},
    )
    if event is None:
        existing = db.events.find_one({"_id": event_id})
        if not existing:
            raise ApiError("Event not found.", 404)
        if existing["status"] != "upcoming" or as_utc(existing["date"]) <= now():
            raise ApiError("Booking is closed for this event.", 409)
        left = existing["available_seats"]
        raise ApiError(
            "This event is sold out." if left == 0
            else f"Only {left} seat(s) left for this event.",
            409,
        )

    booking = {
        "reference": _new_reference(),
        "user_id": g.user["_id"],
        "user_name": g.user["name"],
        "user_email": g.user["email"],
        "event_id": event["_id"],
        "event_title": event["title"],
        "event_date": event["date"],
        "event_venue": event["venue"],
        "event_city": event["city"],
        "organizer_id": event["organizer_id"],
        "quantity": quantity,
        "unit_price": event["price"],
        "total_price": round(event["price"] * quantity, 2),
        "status": "confirmed",
        "created_at": now(),
    }
    try:
        booking["_id"] = db.bookings.insert_one(booking).inserted_id
    except Exception:
        # Give the seats back if the booking could not be saved.
        db.events.update_one({"_id": event_id}, {"$inc": {"available_seats": quantity}})
        raise

    notify(
        g.user["_id"],
        "Booking confirmed",
        f"{quantity} ticket(s) for {event['title']}. Reference {booking['reference']}.",
        "success",
    )
    send_sms(
        g.user.get("phone"),
        f"SportSphere: booking {booking['reference']} confirmed. "
        f"{quantity} ticket(s) for {event['title']}.",
    )
    notify(
        event["organizer_id"],
        "New booking",
        f"{g.user['name']} booked {quantity} ticket(s) for {event['title']}.",
        "info",
    )
    return jsonify({"booking": serialize(booking)}), 201


@bookings_bp.get("")
@login_required
def my_bookings():
    bookings = get_db().bookings.find({"user_id": g.user["_id"]}).sort("created_at", -1)
    return jsonify({"bookings": [serialize(b) for b in bookings]})


def _get_booking_for_user(booking_id, allow_organizer=True):
    booking = get_db().bookings.find_one({"_id": to_object_id(booking_id, "booking id")})
    if not booking:
        raise ApiError("Booking not found.", 404)
    user = g.user
    allowed = (
        booking["user_id"] == user["_id"]
        or user["role"] == "admin"
        or (allow_organizer and booking.get("organizer_id") == user["_id"])
    )
    if not allowed:
        # 404 rather than 403 so booking ids cannot be probed.
        raise ApiError("Booking not found.", 404)
    return booking


@bookings_bp.get("/<booking_id>")
@login_required
def get_booking(booking_id):
    return jsonify({"booking": serialize(_get_booking_for_user(booking_id))})


@bookings_bp.post("/<booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    db = get_db()
    booking = _get_booking_for_user(booking_id, allow_organizer=False)
    if booking["status"] != "confirmed":
        raise ApiError("This booking is already cancelled.", 409)
    if as_utc(booking["event_date"]) <= now():
        raise ApiError("This event has already started.", 409)

    # Only one request can flip confirmed -> cancelled, so seats are
    # returned exactly once.
    result = db.bookings.update_one(
        {"_id": booking["_id"], "status": "confirmed"},
        {"$set": {"status": "cancelled", "cancelled_at": now(),
                  "cancel_reason": "Cancelled by user"}},
    )
    if result.modified_count == 0:
        raise ApiError("This booking is already cancelled.", 409)
    db.events.update_one(
        {"_id": booking["event_id"]},
        {"$inc": {"available_seats": booking["quantity"]}},
    )
    notify(
        booking["user_id"],
        "Booking cancelled",
        f"Booking {booking['reference']} for {booking['event_title']} was cancelled.",
        "warning",
    )
    booking = db.bookings.find_one({"_id": booking["_id"]})
    return jsonify({"booking": serialize(booking)})
