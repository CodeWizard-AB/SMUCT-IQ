# Import Decimal rounding and identifiers for monitoring aggregates.
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

# Import SQL aggregate helpers and database query tools.
from sqlalchemy import case, func
from sqlmodel import Session, select

# Import models for enrolled students, attempts, answers, and snapshots.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.attempt_question_option import AttemptQuestionOption
from backend.app.models.course_enrollment import CourseEnrollment
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.student_answer import StudentAnswer
from backend.app.models.user import User

# Import response schemas for teacher monitoring endpoints.
from backend.app.schemas.exam_monitoring import (
    TeacherAttemptOptionRead,
    TeacherAttemptQuestionRead,
    TeacherExamAttemptDetailRead,
    TeacherExamAttemptListRead,
    TeacherExamAttemptRead,
    TeacherExamParticipantListRead,
    TeacherExamParticipantRead,
    TeacherExamStatisticsRead,
)


# Convert a ratio to a percentage rounded to two decimal places.
def _percentage(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    value = (
        Decimal(numerator)
        * Decimal(100)
        / Decimal(denominator)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(value)


# Build the shared attempt view used by list and detail responses.
def _build_attempt_read(
    attempt: ExamAttempt,
    student: User,
) -> TeacherExamAttemptRead:
    return TeacherExamAttemptRead(
        attempt_id=attempt.id,
        exam_id=attempt.exam_id,
        student_id=student.id,
        student_name=student.full_name,
        student_email=student.email,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        grading_status=attempt.grading_status,
        started_at=attempt.started_at,
        expires_at=attempt.expires_at,
        submitted_at=attempt.submitted_at,
        time_spent_seconds=attempt.time_spent_seconds,
        total_marks=attempt.max_score,
    )


# List teacher-visible attempts for one exam with optional status filtering.
def list_exam_attempts(
    session: Session,
    exam_id: UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> TeacherExamAttemptListRead:
    conditions = [ExamAttempt.exam_id == exam_id]
    if status_filter is not None:
        conditions.append(ExamAttempt.status == status_filter)
    total = session.exec(
        select(func.count(ExamAttempt.id)).where(*conditions)
    ).one()
    rows = session.exec(
        select(ExamAttempt, User)
        .join(User, User.id == ExamAttempt.student_id)
        .where(*conditions)
        .order_by(
            ExamAttempt.started_at.desc(),
            ExamAttempt.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return TeacherExamAttemptListRead(
        items=[
            _build_attempt_read(attempt, student)
            for attempt, student in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


# Return a teacher-visible attempt with question, answer, and grading detail.
def get_exam_attempt_detail(
    session: Session,
    exam_id: UUID,
    attempt_id: UUID,
) -> TeacherExamAttemptDetailRead | None:
    row = session.exec(
        select(ExamAttempt, User).join(
            User,
            User.id == ExamAttempt.student_id,
        ).where(
            ExamAttempt.id == attempt_id,
            ExamAttempt.exam_id == exam_id,
        )
    ).first()
    if row is None:
        return None
    attempt, student = row
    questions = session.exec(
        select(AttemptQuestion)
        .where(AttemptQuestion.attempt_id == attempt.id)
        .order_by(AttemptQuestion.position)
    ).all()
    question_ids = [question.id for question in questions]
    options = (
        session.exec(
            select(AttemptQuestionOption)
            .where(
                AttemptQuestionOption.attempt_question_id.in_(question_ids)
            )
            .order_by(
                AttemptQuestionOption.attempt_question_id,
                AttemptQuestionOption.position,
            )
        ).all()
        if question_ids
        else []
    )
    options_by_question: dict[UUID, list[AttemptQuestionOption]] = {}
    for option in options:
        options_by_question.setdefault(
            option.attempt_question_id,
            [],
        ).append(option)
    answers_by_question = {
        answer.attempt_question_id: answer
        for answer in (
            session.exec(
                select(StudentAnswer).where(
                    StudentAnswer.attempt_question_id.in_(question_ids)
                )
            ).all()
            if question_ids
            else []
        )
    }

    question_reads = []
    for question in questions:
        question_options = options_by_question.get(question.id, [])
        answer = answers_by_question.get(question.id)
        selected_option = next(
            (
                option
                for option in question_options
                if answer is not None
                and option.id == answer.selected_option_id
            ),
            None,
        )
        question_reads.append(
            TeacherAttemptQuestionRead(
                question_id=question.id,
                source_question_id=question.source_question_id,
                position=question.position,
                question_text=question.question_text,
                question_type=question.question_type,
                topic=question.topic,
                difficulty=question.difficulty,
                marks=question.marks,
                correct_answer=question.correct_answer,
                explanation=question.explanation,
                answer_text=answer.answer_text if answer else None,
                selected_option_id=(
                    answer.selected_option_id if answer else None
                ),
                selected_option_text=(
                    selected_option.option_text
                    if selected_option is not None
                    else None
                ),
                answered_at=answer.answered_at if answer else None,
                is_correct=answer.is_correct if answer else None,
                awarded_marks=answer.awarded_marks if answer else None,
                grading_status=(
                    answer.grading_status if answer else "unanswered"
                ),
                feedback=answer.feedback if answer else None,
                options=[
                    TeacherAttemptOptionRead(
                        id=option.id,
                        position=option.position,
                        option_text=option.option_text,
                        is_correct=option.is_correct,
                    )
                    for option in question_options
                ],
            )
        )
    return TeacherExamAttemptDetailRead(
        **_build_attempt_read(attempt, student).model_dump(),
        questions=question_reads,
    )


# List active course enrollments and their attempt summaries for an exam.
def list_exam_participants(
    session: Session,
    exam_id: UUID,
    course_id: UUID,
    page: int,
    page_size: int,
) -> TeacherExamParticipantListRead:
    conditions = (
        CourseEnrollment.course_id == course_id,
        CourseEnrollment.status == "active",
    )
    total = session.exec(
        select(func.count(CourseEnrollment.id)).where(*conditions)
    ).one()
    enrollment_rows = session.exec(
        select(CourseEnrollment, User)
        .join(User, User.id == CourseEnrollment.student_id)
        .where(*conditions)
        .order_by(User.full_name, User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    student_ids = [student.id for _, student in enrollment_rows]
    attempts_by_student: dict[UUID, list[ExamAttempt]] = {}
    if student_ids:
        attempts = session.exec(
            select(ExamAttempt)
            .where(
                ExamAttempt.exam_id == exam_id,
                ExamAttempt.student_id.in_(student_ids),
            )
            .order_by(ExamAttempt.started_at.desc(), ExamAttempt.id.desc())
        ).all()
        for attempt in attempts:
            attempts_by_student.setdefault(
                attempt.student_id,
                [],
            ).append(attempt)

    items = []
    for enrollment, student in enrollment_rows:
        student_attempts = attempts_by_student.get(student.id, [])
        latest_attempt = student_attempts[0] if student_attempts else None
        latest_submitted_attempt = max(
            (
                attempt
                for attempt in student_attempts
                if attempt.submitted_at is not None
            ),
            key=lambda attempt: attempt.submitted_at,
            default=None,
        )
        items.append(
            TeacherExamParticipantRead(
                student_id=student.id,
                student_name=student.full_name,
                student_email=student.email,
                enrollment_status=enrollment.status,
                enrolled_at=enrollment.enrolled_at,
                has_attempted=bool(student_attempts),
                attempt_count=len(student_attempts),
                latest_attempt_id=(
                    latest_attempt.id if latest_attempt is not None else None
                ),
                latest_attempt_status=(
                    latest_attempt.status
                    if latest_attempt is not None
                    else None
                ),
                latest_attempt_started_at=(
                    latest_attempt.started_at
                    if latest_attempt is not None
                    else None
                ),
                latest_submission_at=(
                    latest_submitted_attempt.submitted_at
                    if latest_submitted_attempt is not None
                    else None
                ),
            )
        )
    return TeacherExamParticipantListRead(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


# Calculate exam participation and completion counts for active enrollees.
def get_exam_statistics(
    session: Session,
    exam_id: UUID,
    course_id: UUID,
) -> TeacherExamStatisticsRead:
    total_enrolled = session.exec(
        select(func.count(CourseEnrollment.id)).where(
            CourseEnrollment.course_id == course_id,
            CourseEnrollment.status == "active",
        )
    ).one()
    attempted_students = session.exec(
        select(func.count(func.distinct(CourseEnrollment.student_id)))
        .join(
            ExamAttempt,
            ExamAttempt.student_id == CourseEnrollment.student_id,
        )
        .where(
            CourseEnrollment.course_id == course_id,
            CourseEnrollment.status == "active",
            ExamAttempt.exam_id == exam_id,
        )
    ).one()
    completed_students = session.exec(
        select(func.count(func.distinct(CourseEnrollment.student_id)))
        .join(
            ExamAttempt,
            ExamAttempt.student_id == CourseEnrollment.student_id,
        )
        .where(
            CourseEnrollment.course_id == course_id,
            CourseEnrollment.status == "active",
            ExamAttempt.exam_id == exam_id,
            ExamAttempt.status.in_(("submitted", "timed_out")),
        )
    ).one()
    attempt_counts = session.exec(
        select(
            func.count(ExamAttempt.id),
            func.sum(
                case(
                    (ExamAttempt.status == "in_progress", 1),
                    else_=0,
                )
            ),
            func.sum(
                case((ExamAttempt.status == "submitted", 1), else_=0)
            ),
            func.sum(
                case((ExamAttempt.status == "timed_out", 1), else_=0)
            ),
        ).where(ExamAttempt.exam_id == exam_id)
    ).one()
    total_attempts, in_progress, submitted, timed_out = (
        int(value or 0) for value in attempt_counts
    )
    return TeacherExamStatisticsRead(
        exam_id=exam_id,
        total_enrolled_students=total_enrolled,
        students_attempted=attempted_students,
        students_not_attempted=max(total_enrolled - attempted_students, 0),
        students_completed=completed_students,
        participation_percentage=_percentage(
            attempted_students,
            total_enrolled,
        ),
        completion_percentage=_percentage(
            completed_students,
            total_enrolled,
        ),
        total_attempts=total_attempts,
        in_progress_attempts=in_progress,
        submitted_attempts=submitted,
        timed_out_attempts=timed_out,
        completed_attempts=submitted + timed_out,
    )
