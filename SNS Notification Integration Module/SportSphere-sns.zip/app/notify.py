"""In-app notifications.

Each notification is stored in the database and shown in the user's dashboard.
It is also emailed to the user through Amazon SNS (see sns_service.py).
"""
from .db import get_db, now
from .sns_service import send_email


def notify(user_id, title, message, kind="info"):
    get_db().notifications.insert_one(
        {
            "user_id": user_id,
            "title": title,
            "message": message,
            "kind": kind,  # info | success | warning
            "read": False,
            "created_at": now(),
        }
    )
    user = get_db().users.find_one({"_id": user_id})
    if user:
        send_email(user["email"], title, message)

