# Import UUID generation and SQLite test database helpers.
from uuid import uuid4

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

# Import course models, schemas, and service operations.
from backend.app.models.course import Course
from backend.app.models.user import User
from backend.app.schemas.course import CourseCreate, CourseUpdate
from backend.app.services.course_service import (
    create_course,
    delete_course,
    get_teacher_course,
    list_teacher_courses,
    update_course,
)


# Verify course CRUD uses the authenticated teacher as its owner.
def test_teacher_course_crud():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    User.__table__.create(engine)
    Course.__table__.create(engine)
    teacher_id = uuid4()

    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Test Teacher",
        )
        session.add(teacher)
        session.commit()

        course = create_course(
            session,
            teacher_id,
            CourseCreate(name="Database Systems", course_code="cs-101"),
        )
        assert course.course_code == "CS-101"
        assert get_teacher_course(session, course.id, teacher_id) is not None
        assert get_teacher_course(session, course.id, uuid4()) is None

        courses, total = list_teacher_courses(
            session,
            teacher_id,
            search="cs-101",
            is_active=True,
            page=1,
            page_size=20,
        )
        assert total == 1
        assert courses[0].id == course.id

        updated = update_course(
            session,
            course,
            CourseUpdate(is_active=False, name="Advanced Database Systems"),
        )
        assert updated.name == "Advanced Database Systems"
        assert updated.is_active is False

        delete_course(session, updated)
        assert get_teacher_course(session, course.id, teacher_id) is None

    engine.dispose()
