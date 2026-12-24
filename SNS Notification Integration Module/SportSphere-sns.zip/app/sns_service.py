"""Amazon SNS messaging: email alerts through one topic, SMS sent directly.

Email: each user is subscribed to the topic with a filter policy, so they only
receive messages addressed to them. A subscription without a filter (added in
the AWS console for an administrator) receives every message.

SMS: published straight to the user's phone number.

A failed message is logged and never breaks a signup or a booking.
"""
import json

import boto3
from botocore.config import Config as BotoConfig
from flask import current_app


def _enabled():
    return bool(current_app.config.get("SNS_TOPIC_ARN")) and not current_app.testing


def _client():
    return boto3.client(
        "sns",
        region_name=current_app.config["AWS_REGION"],
        config=BotoConfig(connect_timeout=3, read_timeout=5,
                          retries={"max_attempts": 2}),
    )


def subscribe_email(email):
    """AWS emails a confirmation link; alerts start after the user clicks it."""
    if not _enabled():
        return
    try:
        _client().subscribe(
            TopicArn=current_app.config["SNS_TOPIC_ARN"],
            Protocol="email",
            Endpoint=email,
            Attributes={"FilterPolicy": json.dumps({"recipient": [email]})},
        )
    except Exception:
        current_app.logger.exception("SNS email subscription failed")


def send_email(email, title, message):
    if not _enabled():
        return
    try:
        _client().publish(
            TopicArn=current_app.config["SNS_TOPIC_ARN"],
            Subject=f"SportSphere: {title}"[:100],
            Message=message,
            MessageAttributes={
                "recipient": {"DataType": "String", "StringValue": email}
            },
        )
    except Exception:
        current_app.logger.exception("SNS email failed")


def send_sms(phone, message):
    if not _enabled() or not phone:
        return
    try:
        _client().publish(
            PhoneNumber=phone,
            Message=message,
            MessageAttributes={
                "AWS.SNS.SMS.SMSType": {
                    "DataType": "String", "StringValue": "Transactional"}
            },
        )
    except Exception:
        current_app.logger.exception("SNS SMS failed")
