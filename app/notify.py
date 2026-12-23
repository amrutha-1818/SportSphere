"""In-app notifications.

Each notification is stored in MongoDB and shown in the user's dashboard.
In the AWS phase, this single function is the place to also publish the
message to Amazon SNS.
"""
from .db import get_db, now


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
