"""Serves the HTML pages. All data is loaded by JavaScript from the /api routes."""
from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def home():
    return render_template("index.html")


@pages_bp.get("/events")
def events():
    return render_template("events.html")


@pages_bp.get("/events/<event_id>")
def event_detail(event_id):
    return render_template("event.html")


@pages_bp.get("/login")
def login():
    return render_template("login.html")


@pages_bp.get("/register")
def register():
    return render_template("register.html")


@pages_bp.get("/dashboard")
def dashboard():
    return render_template("dashboard.html")
