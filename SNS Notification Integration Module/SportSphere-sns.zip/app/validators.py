"""Input validation. Every function returns clean data or raises ApiError(422)."""
import re
from datetime import datetime, timezone

from flask import request

from .db import now
from .errors import ApiError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SPORTS = (
    "Cricket", "Football", "Basketball", "Tennis", "Badminton",
    "Hockey", "Kabaddi", "Athletics", "Volleyball", "Other",
)
EVENT_STATUSES = ("upcoming", "completed", "cancelled")


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be JSON.", 400)
    return data


def _text(data, key, errors, label, min_len=1, max_len=200, required=True):
    value = data.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            errors[key] = f"{label} is required."
        return ""
    if not isinstance(value, str):
        errors[key] = f"{label} must be text."
        return ""
    value = value.strip()
    if len(value) < min_len:
        errors[key] = f"{label} must be at least {min_len} characters."
    elif len(value) > max_len:
        errors[key] = f"{label} must be at most {max_len} characters."
    return value


def _fail_if(errors):
    if errors:
        raise ApiError("Please correct the highlighted fields.", 422, errors)


def validate_password(password, errors, key="password"):
    if not isinstance(password, str) or len(password) < 8:
        errors[key] = "Password must be at least 8 characters."
    elif len(password) > 128:
        errors[key] = "Password must be at most 128 characters."
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors[key] = "Password must contain a letter and a number."


def validate_registration(data):
    errors = {}
    name = _text(data, "name", errors, "Name", 2, 80)
    email = _text(data, "email", errors, "Email", 5, 254).lower()
    if email and "email" not in errors and not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."
    validate_password(data.get("password"), errors)
    role = data.get("role", "attendee")
    # Admin accounts can never be created through public registration.
    if role not in ("attendee", "organizer"):
        errors["role"] = "Role must be attendee or organizer."
    # Optional, for SMS alerts. A 10-digit number is treated as Indian (+91).
    phone = re.sub(r"[\s-]", "", str(data.get("phone") or ""))
    if re.fullmatch(r"\d{10}", phone):
        phone = "+91" + phone
    if phone and not re.fullmatch(r"\+[1-9]\d{7,14}", phone):
        errors["phone"] = "Enter a valid mobile number, for example +919876543210."
    _fail_if(errors)
    return {"name": name, "email": email, "password": data["password"],
            "role": role, "phone": phone}


def validate_login(data):
    errors = {}
    email = _text(data, "email", errors, "Email", 1, 254).lower()
    password = data.get("password")
    if not isinstance(password, str) or not password:
        errors["password"] = "Password is required."
    _fail_if(errors)
    return email, password


def parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def validate_event(data, partial=False, existing=None):
    """Validate event fields. With partial=True only the supplied fields are checked."""
    errors = {}
    clean = {}

    def wanted(key):
        return not partial or key in data

    if wanted("title"):
        clean["title"] = _text(data, "title", errors, "Title", 3, 120)
    if wanted("sport"):
        sport = data.get("sport")
        if sport not in SPORTS:
            errors["sport"] = "Choose a sport from the list."
        clean["sport"] = sport
    if wanted("description"):
        clean["description"] = _text(
            data, "description", errors, "Description", 0, 2000, required=False
        )
    if wanted("venue"):
        clean["venue"] = _text(data, "venue", errors, "Venue", 2, 120)
    if wanted("city"):
        clean["city"] = _text(data, "city", errors, "City", 2, 80)
    if wanted("date"):
        date = parse_datetime(data.get("date"))
        if date is None:
            errors["date"] = "Enter a valid date and time."
        else:
            status = data.get("status") or (existing or {}).get("status") or "upcoming"
            if status == "upcoming" and date <= now():
                errors["date"] = "Event date must be in the future."
        clean["date"] = date
    if wanted("price"):
        price = data.get("price")
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            errors["price"] = "Price must be a number."
        elif price < 0 or price > 1_000_000:
            errors["price"] = "Price must be between 0 and 1,000,000."
        else:
            clean["price"] = round(float(price), 2)
    if wanted("total_seats"):
        seats = data.get("total_seats")
        if isinstance(seats, bool) or not isinstance(seats, int):
            errors["total_seats"] = "Total seats must be a whole number."
        elif seats < 1 or seats > 200_000:
            errors["total_seats"] = "Total seats must be between 1 and 200,000."
        else:
            clean["total_seats"] = seats
    if "status" in data:
        if data["status"] not in EVENT_STATUSES:
            errors["status"] = "Invalid status."
        clean["status"] = data["status"]

    _fail_if(errors)
    return clean


def validate_quantity(data, maximum):
    qty = data.get("quantity")
    if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1 or qty > maximum:
        raise ApiError(
            f"Choose between 1 and {maximum} tickets.",
            422,
            {"quantity": f"Quantity must be between 1 and {maximum}."},
        )
    return qty
