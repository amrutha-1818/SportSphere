"""Event APIs: public browsing, and create / update / delete for organizers and admins."""
import re

from flask import Blueprint, g, jsonify, request

from ..auth import roles_required
from ..db import as_utc, get_db, now, serialize, to_object_id
from ..errors import ApiError
from ..notify import notify
from ..validators import SPORTS, json_body, validate_event

events_bp = Blueprint("events", __name__)


def _get_event(event_id):
    event = get_db().events.find_one({"_id": to_object_id(event_id, "event id")})
    if not event:
        raise ApiError("Event not found.", 404)
    return event


def _get_own_event(event_id):
    """Organizers may only manage their own events; admins may manage any."""
    event = _get_event(event_id)
    if g.user["role"] != "admin" and event["organizer_id"] != g.user["_id"]:
        raise ApiError("You can only manage your own events.", 403)
    return event


def cancel_event_bookings(event):
    """Cancel every confirmed booking of an event and tell the ticket holders."""
    db = get_db()
    for booking in db.bookings.find({"event_id": event["_id"], "status": "confirmed"}):
        result = db.bookings.update_one(
            {"_id": booking["_id"], "status": "confirmed"},
            {"$set": {"status": "cancelled", "cancelled_at": now(),
                      "cancel_reason": "Event cancelled"}},
        )
        if result.modified_count:
            notify(
                booking["user_id"],
                "Event cancelled",
                f"{event['title']} was cancelled. Your booking "
                f"{booking['reference']} has been cancelled.",
                "warning",
            )
    db.events.update_one(
        {"_id": event["_id"]}, {"$set": {"available_seats": event["total_seats"]}}
    )


@events_bp.get("")
def list_events():
    db = get_db()
    query = {}
    search = request.args.get("q", "").strip()
    if search:
        pattern = re.escape(search[:80])
        query["$or"] = [
            {"title": {"$regex": pattern, "$options": "i"}},
            {"venue": {"$regex": pattern, "$options": "i"}},
            {"city": {"$regex": pattern, "$options": "i"}},
        ]
    sport = request.args.get("sport")
    if sport:
        if sport not in SPORTS:
            raise ApiError("Unknown sport.", 400)
        query["sport"] = sport
    status = request.args.get("status", "upcoming")
    if status == "upcoming":
        query["status"] = "upcoming"
        query["date"] = {"$gt": now()}
    elif status != "all":
        query["status"] = status

    try:
        limit = min(max(int(request.args.get("limit", 60)), 1), 100)
    except ValueError:
        raise ApiError("limit must be a number.", 400)

    events = db.events.find(query).sort("date", 1).limit(limit)
    return jsonify({"events": [serialize(e) for e in events], "sports": SPORTS})


@events_bp.get("/mine")
@roles_required("organizer", "admin")
def my_events():
    query = {} if g.user["role"] == "admin" else {"organizer_id": g.user["_id"]}
    events = get_db().events.find(query).sort("date", -1)
    return jsonify({"events": [serialize(e) for e in events]})


@events_bp.get("/<event_id>")
def get_event(event_id):
    return jsonify({"event": serialize(_get_event(event_id))})


@events_bp.post("")
@roles_required("organizer", "admin")
def create_event():
    clean = validate_event(json_body())
    clean.pop("status", None)
    event = {
        **clean,
        "available_seats": clean["total_seats"],
        "status": "upcoming",
        "organizer_id": g.user["_id"],
        "organizer_name": g.user["name"],
        "created_at": now(),
        "updated_at": now(),
    }
    event["_id"] = get_db().events.insert_one(event).inserted_id
    return jsonify({"event": serialize(event)}), 201


@events_bp.put("/<event_id>")
@roles_required("organizer", "admin")
def update_event(event_id):
    db = get_db()
    event = _get_own_event(event_id)
    if event["status"] == "cancelled":
        raise ApiError("A cancelled event cannot be edited.", 409)

    clean = validate_event(json_body(), partial=True, existing=event)
    if not clean:
        raise ApiError("Nothing to update.", 400)

    update = {"$set": {**clean, "updated_at": now()}}

    # Changing capacity: never drop below the number of tickets already sold.
    # The seat change is applied with $inc and a guard so it stays correct
    # even if someone books at the same moment.
    guard = {"_id": event["_id"]}
    if "total_seats" in clean:
        delta = clean["total_seats"] - event["total_seats"]
        update["$set"].pop("total_seats")
        update["$inc"] = {"total_seats": delta, "available_seats": delta}
        guard["total_seats"] = event["total_seats"]
        if delta < 0:
            guard["available_seats"] = {"$gte": -delta}

    result = db.events.update_one(guard, update)
    if result.matched_count == 0:
        sold = event["total_seats"] - event["available_seats"]
        raise ApiError(
            f"Total seats cannot be less than tickets already sold ({sold}). "
            "Please try again.",
            409,
            {"total_seats": "Too low for the tickets already sold."},
        )

    updated = db.events.find_one({"_id": event["_id"]})
    if clean.get("status") == "cancelled":
        cancel_event_bookings(updated)
        updated = db.events.find_one({"_id": event["_id"]})
    elif any(k in clean and clean[k] != as_utc(event.get(k))
             for k in ("date", "venue", "city")):
        for booking in db.bookings.find(
            {"event_id": event["_id"], "status": "confirmed"}
        ):
            notify(
                booking["user_id"],
                "Event updated",
                f"Details for {updated['title']} have changed. "
                "Please check the event page.",
                "info",
            )
    # Keep the copy of event details on existing bookings in step.
    db.bookings.update_many(
        {"event_id": event["_id"]},
        {"$set": {
            "event_title": updated["title"],
            "event_date": updated["date"],
            "event_venue": updated["venue"],
            "event_city": updated["city"],
        }},
    )
    return jsonify({"event": serialize(updated)})


@events_bp.delete("/<event_id>")
@roles_required("organizer", "admin")
def delete_event(event_id):
    db = get_db()
    event = _get_own_event(event_id)
    if db.bookings.count_documents({"event_id": event["_id"], "status": "confirmed"}):
        raise ApiError(
            "This event has active bookings. Cancel the event instead of deleting it.",
            409,
        )
    db.events.delete_one({"_id": event["_id"]})
    return jsonify({"message": "Event deleted."})


@events_bp.get("/<event_id>/bookings")
@roles_required("organizer", "admin")
def event_bookings(event_id):
    event = _get_own_event(event_id)
    bookings = get_db().bookings.find({"event_id": event["_id"]}).sort("created_at", -1)
    return jsonify({"event": serialize(event), "bookings": [serialize(b) for b in bookings]})
