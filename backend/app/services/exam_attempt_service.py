# Import secure shuffling and UTC-aware timing utilities.
from datetime import UTC, datetime, timedelta
from math import ceil
from secrets import SystemRandom
from uuid import UUID

# Import aggregates and database query tools.
from sqlalchemy import func
from sqlmodel import Session, select

# Import exam, question, and attempt snapshot models.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.attempt_question_option import AttemptQuestionOption
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.question import Question
from backend.app.models.question_option import QuestionOption
from backend.app.models.student_answer import StudentAnswer

# Import request and response schemas for attempt operations.
from backend.app.schemas.exam_attempt import (
    AttemptAnswerRead,
    AttemptOptionRead,
    AttemptQuestionRead,
    ExamAttemptRead,
    SaveAttemptAnswerRequest,
)
from backend.app.services.exam_result_service import create_attempt_result


# Raise when the attempt is not owned by the current student or does not exist.
class AttemptNotFoundError(LookupError):
    pass


# Raise when the student cannot start the requested examination.
class AttemptUnavailableError(RuntimeError):
    pass


# Raise when an attempt cannot be changed in its current state.
class AttemptStateError(RuntimeError):
    pass


# Raise when an answer does not match the attempt question's answer format.
class InvalidAttemptAnswer(ValueError):
    pass


# Treat database timestamps without timezone information as UTC.
def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# Finalize an in-progress attempt at its server-controlled deadline.
def _finalize_attempt(
    attempt: ExamAttempt,
    submitted_at: datetime,
    timed_out: bool,
) -> None:
    started_at = _as_utc(attempt.started_at)
    expires_at = _as_utc(attempt.expires_at)
    elapsed_seconds = max(
        0,
        int((min(submitted_at, expires_at) - started_at).total_seconds()),
    )
    attempt.status = "timed_out" if timed_out else "submitted"
    attempt.submitted_at = submitted_at
    attempt.time_spent_seconds = elapsed_seconds


# Retrieve an attempt only for its owning student, optionally locking the row.
def _get_owned_attempt(
    session: Session,
    attempt_id: UUID,
    student_id: UUID,
    lock: bool = False,
) -> ExamAttempt:
    statement = select(ExamAttempt).where(
        ExamAttempt.id == attempt_id,
        ExamAttempt.student_id == student_id,
    )
    if lock:
        statement = statement.with_for_update()
    attempt = session.exec(statement).first()
    if attempt is None:
        raise AttemptNotFoundError("Attempt not found.")
    return attempt


# Load answer rows for each question snapshot in one query.
def _load_answers(
    session: Session,
    attempt_question_ids: list[UUID],
) -> dict[UUID, StudentAnswer]:
    if not attempt_question_ids:
        return {}
    return {
        answer.attempt_question_id: answer
        for answer in session.exec(
            select(StudentAnswer).where(
                StudentAnswer.attempt_question_id.in_(attempt_question_ids)
            )
        ).all()
    }


# Build the safe attempt response without exposing answer keys or grading.
def _build_attempt_read(
    session: Session,
    attempt: ExamAttempt,
    now: datetime,
) -> ExamAttemptRead:
    exam = session.get(Exam, attempt.exam_id)
    if exam is None:
        raise AttemptNotFoundError("Attempt not found.")

    question_snapshots = session.exec(
        select(AttemptQuestion)
        .where(AttemptQuestion.attempt_id == attempt.id)
        .order_by(AttemptQuestion.position)
    ).all()
    question_ids = [question.id for question in question_snapshots]
    option_rows = (
        session.exec(
            select(AttemptQuestionOption)
            .where(AttemptQuestionOption.attempt_question_id.in_(question_ids))
            .order_by(
                AttemptQuestionOption.attempt_question_id,
                AttemptQuestionOption.position,
            )
        ).all()
        if question_ids
        else []
    )
    options_by_question: dict[UUID, list[AttemptQuestionOption]] = {}
    for option in option_rows:
        options_by_question.setdefault(option.attempt_question_id, []).append(
            option
        )
    answers_by_question = _load_answers(session, question_ids)

    questions = []
    for question in question_snapshots:
        answer = answers_by_question.get(question.id)
        answered = bool(
            answer
            and (
                answer.selected_option_id is not None
                or (answer.answer_text and answer.answer_text.strip())
            )
        )
        questions.append(
            AttemptQuestionRead(
                question_id=question.id,
                position=question.position,
                question_text=question.question_text,
                question_type=question.question_type,
                marks=question.marks,
                options=[
                    AttemptOptionRead(
                        id=option.id,
                        position=option.position,
                        option_text=option.option_text,
                    )
                    for option in options_by_question.get(question.id, [])
                ],
                answered=answered,
                selected_option_id=(
                    answer.selected_option_id if answer else None
                ),
                answer_text=answer.answer_text if answer else None,
                answered_at=answer.answered_at if answer else None,
            )
        )

    remaining_seconds = 0
    if attempt.status == "in_progress":
        remaining_seconds = max(
            0,
            ceil((_as_utc(attempt.expires_at) - now).total_seconds()),
        )
    return ExamAttemptRead(
        id=attempt.id,
        exam_id=attempt.exam_id,
        exam_title=exam.title,
        instructions=exam.instructions,
        status=attempt.status,
        started_at=attempt.started_at,
        expires_at=attempt.expires_at,
        submitted_at=attempt.submitted_at,
        remaining_seconds=remaining_seconds,
        max_score=attempt.max_score,
        questions=questions,
    )


# Expire and commit an attempt before returning it to the client.
def _read_attempt(
    session: Session,
    attempt: ExamAttempt,
) -> ExamAttemptRead:
    now = datetime.now(UTC)
    if (
        attempt.status == "in_progress"
        and _as_utc(attempt.expires_at) <= now
    ):
        _finalize_attempt(attempt, now, timed_out=True)
        session.add(attempt)
        create_attempt_result(session, attempt, now)
        session.commit()
        session.refresh(attempt)
    return _build_attempt_read(session, attempt, datetime.now(UTC))


# Start or resume a student attempt and freeze its question and option content.
def start_exam_attempt(
    session: Session,
    exam_id: UUID,
    student_id: UUID,
) -> tuple[ExamAttemptRead, bool]:
    exam = session.exec(
        select(Exam).where(Exam.id == exam_id).with_for_update()
    ).first()
    if exam is None:
        raise AttemptNotFoundError("Exam not found.")

    now = datetime.now(UTC)
    existing_attempt = session.exec(
        select(ExamAttempt)
        .where(
            ExamAttempt.exam_id == exam_id,
            ExamAttempt.student_id == student_id,
            ExamAttempt.status == "in_progress",
        )
        .with_for_update()
    ).first()
    if existing_attempt is not None:
        if _as_utc(existing_attempt.expires_at) > now:
            return _read_attempt(session, existing_attempt), False
        _finalize_attempt(existing_attempt, now, timed_out=True)
        session.add(existing_attempt)
        create_attempt_result(session, existing_attempt, now)
        session.commit()
        raise AttemptUnavailableError(
            "The previous attempt expired. Start a new attempt to continue."
        )

    course = session.get(Course, exam.course_id)
    # Temporarily disabled: restore enrollment lookup and validation to require it.
    # enrollment = session.exec(
    #     select(CourseEnrollment)
    #     .where(
    #         CourseEnrollment.course_id == exam.course_id,
    #         CourseEnrollment.student_id == student_id,
    #         CourseEnrollment.status == "active",
    #     )
    #     .with_for_update()
    # ).first()
    if course is None or not course.is_active:
        raise AttemptUnavailableError("This exam is not available.")
    # if enrollment is None:
    #     raise AttemptUnavailableError(
    #         "An active course enrollment is required to start this exam."
    #     )
    if exam.status not in {"scheduled", "published"}:
        raise AttemptUnavailableError("This exam is not available.")
    starts_at = _as_utc(exam.starts_at) if exam.starts_at else None
    ends_at = _as_utc(exam.ends_at) if exam.ends_at else None
    if starts_at is not None and starts_at > now:
        raise AttemptUnavailableError("This exam has not started yet.")
    if ends_at is not None and ends_at <= now:
        raise AttemptUnavailableError("This exam has ended.")

    attempt_count = session.exec(
        select(func.count(ExamAttempt.id)).where(
            ExamAttempt.exam_id == exam_id,
            ExamAttempt.student_id == student_id,
            ExamAttempt.status != "cancelled",
        )
    ).one()
    if (
        exam.max_attempts is not None
        and attempt_count >= exam.max_attempts
    ):
        raise AttemptUnavailableError("The maximum number of attempts was reached.")
    latest_attempt_number = session.exec(
        select(func.max(ExamAttempt.attempt_number)).where(
            ExamAttempt.exam_id == exam_id,
            ExamAttempt.student_id == student_id,
        )
    ).one()
    attempt_number = (latest_attempt_number or 0) + 1

    exam_questions = session.exec(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.position)
    ).all()
    if not exam_questions:
        raise AttemptUnavailableError("This exam does not contain any questions.")
    source_question_ids = [item.question_id for item in exam_questions]
    source_questions = {
        question.id: question
        for question in session.exec(
            select(Question).where(Question.id.in_(source_question_ids))
        ).all()
    }
    source_options = session.exec(
        select(QuestionOption)
        .where(QuestionOption.question_id.in_(source_question_ids))
        .order_by(QuestionOption.question_id, QuestionOption.position)
    ).all()
    options_by_source_question: dict[UUID, list[QuestionOption]] = {}
    for option in source_options:
        options_by_source_question.setdefault(option.question_id, []).append(
            option
        )

    snapshot_specs = []
    for exam_question in exam_questions:
        question = source_questions.get(exam_question.question_id)
        if question is None:
            raise AttemptUnavailableError(
                "This exam contains a question that is no longer available."
            )
        options = options_by_source_question.get(question.id, [])
        if question.question_type in {"mcq", "true_false"}:
            if len(options) < 2 or sum(option.is_correct for option in options) != 1:
                raise AttemptUnavailableError(
                    "This exam contains an invalid question configuration."
                )
            if question.question_type == "true_false" and len(options) != 2:
                raise AttemptUnavailableError(
                    "This exam contains an invalid true/false question."
                )
        elif question.question_type == "short_answer":
            if options:
                raise AttemptUnavailableError(
                    "This exam contains an invalid short-answer question."
                )
        else:
            raise AttemptUnavailableError(
                "This exam contains an unsupported question type."
            )
        snapshot_specs.append((exam_question, question, list(options)))

    randomizer = SystemRandom()
    if exam.shuffle_questions:
        randomizer.shuffle(snapshot_specs)

    expires_at = now + timedelta(minutes=exam.duration_minutes)
    if ends_at is not None:
        expires_at = min(expires_at, ends_at)
    attempt = ExamAttempt(
        exam_id=exam.id,
        student_id=student_id,
        course_enrollment_id=None,
        attempt_number=attempt_number,
        status="in_progress",
        max_score=sum(item.marks for item in exam_questions),
        started_at=now,
        expires_at=expires_at,
    )
    session.add(attempt)
    session.flush()

    for position, (exam_question, question, options) in enumerate(
        snapshot_specs,
        start=1,
    ):
        snapshot = AttemptQuestion(
            attempt_id=attempt.id,
            source_question_id=question.id,
            question_text=question.question_text,
            question_type=question.question_type,
            difficulty=question.difficulty,
            topic=question.topic,
            explanation=question.explanation,
            correct_answer=question.correct_answer,
            position=position,
            marks=exam_question.marks,
        )
        session.add(snapshot)
        if exam.shuffle_options and question.question_type != "short_answer":
            randomizer.shuffle(options)
        for option_position, option in enumerate(options, start=1):
            session.add(
                AttemptQuestionOption(
                    attempt_question_id=snapshot.id,
                    source_option_id=option.id,
                    option_text=option.option_text,
                    position=option_position,
                    is_correct=option.is_correct,
                )
            )

    session.commit()
    session.refresh(attempt)
    return _build_attempt_read(session, attempt, datetime.now(UTC)), True


# Read an attempt and automatically mark it timed out after its deadline.
def get_exam_attempt(
    session: Session,
    attempt_id: UUID,
    student_id: UUID,
) -> ExamAttemptRead:
    attempt = _get_owned_attempt(
        session,
        attempt_id,
        student_id,
        lock=True,
    )
    return _read_attempt(session, attempt)


# Save or clear one response while the attempt remains in progress.
def save_attempt_answer(
    session: Session,
    attempt_id: UUID,
    question_id: UUID,
    student_id: UUID,
    data: SaveAttemptAnswerRequest,
) -> AttemptAnswerRead:
    attempt = _get_owned_attempt(
        session,
        attempt_id,
        student_id,
        lock=True,
    )
    now = datetime.now(UTC)
    if (
        attempt.status == "in_progress"
        and _as_utc(attempt.expires_at) <= now
    ):
        _finalize_attempt(attempt, now, timed_out=True)
        session.add(attempt)
        create_attempt_result(session, attempt, now)
        session.commit()
        raise AttemptStateError("The attempt expired and was submitted.")
    if attempt.status != "in_progress":
        raise AttemptStateError("Answers cannot be changed after submission.")

    question = session.exec(
        select(AttemptQuestion).where(
            AttemptQuestion.id == question_id,
            AttemptQuestion.attempt_id == attempt.id,
        )
    ).first()
    if question is None:
        raise AttemptNotFoundError("Question not found in this attempt.")
    if question.question_type in {"mcq", "true_false"}:
        if data.answer_text is not None:
            raise InvalidAttemptAnswer(
                "Select an option for this question."
            )
        if data.selected_option_id is not None:
            option = session.exec(
                select(AttemptQuestionOption).where(
                    AttemptQuestionOption.id == data.selected_option_id,
                    AttemptQuestionOption.attempt_question_id == question.id,
                )
            ).first()
            if option is None:
                raise InvalidAttemptAnswer(
                    "The selected option does not belong to this question."
                )
    elif question.question_type == "short_answer":
        if data.selected_option_id is not None:
            raise InvalidAttemptAnswer(
                "Enter text for this short-answer question."
            )
    else:
        raise InvalidAttemptAnswer("This question type is not supported.")

    answer_text = data.answer_text
    if answer_text is not None and not answer_text.strip():
        answer_text = None
    answered = data.selected_option_id is not None or answer_text is not None
    answer = session.exec(
        select(StudentAnswer)
        .where(StudentAnswer.attempt_question_id == question.id)
        .with_for_update()
    ).first()
    if answer is None:
        if not answered:
            return AttemptAnswerRead(
                question_id=question.id,
                answered=False,
                selected_option_id=None,
                answer_text=None,
                answered_at=None,
            )
        answer = StudentAnswer(attempt_question_id=question.id)

    answer.selected_option_id = data.selected_option_id
    answer.answer_text = answer_text
    answer.grading_status = "pending" if answered else "unanswered"
    answer.is_correct = None
    answer.awarded_marks = None
    answer.feedback = None
    answer.answered_at = now if answered else None
    answer.graded_by = None
    answer.graded_at = None
    session.add(answer)
    session.commit()
    session.refresh(answer)
    return AttemptAnswerRead(
        question_id=question.id,
        answered=answered,
        selected_option_id=answer.selected_option_id,
        answer_text=answer.answer_text,
        answered_at=answer.answered_at,
    )


# Return an answer-state entry for each question, including unanswered ones.
def get_attempt_answers(
    session: Session,
    attempt_id: UUID,
    student_id: UUID,
) -> list[AttemptAnswerRead]:
    attempt_read = get_exam_attempt(session, attempt_id, student_id)
    return [
        AttemptAnswerRead(
            question_id=question.question_id,
            answered=question.answered,
            selected_option_id=question.selected_option_id,
            answer_text=question.answer_text,
            answered_at=question.answered_at,
        )
        for question in attempt_read.questions
    ]


# Submit an attempt once, or mark it timed out when its deadline has passed.
def submit_exam_attempt(
    session: Session,
    attempt_id: UUID,
    student_id: UUID,
) -> ExamAttemptRead:
    attempt = _get_owned_attempt(
        session,
        attempt_id,
        student_id,
        lock=True,
    )
    if attempt.status in {"submitted", "timed_out"}:
        create_attempt_result(session, attempt, datetime.now(UTC))
        session.commit()
        session.refresh(attempt)
        return _build_attempt_read(session, attempt, datetime.now(UTC))
    if attempt.status != "in_progress":
        raise AttemptStateError("This attempt cannot be submitted.")
    now = datetime.now(UTC)
    timed_out = _as_utc(attempt.expires_at) <= now
    _finalize_attempt(attempt, now, timed_out=timed_out)
    session.add(attempt)
    create_attempt_result(session, attempt, now)
    session.commit()
    session.refresh(attempt)
    return _build_attempt_read(session, attempt, datetime.now(UTC))


# Automatically time out all attempts whose server deadline has passed.
def synchronize_expired_attempts(session: Session) -> int:
    now = datetime.now(UTC)
    expired_attempts = session.exec(
        select(ExamAttempt)
        .where(
            ExamAttempt.status == "in_progress",
            ExamAttempt.expires_at <= now,
        )
        .with_for_update(skip_locked=True)
    ).all()
    for attempt in expired_attempts:
        _finalize_attempt(attempt, now, timed_out=True)
        session.add(attempt)
        create_attempt_result(session, attempt, now)
    if expired_attempts:
        session.commit()
    return len(expired_attempts)
