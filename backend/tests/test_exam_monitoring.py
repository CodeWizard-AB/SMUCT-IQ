# Import timezone-aware dates for attempt and enrollment scenarios.
from datetime import UTC, datetime, timedelta

# Use an in-memory database for isolated exam monitoring tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import models required for courses, attempts, answers, and snapshots.
from backend.app.models import (
    AttemptQuestion,
    AttemptQuestionOption,
    Course,
    CourseEnrollment,
    Exam,
    ExamAttempt,
    StudentAnswer,
    User,
)
from backend.app.services.exam_monitoring_service import (
    get_exam_attempt_detail,
    get_exam_statistics,
    list_exam_attempts,
    list_exam_participants,
)


# Verify attempt monitoring, participant roster, and completion statistics.
def test_teacher_can_monitor_exam_attempts_and_participants():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="monitor-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Monitoring Teacher",
        )
        student = User(
            email="monitor-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Attempting Student",
        )
        not_started_student = User(
            email="monitor-not-started@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Not Started Student",
        )
        session.add_all([teacher, student, not_started_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="MON-101",
            name="Exam Monitoring",
        )
        session.add(course)
        session.commit()
        enrollments = [
            CourseEnrollment(
                course_id=course.id,
                student_id=student.id,
                enrolled_by=teacher.id,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=not_started_student.id,
                enrolled_by=teacher.id,
            ),
        ]
        session.add_all(enrollments)
        session.commit()

        exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Monitoring Exam",
            duration_minutes=45,
            status="published",
        )
        session.add(exam)
        session.commit()

        submitted_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            grading_status="complete",
            max_score=5,
            started_at=now - timedelta(hours=2),
            expires_at=now - timedelta(hours=1),
            submitted_at=now - timedelta(hours=1, minutes=30),
            time_spent_seconds=1800,
        )
        active_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=2,
            status="in_progress",
            max_score=5,
            started_at=now - timedelta(minutes=10),
            expires_at=now + timedelta(minutes=35),
        )
        session.add_all([submitted_attempt, active_attempt])
        session.commit()

        question = AttemptQuestion(
            attempt_id=submitted_attempt.id,
            question_text="Which option is correct?",
            question_type="mcq",
            topic="Databases",
            position=1,
            marks=5,
            correct_answer="Correct option",
            explanation="The selected option is correct.",
        )
        session.add(question)
        session.commit()
        correct_option = AttemptQuestionOption(
            attempt_question_id=question.id,
            option_text="Correct option",
            position=1,
            is_correct=True,
        )
        incorrect_option = AttemptQuestionOption(
            attempt_question_id=question.id,
            option_text="Incorrect option",
            position=2,
        )
        session.add_all([correct_option, incorrect_option])
        session.commit()
        session.add(
            StudentAnswer(
                attempt_question_id=question.id,
                selected_option_id=correct_option.id,
                grading_status="complete",
                is_correct=True,
                awarded_marks=5,
                answered_at=submitted_attempt.submitted_at,
            )
        )
        session.commit()

        attempts = list_exam_attempts(
            session,
            exam.id,
            status_filter=None,
            page=1,
            page_size=20,
        )
        assert attempts.total == 2
        assert {item.status for item in attempts.items} == {
            "submitted",
            "in_progress",
        }
        assert all(item.student_id == student.id for item in attempts.items)
        filtered_attempts = list_exam_attempts(
            session,
            exam.id,
            status_filter="in_progress",
            page=1,
            page_size=20,
        )
        assert filtered_attempts.total == 1
        assert filtered_attempts.items[0].attempt_id == active_attempt.id

        detail = get_exam_attempt_detail(
            session,
            exam.id,
            submitted_attempt.id,
        )
        assert detail is not None
        assert detail.student_email == student.email
        assert detail.submitted_at == submitted_attempt.submitted_at
        assert detail.questions[0].answer_text is None
        assert detail.questions[0].selected_option_text == "Correct option"
        assert detail.questions[0].is_correct is True
        assert detail.questions[0].awarded_marks == 5
        assert detail.questions[0].options[0].is_correct is True
        assert (
            get_exam_attempt_detail(
                session,
                exam.id,
                active_attempt.id,
            )
            is not None
        )
        assert (
            get_exam_attempt_detail(
                session,
                course.id,
                submitted_attempt.id,
            )
            is None
        )

        participants = list_exam_participants(
            session,
            exam.id,
            course.id,
            page=1,
            page_size=20,
        )
        assert participants.total == 2
        attempted_participant = next(
            item for item in participants.items if item.student_id == student.id
        )
        no_attempt_participant = next(
            item
            for item in participants.items
            if item.student_id == not_started_student.id
        )
        assert attempted_participant.has_attempted is True
        assert attempted_participant.attempt_count == 2
        assert attempted_participant.latest_attempt_id == active_attempt.id
        assert no_attempt_participant.has_attempted is False
        assert no_attempt_participant.attempt_count == 0

        statistics = get_exam_statistics(session, exam.id, course.id)
        assert statistics.total_enrolled_students == 2
        assert statistics.students_attempted == 1
        assert statistics.students_not_attempted == 1
        assert statistics.students_completed == 1
        assert statistics.participation_percentage == 50.0
        assert statistics.completion_percentage == 50.0
        assert statistics.total_attempts == 2
        assert statistics.in_progress_attempts == 1
        assert statistics.submitted_attempts == 1
        assert statistics.completed_attempts == 1

    engine.dispose()
