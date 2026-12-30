# RFID Card Attendance

Students tap their card on a reader in the classroom. The dashboard shows the class roll filling in live.

    card -> RFID reader -> Flask API -> MySQL
                             ^
                       React dashboard

## Setup

You need Python 3.10+, Node.js 20.19+ (or 22.12+) and a running MySQL server.

### 1. Backend

    cd backend
    python -m venv .venv
    .venv\Scripts\activate          (Windows)
    source .venv/bin/activate       (macOS or Linux)
    pip install -r requirements.txt

Copy `.env.example` to `.env`. Put your MySQL password in `DATABASE_URL`, and set `SECRET_KEY`.
If the password contains `@`, `:`, `/` or `#`, URL-encode it (`@` becomes `%40`).

    python seed.py                  creates the database, tables and sample data
    python app.py                   starts the API on port 5000

Keep the reader key that `seed.py` prints. It is shown once; the Readers page can issue a new one.

### 2. Frontend (second terminal)

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173

| Role     | Email                | Password      |
|----------|----------------------|---------------|
| Admin    | admin@example.com    | admin12345    |
| Lecturer | lecturer@example.com | lecturer12345 |

These accounts are for development only. Before real use, create your own admin and remove them.

### 3. Try it without hardware

`seed.py` creates a class that is running now, for two hours. Open it in the browser, then in a third terminal:

    cd backend
    python simulate_reader.py YOUR_READER_KEY

Type `04A31F25`, `04A31F4A` or `04A31F6F`. You can also use Test tap on the Readers page.

## How a tap is decided

| Result             | When                                                              |
|--------------------|-------------------------------------------------------------------|
| `present`          | Tapped from 15 minutes before the start until the late limit      |
| `late`             | Tapped after the late limit (15 minutes unless changed)           |
| `duplicate`        | Already marked for this class; nothing changes                    |
| `unknown_card`     | The card is not assigned to a student                             |
| `not_enrolled`     | The student does not take the course in this room                 |
| `no_session`       | No class is scheduled in this room now                            |
| `student_inactive` | The student was made inactive                                     |

A student with no record when the class ends is absent. Every tap is kept in the `scans` table.

## What the reader sends

    POST /api/device/scan
    X-Device-Key: rdr_...
    Content-Type: application/json

    {"uid": "04A31F25"}

The reply tells the device what to show and whether to use the green or red light:

    {"result": "present", "accepted": true, "message": "Welcome", "student": "Aline Uwase", "course": "SWE305"}

`POST /api/device/heartbeat` with the same key, about every 30 seconds, keeps the reader shown as Online.

## Tables

`users`, `students`, `courses`, `enrollments`, `devices`, `sessions`, `attendance`, `scans`. See `backend/models.py`.

## Tests

    cd backend
    python -m pytest

Tests use a separate database with `_test` added to its name.

## Known limits

- A card ID can be copied, and a student can tap a friend's card. The live roll helps a lecturer notice this.
- Traffic is plain HTTP on your network. Use HTTPS and a production server such as gunicorn or waitress when you deploy.
- Login attempts are not rate limited.
