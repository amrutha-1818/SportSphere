"""In-app notifications.

Each notification is stored in the database and shown in the user's dashboard.
It is also published to Amazon SNS when SNS_TOPIC_ARN is set. Everyone
subscribed to the topic receives it, so subscribe administrators only.
"""
import boto3
from flask import current_app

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
    _publish(user_id, title, message)


def _publish(user_id, title, message):
    topic = current_app.config.get("SNS_TOPIC_ARN")
    if not topic or current_app.testing:
        return
    try:
        user = get_db().users.find_one({"_id": user_id}) or {}
        boto3.client("sns", region_name=current_app.config["AWS_REGION"]).publish(
            TopicArn=topic,
            Subject=f"SportSphere: {title}"[:100],
            Message=f"For: {user.get('email', user_id)}\n\n{message}",
        )
    except Exception:
        # A failed message must never break a signup or a booking.
        current_app.logger.exception("SNS publish failed")
