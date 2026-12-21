# Import datetime utilities for evaluating exam schedule windows.
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

# Import conditional aggregates and SQL filters.
from sqlalchemy import case, func, or_
from sqlmodel import Session, select

# Import models that define student exam visibility and history.
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.user import User

# Import schemas for available and completed exam responses.
from backend.app.schemas.student_exams import (
    StudentCompletedExamListRead,
    StudentCompletedExamRead,
    StudentExamListRead,
    StudentExamRead,
)


# Normalize stored timestamps before evaluating their schedule windows.
def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# Build available-exam queries without course-enrollment restrictions.
def _available_exam_statement(
    student_id: UUID,
    now: datetime,
    search: str | None = None,
    availability: Literal["upcoming", "active"] | None = None,
    exam_id: UUID | None = None,
):
    # Temporarily disabled: restore this filter to require active enrollment.
    # active_course_ids = select(CourseEnrollment.course_id).where(
    #     CourseEnrollment.student_id == student_id,
    #     CourseEnrollment.status == "active",
    # )
    attempt_stats = (
        select(
            ExamAttempt.exam_id.label("exam_id"),
            func.sum(
                case(
                    (ExamAttempt.status != "cancelled", 1),
                    else_=0,
                )
            ).label("attempt_count"),
            func.sum(
                case(
                    (ExamAttempt.status == "in_progress", 1),
                    else_=0,
                )
            ).label("in_progress_count"),
        )
        .where(ExamAttempt.student_id == student_id)
        .group_by(ExamAttempt.exam_id)
        .subquery()
    )
    question_stats = (
        select(
            ExamQuestion.exam_id.label("exam_id"),
            func.coalesce(func.sum(ExamQuestion.marks), 0).label("total_marks"),
        )
        .group_by(ExamQuestion.exam_id)
        .subquery()
    )

    statement = (
        select(
            Exam,
            Course.name,
            User.id,
            User.full_name,
            User.email,
            func.coalesce(question_stats.c.total_marks, 0),
            func.coalesce(attempt_stats.c.attempt_count, 0),
            func.coalesce(attempt_stats.c.in_progress_count, 0),
        )
        .join(Course, Course.id == Exam.course_id)
        .join(User, User.id == Exam.teacher_id)
        .outerjoin(question_stats, question_stats.c.exam_id == Exam.id)
        .outerjoin(attempt_stats, attempt_stats.c.exam_id == Exam.id)
        .where(
            # Exam.course_id.in_(active_course_ids),
            Course.is_active.is_(True),
            Exam.status.in_(("scheduled", "published")),
            or_(Exam.ends_at.is_(None), Exam.ends_at > now),
            or_(
                Exam.max_attempts.is_(None),
                func.coalesce(attempt_stats.c.attempt_count, 0)
                < Exam.max_attempts,
                func.coalesce(attempt_stats.c.in_progress_count, 0) > 0,
            ),
        )
        .order_by(Exam.starts_at, Exam.title)
    )
    if availability == "upcoming":
        statement = statement.where(Exam.starts_at > now)
    elif availability == "active":
        statement = statement.where(
            or_(Exam.starts_at.is_(None), Exam.starts_at <= now)
        )
    if search:
        search_pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                Exam.title.ilike(search_pattern),
                Course.name.ilike(search_pattern),
                User.full_name.ilike(search_pattern),
            )
        )
    if exam_id is not None:
        statement = statement.where(Exam.id == exam_id)
    return statement


# Convert one available-exam database row to its public response schema.
def _available_exam_read(
    row: tuple,
    now: datetime,
    in_progress_attempt_id: UUID | None,
) -> StudentExamRead:
    (
        exam,
        course_name,
        teacher_id,
        teacher_name,
        teacher_email,
        total_marks,
        attempt_count,
        _,
    ) = row
    starts_at = _as_utc(exam.starts_at) if exam.starts_at else None
    availability = (
        "upcoming"
        if starts_at is not None and starts_at > now
        else "active"
    )
    attempts_remaining = (
        None
        if exam.max_attempts is None
        else max(0, exam.max_attempts - attempt_count)
    )
    return StudentExamRead(
        exam_id=exam.id,
        title=exam.title,
        description=exam.description,
        course_name=course_name,
        teacher_id=teacher_id,
        teacher_name=teacher_name,
        teacher_email=teacher_email,
        instructions=exam.instructions,
        total_marks=total_marks,
        duration_minutes=exam.duration_minutes,
        starts_at=exam.starts_at,
        ends_at=exam.ends_at,
        availability=availability,
        attempts_remaining=attempts_remaining,
        in_progress_attempt_id=in_progress_attempt_id,
    )


# Attach the student's active attempt, if one exists for the listed exams.
def _load_in_progress_attempts(
    session: Session,
    student_id: UUID,
    exam_ids: list[UUID],
) -> dict[UUID, UUID]:
    if not exam_ids:
        return {}
    attempts = session.exec(
        select(ExamAttempt)
        .where(
            ExamAttempt.student_id == student_id,
            ExamAttempt.exam_id.in_(exam_ids),
            ExamAttempt.status == "in_progress",
        )
        .order_by(ExamAttempt.started_at.desc())
    ).all()
    active_attempts: dict[UUID, UUID] = {}
    for attempt in attempts:
        active_attempts.setdefault(attempt.exam_id, attempt.id)
    return active_attempts


# List eligible exams with optional text search and availability filtering.
def list_available_student_exams(
    session: Session,
    student_id: UUID,
    search: str | None,
    availability: Literal["upcoming", "active"] | None,
    page: int,
    page_size: int,
) -> StudentExamListRead:
    now = datetime.now(UTC)
    statement = _available_exam_statement(
        student_id,
        now,
        search=search,
        availability=availability,
    )
    total = session.exec(
        select(func.count()).select_from(statement.order_by(None).subquery())
    ).one()
    rows = session.exec(
        statement.offset((page - 1) * page_size).limit(page_size)
    ).all()
    active_attempts = _load_in_progress_attempts(
        session,
        student_id,
        [row[0].id for row in rows],
    )
    return StudentExamListRead(
        items=[
            _available_exam_read(
                row,
                now,
                active_attempts.get(row[0].id),
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


# Retrieve details only for an exam currently available to this student.
def get_available_student_exam(
    session: Session,
    student_id: UUID,
    exam_id: UUID,
) -> StudentExamRead | None:
    now = datetime.now(UTC)
    row = session.exec(
        _available_exam_statement(
            student_id,
            now,
            exam_id=exam_id,
        )
    ).first()
    if row is None:
        return None
    active_attempts = _load_in_progress_attempts(
        session,
        student_id,
        [exam_id],
    )
    return _available_exam_read(
        row,
        now,
        active_attempts.get(exam_id),
    )


# List each completed exam once, using the student's latest completed attempt.
def list_completed_student_exams(
    session: Session,
    student_id: UUID,
    search: str | None,
    page: int,
    page_size: int,
) -> StudentCompletedExamListRead:
    attempt_rank = (
        select(
            ExamAttempt.id.label("attempt_id"),
            func.row_number()
            .over(
                partition_by=ExamAttempt.exam_id,
                order_by=(
                    func.coalesce(
                        ExamAttempt.submitted_at,
                        ExamAttempt.started_at,
                    ).desc(),
                    ExamAttempt.started_at.desc(),
                    ExamAttempt.id.desc(),
                ),
            )
            .label("attempt_rank"),
        )
        .where(
            ExamAttempt.student_id == student_id,
            ExamAttempt.status.in_(("submitted", "timed_out")),
        )
        .subquery()
    )
    question_stats = (
        select(
            ExamQuestion.exam_id.label("exam_id"),
            func.coalesce(func.sum(ExamQuestion.marks), 0).label("total_marks"),
        )
        .group_by(ExamQuestion.exam_id)
        .subquery()
    )
    statement = (
        select(
            ExamAttempt,
            Exam,
            Course.name,
            User.id,
            User.full_name,
            User.email,
            func.coalesce(question_stats.c.total_marks, 0),
        )
        .join(attempt_rank, attempt_rank.c.attempt_id == ExamAttempt.id)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .join(Course, Course.id == Exam.course_id)
        .join(User, User.id == Exam.teacher_id)
        .outerjoin(question_stats, question_stats.c.exam_id == Exam.id)
        .where(attempt_rank.c.attempt_rank == 1)
        .order_by(
            func.coalesce(
                ExamAttempt.submitted_at,
                ExamAttempt.started_at,
            ).desc(),
            ExamAttempt.started_at.desc(),
        )
    )
    if search:
        search_pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                Exam.title.ilike(search_pattern),
                Course.name.ilike(search_pattern),
                User.full_name.ilike(search_pattern),
            )
        )

    total = session.exec(
        select(func.count()).select_from(statement.order_by(None).subquery())
    ).one()
    rows = session.exec(
        statement.offset((page - 1) * page_size).limit(page_size)
    ).all()
    return StudentCompletedExamListRead(
        items=[
            StudentCompletedExamRead(
                exam_id=exam.id,
                title=exam.title,
                description=exam.description,
                course_name=course_name,
                teacher_id=teacher_id,
                teacher_name=teacher_name,
                teacher_email=teacher_email,
                instructions=exam.instructions,
                total_marks=total_marks,
                duration_minutes=exam.duration_minutes,
                starts_at=exam.starts_at,
                ends_at=exam.ends_at,
                attempt_id=attempt.id,
                attempt_number=attempt.attempt_number,
                attempt_status=attempt.status,
                submitted_at=attempt.submitted_at,
            )
            for (
                attempt,
                exam,
                course_name,
                teacher_id,
                teacher_name,
                teacher_email,
                total_marks,
            ) in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
