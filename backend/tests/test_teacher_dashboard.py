# Import timezone-aware dates, decimals, and identifiers for dashboard fixtures.
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

# Import HTTPException to assert role-protected route access.
from fastapi import HTTPException

# Use an in-memory database for isolated dashboard service tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import dashboard-related models and the teacher authorization dependency.
from backend.app.api.v1.exams import require_teacher
from backend.app.models import (
    ActivityLog,
    Course,
    Exam,
    ExamAttempt,
    ExamQuestion,
    ExamResult,
    Question,
    Role,
    User,
    UserRole,
)
from backend.app.services.teacher_dashboard_service import (
    get_teacher_dashboard,
    list_teacher_activity,
    list_teacher_upcoming_exams,
)


# Verify teacher ownership, aggregates, schedules, and related activity.
def test_teacher_dashboard_scopes_and_aggregates_teacher_data():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="teacher-dashboard@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Dashboard Teacher",
            is_verified=True,
        )
        other_teacher = User(
            email="other-dashboard-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Teacher",
            is_verified=True,
        )
        student = User(
            email="teacher-dashboard-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Dashboard Student",
            is_verified=True,
        )
        session.add_all([teacher, other_teacher, student])
        session.commit()

        teacher_role = Role(name="teacher")
        session.add(teacher_role)
        session.commit()
        session.add(UserRole(user_id=teacher.id, role_id=teacher_role.id))

        course = Course(
            teacher_id=teacher.id,
            course_code="TD-101",
            name="Teacher Dashboard Course",
        )
        other_course = Course(
            teacher_id=other_teacher.id,
            course_code="TD-201",
            name="Other Teacher Course",
        )
        session.add_all([course, other_course])
        session.commit()

        own_question = Question(
            created_by=teacher.id,
            question_text="What is a relational database?",
            question_type="short_answer",
            status="draft",
            marks=5,
            correct_answer="A database organized around relations.",
        )
        another_question = Question(
            created_by=teacher.id,
            question_text="What is a foreign key?",
            question_type="short_answer",
            status="approved",
            marks=3,
            correct_answer="A reference to a key in another table.",
        )
        foreign_question = Question(
            created_by=other_teacher.id,
            question_text="What is an index?",
            question_type="short_answer",
            marks=2,
            correct_answer="A data structure that speeds up lookup.",
        )
        session.add_all([own_question, another_question, foreign_question])
        session.commit()

        draft_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Draft Exam",
            duration_minutes=60,
            status="draft",
        )
        active_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Active Exam",
            duration_minutes=60,
            status="published",
            starts_at=now - timedelta(minutes=30),
            ends_at=now + timedelta(hours=1),
        )
        scheduled_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Scheduled Exam",
            duration_minutes=45,
            status="scheduled",
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
        )
        future_published_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Future Published Exam",
            duration_minutes=45,
            status="published",
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=2, hours=1),
        )
        closed_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Closed Exam",
            duration_minutes=30,
            status="closed",
            starts_at=now - timedelta(days=2),
            ends_at=now - timedelta(days=1),
        )
        foreign_exam = Exam(
            teacher_id=other_teacher.id,
            course_id=other_course.id,
            title="Other Teacher Exam",
            duration_minutes=60,
            status="scheduled",
            starts_at=now + timedelta(hours=2),
            ends_at=now + timedelta(hours=3),
        )
        session.add_all(
            [
                draft_exam,
                active_exam,
                scheduled_exam,
                future_published_exam,
                closed_exam,
                foreign_exam,
            ]
        )
        session.commit()
        session.add_all(
            [
                ExamQuestion(
                    exam_id=scheduled_exam.id,
                    question_id=own_question.id,
                    position=1,
                    marks=7,
                ),
                ExamQuestion(
                    exam_id=scheduled_exam.id,
                    question_id=another_question.id,
                    position=2,
                    marks=4,
                ),
            ]
        )
        attempts = [
            ExamAttempt(
                exam_id=active_exam.id,
                student_id=student.id,
                attempt_number=1,
                status="submitted",
                max_score=10,
                expires_at=now - timedelta(minutes=1),
                submitted_at=now - timedelta(minutes=1),
            ),
            ExamAttempt(
                exam_id=closed_exam.id,
                student_id=student.id,
                attempt_number=1,
                status="submitted",
                max_score=10,
                expires_at=now - timedelta(days=1),
                submitted_at=now - timedelta(days=1),
            ),
            ExamAttempt(
                exam_id=closed_exam.id,
                student_id=student.id,
                attempt_number=2,
                status="submitted",
                max_score=10,
                expires_at=now - timedelta(days=1),
                submitted_at=now - timedelta(days=1),
            ),
            ExamAttempt(
                exam_id=foreign_exam.id,
                student_id=student.id,
                attempt_number=1,
                status="submitted",
                max_score=10,
                expires_at=now - timedelta(minutes=1),
                submitted_at=now - timedelta(minutes=1),
            ),
        ]
        session.add_all(attempts)
        session.commit()
        session.add_all(
            [
                ExamResult(
                    attempt_id=attempts[0].id,
                    exam_id=active_exam.id,
                    student_id=student.id,
                    max_score=10,
                    obtained_score=8,
                    percentage=Decimal("80.00"),
                    grading_status="complete",
                    publication_status="pending",
                ),
                ExamResult(
                    attempt_id=attempts[1].id,
                    exam_id=closed_exam.id,
                    student_id=student.id,
                    max_score=10,
                    obtained_score=6,
                    percentage=Decimal("60.00"),
                    grading_status="complete",
                    publication_status="published",
                ),
                ExamResult(
                    attempt_id=attempts[2].id,
                    exam_id=closed_exam.id,
                    student_id=student.id,
                    max_score=10,
                    obtained_score=10,
                    percentage=Decimal("100.00"),
                    grading_status="pending",
                    publication_status="pending",
                ),
            ]
        )
        session.add_all(
            [
                ActivityLog(
                    actor_user_id=teacher.id,
                    action="exam_created",
                    entity_type="exam",
                    entity_id=draft_exam.id,
                    summary="Created a draft exam.",
                    occurred_at=now - timedelta(minutes=3),
                ),
                ActivityLog(
                    actor_user_id=student.id,
                    action="attempt_submitted",
                    entity_type="exam",
                    entity_id=active_exam.id,
                    summary="A student submitted an exam.",
                    occurred_at=now - timedelta(minutes=2),
                ),
                ActivityLog(
                    actor_user_id=student.id,
                    action="attempt_submitted",
                    entity_type="exam_attempt",
                    entity_id=attempts[0].id,
                    summary="A teacher's student submitted an attempt.",
                    occurred_at=now - timedelta(minutes=2, seconds=30),
                ),
                ActivityLog(
                    actor_user_id=student.id,
                    action="attempt_submitted",
                    entity_type="exam",
                    entity_id=foreign_exam.id,
                    summary="An unrelated teacher's student submitted an exam.",
                    occurred_at=now - timedelta(minutes=1),
                ),
            ]
        )
        session.commit()

        dashboard = get_teacher_dashboard(session, teacher)
        assert require_teacher(current_user=teacher, session=session) == teacher
        with pytest.raises(HTTPException) as unauthorized:
            require_teacher(current_user=other_teacher, session=session)
        assert unauthorized.value.status_code == 403

        assert dashboard.total_questions == 2
        assert dashboard.total_exams == 5
        assert dashboard.published_exam_count == 3
        assert dashboard.draft_exam_count == 1
        assert dashboard.total_student_attempts == 3
        assert dashboard.average_student_score == 70
        assert len(dashboard.quick_actions) == 2
        assert dashboard.quick_actions[0].endpoint == (
            "/api/v1/generation/questions"
        )
        assert [exam.title for exam in dashboard.upcoming_exams] == [
            "Scheduled Exam",
            "Future Published Exam",
        ]
        assert dashboard.upcoming_exams[0].question_count == 2
        assert dashboard.upcoming_exams[0].total_marks == 11

        activity = list_teacher_activity(session, teacher.id, limit=10)
        assert len(activity) == 3
        assert all("unrelated teacher" not in item.summary for item in activity)
        assert activity[0].actor_name == "Dashboard Student"

        upcoming = list_teacher_upcoming_exams(session, teacher.id, limit=1)
        assert [exam.title for exam in upcoming] == ["Scheduled Exam"]

    engine.dispose()
