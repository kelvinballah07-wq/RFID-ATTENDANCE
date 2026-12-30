import csv
import io
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, Response, abort, current_app, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from auth import device_required, login_required, make_token, new_device_key
from models import Attendance, Course, Device, Scan, Session, Student, User, db, iso, utcnow
from scanning import normalize_uid, process_scan

api = Blueprint("api", __name__, url_prefix="/api")


# ---------- helpers ----------

def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Send a JSON object.")
    return data


def text(data, field, label, limit=120, required=True):
    value = str(data.get(field) or "").strip()
    if required and not value:
        abort(400, f"{label} is required.")
    if len(value) > limit:
        abort(400, f"{label} must be {limit} characters or fewer.")
    return value


def when(data, field, label):
    try:
        value = datetime.fromisoformat(str(data.get(field)))
    except ValueError:
        abort(400, f"{label} is not a valid date and time.")
    if value.tzinfo is None:
        abort(400, f"{label} must include a timezone.")
    return value.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)


def find(model, item_id, label):
    item = db.session.get(model, item_id) if item_id else None
    return item or abort(404, f"{label} not found.")


def save(conflict):
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, conflict)


def my_course(course_id):
    """The course, if the signed-in user may manage it."""
    course = find(Course, course_id, "Course")
    if g.user.role != "admin" and course.lecturer_id != g.user.id:
        abort(403, "This course belongs to another lecturer.")
    return course


def my_session(session_id):
    session = find(Session, session_id, "Session")
    my_course(session.course_id)
    return session


# ---------- readers (called by the hardware) ----------

@api.post("/device/scan")
@device_required
def device_scan():
    uid = normalize_uid(body().get("uid"))
    if uid is None:
        abort(400, "uid must be 4, 7 or 10 bytes in hexadecimal.")
    return jsonify(process_scan(g.device, uid))


@api.post("/device/heartbeat")
@device_required
def device_heartbeat():
    g.device.last_seen_at = utcnow()
    db.session.commit()
    return jsonify(ok=True, room=g.device.room, server_time=iso(utcnow()))


# ---------- sign in ----------

@api.post("/auth/login")
def login():
    data = body()
    user = User.query.filter_by(email=str(data.get("email") or "").strip().lower()).first()
    if user is None or not user.check_password(str(data.get("password") or "")):
        abort(401, "Email or password is incorrect.")
    return jsonify(token=make_token(user), user=user.to_dict())


@api.get("/auth/me")
@login_required
def me():
    return jsonify(g.user.to_dict())


# ---------- staff ----------

@api.get("/users")
@login_required(admin=True)
def list_users():
    return jsonify([u.to_dict() for u in User.query.order_by(User.name)])


@api.post("/users")
@login_required(admin=True)
def create_user():
    data = body()
    if data.get("role") not in ("admin", "lecturer"):
        abort(400, "Role must be admin or lecturer.")
    password = str(data.get("password") or "")
    if len(password) < 8:
        abort(400, "Password must be at least 8 characters.")
    user = User(
        name=text(data, "name", "Name"),
        email=text(data, "email", "Email", 190).lower(),
        role=data["role"],
    )
    user.set_password(password)
    db.session.add(user)
    save("That email is already in use.")
    return jsonify(user.to_dict()), 201


@api.delete("/users/<int:user_id>")
@login_required(admin=True)
def delete_user(user_id):
    if user_id == g.user.id:
        abort(400, "You can't remove your own account.")
    db.session.delete(find(User, user_id, "User"))
    db.session.commit()
    return "", 204


# ---------- students ----------

def fill_student(student, data):
    student.name = text(data, "name", "Name")
    student.reg_number = text(data, "reg_number", "Registration number", 40)
    student.program = text(data, "program", "Program", required=False)
    student.active = bool(data.get("active", True))
    student.card_uid = None
    if data.get("card_uid"):
        student.card_uid = normalize_uid(data["card_uid"]) or abort(
            400, "Card ID must be 8, 14 or 20 hexadecimal digits."
        )


@api.get("/students")
@login_required
def list_students():
    query = Student.query
    if g.user.role != "admin":
        query = query.filter(Student.courses.any(Course.lecturer_id == g.user.id))
    return jsonify([s.to_dict() for s in query.order_by(Student.name)])


@api.post("/students")
@login_required(admin=True)
def create_student():
    student = Student()
    fill_student(student, body())
    db.session.add(student)
    save("That registration number or card is already in use.")
    return jsonify(student.to_dict()), 201


@api.put("/students/<int:student_id>")
@login_required(admin=True)
def update_student(student_id):
    student = find(Student, student_id, "Student")
    data = body()
    with db.session.no_autoflush:
        fill_student(student, data)
    save("That registration number or card is already in use.")
    return jsonify(student.to_dict())


@api.delete("/students/<int:student_id>")
@login_required(admin=True)
def delete_student(student_id):
    db.session.delete(find(Student, student_id, "Student"))
    db.session.commit()
    return "", 204


# ---------- courses ----------

def fill_course(course, data):
    course.code = text(data, "code", "Course code", 30).upper()
    course.name = text(data, "name", "Course name", 160)
    lecturer_id = data.get("lecturer_id")
    course.lecturer_id = find(User, lecturer_id, "Lecturer").id if lecturer_id else None


@api.get("/courses")
@login_required
def list_courses():
    query = Course.query
    if g.user.role != "admin":
        query = query.filter_by(lecturer_id=g.user.id)
    return jsonify([c.to_dict() for c in query.order_by(Course.code)])


@api.post("/courses")
@login_required(admin=True)
def create_course():
    course = Course()
    fill_course(course, body())
    db.session.add(course)
    save("That course code is already in use.")
    return jsonify(course.to_dict()), 201


@api.put("/courses/<int:course_id>")
@login_required(admin=True)
def update_course(course_id):
    course = find(Course, course_id, "Course")
    data = body()
    with db.session.no_autoflush:
        fill_course(course, data)
    save("That course code is already in use.")
    return jsonify(course.to_dict())


@api.delete("/courses/<int:course_id>")
@login_required(admin=True)
def delete_course(course_id):
    db.session.delete(find(Course, course_id, "Course"))
    db.session.commit()
    return "", 204


@api.get("/courses/<int:course_id>/students")
@login_required
def course_students(course_id):
    return jsonify([s.id for s in my_course(course_id).students])


@api.put("/courses/<int:course_id>/students")
@login_required(admin=True)
def set_course_students(course_id):
    course = find(Course, course_id, "Course")
    ids = body().get("student_ids")
    if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
        abort(400, "student_ids must be a list of student ids.")
    course.students = Student.query.filter(Student.id.in_(ids)).all()
    db.session.commit()
    return jsonify(course.to_dict())


# ---------- readers (managed from the dashboard) ----------

@api.get("/devices")
@login_required
def list_devices():
    return jsonify([d.to_dict() for d in Device.query.order_by(Device.room)])


@api.post("/devices")
@login_required(admin=True)
def create_device():
    data = body()
    key, key_hash = new_device_key()
    device = Device(
        name=text(data, "name", "Name", 80), room=text(data, "room", "Room", 80), key_hash=key_hash
    )
    db.session.add(device)
    save("A reader with that name already exists.")
    return jsonify(**device.to_dict(), key=key), 201


@api.post("/devices/<int:device_id>/key")
@login_required(admin=True)
def reset_device_key(device_id):
    device = find(Device, device_id, "Reader")
    key, device.key_hash = new_device_key()
    db.session.commit()
    return jsonify(**device.to_dict(), key=key)


@api.put("/devices/<int:device_id>/active")
@login_required(admin=True)
def set_device_active(device_id):
    device = find(Device, device_id, "Reader")
    device.active = bool(body().get("active"))
    db.session.commit()
    return jsonify(device.to_dict())


@api.post("/devices/<int:device_id>/test-scan")
@login_required(admin=True)
def test_scan(device_id):
    """Pretend a card touched this reader. Handy before the hardware arrives."""
    device = find(Device, device_id, "Reader")
    if not device.active:
        abort(400, "This reader is disabled.")
    uid = normalize_uid(body().get("uid")) or abort(
        400, "Card ID must be 8, 14 or 20 hexadecimal digits."
    )
    return jsonify(process_scan(device, uid))


@api.get("/scans")
@login_required(admin=True)
def list_scans():
    query = Scan.query
    if request.args.get("result"):
        query = query.filter_by(result=request.args["result"])
    if request.args.get("after_id", type=int) is not None:
        query = query.filter(Scan.id > request.args.get("after_id", type=int))
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    return jsonify([s.to_dict() for s in query.order_by(Scan.id.desc()).limit(limit)])


# ---------- sessions ----------

@api.get("/sessions")
@login_required
def list_sessions():
    query = Session.query.join(Course)
    if g.user.role != "admin":
        query = query.filter(Course.lecturer_id == g.user.id)
    if request.args.get("from"):
        query = query.filter(Session.ends_at > when(request.args, "from", "From"))
    if request.args.get("to"):
        query = query.filter(Session.starts_at < when(request.args, "to", "To"))
    return jsonify([s.to_dict() for s in query.order_by(Session.starts_at.desc()).limit(200)])


@api.post("/sessions")
@login_required
def create_session():
    data = body()
    course = my_course(data.get("course_id"))
    device = find(Device, data.get("device_id"), "Reader")
    starts_at = when(data, "starts_at", "Start time")
    ends_at = when(data, "ends_at", "End time")
    if not timedelta(0) < ends_at - starts_at <= timedelta(hours=12):
        abort(400, "The class must end after it starts, and last 12 hours at most.")
    late_after = data.get("late_after_minutes", 15)
    if not isinstance(late_after, int) or not 0 <= late_after <= 240:
        abort(400, "Late after must be between 0 and 240 minutes.")
    clash = Session.query.filter(
        Session.device_id == device.id, Session.starts_at < ends_at, Session.ends_at > starts_at
    ).first()
    if clash:
        abort(409, f"{device.room} is already booked for {clash.course.code} at that time.")
    session = Session(
        course=course,
        device=device,
        starts_at=starts_at,
        ends_at=ends_at,
        late_after_minutes=late_after,
    )
    db.session.add(session)
    db.session.commit()
    return jsonify(session.to_dict()), 201


def roll(session):
    """Everyone enrolled, plus anyone who was marked and has since left the course."""
    records = {r.student_id: r for r in session.records}
    students = {s.id: s for s in session.course.students}
    students.update({r.student_id: r.student for r in session.records})
    missing = "absent" if session.state == "ended" else "waiting"
    rows = []
    for student in sorted(students.values(), key=lambda s: s.name):
        record = records.get(student.id)
        rows.append(
            {
                "student_id": student.id,
                "name": student.name,
                "reg_number": student.reg_number,
                "has_card": bool(student.card_uid),
                "status": record.status if record else missing,
                "method": record.method if record else None,
                "marked_at": iso(record.marked_at) if record else None,
            }
        )
    return rows


@api.get("/sessions/<int:session_id>")
@login_required
def get_session(session_id):
    session = my_session(session_id)
    last = Scan.query.filter_by(session_id=session.id).order_by(Scan.id.desc()).first()
    return jsonify(
        **session.to_dict(), roll=roll(session), last_scan=last.to_dict() if last else None
    )


@api.post("/sessions/<int:session_id>/end")
@login_required
def end_session(session_id):
    session = my_session(session_id)
    if session.state != "live":
        abort(400, "Only a class that is running can be ended.")
    session.ends_at = utcnow()
    db.session.commit()
    return jsonify(session.to_dict())


@api.delete("/sessions/<int:session_id>")
@login_required
def delete_session(session_id):
    db.session.delete(my_session(session_id))
    db.session.commit()
    return "", 204


@api.put("/sessions/<int:session_id>/students/<int:student_id>")
@login_required
def mark_manually(session_id, student_id):
    """For a forgotten card: status is present, late or absent."""
    session = my_session(session_id)
    status = body().get("status")
    if status not in ("present", "late", "absent"):
        abort(400, "Status must be present, late or absent.")
    record = Attendance.query.filter_by(session_id=session.id, student_id=student_id).first()
    if record is None and student_id not in {s.id for s in session.course.students}:
        abort(404, "That student is not in this course.")
    if status == "absent":
        if record:
            db.session.delete(record)
    else:
        if record is None:
            record = Attendance(session_id=session.id, student_id=student_id, marked_at=utcnow())
            db.session.add(record)
        record.status, record.method, record.marked_by = status, "manual", g.user.id
    save("That student was just marked by a card. Reload and try again.")
    return jsonify(ok=True)


@api.get("/sessions/<int:session_id>/export.csv")
@login_required
def export_session(session_id):
    session = my_session(session_id)
    tz = ZoneInfo(current_app.config["APP_TIMEZONE"])

    def local(value):
        if not value:
            return ""
        return datetime.fromisoformat(value).astimezone(tz).strftime("%Y-%m-%d %H:%M")

    def safe(value):
        # Stops Excel from running a name such as "=cmd()" as a formula.
        return "'" + value if value[:1] in "=+-@\t\r" and value else value

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Registration number", "Name", "Status", "Marked at", "Method"])
    for row in roll(session):
        writer.writerow(
            [safe(row["reg_number"]), safe(row["name"]), row["status"],
             local(row["marked_at"]), row["method"] or ""]
        )
    filename = f"attendance-{session.id}.csv"
    return Response(
        "\ufeff" + out.getvalue(),  # BOM so Excel reads accented names correctly
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
