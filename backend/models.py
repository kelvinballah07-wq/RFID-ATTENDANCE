from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    """Current UTC time without tzinfo, which is how MySQL DATETIME stores it."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def iso(dt):
    return dt.isoformat() + "Z" if dt else None


class User(db.Model):
    """Someone who signs in to the dashboard. Students do not sign in."""

    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum("admin", "lecturer", name="user_role"), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email, "role": self.role}


enrollments = db.Table(
    "enrollments",
    db.Column("student_id", db.ForeignKey("students.id", ondelete="CASCADE"), primary_key=True),
    db.Column("course_id", db.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
)


class Student(db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    reg_number = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    program = db.Column(db.String(120), nullable=False, default="")
    card_uid = db.Column(db.String(20), unique=True)  # NULL until a card is assigned
    active = db.Column(db.Boolean, nullable=False, default=True)
    courses = db.relationship("Course", secondary=enrollments, back_populates="students")

    def to_dict(self):
        return {
            "id": self.id,
            "reg_number": self.reg_number,
            "name": self.name,
            "program": self.program,
            "card_uid": self.card_uid,
            "active": self.active,
        }


class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), nullable=False, unique=True)
    name = db.Column(db.String(160), nullable=False)
    lecturer_id = db.Column(db.ForeignKey("users.id", ondelete="SET NULL"))
    lecturer = db.relationship("User")
    students = db.relationship(
        "Student", secondary=enrollments, back_populates="courses", order_by="Student.name"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "lecturer_id": self.lecturer_id,
            "lecturer": self.lecturer.name if self.lecturer else None,
            "student_count": len(self.students),
        }


class Device(db.Model):
    """A physical RFID reader, normally one per room."""

    __tablename__ = "devices"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    room = db.Column(db.String(80), nullable=False)
    key_hash = db.Column(db.String(64), nullable=False, unique=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    last_seen_at = db.Column(db.DateTime)

    def to_dict(self):
        online = bool(
            self.last_seen_at and (utcnow() - self.last_seen_at).total_seconds() < 90
        )
        return {
            "id": self.id,
            "name": self.name,
            "room": self.room,
            "active": self.active,
            "online": online,
            "last_seen_at": iso(self.last_seen_at),
        }


class Session(db.Model):
    """One class meeting. The reader in its room records attendance for it."""

    __tablename__ = "sessions"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    device_id = db.Column(db.ForeignKey("devices.id"), nullable=False, index=True)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    ends_at = db.Column(db.DateTime, nullable=False)
    late_after_minutes = db.Column(db.Integer, nullable=False, default=15)
    course = db.relationship("Course", backref=db.backref("sessions", passive_deletes=True))
    device = db.relationship("Device")
    records = db.relationship("Attendance", back_populates="session", passive_deletes=True)

    @property
    def state(self):
        now = utcnow()
        if now < self.starts_at:
            return "upcoming"
        return "live" if now < self.ends_at else "ended"

    def to_dict(self):
        counts = {"present": 0, "late": 0}
        for record in self.records:
            counts[record.status] += 1
        return {
            "id": self.id,
            "course": {"id": self.course.id, "code": self.course.code, "name": self.course.name},
            "device_id": self.device_id,
            "room": self.device.room,
            "starts_at": iso(self.starts_at),
            "ends_at": iso(self.ends_at),
            "late_after_minutes": self.late_after_minutes,
            "state": self.state,
            "expected": len(self.course.students),
            **counts,
        }


class Attendance(db.Model):
    """At most one row per student per session. No row means absent."""

    __tablename__ = "attendance"
    __table_args__ = (db.UniqueConstraint("session_id", "student_id", name="uq_session_student"),)
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    student_id = db.Column(db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.Enum("present", "late", name="attendance_status"), nullable=False)
    method = db.Column(db.Enum("card", "manual", name="attendance_method"), nullable=False)
    marked_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    marked_by = db.Column(db.ForeignKey("users.id", ondelete="SET NULL"))  # manual marks only
    session = db.relationship("Session", back_populates="records")
    student = db.relationship("Student", backref=db.backref("records", passive_deletes=True))


class Scan(db.Model):
    """Every tap on every reader, including refused ones."""

    __tablename__ = "scans"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    student_id = db.Column(db.ForeignKey("students.id", ondelete="SET NULL"))
    session_id = db.Column(db.ForeignKey("sessions.id", ondelete="SET NULL"))
    card_uid = db.Column(db.String(20), nullable=False)
    result = db.Column(db.String(30), nullable=False)
    scanned_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    device = db.relationship("Device")
    student = db.relationship("Student")
    session = db.relationship("Session")

    def to_dict(self):
        return {
            "id": self.id,
            "card_uid": self.card_uid,
            "result": self.result,
            "scanned_at": iso(self.scanned_at),
            "room": self.device.room,
            "student": self.student.name if self.student else None,
            "session_id": self.session_id,
            "course": self.session.course.code if self.session else None,
        }
