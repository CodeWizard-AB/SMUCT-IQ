# Import UTC timestamps and decimal rounding for score calculation.
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

# Import database query and lock tools.
from sqlalchemy import func
from sqlmodel import Session, select

# Import attempt snapshots, answers, and result models.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.attempt_question_option import AttemptQuestionOption
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_result import ExamResult
from backend.app.models.student_answer import StudentAnswer


# Treat database timestamps without timezone information as UTC.
def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# Check whether an after-close result has reached its release point.
def _exam_is_closed(session: Session, exam: Exam, now: datetime) -> bool:
    has_closed = (
        exam.closed_at is not None
        or exam.status == "closed"
        or (
            exam.ends_at is not None
            and _as_utc(exam.ends_at) <= now
        )
    )
    if not has_closed:
        return False
    active_attempt_count = session.exec(
        select(func.count(ExamAttempt.id)).where(
            ExamAttempt.exam_id == exam.id,
            ExamAttempt.status == "in_progress",
        )
    ).one()
    return active_attempt_count == 0


# Publish a fully graded result when its teacher-selected policy permits it.
def _publish_if_ready(
    session: Session,
    result: ExamResult,
    exam: Exam,
    now: datetime,
) -> bool:
    if (
        result.grading_status != "complete"
        or result.publication_status == "published"
    ):
        return False
    release_allowed = (
        exam.result_release_policy == "immediate"
        or (
            exam.result_release_policy == "after_close"
            and _exam_is_closed(session, exam, now)
        )
    )
    if not release_allowed:
        return False
    result.publication_status = "published"
    result.published_at = now
    return True


# Grade objective answers and create one result for a finalized attempt.
def create_attempt_result(
    session: Session,
    attempt: ExamAttempt,
    now: datetime | None = None,
) -> ExamResult:
    current_time = now or datetime.now(UTC)
    exam = session.get(Exam, attempt.exam_id)
    if exam is None:
        raise LookupError("Exam not found for this attempt.")

    result = session.exec(
        select(ExamResult)
        .where(ExamResult.attempt_id == attempt.id)
        .with_for_update()
    ).first()
    if result is not None:
        _publish_if_ready(session, result, exam, current_time)
        attempt.grading_status = result.grading_status
        session.add_all([attempt, result])
        return result

    questions = session.exec(
        select(AttemptQuestion)
        .where(AttemptQuestion.attempt_id == attempt.id)
        .order_by(AttemptQuestion.position)
    ).all()
    question_ids = [question.id for question in questions]
    options = (
        session.exec(
            select(AttemptQuestionOption).where(
                AttemptQuestionOption.attempt_question_id.in_(question_ids)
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

    has_pending_manual_grading = False
    obtained_marks = 0
    for question in questions:
        answer = answers_by_question.get(question.id)
        if answer is None:
            answer = StudentAnswer(attempt_question_id=question.id)
            answers_by_question[question.id] = answer

        if question.question_type in {"mcq", "true_false"}:
            selected_option = next(
                (
                    option
                    for option in options_by_question.get(question.id, [])
                    if option.id == answer.selected_option_id
                ),
                None,
            )
            answer.is_correct = bool(
                selected_option and selected_option.is_correct
            )
            answer.awarded_marks = question.marks if answer.is_correct else 0
            answer.grading_status = "complete"
            answer.graded_at = current_time
        elif answer.answer_text and answer.answer_text.strip():
            answer.is_correct = None
            answer.awarded_marks = None
            answer.grading_status = "pending"
            answer.graded_at = None
            has_pending_manual_grading = True
        else:
            answer.is_correct = False
            answer.awarded_marks = 0
            answer.grading_status = "complete"
            answer.graded_at = current_time

        if answer.awarded_marks is not None:
            obtained_marks += answer.awarded_marks
        session.add(answer)

    grading_status = (
        "pending" if has_pending_manual_grading else "complete"
    )
    if attempt.max_score:
        percentage = (
            Decimal(obtained_marks)
            * Decimal("100")
            / Decimal(attempt.max_score)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        percentage = Decimal("0.00")
    passed = (
        obtained_marks >= exam.pass_mark
        if grading_status == "complete" and exam.pass_mark is not None
        else None
    )
    result = ExamResult(
        attempt_id=attempt.id,
        exam_id=attempt.exam_id,
        student_id=attempt.student_id,
        max_score=attempt.max_score,
        obtained_score=obtained_marks,
        percentage=percentage,
        passed=passed,
        grading_status=grading_status,
        publication_status="pending",
        calculated_at=current_time,
    )
    _publish_if_ready(session, result, exam, current_time)
    attempt.grading_status = grading_status
    session.add_all([attempt, result])
    return result


# Release all completed results whose exam policy is now satisfied.
def release_due_exam_results(
    session: Session,
    exam_id: UUID | None = None,
) -> int:
    statement = (
        select(ExamResult, Exam)
        .join(Exam, Exam.id == ExamResult.exam_id)
        .where(
            ExamResult.grading_status == "complete",
            ExamResult.publication_status == "pending",
        )
        .with_for_update(skip_locked=True)
    )
    if exam_id is not None:
        statement = statement.where(Exam.id == exam_id)

    now = datetime.now(UTC)
    released = 0
    for result, exam in session.exec(statement).all():
        if _publish_if_ready(session, result, exam, now):
            session.add(result)
            released += 1
    if released:
        session.commit()
    return released
