"""Run with: python -m pytest

Uses a separate MySQL database (TEST_DATABASE_URL, or DATABASE_URL + "_test").
Its tables are deleted on every run.
"""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from app import create_app, create_database  # noqa: E402
from auth import new_device_key  # noqa: E402
from models import Attendance, Course, Device, Session, Student, User, db, utcnow  # noqa: E402

URL = os.getenv("TEST_DATABASE_URL") or os.environ["DATABASE_URL"] + "_test"
CARD = "04A31F25"


@pytest.fixture
def world():
    create_database(URL)
    app = create_app(URL)
    with app.app_context():
        db.drop_all()
        db.create_all()
        staff = {}
        for name, role in [("admin", "admin"), ("ann", "lecturer"), ("bob", "lecturer")]:
            staff[name] = User(name=name, email=f"{name}@x.rw", role=role)
            staff[name].set_password("password1")
        key, key_hash = new_device_key()
        student = Student(name="Aline", reg_number="1", card_uid=CARD)
        course = Course(code="IOT", name="IoT", lecturer=staff["ann"], students=[student])
        device = Device(name="R1", room="Lab", key_hash=key_hash)
        db.session.add_all([*staff.values(), student, course, device])
        db.session.commit()
        client = app.test_client()

        class World:
            pass

        w = World()
        w.app, w.client, w.key = app, client, key
        w.student, w.course, w.device = student, course, device

        def tap(uid=CARD, key=key):
            return client.post("/api/device/scan", json={"uid": uid}, headers={"X-Device-Key": key})

        def login(name):
            reply = client.post("/api/auth/login", json={"email": f"{name}@x.rw", "password": "password1"})
            return {"Authorization": "Bearer " + reply.json["token"]}

        def add_session(start, end, course=course):
            s = Session(course=course, device=device, late_after_minutes=15,
                        starts_at=utcnow() + timedelta(minutes=start),
                        ends_at=utcnow() + timedelta(minutes=end))
            db.session.add(s)
            db.session.commit()
            return s

        w.tap, w.login, w.add_session = tap, login, add_session
        yield w
        db.session.remove()
        db.engine.dispose()


def result(reply):
    return reply.json["result"]


def test_on_time_then_duplicate(world):
    world.add_session(-5, 60)
    assert result(world.tap("04 a3:1f-25")) == "present"
    assert result(world.tap()) == "duplicate"
    assert Attendance.query.count() == 1


def test_late(world):
    world.add_session(-16, 60)
    assert result(world.tap()) == "late"


def test_early_window(world):
    world.add_session(14, 60)
    assert result(world.tap()) == "present"


def test_refusals(world):
    assert result(world.tap()) == "no_session"
    world.add_session(16, 60)
    assert result(world.tap()) == "no_session"
    assert result(world.tap("DEADBEEF")) == "unknown_card"
    world.add_session(-5, 10, Course(code="DB", name="DB"))
    assert result(world.tap()) == "not_enrolled"
    world.student.active = False
    db.session.commit()
    assert result(world.tap()) == "student_inactive"
    assert Attendance.query.count() == 0


def test_changeover_matches_the_class_the_student_takes(world):
    world.add_session(-60, 5, Course(code="DB", name="DB"))
    upcoming = world.add_session(5, 60)
    assert result(world.tap()) == "present"
    assert Attendance.query.one().session_id == upcoming.id


def test_simultaneous_taps_make_one_record(world):
    world.add_session(-5, 60)

    def tap(_):
        return world.app.test_client().post(
            "/api/device/scan", json={"uid": CARD}, headers={"X-Device-Key": world.key})

    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(tap, range(8)))
    assert sorted(result(r) for r in replies) == ["duplicate"] * 7 + ["present"]


def test_reader_key_is_required(world):
    assert world.tap(key="wrong").status_code == 401
    assert world.tap(uid="xyz").status_code == 400
    world.device.active = False
    db.session.commit()
    assert world.tap().status_code == 401


def test_permissions(world):
    session = world.add_session(-5, 60)
    ann, bob = world.login("ann"), world.login("bob")
    url = f"/api/sessions/{session.id}"
    assert world.client.get(url).status_code == 401
    assert world.client.get(url, headers=ann).status_code == 200
    assert world.client.get(url, headers=bob).status_code == 403
    assert world.client.get("/api/students", headers=bob).json == []
    assert world.client.post("/api/students", json={}, headers=ann).status_code == 403


def test_manual_mark_and_export(world):
    session = world.add_session(-5, 60)
    ann = world.login("ann")
    url = f"/api/sessions/{session.id}/students/{world.student.id}"
    assert world.client.put(url, json={"status": "late"}, headers=ann).status_code == 200
    csv = world.client.get(f"/api/sessions/{session.id}/export.csv", headers=ann)
    assert "Aline,late" in csv.text and "manual" in csv.text
    world.client.put(url, json={"status": "absent"}, headers=ann)
    assert result(world.tap()) == "present"


def test_room_clash(world):
    session = world.add_session(0, 60)
    reply = world.client.post("/api/sessions", headers=world.login("ann"), json={
        "course_id": world.course.id, "device_id": world.device.id,
        "starts_at": session.starts_at.isoformat() + "Z", "ends_at": session.ends_at.isoformat() + "Z"})
    assert reply.status_code == 409


def test_card_belongs_to_one_student(world):
    reply = world.client.post("/api/students", headers=world.login("admin"),
                              json={"name": "B", "reg_number": "2", "card_uid": CARD})
    assert reply.status_code == 409


def test_deletes_cascade(world):
    session = world.add_session(-5, 60)
    world.tap()
    admin = world.login("admin")
    assert world.client.delete(f"/api/sessions/{session.id}", headers=admin).status_code == 204
    world.add_session(-5, 60)
    world.tap()
    assert world.client.delete(f"/api/students/{world.student.id}", headers=admin).status_code == 204
    assert world.client.delete(f"/api/courses/{world.course.id}", headers=admin).status_code == 204
    assert Attendance.query.count() == 0 and Session.query.count() == 0
