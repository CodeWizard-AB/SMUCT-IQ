# Import database result and question review models.
from uuid import UUID

from sqlalchemy import func
from sqlmodel import Session, select

# Import attempt snapshots and result-related records.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.attempt_question_option import AttemptQuestionOption
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_result import ExamResult
from backend.app.models.student_answer import StudentAnswer

# Import result response schemas.
from backend.app.schemas.student_results import (
    StudentResultDetailRead,
    StudentResultListRead,
    StudentResultOptionRead,
    StudentResultQuestionRead,
    StudentResultSummaryRead,
)

# Import result release logic used by student result queries.
from backend.app.services.exam_result_service import release_due_exam_results


# Return whether student-facing score data can be disclosed.
def _result_is_visible(result: ExamResult) -> bool:
    return (
        result.grading_status == "complete"
        and result.publication_status == "published"
    )


# Build the score-safe summary for one result and its attempt.
def _build_summary(
    result: ExamResult,
    attempt: ExamAttempt,
    exam: Exam,
) -> StudentResultSummaryRead:
    visible = _result_is_visible(result)
    return StudentResultSummaryRead(
        result_id=result.id,
        attempt_id=attempt.id,
        exam_id=exam.id,
        exam_title=exam.title,
        submitted_at=attempt.submitted_at,
        total_marks=result.max_score,
        obtained_marks=result.obtained_score if visible else None,
        percentage=result.percentage if visible else None,
        passed=result.passed if visible else None,
        grading_status=result.grading_status,
        publication_status=result.publication_status,
        published_at=result.published_at,
    )


# Load a result only when it belongs to the authenticated student.
def _get_student_result(
    session: Session,
    student_id: UUID,
    result_id: UUID,
) -> tuple[ExamResult, ExamAttempt, Exam] | None:
    row = session.exec(
        select(ExamResult, ExamAttempt, Exam)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(Exam, Exam.id == ExamResult.exam_id)
        .where(
            ExamResult.id == result_id,
            ExamResult.student_id == student_id,
            ExamAttempt.student_id == student_id,
        )
    ).first()
    return row


# List a student's results, including pending publication and grading states.
def list_student_results(
    session: Session,
    student_id: UUID,
    page: int,
    page_size: int,
) -> StudentResultListRead:
    release_due_exam_results(session)
    rows_statement = (
        select(ExamResult, ExamAttempt, Exam)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(Exam, Exam.id == ExamResult.exam_id)
        .where(
            ExamResult.student_id == student_id,
            ExamAttempt.student_id == student_id,
        )
        .order_by(
            func.coalesce(
                ExamAttempt.submitted_at,
                ExamAttempt.started_at,
            ).desc()
        )
    )
    total = session.exec(
        select(func.count(ExamResult.id)).where(
            ExamResult.student_id == student_id
        )
    ).one()
    rows = session.exec(
        rows_statement.offset((page - 1) * page_size).limit(page_size)
    ).all()
    return StudentResultListRead(
        items=[
            _build_summary(result, attempt, exam)
            for result, attempt, exam in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


# Return a result with question review only after both release gates pass.
def get_student_result(
    session: Session,
    student_id: UUID,
    result_id: UUID,
) -> StudentResultDetailRead | None:
    release_due_exam_results(session)
    record = _get_student_result(session, student_id, result_id)
    if record is None:
        return None
    result, attempt, exam = record
    answer_review_available = (
        _result_is_visible(result)
        and exam.show_correct_answers_after_release
    )
    questions: list[StudentResultQuestionRead] = []
    if answer_review_available:
        questions = _build_question_review(session, attempt.id)
    return StudentResultDetailRead(
        **_build_summary(result, attempt, exam).model_dump(),
        answer_review_available=answer_review_available,
        questions=questions,
    )


# Return result details by attempt while enforcing student ownership.
def get_attempt_result(
    session: Session,
    student_id: UUID,
    attempt_id: UUID,
) -> StudentResultDetailRead | None:
    result = session.exec(
        select(ExamResult).where(
            ExamResult.attempt_id == attempt_id,
            ExamResult.student_id == student_id,
        )
    ).first()
    if result is None:
        return None
    return get_student_result(session, student_id, result.id)


# Build the answer review for a released attempt.
def _build_question_review(
    session: Session,
    attempt_id: UUID,
) -> list[StudentResultQuestionRead]:
    questions = session.exec(
        select(AttemptQuestion)
        .where(AttemptQuestion.attempt_id == attempt_id)
        .order_by(AttemptQuestion.position)
    ).all()
    question_ids = [question.id for question in questions]
    if not question_ids:
        return []

    options = session.exec(
        select(AttemptQuestionOption)
        .where(AttemptQuestionOption.attempt_question_id.in_(question_ids))
        .order_by(
            AttemptQuestionOption.attempt_question_id,
            AttemptQuestionOption.position,
        )
    ).all()
    options_by_question: dict[UUID, list[AttemptQuestionOption]] = {}
    for option in options:
        options_by_question.setdefault(
            option.attempt_question_id,
            [],
        ).append(option)
    answers_by_question = {
        answer.attempt_question_id: answer
        for answer in session.exec(
            select(StudentAnswer).where(
                StudentAnswer.attempt_question_id.in_(question_ids)
            )
        ).all()
    }

    review: list[StudentResultQuestionRead] = []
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
        correct_option = next(
            (option for option in question_options if option.is_correct),
            None,
        )
        student_answer = (
            selected_option.option_text
            if selected_option is not None
            else answer.answer_text if answer is not None else None
        )
        correct_answer = (
            correct_option.option_text
            if correct_option is not None
            else question.correct_answer
        )
        review.append(
            StudentResultQuestionRead(
                question_id=question.id,
                position=question.position,
                question_text=question.question_text,
                question_type=question.question_type,
                marks=question.marks,
                student_answer=student_answer,
                correct_answer=correct_answer,
                is_correct=answer.is_correct if answer is not None else False,
                awarded_marks=(
                    answer.awarded_marks if answer is not None else 0
                ),
                explanation=question.explanation,
                options=[
                    StudentResultOptionRead(
                        id=option.id,
                        position=option.position,
                        option_text=option.option_text,
                        is_selected=(
                            selected_option is not None
                            and option.id == selected_option.id
                        ),
                        is_correct=option.is_correct,
                    )
                    for option in question_options
                ],
            )
        )
    return review
