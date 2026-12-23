"""Administrator-only APIs: manage users and see every booking."""
from flask import Blueprint, g, jsonify

from ..auth import ROLES, roles_required
from ..db import get_db, serialize, to_object_id
from ..errors import ApiError
from ..notify import notify
from ..validators import json_body

admin_bp = Blueprint("admin", __name__)


def _get_other_user(user_id):
    user = get_db().users.find_one({"_id": to_object_id(user_id, "user id")})
    if not user:
        raise ApiError("User not found.", 404)
    if user["_id"] == g.user["_id"]:
        raise ApiError("You cannot change or delete your own admin account here.", 400)
    return user


@admin_bp.get("/users")
@roles_required("admin")
def list_users():
    users = get_db().users.find().sort("created_at", -1)
    return jsonify({"users": [serialize(u) for u in users]})


@admin_bp.patch("/users/<user_id>")
@roles_required("admin")
def change_role(user_id):
    user = _get_other_user(user_id)
    role = json_body().get("role")
    if role not in ROLES:
        raise ApiError("Invalid role.", 422, {"role": "Choose a valid role."})
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {"role": role}})
    notify(user["_id"], "Role updated", f"Your account role is now: {role}.", "info")
    user["role"] = role
    return jsonify({"user": serialize(user)})


@admin_bp.delete("/users/<user_id>")
@roles_required("admin")
def delete_user(user_id):
    db = get_db()
    user = _get_other_user(user_id)
    if db.events.count_documents({"organizer_id": user["_id"]}):
        raise ApiError("This user still owns events. Delete or cancel them first.", 409)
    if db.bookings.count_documents({"user_id": user["_id"], "status": "confirmed"}):
        raise ApiError("This user has active bookings. Cancel them first.", 409)
    db.notifications.delete_many({"user_id": user["_id"]})
    db.users.delete_one({"_id": user["_id"]})
    return jsonify({"message": "User deleted."})


@admin_bp.get("/bookings")
@roles_required("admin")
def all_bookings():
    bookings = get_db().bookings.find().sort("created_at", -1).limit(500)
    return jsonify({"bookings": [serialize(b) for b in bookings]})
