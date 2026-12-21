# Import timezone-aware dates for attempt deadline tests.
from datetime import UTC, datetime, timedelta

import pytest

# Use an in-memory database for isolated examination attempt tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

# Import models required for course access and attempt snapshots.
from backend.app.models import (
    Course,
    CourseEnrollment,
    Exam,
    ExamAttempt,
    ExamQuestion,
    ExamResult,
    Question,
    QuestionOption,
    User,
)
from backend.app.schemas.exam_attempt import SaveAttemptAnswerRequest
from backend.app.services.exam_attempt_service import (
    AttemptNotFoundError,
    AttemptStateError,
    AttemptUnavailableError,
    InvalidAttemptAnswer,
    get_attempt_answers,
    get_exam_attempt,
    save_attempt_answer,
    start_exam_attempt,
    submit_exam_attempt,
    synchronize_expired_attempts,
)


# Verify safe snapshots, answer updates, ownership, submission, and timeouts.
def test_student_attempt_lifecycle_and_saved_answers():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="attempt-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Attempt Teacher",
            is_verified=True,
        )
        student = User(
            email="attempt-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Attempt Student",
            is_verified=True,
        )
        other_student = User(
            email="attempt-other-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
            is_verified=True,
        )
        session.add_all([teacher, student, other_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="OA-101",
            name="Online Assessment",
        )
        session.add(course)
        session.commit()
        enrollment = CourseEnrollment(
            course_id=course.id,
            student_id=student.id,
            enrolled_by=teacher.id,
        )
        session.add(enrollment)

        mcq = Question(
            created_by=teacher.id,
            question_text="Which one is a database?",
            question_type="mcq",
            status="published",
            explanation="A database stores organized data.",
            marks=5,
        )
        short_answer = Question(
            created_by=teacher.id,
            question_text="Define a transaction.",
            question_type="short_answer",
            status="published",
            correct_answer="A unit of work in a database.",
            marks=3,
        )
        session.add_all([mcq, short_answer])
        session.commit()

        options = [
            QuestionOption(
                question_id=mcq.id,
                option_text="A database",
                position=1,
                is_correct=True,
            ),
            QuestionOption(
                question_id=mcq.id,
                option_text="A compiler",
                position=2,
            ),
            QuestionOption(
                question_id=mcq.id,
                option_text="A network cable",
                position=3,
            ),
            QuestionOption(
                question_id=mcq.id,
                option_text="A text editor",
                position=4,
            ),
        ]
        session.add_all(options)

        exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Online Assessment",
            duration_minutes=60,
            instructions="Read each question before answering.",
            status="published",
            starts_at=now - timedelta(minutes=5),
            ends_at=now + timedelta(hours=2),
            max_attempts=1,
            shuffle_questions=False,
            shuffle_options=False,
        )
        timeout_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Timeout Assessment",
            duration_minutes=60,
            status="published",
            starts_at=now - timedelta(minutes=5),
            ends_at=now + timedelta(hours=2),
        )
        session.add_all([exam, timeout_exam])
        session.commit()
        session.add_all(
            [
                ExamQuestion(
                    exam_id=exam.id,
                    question_id=mcq.id,
                    position=1,
                    marks=5,
                ),
                ExamQuestion(
                    exam_id=exam.id,
                    question_id=short_answer.id,
                    position=2,
                    marks=3,
                ),
                ExamQuestion(
                    exam_id=timeout_exam.id,
                    question_id=mcq.id,
                    position=1,
                    marks=5,
                ),
            ]
        )
        session.commit()

        attempt_read, created = start_exam_attempt(
            session,
            exam.id,
            student.id,
        )
        assert created is True
        assert attempt_read.status == "in_progress"
        assert attempt_read.instructions == exam.instructions
        assert attempt_read.max_score == 8
        assert attempt_read.remaining_seconds > 0
        assert len(attempt_read.questions[0].options) == 4
        assert "correct_answer" not in attempt_read.model_dump_json()
        assert "is_correct" not in attempt_read.model_dump_json()
        assert "explanation" not in attempt_read.model_dump_json()

        unenrolled_attempt, unenrolled_created = start_exam_attempt(
            session,
            exam.id,
            other_student.id,
        )
        assert unenrolled_created is True
        assert unenrolled_attempt.status == "in_progress"
        unenrolled_record = session.get(ExamAttempt, unenrolled_attempt.id)
        assert unenrolled_record is not None
        assert unenrolled_record.course_enrollment_id is None

        resumed, created = start_exam_attempt(session, exam.id, student.id)
        assert created is False
        assert resumed.id == attempt_read.id

        mcq_snapshot, short_snapshot = attempt_read.questions
        initial_answers = get_attempt_answers(
            session,
            attempt_read.id,
            student.id,
        )
        assert len(initial_answers) == 2
        assert all(not answer.answered for answer in initial_answers)

        selected_answer = save_attempt_answer(
            session,
            attempt_read.id,
            mcq_snapshot.question_id,
            student.id,
            SaveAttemptAnswerRequest(
                selected_option_id=mcq_snapshot.options[1].id
            ),
        )
        assert selected_answer.answered is True
        updated_answer = save_attempt_answer(
            session,
            attempt_read.id,
            mcq_snapshot.question_id,
            student.id,
            SaveAttemptAnswerRequest(
                selected_option_id=mcq_snapshot.options[0].id
            ),
        )
        assert updated_answer.selected_option_id == mcq_snapshot.options[0].id

        text_answer = save_attempt_answer(
            session,
            attempt_read.id,
            short_snapshot.question_id,
            student.id,
            SaveAttemptAnswerRequest(answer_text="A group of database operations."),
        )
        assert text_answer.answer_text == "A group of database operations."
        saved_answers = get_attempt_answers(
            session,
            attempt_read.id,
            student.id,
        )
        assert all(answer.answered for answer in saved_answers)

        with pytest.raises(InvalidAttemptAnswer):
            save_attempt_answer(
                session,
                attempt_read.id,
                short_snapshot.question_id,
                student.id,
                SaveAttemptAnswerRequest(
                    selected_option_id=mcq_snapshot.options[0].id
                ),
            )
        with pytest.raises(AttemptNotFoundError):
            get_exam_attempt(session, attempt_read.id, other_student.id)

        submitted = submit_exam_attempt(session, attempt_read.id, student.id)
        assert submitted.status == "submitted"
        assert submitted.remaining_seconds == 0
        assert submitted.submitted_at is not None
        result = session.exec(
            select(ExamResult).where(
                ExamResult.attempt_id == attempt_read.id
            )
        ).first()
        assert result is not None
        assert result.grading_status == "pending"
        assert result.publication_status == "pending"
        assert submit_exam_attempt(
            session,
            attempt_read.id,
            student.id,
        ).status == "submitted"
        with pytest.raises(AttemptStateError):
            save_attempt_answer(
                session,
                attempt_read.id,
                mcq_snapshot.question_id,
                student.id,
                SaveAttemptAnswerRequest(
                    selected_option_id=mcq_snapshot.options[0].id
                ),
            )
        with pytest.raises(AttemptUnavailableError):
            start_exam_attempt(session, exam.id, student.id)

        timeout_read, _ = start_exam_attempt(
            session,
            timeout_exam.id,
            student.id,
        )
        timeout_attempt = session.get(ExamAttempt, timeout_read.id)
        assert timeout_attempt is not None
        timeout_attempt.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.add(timeout_attempt)
        session.commit()

        assert synchronize_expired_attempts(session) == 1
        timed_out = get_exam_attempt(
            session,
            timeout_read.id,
            student.id,
        )
        assert timed_out.status == "timed_out"
        assert timed_out.remaining_seconds == 0

    engine.dispose()
