"""What happens when a card touches a reader."""

import re
from datetime import timedelta

from sqlalchemy.exc import IntegrityError

from models import Attendance, Scan, Session, Student, db, utcnow

# Students can tap this long before the class starts.
EARLY_MINUTES = 15

MESSAGES = {
    "present": "Welcome",
    "late": "Marked late",
    "duplicate": "Already marked",
    "unknown_card": "Unknown card",
    "student_inactive": "Student inactive",
    "no_session": "No class now",
    "not_enrolled": "Not in this class",
}


def normalize_uid(raw):
    """'04 a3:1f-9b' -> '04A31F9B'. Returns None if it is not a card UID."""
    uid = re.sub(r"[\s:\-]", "", str(raw or "")).upper()
    # RFID card UIDs are 4, 7 or 10 bytes, so 8, 14 or 20 hex digits.
    return uid if re.fullmatch(r"[0-9A-F]{8}|[0-9A-F]{14}|[0-9A-F]{20}", uid) else None


def find_session(device, student, now):
    """Pick the class this tap is for.

    A class that is running wins. During the changeover before the next class,
    a student who is only enrolled in the next one is matched to that instead.
    """
    candidates = (
        Session.query.filter(
            Session.device_id == device.id,
            Session.starts_at <= now + timedelta(minutes=EARLY_MINUTES),
            Session.ends_at > now,
        )
        .order_by(Session.starts_at)
        .all()
    )
    for session in candidates:
        if student in session.course.students:
            return session, True
    return (candidates[0], False) if candidates else (None, False)


def process_scan(device, uid):
    now = utcnow()
    session = None
    student = Student.query.filter_by(card_uid=uid).first()

    if student is None:
        result = "unknown_card"
    elif not student.active:
        result = "student_inactive"
    else:
        session, enrolled = find_session(device, student, now)
        if session is None:
            result = "no_session"
        elif not enrolled:
            result = "not_enrolled"
        else:
            late_from = session.starts_at + timedelta(minutes=session.late_after_minutes)
            result = "late" if now > late_from else "present"
            try:
                with db.session.begin_nested():
                    db.session.add(
                        Attendance(
                            session_id=session.id,
                            student_id=student.id,
                            status=result,
                            method="card",
                            marked_at=now,
                        )
                    )
            except IntegrityError:
                # The unique key makes double taps safe even if they arrive together.
                result = "duplicate"

    device.last_seen_at = now
    db.session.add(
        Scan(
            device_id=device.id,
            student_id=student.id if student else None,
            session_id=session.id if session else None,
            card_uid=uid,
            result=result,
            scanned_at=now,
        )
    )
    db.session.commit()
    return {
        "result": result,
        "accepted": result in ("present", "late", "duplicate"),
        "message": MESSAGES[result],
        "student": student.name if student else None,
        "course": session.course.code if session else None,
    }
