# Import timezone-aware scheduling helpers and UUID generation.
from datetime import UTC, datetime, timedelta
from uuid import uuid4

# Import pytest and SQLite-backed SQLModel utilities.
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

# Import the models required for exam-management operations.
from backend.app.models import (
    Course,
    Exam,
    ExamQuestion,
    GenerationJob,
    Question,
    User,
)

# Import exam request schemas.
from backend.app.schemas.exam import (
    ExamCreate,
    ExamDuplicateRequest,
    ExamQuestionAdd,
    ExamQuestionUpdate,
    PublishExamRequest,
)

# Import exam management operations.
from backend.app.services.exam_service import (
    ExamStateError,
    add_exam_question,
    create_exam,
    delete_draft_exam,
    duplicate_exam,
    get_teacher_exam,
    publish_exam,
    remove_exam_question,
    update_exam_question,
)


# Create the tables needed by the exam-management tests.
def create_tables(engine):
    for model in (User, GenerationJob, Course, Question, Exam, ExamQuestion):
        model.__table__.create(engine)


# Verify draft question ordering, marks, duplication, and deletion behavior.
def test_draft_exam_question_management_duplicate_and_delete():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_tables(engine)
    teacher_id = uuid4()

    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="management-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Management Teacher",
        )
        session.add(teacher)
        session.commit()

        course = Course(teacher_id=teacher_id, name="Databases")
        questions = [
            Question(
                created_by=teacher_id,
                question_text=f"Question {index}",
                question_type="short_answer",
                marks=mark,
                correct_answer="Answer",
            )
            for index, mark in enumerate((2, 3, 5), start=1)
        ]
        session.add(course)
        session.add_all(questions)
        session.commit()

        exam = create_exam(
            session,
            teacher_id,
            ExamCreate(
                course_id=course.id,
                title="Midterm",
                description="Database assessment",
                instructions="Answer every question.",
                duration_minutes=60,
                questions=[
                    {"question_id": questions[0].id},
                    {"question_id": questions[1].id},
                ],
            ),
        )
        assert exam.status == "draft"

        exam = update_exam_question(
            session,
            exam,
            questions[0].id,
            ExamQuestionUpdate(marks=8, position=2),
        )
        rows = session.exec(
            select(ExamQuestion)
            .where(ExamQuestion.exam_id == exam.id)
            .order_by(ExamQuestion.position)
        ).all()
        assert [(row.question_id, row.position, row.marks) for row in rows] == [
            (questions[1].id, 1, 3),
            (questions[0].id, 2, 8),
        ]

        exam = add_exam_question(
            session,
            exam,
            ExamQuestionAdd(
                question_id=questions[2].id,
                marks=4,
                position=2,
            ),
        )
        rows = session.exec(
            select(ExamQuestion)
            .where(ExamQuestion.exam_id == exam.id)
            .order_by(ExamQuestion.position)
        ).all()
        assert [(row.question_id, row.position) for row in rows] == [
            (questions[1].id, 1),
            (questions[2].id, 2),
            (questions[0].id, 3),
        ]

        exam = remove_exam_question(session, exam, questions[1].id)
        rows = session.exec(
            select(ExamQuestion)
            .where(ExamQuestion.exam_id == exam.id)
            .order_by(ExamQuestion.position)
        ).all()
        assert [(row.question_id, row.position) for row in rows] == [
            (questions[2].id, 1),
            (questions[0].id, 2),
        ]

        starts_at = datetime.now(UTC) + timedelta(hours=1)
        ends_at = starts_at + timedelta(hours=2)
        exam = publish_exam(
            session,
            exam,
            PublishExamRequest(starts_at=starts_at, ends_at=ends_at),
        )
        assert exam.status == "scheduled"
        with pytest.raises(ExamStateError):
            remove_exam_question(session, exam, questions[0].id)

        duplicate = duplicate_exam(
            session,
            exam,
            ExamDuplicateRequest(),
        )
        assert duplicate.status == "draft"
        assert duplicate.title == "Midterm (Copy)"
        assert duplicate.starts_at is None
        assert duplicate.ends_at is None
        duplicate_rows = session.exec(
            select(ExamQuestion)
            .where(ExamQuestion.exam_id == duplicate.id)
            .order_by(ExamQuestion.position)
        ).all()
        assert [
            (row.question_id, row.position, row.marks)
            for row in duplicate_rows
        ] == [
            (questions[2].id, 1, 4),
            (questions[0].id, 2, 8),
        ]

        delete_draft_exam(session, duplicate)
        assert get_teacher_exam(session, duplicate.id, teacher_id) is None
        assert session.get(Question, questions[0].id) is not None
        with pytest.raises(ExamStateError):
            delete_draft_exam(session, exam)

    engine.dispose()


# Verify schedule dates can be saved on a draft and used when publishing.
def test_draft_schedule_is_preserved_when_publishing():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_tables(engine)
    teacher_id = uuid4()

    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="schedule-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Schedule Teacher",
        )
        session.add(teacher)
        session.commit()
        course = Course(teacher_id=teacher_id, name="Databases")
        question = Question(
            created_by=teacher_id,
            question_text="Define a primary key.",
            question_type="short_answer",
            correct_answer="A unique row identifier.",
        )
        session.add_all((course, question))
        session.commit()

        starts_at = datetime.now(UTC) + timedelta(hours=1)
        ends_at = starts_at + timedelta(hours=1)
        exam = create_exam(
            session,
            teacher_id,
            ExamCreate(
                course_id=course.id,
                title="Scheduled draft",
                duration_minutes=30,
                starts_at=starts_at,
                ends_at=ends_at,
                questions=[{"question_id": question.id}],
            ),
        )
        assert exam.status == "draft"
        assert exam.starts_at.replace(tzinfo=UTC) == starts_at
        assert exam.ends_at.replace(tzinfo=UTC) == ends_at

        exam = publish_exam(session, exam, PublishExamRequest())
        assert exam.status == "scheduled"
        assert exam.starts_at.replace(tzinfo=UTC) == starts_at
        assert exam.ends_at.replace(tzinfo=UTC) == ends_at

    engine.dispose()
