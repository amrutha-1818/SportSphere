# SportSphere

**Cloud-based sports event management and ticketing platform** (local development phase).

SportSphere lets attendees discover sports events and book tickets, lets organizers
publish and manage events, and gives administrators control over users, events and
bookings. This phase runs fully on a local machine with **HTML, CSS, JavaScript,
Python (Flask) and MongoDB**. AWS (EC2, DynamoDB, SNS, IAM) is added in the next phase.

---

## Features

**Attendees**
- Register and log in
- Browse upcoming events, search by name / venue / city, filter by sport
- Book 1 to 10 tickets per booking, with a booking reference
- See all bookings in a dashboard and cancel before the event starts
- In-app notifications (booking confirmed, booking cancelled, event changed)

**Organizers**
- Create, edit, cancel and delete their own events
- Set price and capacity (capacity can never drop below tickets already sold)
- See who booked each event, tickets sold and revenue

**Administrators**
- Manage every event and every booking
- View all users, change roles, delete users
- Platform-wide numbers (users, events, tickets sold, revenue)

**Platform**
- REST API with validation and consistent JSON error messages
- Passwords stored as salted hashes, login with signed tokens (JWT)
- Role checks on the server for every protected action
- Seats are reserved atomically, so an event can never be oversold
- Responsive layout for phones and desktops
- Automated tests for the backend

---

## Technologies

| Layer    | Technology                                   |
|----------|----------------------------------------------|
| Frontend | HTML5, CSS3, JavaScript (no framework)       |
| Backend  | Python 3.10+, Flask 3                        |
| Database | MongoDB (PyMongo driver)                     |
| Auth     | PyJWT tokens, Werkzeug password hashing      |
| Testing  | pytest, mongomock                            |

---

## Project structure and purpose of each file

```
sportsphere/
├── run.py                 Starts the development server
├── config.py              Reads settings from the .env file
├── seed.py                Creates the admin account and sample events
├── requirements.txt       Python packages to install
├── .env.example           Template for your private .env file
├── .gitignore             Keeps .env, venv and cache files out of GitHub
├── README.md              This file
├── app/
│   ├── __init__.py        Builds the Flask app, registers routes and error handlers
│   ├── db.py              MongoDB connection, indexes, JSON conversion helpers
│   ├── auth.py            Login tokens and the role-checking decorators
│   ├── validators.py      Input validation for every form / API body
│   ├── errors.py          The ApiError exception used for all expected failures
│   ├── notify.py          Saves in-app notifications (place to add Amazon SNS later)
│   ├── routes/
│   │   ├── pages.py           Serves the HTML pages
│   │   ├── auth.py            /api/auth      register, login, profile
│   │   ├── events.py          /api/events    list, view, create, update, delete
│   │   ├── bookings.py        /api/bookings  book, list, view, cancel
│   │   ├── notifications.py   /api/notifications
│   │   ├── dashboard.py       /api/dashboard summary numbers per role
│   │   └── admin.py           /api/admin     users and all bookings
│   ├── templates/
│   │   ├── base.html          Shared layout: header, footer, scripts
│   │   ├── index.html         Home page
│   │   ├── events.html        Event list with search and filter
│   │   ├── event.html         Event details and ticket booking
│   │   ├── login.html         Login form
│   │   ├── register.html      Registration form
│   │   └── dashboard.html     Role-based dashboard
│   └── static/
│       ├── css/style.css      All styling and responsive rules
│       ├── favicon.svg        Browser tab icon
│       └── js/
│           ├── common.js      API helper, login state, navigation, toasts, modals
│           ├── home.js        Home page numbers and featured events
│           ├── events.js      Search and filter
│           ├── event.js       Event details and booking
│           ├── auth.js        Login and registration forms
│           └── dashboard.js   Dashboard tabs for each role
└── tests/
    ├── conftest.py        Test setup (in-memory database)
    ├── test_auth.py       Registration, login, profile
    ├── test_events.py     Event CRUD, permissions, capacity rules
    ├── test_bookings.py   Booking, seat limits, cancellation, privacy
    └── test_admin.py      Admin-only actions, notifications
```

---

## Installation

### 1. Prerequisites
- **Python 3.10 or newer** - https://www.python.org/downloads/
- **MongoDB Community Server** running locally - https://www.mongodb.com/try/download/community
  (or a free MongoDB Atlas cluster; then use its connection string as `MONGO_URI`)
- **Git** - https://git-scm.com/downloads

### 2. Get the code
```bash
git clone https://github.com/<your-username>/sportsphere.git
cd sportsphere
```
(or unzip the project and open a terminal in the `sportsphere` folder)

### 3. Create a virtual environment and install packages
Windows (PowerShell):
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
macOS / Linux:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Create your `.env` file
Windows: `copy .env.example .env`   macOS / Linux: `cp .env.example .env`

Open `.env` and set:
- `SECRET_KEY` - generate with `python -c "import secrets; print(secrets.token_hex(32))"`
- `ADMIN_EMAIL` and `ADMIN_PASSWORD` - the admin login you want (password 8+ characters)
- `MONGO_URI` - leave as `mongodb://localhost:27017` for a local MongoDB

### 5. Start MongoDB
- Windows: it normally runs as a service after installation (check "MongoDB Server" in Services).
- macOS (Homebrew): `brew services start mongodb-community`
- Linux: `sudo systemctl start mongod`

### 6. Create the admin account and sample events
```bash
python seed.py
```

---

## Running the project

```bash
python run.py
```
Open **http://127.0.0.1:5000** in your browser.

Try it:
1. **Sign up** as an *attendee*, open an event and book tickets, then view them in the dashboard.
2. **Sign up** with another email as an *organizer*, create an event and view its bookings.
3. **Log in** with the admin email and password from your `.env` to manage users, events and bookings.

## Running the tests

```bash
python -m pytest
```
The tests use an in-memory database, so MongoDB does not need to be running.

---

## REST API summary

All API routes start with `/api`. Protected routes need the header
`Authorization: Bearer <token>` (the token is returned by register and login).
Errors are returned as `{"error": "message", "fields": {"field": "message"}}`.

| Method | Route | Who | Purpose |
|--------|-------|-----|---------|
| POST | `/api/auth/register` | Anyone | Create attendee or organizer account |
| POST | `/api/auth/login` | Anyone | Log in |
| GET | `/api/auth/me` | Logged in | Current user |
| PUT | `/api/auth/me` | Logged in | Update name or password |
| GET | `/api/events` | Anyone | List events (`q`, `sport`, `status`, `limit`) |
| GET | `/api/events/<id>` | Anyone | One event |
| GET | `/api/events/mine` | Organizer, Admin | Own events (admin: all) |
| POST | `/api/events` | Organizer, Admin | Create event |
| PUT | `/api/events/<id>` | Owner, Admin | Update or cancel event |
| DELETE | `/api/events/<id>` | Owner, Admin | Delete event (no active bookings) |
| GET | `/api/events/<id>/bookings` | Owner, Admin | Bookings of an event |
| POST | `/api/bookings` | Attendee | Book tickets |
| GET | `/api/bookings` | Logged in | My bookings |
| GET | `/api/bookings/<id>` | Owner, Organizer, Admin | One booking |
| POST | `/api/bookings/<id>/cancel` | Owner, Admin | Cancel booking |
| GET | `/api/notifications` | Logged in | My notifications |
| POST | `/api/notifications/<id>/read` | Logged in | Mark one as read |
| POST | `/api/notifications/read-all` | Logged in | Mark all as read |
| GET | `/api/dashboard` | Logged in | Summary numbers for my role |
| GET | `/api/admin/users` | Admin | All users |
| PATCH | `/api/admin/users/<id>` | Admin | Change a user's role |
| DELETE | `/api/admin/users/<id>` | Admin | Delete a user |
| GET | `/api/admin/bookings` | Admin | All bookings |

### MongoDB collections
`users`, `events`, `bookings`, `notifications` (created automatically on first use).

---

## Pushing to GitHub

1. Create a new **empty** repository on https://github.com/new (no README, no .gitignore).
2. In the project folder:
```bash
git init
git add .
git status          # check that .env is NOT listed
git commit -m "SportSphere: Flask + MongoDB sports ticketing platform"
git branch -M main
git remote add origin https://github.com/<your-username>/sportsphere.git
git push -u origin main
```

### Security checklist
- `.env` is listed in `.gitignore` - never remove it from there.
- Only `.env.example` (with placeholder values) is committed.
- No passwords, keys or connection strings are written in the source code.

---

## Running on AWS (DynamoDB and SNS)

The app uses DynamoDB by default (`DB_BACKEND=dynamodb`). Set `DB_BACKEND=mongodb`
to run it with MongoDB as described above.

1. Create four tables in `ap-south-1`, each with a String partition key:
   `SportSphereUsers` (`user_id`), `SportSphereEvents` (`event_id`),
   `SportSphereRegistrations` (`registration_id`),
   `SportSphereNotifications` (`notification_id`).
2. Create a Standard SNS topic and set `SNS_TOPIC_ARN`. Subscribe administrators only.
3. Give the server an IAM role that can read and write those tables and publish to the topic.
4. Set up `.env`, run `python seed.py`, then `python run.py`.
