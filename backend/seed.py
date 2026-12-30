"""Creates the database and tables and fills them with sample data.

    python seed.py            first run; refuses if there is data already
    python seed.py --reset    deletes EVERYTHING and starts again
"""

import sys
from datetime import timedelta

from app import create_app, create_database
from auth import new_device_key
from models import Attendance, Course, Device, Session, Student, User, db, utcnow

NAMES = [
    "Aline Uwase", "Eric Mugisha", "Diane Ingabire", "Patrick Habimana", "Grace Mukamana",
    "Jean Bosco Nkurunziza", "Sandrine Umutoni", "Kevin Ishimwe", "Claudine Nyirahabimana",
    "Olivier Niyonzima", "Esther Keza", "Fabrice Tuyishime", "Josiane Uwimana", "Samuel Gasana",
    "Vanessa Teta", "Yves Hakizimana",
]


def seed():
    admin = User(name="System Admin", email="admin@example.com", role="admin")
    admin.set_password("admin12345")
    lecturer = User(name="Dr. Marie Uwera", email="lecturer@example.com", role="lecturer")
    lecturer.set_password("lecturer12345")

    # The last two students have no card yet, so you can try assigning one.
    students = [
        Student(
            name=name,
            reg_number=f"SE/2026/{i:03d}",
            program="Software Engineering",
            card_uid=f"04A3{0x1F00 + i * 37:04X}" if i <= len(NAMES) - 2 else None,
        )
        for i, name in enumerate(NAMES, 1)
    ]
    iot = Course(code="SWE305", name="Internet of Things", lecturer=lecturer, students=students)
    databases = Course(code="SWE302", name="Database Systems", lecturer=lecturer, students=students[:10])

    key, key_hash = new_device_key()
    lab = Device(name="Reader 1", room="Computer Lab A", key_hash=key_hash)
    _, hall_hash = new_device_key()
    hall = Device(name="Reader 2", room="Lecture Hall 2", key_hash=hall_hash)

    now = utcnow().replace(second=0)
    live = Session(course=iot, device=lab, starts_at=now - timedelta(minutes=5),
                   ends_at=now + timedelta(hours=2), late_after_minutes=15)
    done = Session(course=databases, device=hall, starts_at=now - timedelta(days=1, hours=2),
                   ends_at=now - timedelta(days=1), late_after_minutes=15)
    db.session.add_all([admin, lecturer, *students, iot, databases, lab, hall, live, done])
    db.session.flush()
    for i, student in enumerate(students[:8]):
        db.session.add(Attendance(
            session_id=done.id, student_id=student.id, method="card",
            status="late" if i > 5 else "present",
            marked_at=done.starts_at + timedelta(minutes=2 + 3 * i),
        ))
    db.session.commit()

    print("Database ready.\n")
    print("  Admin     admin@example.com / admin12345")
    print("  Lecturer  lecturer@example.com / lecturer12345")
    print(f"\n  Key for Reader 1 (shown once):\n  {key}")


if __name__ == "__main__":
    app = create_app()
    create_database(app.config["SQLALCHEMY_DATABASE_URI"])
    with app.app_context():
        if "--reset" in sys.argv:
            db.drop_all()
        db.create_all()
        if User.query.first():
            sys.exit("There is data already. Run 'python seed.py --reset' to delete it and start again.")
        seed()
