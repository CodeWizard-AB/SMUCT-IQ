# Import timezone-aware dates for filtering scheduled exams.
from datetime import UTC, datetime
from uuid import UUID

# Import query filters and aggregate functions.
from sqlalchemy import and_, func, or_
from sqlmodel import Session, select

# Import models used to calculate the teacher's dashboard.
from backend.app.models.activity_log import ActivityLog
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.exam_result import ExamResult
from backend.app.models.generation_job import GenerationJob
from backend.app.models.question import Question
from backend.app.models.user import User

# Import response schemas for teacher dashboard data.
from backend.app.schemas.teacher_dashboard import (
    TeacherActivityRead,
    TeacherDashboardRead,
    TeacherQuickActionRead,
    TeacherUpcomingExamRead,
)


# Find recent activity from the teacher or associated with owned resources.
def list_teacher_activity(
    session: Session,
    teacher_id: UUID,
    limit: int,
) -> list[TeacherActivityRead]:
    owned_exams = select(Exam.id).where(Exam.teacher_id == teacher_id)
    owned_questions = select(Question.id).where(
        Question.created_by == teacher_id
    )
    owned_courses = select(Course.id).where(Course.teacher_id == teacher_id)
    owned_generation_jobs = select(GenerationJob.id).where(
        GenerationJob.teacher_id == teacher_id
    )
    owned_attempts = (
        select(ExamAttempt.id)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .where(Exam.teacher_id == teacher_id)
    )
    activity_statement = (
        select(ActivityLog, User.full_name)
        .outerjoin(User, User.id == ActivityLog.actor_user_id)
        .where(
            or_(
                ActivityLog.actor_user_id == teacher_id,
                ActivityLog.subject_user_id == teacher_id,
                and_(
                    ActivityLog.entity_type == "exam",
                    ActivityLog.entity_id.in_(owned_exams),
                ),
                and_(
                    ActivityLog.entity_type == "question",
                    ActivityLog.entity_id.in_(owned_questions),
                ),
                and_(
                    ActivityLog.entity_type == "course",
                    ActivityLog.entity_id.in_(owned_courses),
                ),
                and_(
                    ActivityLog.entity_type == "generation_job",
                    ActivityLog.entity_id.in_(owned_generation_jobs),
                ),
                and_(
                    ActivityLog.entity_type == "exam_attempt",
                    ActivityLog.entity_id.in_(owned_attempts),
                ),
            )
        )
        .order_by(ActivityLog.occurred_at.desc())
        .limit(limit)
    )
    rows = session.exec(activity_statement).all()
    return [
        TeacherActivityRead(
            id=activity.id,
            actor_user_id=activity.actor_user_id,
            actor_name=actor_name,
            action=activity.action,
            entity_type=activity.entity_type,
            entity_id=activity.entity_id,
            summary=activity.summary,
            occurred_at=activity.occurred_at,
        )
        for activity, actor_name in rows
    ]


# Retrieve future, scheduled or published exams owned by the teacher.
def list_teacher_upcoming_exams(
    session: Session,
    teacher_id: UUID,
    limit: int,
) -> list[TeacherUpcomingExamRead]:
    now = datetime.now(UTC)
    exam_rows = session.exec(
        select(Exam, Course.name)
        .join(Course, Course.id == Exam.course_id)
        .where(
            Exam.teacher_id == teacher_id,
            Exam.status.in_(("scheduled", "published")),
            Exam.starts_at.is_not(None),
            Exam.starts_at > now,
            or_(Exam.ends_at.is_(None), Exam.ends_at > now),
        )
        .order_by(Exam.starts_at, Exam.title)
        .limit(limit)
    ).all()
    if not exam_rows:
        return []

    exam_ids = [exam.id for exam, _ in exam_rows]
    question_stats = {
        exam_id: (question_count, total_marks)
        for exam_id, question_count, total_marks in session.exec(
            select(
                ExamQuestion.exam_id,
                func.count(ExamQuestion.question_id),
                func.coalesce(func.sum(ExamQuestion.marks), 0),
            )
            .where(ExamQuestion.exam_id.in_(exam_ids))
            .group_by(ExamQuestion.exam_id)
        ).all()
    }
    return [
        TeacherUpcomingExamRead(
            exam_id=exam.id,
            title=exam.title,
            course_name=course_name,
            starts_at=exam.starts_at,
            ends_at=exam.ends_at,
            duration_minutes=exam.duration_minutes,
            status=exam.status,
            question_count=question_stats.get(exam.id, (0, 0))[0],
            total_marks=question_stats.get(exam.id, (0, 0))[1],
        )
        for exam, course_name in exam_rows
    ]


# Aggregate teacher-owned questions, exams, attempts, and graded results.
def get_teacher_dashboard(
    session: Session,
    teacher: User,
) -> TeacherDashboardRead:
    teacher_id = teacher.id
    total_questions = session.exec(
        select(func.count(Question.id)).where(
            Question.created_by == teacher_id
        )
    ).one()
    total_exams = session.exec(
        select(func.count(Exam.id)).where(Exam.teacher_id == teacher_id)
    ).one()
    published_exams = session.exec(
        select(func.count(Exam.id)).where(
            Exam.teacher_id == teacher_id,
            Exam.status.in_(("scheduled", "published")),
        )
    ).one()
    draft_exams = session.exec(
        select(func.count(Exam.id)).where(
            Exam.teacher_id == teacher_id,
            Exam.status == "draft",
        )
    ).one()
    total_attempts = session.exec(
        select(func.count(ExamAttempt.id))
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .where(Exam.teacher_id == teacher_id)
    ).one()
    average_score = session.exec(
        select(func.avg(ExamResult.percentage))
        .join(Exam, Exam.id == ExamResult.exam_id)
        .where(
            Exam.teacher_id == teacher_id,
            ExamResult.grading_status == "complete",
        )
    ).one()
    recent_activity = list_teacher_activity(session, teacher_id, limit=5)
    upcoming_exams = list_teacher_upcoming_exams(
        session,
        teacher_id,
        limit=5,
    )

    return TeacherDashboardRead(
        total_questions=total_questions,
        total_exams=total_exams,
        published_exam_count=published_exams,
        draft_exam_count=draft_exams,
        total_student_attempts=total_attempts,
        average_student_score=(
            float(average_score) if average_score is not None else None
        ),
        recent_activity=recent_activity,
        upcoming_exams=upcoming_exams,
        quick_actions=[
            TeacherQuickActionRead(
                key="generate_questions",
                label="Generate questions",
                method="POST",
                endpoint="/api/v1/generation/questions",
            ),
            TeacherQuickActionRead(
                key="create_exam",
                label="Create exam",
                method="POST",
                endpoint="/api/v1/exams",
            ),
        ],
    )
