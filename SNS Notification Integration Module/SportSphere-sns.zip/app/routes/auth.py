"""Registration, login and profile APIs."""
from flask import Blueprint, g, jsonify
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth import create_token, login_required
from ..db import get_db, now, serialize
from ..errors import ApiError
from ..notify import notify
from ..sns_service import subscribe_email
from ..validators import (
    _fail_if, _text, json_body, validate_login, validate_password,
    validate_registration,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
def register():
    data = validate_registration(json_body())
    user = {
        "name": data["name"],
        "email": data["email"],
        "password_hash": generate_password_hash(data["password"]),
        "role": data["role"],
        "created_at": now(),
    }
    if data["phone"]:
        user["phone"] = data["phone"]
    try:
        user["_id"] = get_db().users.insert_one(user).inserted_id
    except DuplicateKeyError:
        raise ApiError(
            "An account with this email already exists.",
            409,
            {"email": "This email is already registered."},
        )
    subscribe_email(user["email"])
    notify(user["_id"], "Welcome to SportSphere", "Your account is ready.", "success")
    return jsonify({"token": create_token(user), "user": serialize(user)}), 201


@auth_bp.post("/login")
def login():
    email, password = validate_login(json_body())
    user = get_db().users.find_one({"email": email})
    # Same message for unknown email and wrong password, so nobody can
    # discover which emails are registered.
    if not user or not check_password_hash(user["password_hash"], password):
        raise ApiError("Incorrect email or password.", 401)
    return jsonify({"token": create_token(user), "user": serialize(user)})


@auth_bp.get("/me")
@login_required
def me():
    return jsonify({"user": serialize(g.user)})


@auth_bp.put("/me")
@login_required
def update_me():
    data = json_body()
    errors = {}
    changes = {}
    if "name" in data:
        changes["name"] = _text(data, "name", errors, "Name", 2, 80)
    if data.get("new_password"):
        if not check_password_hash(
            g.user["password_hash"], str(data.get("current_password", ""))
        ):
            errors["current_password"] = "Current password is incorrect."
        validate_password(data["new_password"], errors, "new_password")
        if not errors:
            changes["password_hash"] = generate_password_hash(data["new_password"])
    _fail_if(errors)
    if not changes:
        raise ApiError("Nothing to update.", 400)
    get_db().users.update_one({"_id": g.user["_id"]}, {"$set": changes})
    user = get_db().users.find_one({"_id": g.user["_id"]})
    return jsonify({"user": serialize(user)})
