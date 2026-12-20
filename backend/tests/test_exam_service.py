# Import timezone-aware date helpers and SQLite test database utilities.
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

# Import the models needed to exercise exam creation and state changes.
from backend.app.models import Course, Exam, ExamQuestion, GenerationJob, Question, User

# Import schemas and exam service operations.
from backend.app.schemas.exam import (
    ExamCreate,
    ExamQuestionCreate,
    PublishExamRequest,
)
from backend.app.services.exam_service import (
    archive_exam,
    close_exam,
    create_exam,
    get_teacher_exam,
    publish_exam,
    synchronize_exam_lifecycle,
)


# Exercise draft creation, scheduling, automatic lifecycle updates, and archive.
def test_exam_creation_publication_and_lifecycle():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for model in (User, GenerationJob, Course, Question, Exam, ExamQuestion):
        model.__table__.create(engine)

    teacher_id = uuid4()
    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="exam-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Exam Teacher",
        )
        session.add(teacher)
        session.commit()

        course = Course(
            teacher_id=teacher_id,
            course_code="CS-201",
            name="Database Systems",
        )
        session.add(course)
        session.commit()

        question = Question(
            created_by=teacher_id,
            question_text="What is a primary key?",
            question_type="short_answer",
            marks=3,
            correct_answer="A unique row identifier.",
        )
        session.add(question)
        session.commit()

        exam = create_exam(
            session,
            teacher_id,
            ExamCreate(
                course_id=course.id,
                title="  Midterm Exam  ",
                duration_minutes=90,
                questions=[
                    ExamQuestionCreate(question_id=question.id),
                ],
            ),
        )
        assert exam.status == "draft"

        starts_at = datetime.now(UTC) + timedelta(hours=1)
        ends_at = starts_at + timedelta(hours=2)
        exam = publish_exam(
            session,
            exam,
            PublishExamRequest(starts_at=starts_at, ends_at=ends_at),
        )
        assert exam.status == "scheduled"

        exam.starts_at = datetime.now(UTC) - timedelta(minutes=1)
        exam.ends_at = datetime.now(UTC) + timedelta(hours=1)
        session.add(exam)
        session.commit()
        synchronize_exam_lifecycle(session)

        exam = get_teacher_exam(session, exam.id, teacher_id)
        assert exam is not None
        assert exam.status == "published"

        exam = close_exam(session, exam)
        assert exam.status == "closed"
        exam = archive_exam(session, exam)
        assert exam.status == "archived"

    engine.dispose()
