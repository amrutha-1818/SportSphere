"""Application settings, read from environment variables (.env file)."""
import os
import secrets

from dotenv import load_dotenv

load_dotenv()


class Config:
    # If SECRET_KEY is not set, a random one is generated at start-up.
    # Logins then stop working after every restart, so set it in .env.
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    SECRET_KEY_IS_TEMPORARY = not os.getenv("SECRET_KEY")

    # "dynamodb" (AWS) or "mongodb" (local development)
    DB_BACKEND = os.getenv("DB_BACKEND", "dynamodb")
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
    # Leave empty to switch Amazon SNS messages off
    SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "")

    MONGO_URI = os.getenv("MONGO_URI")
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "sportsphere")

    if DB_BACKEND == "mongodb" and not MONGO_URI:
        raise ValueError("MONGO_URI is missing from .env")

    TOKEN_EXPIRY_HOURS = int(os.getenv("TOKEN_EXPIRY_HOURS", "12"))

    # Maximum tickets one booking may contain
    MAX_TICKETS_PER_BOOKING = 10

    JSON_SORT_KEYS = False
