"""Notification APIs for the signed-in user."""
from flask import Blueprint, g, jsonify

from ..auth import login_required
from ..db import get_db, serialize, to_object_id
from ..errors import ApiError

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.get("")
@login_required
def list_notifications():
    db = get_db()
    items = db.notifications.find({"user_id": g.user["_id"]}).sort("created_at", -1).limit(50)
    unread = db.notifications.count_documents({"user_id": g.user["_id"], "read": False})
    return jsonify({"notifications": [serialize(n) for n in items], "unread": unread})


@notifications_bp.post("/<notification_id>/read")
@login_required
def mark_read(notification_id):
    result = get_db().notifications.update_one(
        {"_id": to_object_id(notification_id, "notification id"), "user_id": g.user["_id"]},
        {"$set": {"read": True}},
    )
    if result.matched_count == 0:
        raise ApiError("Notification not found.", 404)
    return jsonify({"message": "Marked as read."})


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    get_db().notifications.update_many(
        {"user_id": g.user["_id"], "read": False}, {"$set": {"read": True}}
    )
    return jsonify({"message": "All notifications marked as read."})
