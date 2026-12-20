# Import CSV tools, precise rounding, and identifiers for result operations.
import csv
from decimal import ROUND_HALF_UP, Decimal
from io import StringIO
from uuid import UUID

# Import query helpers and SQLModel database tools.
from sqlalchemy import func
from sqlmodel import Session, select

# Import attempt snapshots, exam, results, adjustments, and student answers.
from backend.app.models.attempt_question import AttemptQuestion
from backend.app.models.exam import Exam
from backend.app.models.exam_attempt import ExamAttempt
from backend.app.models.exam_result import ExamResult
from backend.app.models.result_adjustment import ResultAdjustment
from backend.app.models.student_answer import StudentAnswer
from backend.app.models.user import User

# Import teacher-facing result response schemas.
from backend.app.schemas.teacher_results import (
    TeacherExamAnalyticsRead,
    TeacherExamResultRead,
    TeacherExamResultsListRead,
    TeacherQuestionPerformanceRead,
    TeacherResultAdjustmentRead,
    TeacherResultAdjustmentResponse,
    TeacherStudentExamResultsRead,
)


# Raise when a result cannot be found under the teacher's ownership.
class TeacherResultNotFoundError(LookupError):
    pass


# Raise when an incomplete result cannot be safely adjusted.
class TeacherResultStateError(ValueError):
    pass


# Round percentage calculations consistently to two decimal places.
def _percentage(obtained_marks: int, total_marks: int) -> Decimal:
    if total_marks == 0:
        return Decimal("0.00")
    return (
        Decimal(obtained_marks)
        * Decimal(100)
        / Decimal(total_marks)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# Build the shared teacher-visible result representation.
def _build_result_read(
    result: ExamResult,
    attempt: ExamAttempt,
    student: User,
) -> TeacherExamResultRead:
    return TeacherExamResultRead(
        result_id=result.id,
        attempt_id=attempt.id,
        student_id=student.id,
        student_name=student.full_name,
        student_email=student.email,
        attempt_number=attempt.attempt_number,
        submitted_at=attempt.submitted_at,
        total_marks=result.max_score,
        obtained_marks=result.obtained_score,
        percentage=(
            result.percentage
            if result.grading_status == "complete"
            else None
        ),
        passed=result.passed,
        grading_status=result.grading_status,
        publication_status=result.publication_status,
        published_at=result.published_at,
    )


# List teacher-visible results for one exam with pagination.
def list_exam_results(
    session: Session,
    exam_id: UUID,
    page: int,
    page_size: int,
) -> TeacherExamResultsListRead:
    total = session.exec(
        select(func.count(ExamResult.id)).where(
            ExamResult.exam_id == exam_id
        )
    ).one()
    rows = session.exec(
        select(ExamResult, ExamAttempt, User)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(User, User.id == ExamResult.student_id)
        .where(ExamResult.exam_id == exam_id)
        .order_by(
            ExamAttempt.submitted_at.desc(),
            ExamAttempt.started_at.desc(),
            ExamResult.id,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return TeacherExamResultsListRead(
        items=[
            _build_result_read(result, attempt, student)
            for result, attempt, student in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


# Return all attempt results for one student in a teacher-owned exam.
def get_student_exam_results(
    session: Session,
    exam_id: UUID,
    student_id: UUID,
) -> TeacherStudentExamResultsRead | None:
    rows = session.exec(
        select(ExamResult, ExamAttempt, User)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(User, User.id == ExamResult.student_id)
        .where(
            ExamResult.exam_id == exam_id,
            ExamResult.student_id == student_id,
        )
        .order_by(
            ExamAttempt.attempt_number.desc(),
            ExamAttempt.submitted_at.desc(),
        )
    ).all()
    if not rows:
        return None
    student = rows[0][2]
    return TeacherStudentExamResultsRead(
        student_id=student.id,
        student_name=student.full_name,
        student_email=student.email,
        results=[
            _build_result_read(result, attempt, result_student)
            for result, attempt, result_student in rows
        ],
    )


# Calculate class scores and question-wise performance from completed results.
def get_exam_analytics(
    session: Session,
    exam_id: UUID,
) -> TeacherExamAnalyticsRead:
    results = session.exec(
        select(ExamResult).where(ExamResult.exam_id == exam_id)
    ).all()
    completed_results = [
        result
        for result in results
        if result.grading_status == "complete"
    ]
    percentages = [result.percentage for result in completed_results]
    average_score = (
        (
            sum(percentages, Decimal("0"))
            / Decimal(len(percentages))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if percentages
        else None
    )
    highest_score = max(percentages) if percentages else None
    lowest_score = min(percentages) if percentages else None
    attempts_total = session.exec(
        select(func.count(ExamAttempt.id)).where(
            ExamAttempt.exam_id == exam_id
        )
    ).one()

    graded_rows = session.exec(
        select(AttemptQuestion, StudentAnswer)
        .join(ExamAttempt, ExamAttempt.id == AttemptQuestion.attempt_id)
        .join(ExamResult, ExamResult.attempt_id == ExamAttempt.id)
        .join(
            StudentAnswer,
            StudentAnswer.attempt_question_id == AttemptQuestion.id,
        )
        .where(
            ExamAttempt.exam_id == exam_id,
            ExamResult.grading_status == "complete",
            StudentAnswer.grading_status == "complete",
        )
        .order_by(AttemptQuestion.position)
    ).all()
    question_groups: dict[
        tuple[UUID | None, str, int],
        dict[str, int],
    ] = {}
    for question, answer in graded_rows:
        key = (
            question.source_question_id,
            question.question_text,
            question.position,
        )
        group = question_groups.setdefault(
            key,
            {
                "attempts_graded": 0,
                "correct_answers": 0,
                "correctness_known_count": 0,
                "total_marks_awarded": 0,
                "total_marks_available": 0,
            },
        )
        group["attempts_graded"] += 1
        group["total_marks_awarded"] += answer.awarded_marks or 0
        group["total_marks_available"] += question.marks
        if answer.is_correct is not None:
            group["correctness_known_count"] += 1
            group["correct_answers"] += int(answer.is_correct)

    question_performance = []
    for (question_id, question_text, position), group in question_groups.items():
        question_performance.append(
            TeacherQuestionPerformanceRead(
                question_id=question_id,
                question_text=question_text,
                position=position,
                attempts_graded=group["attempts_graded"],
                correct_answers=group["correct_answers"],
                correctness_known_count=group["correctness_known_count"],
                total_marks_awarded=group["total_marks_awarded"],
                total_marks_available=group["total_marks_available"],
                score_percentage=_percentage(
                    group["total_marks_awarded"],
                    group["total_marks_available"],
                ),
            )
        )
    question_performance.sort(key=lambda question: question.position)
    return TeacherExamAnalyticsRead(
        exam_id=exam_id,
        total_attempts=attempts_total,
        total_results=len(results),
        completed_results=len(completed_results),
        pending_grading_results=len(results) - len(completed_results),
        class_average=average_score,
        highest_score=highest_score,
        lowest_score=lowest_score,
        question_performance=question_performance,
    )


# Prevent spreadsheet formula execution for user-controlled CSV text values.
def _safe_csv_value(value: object) -> object:
    if not isinstance(value, str):
        return value
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


# Export every result for an exam, including grading and release states.
def export_exam_results_csv(
    session: Session,
    exam_id: UUID,
) -> str:
    rows = session.exec(
        select(ExamResult, ExamAttempt, User)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(User, User.id == ExamResult.student_id)
        .where(ExamResult.exam_id == exam_id)
        .order_by(
            ExamAttempt.submitted_at,
            ExamAttempt.started_at,
            ExamResult.id,
        )
    ).all()
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "student_id",
            "student_name",
            "student_email",
            "attempt_id",
            "attempt_number",
            "submitted_at",
            "obtained_marks",
            "total_marks",
            "percentage",
            "passed",
            "grading_status",
            "publication_status",
        ]
    )
    for result, attempt, student in rows:
        writer.writerow(
            [
                str(student.id),
                _safe_csv_value(student.full_name),
                _safe_csv_value(student.email),
                str(attempt.id),
                attempt.attempt_number,
                attempt.submitted_at.isoformat()
                if attempt.submitted_at is not None
                else "",
                result.obtained_score,
                result.max_score,
                str(result.percentage)
                if result.grading_status == "complete"
                else "",
                result.passed
                if result.grading_status == "complete"
                else "",
                result.grading_status,
                result.publication_status,
            ]
        )
    return output.getvalue()


# Update a completed score and persist the required adjustment audit record.
def adjust_exam_result(
    session: Session,
    result_id: UUID,
    teacher_id: UUID,
    obtained_marks: int,
    reason: str,
) -> TeacherResultAdjustmentResponse:
    row = session.exec(
        select(ExamResult, Exam, ExamAttempt, User)
        .join(Exam, Exam.id == ExamResult.exam_id)
        .join(ExamAttempt, ExamAttempt.id == ExamResult.attempt_id)
        .join(User, User.id == ExamResult.student_id)
        .where(
            ExamResult.id == result_id,
            Exam.teacher_id == teacher_id,
        )
        .with_for_update()
    ).first()
    if row is None:
        raise TeacherResultNotFoundError("Result not found.")
    result, exam, attempt, student = row
    if result.grading_status != "complete":
        raise TeacherResultStateError(
            "A result cannot be adjusted until grading is complete."
        )
    if obtained_marks > result.max_score:
        raise ValueError("obtained_marks cannot exceed the exam total.")

    previous_score = result.obtained_score
    result.obtained_score = obtained_marks
    result.percentage = _percentage(obtained_marks, result.max_score)
    result.passed = (
        obtained_marks >= exam.pass_mark
        if exam.pass_mark is not None
        else None
    )
    adjustment = ResultAdjustment(
        result_id=result.id,
        adjusted_by=teacher_id,
        previous_score=previous_score,
        adjusted_score=obtained_marks,
        reason=reason,
    )
    session.add_all([result, adjustment])
    session.commit()
    session.refresh(result)
    session.refresh(adjustment)
    return TeacherResultAdjustmentResponse(
        result=_build_result_read(result, attempt, student),
        adjustment=TeacherResultAdjustmentRead(
            id=adjustment.id,
            result_id=adjustment.result_id,
            adjusted_by=adjustment.adjusted_by,
            previous_score=adjustment.previous_score,
            adjusted_score=adjustment.adjusted_score,
            reason=adjustment.reason,
            adjusted_at=adjustment.adjusted_at,
        ),
    )
