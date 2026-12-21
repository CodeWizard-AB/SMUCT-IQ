# Import timezone handling, aggregates, filters, and query tools.
from datetime import UTC, datetime
from statistics import mean
from uuid import UUID

from sqlalchemy import func, or_
from sqlmodel import Session, select

# Import dashboard-related database models.
from backend.app.models.activity_log import ActivityLog
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.exam_result import ExamResult
from backend.app.models.user import User

# Import response schemas for dashboard data.
from backend.app.schemas.student_dashboard import (
    StudentActivityRead,
    StudentDashboardExamRead,
    StudentDashboardRead,
    StudentDashboardResultRead,
)


# Interpret naive database datetimes as UTC before comparing them.
def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# Load active, scheduled or published exams from active courses.
def _load_eligible_exams(
    session: Session,
    student_id: UUID,
    now: datetime,
) -> tuple[list[StudentDashboardExamRead], dict[UUID, list[ExamAttempt]]]:
    # Temporarily disabled: restore this filter to scope exams by enrollment.
    # enrolled_course_ids = (
    #     select(CourseEnrollment.course_id)
    #     .where(
    #         CourseEnrollment.student_id == student_id,
    #         CourseEnrollment.status == "active",
    #     )
    # )
    rows = session.exec(
        select(Exam, Course.name, User.full_name)
        .join(Course, Course.id == Exam.course_id)
        .join(User, User.id == Exam.teacher_id)
        .where(
            # Exam.course_id.in_(enrolled_course_ids),
            Course.is_active.is_(True),
            Exam.status.in_(("scheduled", "published")),
        )
        .order_by(Exam.starts_at, Exam.title)
    ).all()
    if not rows:
        return [], {}

    exam_ids = [exam.id for exam, _, _ in rows]
    attempt_rows = session.exec(
        select(ExamAttempt)
        .where(
            ExamAttempt.student_id == student_id,
            ExamAttempt.exam_id.in_(exam_ids),
        )
        .order_by(ExamAttempt.started_at.desc())
    ).all()
    attempts_by_exam: dict[UUID, list[ExamAttempt]] = {}
    for attempt in attempt_rows:
        attempts_by_exam.setdefault(attempt.exam_id, []).append(attempt)

    question_totals = {
        exam_id: total_marks
        for exam_id, total_marks in session.exec(
            select(
                ExamQuestion.exam_id,
                func.coalesce(func.sum(ExamQuestion.marks), 0),
            )
            .where(ExamQuestion.exam_id.in_(exam_ids))
            .group_by(ExamQuestion.exam_id)
        ).all()
    }

    available: list[StudentDashboardExamRead] = []
    for exam, course_name, teacher_name in rows:
        starts_at = _as_utc(exam.starts_at) if exam.starts_at else None
        ends_at = _as_utc(exam.ends_at) if exam.ends_at else None
        if ends_at is not None and ends_at <= now:
            continue
        availability = (
            "upcoming"
            if starts_at is not None and starts_at > now
            else "active"
        )

        exam_attempts = attempts_by_exam.get(exam.id, [])
        counted_attempts = [
            attempt
            for attempt in exam_attempts
            if attempt.status != "cancelled"
        ]
        in_progress = next(
            (
                attempt
                for attempt in exam_attempts
                if attempt.status == "in_progress"
            ),
            None,
        )
        if exam.max_attempts is None:
            attempts_remaining = None
        else:
            attempts_remaining = max(
                0,
                exam.max_attempts - len(counted_attempts),
            )
        if attempts_remaining == 0 and in_progress is None:
            continue

        available.append(
            StudentDashboardExamRead(
                exam_id=exam.id,
                title=exam.title,
                course_name=course_name,
                teacher_name=teacher_name,
                instructions=exam.instructions,
                total_marks=question_totals.get(exam.id, 0),
                duration_minutes=exam.duration_minutes,
                starts_at=exam.starts_at,
                ends_at=exam.ends_at,
                availability=availability,
                attempts_remaining=attempts_remaining,
                in_progress_attempt_id=in_progress.id if in_progress else None,
            )
        )

    return available, attempts_by_exam


# Retrieve recent results that are published and fully graded.
def _load_recent_results(
    session: Session,
    student_id: UUID,
    limit: int,
) -> tuple[list[StudentDashboardResultRead], float | None]:
    published_results = session.exec(
        select(ExamResult, Exam.title)
        .join(Exam, Exam.id == ExamResult.exam_id)
        .where(
            ExamResult.student_id == student_id,
            ExamResult.grading_status == "complete",
            ExamResult.publication_status == "published",
        )
        .order_by(
            ExamResult.published_at.desc(),
            ExamResult.calculated_at.desc(),
        )
    ).all()
    recent = [
        StudentDashboardResultRead(
            result_id=result.id,
            exam_id=result.exam_id,
            exam_title=exam_title,
            obtained_score=result.obtained_score,
            max_score=result.max_score,
            percentage=result.percentage,
            passed=result.passed,
            published_at=result.published_at,
        )
        for result, exam_title in published_results[:limit]
    ]
    average_score = (
        mean(float(result.percentage) for result, _ in published_results)
        if published_results
        else None
    )
    return recent, average_score


# Build exam counts, recent released results, and quick-access exams.
def get_student_dashboard(
    session: Session,
    student: User,
    recent_results_limit: int = 5,
) -> StudentDashboardRead:
    now = datetime.now(UTC)
    available_exams, attempts_by_exam = _load_eligible_exams(
        session,
        student.id,
        now,
    )
    completed_exam_ids = {
        attempt.exam_id
        for attempt in session.exec(
            select(ExamAttempt).where(
                ExamAttempt.student_id == student.id,
                ExamAttempt.status.in_(("submitted", "timed_out")),
            )
        ).all()
    }
    recent_results, average_score = _load_recent_results(
        session,
        student.id,
        recent_results_limit,
    )
    upcoming_count = sum(
        exam.availability == "upcoming" for exam in available_exams
    )
    active_count = sum(
        exam.availability == "active" for exam in available_exams
    )
    pending_count = sum(
        not any(
            attempt.status != "cancelled"
            for attempt in attempts_by_exam.get(exam.exam_id, [])
        )
        for exam in available_exams
    )
    return StudentDashboardRead(
        welcome_message=f"Welcome back, {student.full_name}!",
        available_exam_count=len(available_exams),
        upcoming_exam_count=upcoming_count,
        active_exam_count=active_count,
        completed_exam_count=len(completed_exam_ids),
        pending_exam_count=pending_count,
        average_score=average_score,
        recent_results=recent_results,
        available_exams=available_exams[:5],
    )


# List a student's activity as actor or subject, newest first.
def list_student_activity(
    session: Session,
    student_id: UUID,
    limit: int,
) -> list[StudentActivityRead]:
    rows = session.exec(
        select(ActivityLog)
        .where(
            or_(
                ActivityLog.actor_user_id == student_id,
                ActivityLog.subject_user_id == student_id,
            )
        )
        .order_by(ActivityLog.occurred_at.desc())
        .limit(limit)
    ).all()
    return [
        StudentActivityRead(
            id=activity.id,
            action=activity.action,
            entity_type=activity.entity_type,
            entity_id=activity.entity_id,
            summary=activity.summary,
            occurred_at=activity.occurred_at,
        )
        for activity in rows
    ]


# Return the student's upcoming enrolled exams with remaining attempts.
def list_student_upcoming_exams(
    session: Session,
    student_id: UUID,
    limit: int,
) -> list[StudentDashboardExamRead]:
    exams, _ = _load_eligible_exams(
        session,
        student_id,
        datetime.now(UTC),
    )
    return [
        exam
        for exam in exams
        if exam.availability == "upcoming"
    ][:limit]
