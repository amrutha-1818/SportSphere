"""Login tokens (JWT) and the decorators that protect API routes by role."""
from datetime import timedelta
from functools import wraps

import jwt
from bson import ObjectId
from flask import current_app, g, request

from .db import get_db, now
from .errors import ApiError

ROLES = ("attendee", "organizer", "admin")


def create_token(user):
    payload = {
        "sub": str(user["_id"]),
        "iat": now(),
        "exp": now() + timedelta(hours=current_app.config["TOKEN_EXPIRY_HOURS"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def _current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError("Please log in to continue.", 401)
    try:
        payload = jwt.decode(
            header[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"]
        )
        user_id = ObjectId(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise ApiError("Your session has expired. Please log in again.", 401)
    except Exception:
        raise ApiError("Invalid login token.", 401)

    # The role is always read from the database, never trusted from the token,
    # so role changes and deleted accounts take effect immediately.
    user = get_db().users.find_one({"_id": user_id})
    if not user:
        raise ApiError("Account not found.", 401)
    return user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.user = _current_user()
        return view(*args, **kwargs)

    return wrapper


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            g.user = _current_user()
            if g.user["role"] not in roles:
                raise ApiError("You do not have permission to do this.", 403)
            return view(*args, **kwargs)

        return wrapper

    return decorator
