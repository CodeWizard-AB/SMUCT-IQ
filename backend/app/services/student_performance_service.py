# Import precise percentage rounding and identifiers for performance queries.
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

# Import aggregate query helpers and SQLModel database tools.
from sqlalchemy import distinct, func
from sqlmodel import Session, select

# Import attempt snapshots, courses, exams, attempts, and results.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_result import ExamResult
from backend.app.models.student_answer import StudentAnswer

# Import response models for overview, history, and topic reporting.
from backend.app.schemas.student_performance import (
    StudentExamHistoryItemRead,
    StudentExamHistoryRead,
    StudentPerformancePointRead,
    StudentPerformanceRead,
    StudentSubjectPerformanceRead,
    StudentTopicPerformanceItemRead,
    StudentTopicPerformanceRead,
)

# Ensure due results are released before calculating student-visible scores.
from backend.app.services.exam_result_service import release_due_exam_results


# Round API percentages consistently to two decimal places.
def _percentage(value: Decimal | int | float) -> Decimal:
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# Return the aggregate scores that are safe for the student to see.
def _visible_result_filter():
    return (
        ExamResult.grading_status == "complete",
        ExamResult.publication_status == "published",
    )


# Build released-result aggregates grouped by course.
def _load_subject_performance(
    session: Session,
    student_id: UUID,
) -> list[StudentSubjectPerformanceRead]:
    rows = session.exec(
        select(
            Course.id,
            Course.name,
            Course.course_code,
            func.count(ExamResult.id),
            func.avg(ExamResult.percentage),
            func.max(ExamResult.percentage),
            func.min(ExamResult.percentage),
        )
        .join(Exam, Exam.course_id == Course.id)
        .join(ExamResult, ExamResult.exam_id == Exam.id)
        .where(
            ExamResult.student_id == student_id,
            *_visible_result_filter(),
        )
        .group_by(Course.id, Course.name, Course.course_code)
        .order_by(Course.name, Course.id)
    ).all()
    return [
        StudentSubjectPerformanceRead(
            course_id=course_id,
            subject=course_name,
            course_code=course_code,
            exams_completed=count,
            average_score=_percentage(average),
            highest_score=_percentage(highest),
            lowest_score=_percentage(lowest),
        )
        for (
            course_id,
            course_name,
            course_code,
            count,
            average,
            highest,
            lowest,
        ) in rows
    ]


# Return summary statistics and recent, released scores for progress charts.
def get_student_performance(
    session: Session,
    student_id: UUID,
) -> StudentPerformanceRead:
    release_due_exam_results(session)
    total_attempted = session.exec(
        select(func.count(ExamAttempt.id)).where(
            ExamAttempt.student_id == student_id
        )
    ).one()
    total_completed = session.exec(
        select(func.count(ExamAttempt.id)).where(
            ExamAttempt.student_id == student_id,
            ExamAttempt.status.in_(("submitted", "timed_out")),
        )
    ).one()
    aggregates = session.exec(
        select(
            func.avg(ExamResult.percentage),
            func.max(ExamResult.percentage),
            func.min(ExamResult.percentage),
        )
        .where(
            ExamResult.student_id == student_id,
            *_visible_result_filter(),
        )
    ).one()
    average_score, highest_score, lowest_score = aggregates

    recent_rows = session.exec(
        select(ExamAttempt, ExamResult, Exam, Course)
        .join(ExamResult, ExamResult.attempt_id == ExamAttempt.id)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .join(Course, Course.id == Exam.course_id)
        .where(
            ExamAttempt.student_id == student_id,
            *_visible_result_filter(),
        )
        .order_by(
            ExamAttempt.submitted_at.desc(),
            ExamAttempt.started_at.desc(),
        )
        .limit(10)
    ).all()
    recent_performance = [
        StudentPerformancePointRead(
            attempt_id=attempt.id,
            exam_id=exam.id,
            exam_title=exam.title,
            course_id=course.id,
            subject=course.name,
            course_code=course.course_code,
            submitted_at=attempt.submitted_at or attempt.started_at,
            percentage=_percentage(result.percentage),
        )
        for attempt, result, exam, course in recent_rows
    ]

    return StudentPerformanceRead(
        total_exams_attempted=total_attempted,
        total_exams_completed=total_completed,
        average_score=(
            _percentage(average_score)
            if average_score is not None
            else None
        ),
        highest_score=(
            _percentage(highest_score)
            if highest_score is not None
            else None
        ),
        lowest_score=(
            _percentage(lowest_score)
            if lowest_score is not None
            else None
        ),
        recent_performance=recent_performance,
        subject_performance=_load_subject_performance(session, student_id),
    )


# Return paginated attempt history while respecting result publication rules.
def list_student_exam_history(
    session: Session,
    student_id: UUID,
    page: int,
    page_size: int,
) -> StudentExamHistoryRead:
    release_due_exam_results(session)
    conditions = (ExamAttempt.student_id == student_id,)
    total = session.exec(
        select(func.count(ExamAttempt.id)).where(*conditions)
    ).one()
    rows = session.exec(
        select(ExamAttempt, Exam, Course, ExamResult)
        .join(Exam, Exam.id == ExamAttempt.exam_id)
        .join(Course, Course.id == Exam.course_id)
        .outerjoin(ExamResult, ExamResult.attempt_id == ExamAttempt.id)
        .where(*conditions)
        .order_by(
            ExamAttempt.started_at.desc(),
            ExamAttempt.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = []
    for attempt, exam, course, result in rows:
        visible = (
            result is not None
            and result.grading_status == "complete"
            and result.publication_status == "published"
        )
        items.append(
            StudentExamHistoryItemRead(
                attempt_id=attempt.id,
                exam_id=exam.id,
                exam_title=exam.title,
                course_id=course.id,
                subject=course.name,
                course_code=course.course_code,
                attempt_number=attempt.attempt_number,
                status=attempt.status,
                started_at=attempt.started_at,
                submitted_at=attempt.submitted_at,
                total_marks=attempt.max_score,
                obtained_marks=result.obtained_score if visible else None,
                percentage=result.percentage if visible else None,
                grading_status=(
                    result.grading_status
                    if result is not None
                    else attempt.grading_status
                ),
                publication_status=(
                    result.publication_status if result is not None else None
                ),
            )
        )
    return StudentExamHistoryRead(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


# Aggregate released question scores by course and topic.
def list_student_topic_performance(
    session: Session,
    student_id: UUID,
    page: int,
    page_size: int,
) -> StudentTopicPerformanceRead:
    release_due_exam_results(session)
    topic_name = func.coalesce(
        func.nullif(func.trim(AttemptQuestion.topic), ""),
        "Uncategorized",
    )
    topic_rows = (
        select(
            Course.id.label("course_id"),
            Course.name.label("subject"),
            Course.course_code.label("course_code"),
            topic_name.label("topic"),
            func.count(distinct(ExamAttempt.id)).label("attempts_count"),
            func.count(AttemptQuestion.id).label("questions_count"),
            func.sum(AttemptQuestion.marks).label("total_marks"),
            func.sum(func.coalesce(StudentAnswer.awarded_marks, 0)).label(
                "obtained_marks"
            ),
        )
        .join(Exam, Exam.course_id == Course.id)
        .join(ExamAttempt, ExamAttempt.exam_id == Exam.id)
        .join(ExamResult, ExamResult.attempt_id == ExamAttempt.id)
        .join(AttemptQuestion, AttemptQuestion.attempt_id == ExamAttempt.id)
        .outerjoin(
            StudentAnswer,
            StudentAnswer.attempt_question_id == AttemptQuestion.id,
        )
        .where(
            ExamAttempt.student_id == student_id,
            *_visible_result_filter(),
        )
        .group_by(Course.id, Course.name, Course.course_code, topic_name)
        .subquery()
    )
    total = session.exec(
        select(func.count()).select_from(topic_rows)
    ).one()
    rows = session.exec(
        select(
            topic_rows.c.course_id,
            topic_rows.c.subject,
            topic_rows.c.course_code,
            topic_rows.c.topic,
            topic_rows.c.attempts_count,
            topic_rows.c.questions_count,
            topic_rows.c.total_marks,
            topic_rows.c.obtained_marks,
        )
        .order_by(topic_rows.c.subject, topic_rows.c.topic, topic_rows.c.course_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = []
    for row in rows:
        total_marks = row.total_marks or 0
        obtained_marks = row.obtained_marks or 0
        average_score = (
            _percentage(
                Decimal(obtained_marks) * Decimal(100) / Decimal(total_marks)
            )
            if total_marks
            else Decimal("0.00")
        )
        items.append(
            StudentTopicPerformanceItemRead(
                course_id=row.course_id,
                subject=row.subject,
                course_code=row.course_code,
                topic=row.topic,
                attempts_count=row.attempts_count,
                questions_count=row.questions_count,
                total_marks=total_marks,
                obtained_marks=obtained_marks,
                average_score=average_score,
            )
        )
    return StudentTopicPerformanceRead(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )
