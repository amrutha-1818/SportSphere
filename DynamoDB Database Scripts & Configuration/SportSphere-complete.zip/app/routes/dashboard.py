"""Summary numbers shown at the top of each role's dashboard."""
from flask import Blueprint, g, jsonify

from ..auth import login_required
from ..db import get_db, now

dashboard_bp = Blueprint("dashboard", __name__)


def _booking_totals(match):
    rows = list(get_db().bookings.aggregate([
        {"$match": {**match, "status": "confirmed"}},
        {"$group": {"_id": None, "tickets": {"$sum": "$quantity"},
                    "amount": {"$sum": "$total_price"}, "bookings": {"$sum": 1}}},
    ]))
    row = rows[0] if rows else {}
    return {
        "bookings": row.get("bookings", 0),
        "tickets": row.get("tickets", 0),
        "amount": round(row.get("amount", 0), 2),
    }


@dashboard_bp.get("")
@login_required
def summary():
    db = get_db()
    user = g.user
    role = user["role"]

    if role == "attendee":
        totals = _booking_totals({"user_id": user["_id"]})
        upcoming = db.bookings.count_documents(
            {"user_id": user["_id"], "status": "confirmed", "event_date": {"$gt": now()}}
        )
        stats = [
            {"label": "Upcoming events", "value": upcoming},
            {"label": "Active bookings", "value": totals["bookings"]},
            {"label": "Tickets held", "value": totals["tickets"]},
            {"label": "Total spent", "value": totals["amount"], "money": True},
        ]
    elif role == "organizer":
        totals = _booking_totals({"organizer_id": user["_id"]})
        stats = [
            {"label": "My events", "value": db.events.count_documents({"organizer_id": user["_id"]})},
            {"label": "Upcoming", "value": db.events.count_documents(
                {"organizer_id": user["_id"], "status": "upcoming", "date": {"$gt": now()}})},
            {"label": "Tickets sold", "value": totals["tickets"]},
            {"label": "Revenue", "value": totals["amount"], "money": True},
        ]
    else:
        totals = _booking_totals({})
        stats = [
            {"label": "Users", "value": db.users.count_documents({})},
            {"label": "Events", "value": db.events.count_documents({})},
            {"label": "Tickets sold", "value": totals["tickets"]},
            {"label": "Revenue", "value": totals["amount"], "money": True},
        ]
    return jsonify({"role": role, "stats": stats})
