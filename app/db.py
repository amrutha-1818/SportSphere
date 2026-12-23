'''
"""MongoDB connection, indexes and small helpers shared by all routes."""
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import current_app
from pymongo import ASCENDING, DESCENDING, MongoClient

from .errors import ApiError


def init_db(app, mongo_client=None):
    client = mongo_client or MongoClient(
        app.config["MONGO_URI"], serverSelectionTimeoutMS=5000, tz_aware=True
    )
    db = client[app.config["MONGO_DB_NAME"]]
    app.extensions["mongo_client"] = client
    app.extensions["mongo_db"] = db
    try:
        db.users.create_index([("email", ASCENDING)], unique=True)
        db.events.create_index([("date", ASCENDING)])
        db.events.create_index([("organizer_id", ASCENDING)])
        db.bookings.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db.bookings.create_index([("event_id", ASCENDING)])
        db.bookings.create_index([("reference", ASCENDING)], unique=True)
        db.notifications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    except Exception as exc:  # MongoDB not reachable yet
        app.logger.error("Could not connect to MongoDB: %s", exc)


def get_db():
    return current_app.extensions["mongo_db"]


def now():
    return datetime.now(timezone.utc)


def as_utc(value):
    """Datetimes read from MongoDB may be naive (UTC); make them timezone-aware."""
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def to_object_id(value, label="id"):
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        raise ApiError(f"Invalid {label}.", 400)


def serialize(doc):
    """Turn a MongoDB document into JSON-safe data (ids and dates to strings)."""
    if doc is None:
        return None
    out = {}
    for key, value in doc.items():
        if key == "password_hash":
            continue
        if key == "_id":
            key = "id"
        if isinstance(value, ObjectId):
            value = str(value)
        elif isinstance(value, datetime):
            value = as_utc(value).isoformat()
        out[key] = value
    return out
'''

"""MongoDB connection, indexes and small helpers shared by all routes."""
from datetime import datetime, timezone

import certifi
from bson import ObjectId
from bson.errors import InvalidId
from flask import current_app
from pymongo import ASCENDING, DESCENDING, MongoClient

from .errors import ApiError


def init_db(app, mongo_client=None):
    client = mongo_client or MongoClient(
        app.config["MONGO_URI"],
        serverSelectionTimeoutMS=15000,
        tz_aware=True,
        tlsCAFile=certifi.where()
    )

    db = client[app.config["MONGO_DB_NAME"]]

    app.extensions["mongo_client"] = client
    app.extensions["mongo_db"] = db

    try:
        # Verify MongoDB connection
        client.admin.command("ping")

        db.users.create_index([("email", ASCENDING)], unique=True)
        db.events.create_index([("date", ASCENDING)])
        db.events.create_index([("organizer_id", ASCENDING)])
        db.bookings.create_index(
            [("user_id", ASCENDING), ("created_at", DESCENDING)]
        )
        db.bookings.create_index([("event_id", ASCENDING)])
        db.bookings.create_index([("reference", ASCENDING)], unique=True)
        db.notifications.create_index(
            [("user_id", ASCENDING), ("created_at", DESCENDING)]
        )

        app.logger.info("MongoDB Atlas connected successfully!")

    except Exception as exc:
        app.logger.exception("Could not connect to MongoDB: %s", exc)
        raise


def get_db():
    return current_app.extensions["mongo_db"]


def now():
    return datetime.now(timezone.utc)


def as_utc(value):
    """Datetimes read from MongoDB may be naive (UTC); make them timezone-aware."""
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def to_object_id(value, label="id"):
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        raise ApiError(f"Invalid {label}.", 400)


def serialize(doc):
    """Turn a MongoDB document into JSON-safe data (ids and dates to strings)."""
    if doc is None:
        return None

    out = {}

    for key, value in doc.items():
        if key == "password_hash":
            continue

        if key == "_id":
            key = "id"

        if isinstance(value, ObjectId):
            value = str(value)

        elif isinstance(value, datetime):
            value = as_utc(value).isoformat()

        out[key] = value

    return out
