# Import UUID generation and SQLite test database helpers.
from uuid import uuid4

# Import pytest, validation errors, and SQLModel utilities.
import pytest
from pydantic import ValidationError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from backend.app.api.v1.questions import build_question_read

# Import the question, exam-reference, and owner models.
from backend.app.models import (
    Course,
    Exam,
    ExamQuestion,
    GenerationJob,
    Question,
    QuestionOption,
    User,
)

# Import request schemas and question-management operations.
from backend.app.schemas.question import (
    BulkQuestionDeleteRequest,
    QuestionCreate,
    QuestionOptionCreate,
    QuestionOptionRead,
)
from backend.app.services.question_bank_service import (
    QuestionInUseError,
    QuestionStateError,
    approve_question,
    archive_question,
    bulk_delete_questions,
    create_manual_question,
)


# Create tables used in the question-bank management tests.
def create_question_tables(engine, include_exams=False):
    models = [User, GenerationJob, Question, QuestionOption]
    if include_exams:
        models.extend((Course, Exam, ExamQuestion))
    for model in models:
        model.__table__.create(engine)


# Verify draft approval validates content and archive is a one-way transition.
def test_approve_and_archive_question():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_question_tables(engine)
    teacher_id = uuid4()

    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="bank-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Question Bank Teacher",
        )
        session.add(teacher)
        session.commit()

        question = create_manual_question(
            session,
            teacher_id,
            QuestionCreate(
                question_text="Which key uniquely identifies a row?",
                question_type="mcq",
                options=[
                    QuestionOptionCreate(
                        option_text="Primary key",
                        is_correct=True,
                    ),
                    QuestionOptionCreate(
                        option_text="Display label",
                        is_correct=False,
                    ),
                ],
            ),
        )
        response = build_question_read(session, question)
        assert all(
            isinstance(option, QuestionOptionRead)
            for option in response.options
        )
        response.model_dump_json()

        approved = approve_question(session, question)
        assert approved.status == "published"
        with pytest.raises(QuestionStateError):
            approve_question(session, approved)

        archived = archive_question(session, approved)
        assert archived.status == "archived"
        with pytest.raises(QuestionStateError):
            archive_question(session, archived)

        incomplete = Question(
            created_by=teacher_id,
            question_text="An incomplete MCQ",
            question_type="mcq",
        )
        session.add(incomplete)
        session.commit()
        with pytest.raises(ValueError, match="options"):
            approve_question(session, incomplete)

    engine.dispose()


# Verify bulk deletion is atomic and refuses questions assigned to exams.
def test_bulk_question_delete_is_atomic_and_checks_ownership():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_question_tables(engine, include_exams=True)
    teacher_id = uuid4()
    other_teacher_id = uuid4()

    with Session(engine) as session:
        teacher = User(
            id=teacher_id,
            email="bulk-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Bulk Teacher",
        )
        other_teacher = User(
            id=other_teacher_id,
            email="other-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Teacher",
        )
        session.add_all((teacher, other_teacher))
        session.commit()

        course = Course(teacher_id=teacher_id, name="Databases")
        used_question = Question(
            created_by=teacher_id,
            question_text="Referenced question",
            question_type="short_answer",
            correct_answer="Answer",
        )
        unused_question = Question(
            created_by=teacher_id,
            question_text="Unused question",
            question_type="short_answer",
            correct_answer="Answer",
        )
        foreign_question = Question(
            created_by=other_teacher_id,
            question_text="Another teacher's question",
            question_type="short_answer",
            correct_answer="Answer",
        )
        session.add_all((course, used_question, unused_question, foreign_question))
        session.commit()

        option = QuestionOption(
            question_id=unused_question.id,
            option_text="Unused option",
            position=1,
        )
        exam = Exam(
            teacher_id=teacher_id,
            course_id=course.id,
            title="Midterm",
            duration_minutes=60,
        )
        session.add_all((option, exam))
        session.commit()
        session.add(
            ExamQuestion(
                exam_id=exam.id,
                question_id=used_question.id,
                position=1,
                marks=1,
            )
        )
        session.commit()

        request = BulkQuestionDeleteRequest(
            question_ids=[used_question.id, unused_question.id],
        )
        with pytest.raises(QuestionInUseError):
            bulk_delete_questions(session, teacher_id, request)
        assert session.get(Question, unused_question.id) is not None

        with pytest.raises(LookupError):
            bulk_delete_questions(
                session,
                teacher_id,
                BulkQuestionDeleteRequest(
                    question_ids=[unused_question.id, foreign_question.id],
                ),
            )
        assert session.get(Question, unused_question.id) is not None

        deleted_ids = bulk_delete_questions(
            session,
            teacher_id,
            BulkQuestionDeleteRequest(question_ids=[unused_question.id]),
        )
        assert deleted_ids == [unused_question.id]
        assert session.exec(
            select(Question.id).where(Question.id == unused_question.id)
        ).first() is None
        assert session.exec(
            select(QuestionOption.id).where(
                QuestionOption.question_id == unused_question.id
            )
        ).first() is None

    engine.dispose()


# Reject empty or duplicate question identifiers in bulk delete requests.
def test_bulk_question_delete_requires_unique_ids():
    question_id = uuid4()
    with pytest.raises(ValidationError):
        BulkQuestionDeleteRequest(question_ids=[])
    with pytest.raises(ValidationError):
        BulkQuestionDeleteRequest(question_ids=[question_id, question_id])
