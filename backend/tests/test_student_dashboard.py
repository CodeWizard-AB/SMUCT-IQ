# Import timezone-aware dates, decimals, and identifiers for dashboard fixtures.
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

# Import HTTPException to assert role-protected route access.
from fastapi import HTTPException

# Use an in-memory database for isolated dashboard service tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.app.api.v1.student_dashboard import require_student

# Import dashboard-related models and the dashboard service functions.
from backend.app.models import (
    ActivityLog,
    Course,
    CourseEnrollment,
    Exam,
    ExamAttempt,
    ExamQuestion,
    ExamResult,
    Question,
    Role,
    User,
    UserRole,
)
from backend.app.services.student_dashboard_service import (
    get_student_dashboard,
    list_student_activity,
    list_student_upcoming_exams,
)


# Verify course-independent exam visibility and student-owned dashboard data.
def test_student_dashboard_scopes_and_classifies_student_data():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="dashboard-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Dashboard Teacher",
            is_verified=True,
        )
        student = User(
            email="dashboard-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Dashboard Student",
            is_verified=True,
        )
        other_student = User(
            email="dashboard-other@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
            is_verified=True,
        )
        session.add_all([teacher, student, other_student])
        session.commit()
        student_role = Role(name="student")
        session.add(student_role)
        session.commit()
        session.add(UserRole(user_id=student.id, role_id=student_role.id))

        course = Course(
            teacher_id=teacher.id,
            course_code="DB-101",
            name="Database Systems",
        )
        other_course = Course(
            teacher_id=teacher.id,
            course_code="DB-102",
            name="Unenrolled Course",
        )
        session.add_all([course, other_course])
        session.commit()
        session.add(
            CourseEnrollment(
                course_id=course.id,
                student_id=student.id,
                enrolled_by=teacher.id,
            )
        )

        question = Question(
            created_by=teacher.id,
            question_text="What is normalization?",
            question_type="short_answer",
            marks=5,
            correct_answer="Organizing data to reduce redundancy.",
        )
        session.add(question)
        session.commit()

        active_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Active Exam",
            duration_minutes=60,
            status="published",
            starts_at=now - timedelta(minutes=30),
            ends_at=now + timedelta(hours=1),
            max_attempts=1,
        )
        upcoming_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Upcoming Exam",
            duration_minutes=45,
            status="scheduled",
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
        )
        expired_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Completed Exam",
            duration_minutes=30,
            status="closed",
            starts_at=now - timedelta(days=2),
            ends_at=now - timedelta(days=1),
        )
        unenrolled_exam = Exam(
            teacher_id=teacher.id,
            course_id=other_course.id,
            title="Unenrolled Exam",
            duration_minutes=30,
            status="published",
            starts_at=now - timedelta(minutes=1),
            ends_at=now + timedelta(hours=1),
        )
        session.add_all(
            [active_exam, upcoming_exam, expired_exam, unenrolled_exam]
        )
        session.commit()
        session.add_all(
            [
                ExamQuestion(
                    exam_id=active_exam.id,
                    question_id=question.id,
                    position=1,
                    marks=10,
                ),
                ExamQuestion(
                    exam_id=upcoming_exam.id,
                    question_id=question.id,
                    position=1,
                    marks=5,
                ),
            ]
        )

        active_attempt = ExamAttempt(
            exam_id=active_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="in_progress",
            max_score=10,
            expires_at=now + timedelta(minutes=30),
        )
        completed_attempt = ExamAttempt(
            exam_id=expired_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=10,
            expires_at=now - timedelta(days=1),
            submitted_at=now - timedelta(days=1),
        )
        unreleased_attempt = ExamAttempt(
            exam_id=expired_exam.id,
            student_id=student.id,
            attempt_number=2,
            status="submitted",
            max_score=10,
            expires_at=now - timedelta(days=1),
            submitted_at=now - timedelta(days=1),
        )
        session.add_all([active_attempt, completed_attempt, unreleased_attempt])
        session.commit()
        session.add(
            ExamResult(
                attempt_id=completed_attempt.id,
                exam_id=expired_exam.id,
                student_id=student.id,
                max_score=10,
                obtained_score=8,
                percentage=Decimal("80.00"),
                passed=True,
                grading_status="complete",
                publication_status="published",
                calculated_at=now - timedelta(hours=1),
                published_at=now - timedelta(minutes=30),
            )
        )
        session.add(
            ExamResult(
                attempt_id=unreleased_attempt.id,
                exam_id=expired_exam.id,
                student_id=student.id,
                max_score=10,
                obtained_score=10,
                percentage=Decimal("100.00"),
                passed=True,
                grading_status="complete",
                publication_status="pending",
                calculated_at=now - timedelta(minutes=20),
            )
        )
        session.add_all(
            [
                ActivityLog(
                    actor_user_id=student.id,
                    action="exam_started",
                    summary="Started the active exam.",
                ),
                ActivityLog(
                    actor_user_id=teacher.id,
                    subject_user_id=student.id,
                    action="result_published",
                    summary="A result was published.",
                ),
                ActivityLog(
                    actor_user_id=other_student.id,
                    action="exam_started",
                    summary="Another student's private activity.",
                ),
            ]
        )
        session.commit()

        dashboard = get_student_dashboard(session, student)
        assert require_student(current_user=student, session=session) == student
        with pytest.raises(HTTPException) as unauthorized:
            require_student(current_user=other_student, session=session)
        assert unauthorized.value.status_code == 403
        assert dashboard.welcome_message == "Welcome back, Dashboard Student!"
        assert dashboard.available_exam_count == 3
        assert dashboard.active_exam_count == 2
        assert dashboard.upcoming_exam_count == 1
        assert dashboard.completed_exam_count == 1
        assert dashboard.pending_exam_count == 2
        assert dashboard.average_score == 80
        assert [result.exam_title for result in dashboard.recent_results] == [
            "Completed Exam"
        ]
        assert dashboard.available_exams[0].in_progress_attempt_id == (
            active_attempt.id
        )
        assert dashboard.available_exams[0].total_marks == 10

        upcoming = list_student_upcoming_exams(session, student.id, limit=10)
        assert [exam.title for exam in upcoming] == ["Upcoming Exam"]

        activity = list_student_activity(session, student.id, limit=10)
        assert len(activity) == 2
        assert all("Another student's" not in item.summary for item in activity)

    engine.dispose()
