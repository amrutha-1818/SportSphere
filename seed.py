"""Creates the admin account (from .env) and a few sample events.

Run once after starting MongoDB:   python seed.py
Safe to run again - it never creates duplicates.
"""
import os
from datetime import timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, now

SAMPLE_EVENTS = [
    ("City Premier League Final", "Cricket", "Eden Arena", "Kolkata", 10, 1200, 5000),
    ("Coastal Derby Night", "Football", "Marina Stadium", "Chennai", 18, 600, 3000),
    ("Hoops Invitational", "Basketball", "Indoor Sports Complex", "Bengaluru", 25, 450, 800),
    ("Open Badminton Championship", "Badminton", "Gachibowli Hall", "Hyderabad", 32, 300, 600),
    ("Pro Kabaddi Showdown", "Kabaddi", "Shivaji Arena", "Pune", 40, 500, 1500),
    ("Sunrise City Marathon", "Athletics", "Riverfront Start Line", "Ahmedabad", 55, 250, 4000),
]


def main():
    app = create_app()
    with app.app_context():
        db = get_db()
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        if not email or len(password) < 8:
            raise SystemExit(
                "Set ADMIN_EMAIL and ADMIN_PASSWORD (8+ characters) in your .env file first."
            )

        admin = db.users.find_one({"email": email})
        if admin:
            print(f"Admin already exists: {email}")
        else:
            admin = {
                "name": os.getenv("ADMIN_NAME", "SportSphere Admin"),
                "email": email,
                "password_hash": generate_password_hash(password),
                "role": "admin",
                "created_at": now(),
            }
            admin["_id"] = db.users.insert_one(admin).inserted_id
            print(f"Admin created: {email}")

        if db.events.count_documents({}) == 0:
            for title, sport, venue, city, days, price, seats in SAMPLE_EVENTS:
                db.events.insert_one({
                    "title": title,
                    "sport": sport,
                    "description": f"Join us for {title} at {venue}, {city}. "
                                   "Gates open one hour before the start.",
                    "venue": venue,
                    "city": city,
                    "date": now() + timedelta(days=days),
                    "price": float(price),
                    "total_seats": seats,
                    "available_seats": seats,
                    "status": "upcoming",
                    "organizer_id": admin["_id"],
                    "organizer_name": admin["name"],
                    "created_at": now(),
                    "updated_at": now(),
                })
            print(f"Added {len(SAMPLE_EVENTS)} sample events.")
        else:
            print("Events already exist - no sample events added.")


if __name__ == "__main__":
    main()
