# Import timezone-aware dates and precise scores for teacher result tests.
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

# Use an in-memory database for isolated grading and analytics tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

# Import models required for results, adjustments, and question performance.
from backend.app.models import (
    AttemptQuestion,
    Course,
    Exam,
    ExamAttempt,
    ExamResult,
    Question,
    ResultAdjustment,
    StudentAnswer,
    User,
)
from backend.app.schemas.teacher_results import TeacherResultAdjustmentRequest
from backend.app.services.teacher_result_service import (
    TeacherResultNotFoundError,
    TeacherResultStateError,
    adjust_exam_result,
    export_exam_results_csv,
    get_exam_analytics,
    get_student_exam_results,
    list_exam_results,
)


# Verify result views, analytics, CSV safety, and audited score corrections.
def test_teacher_results_analytics_export_and_adjustment():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="teacher-results@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Results Teacher",
        )
        other_teacher = User(
            email="other-teacher-results@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Teacher",
        )
        student = User(
            email="student-results@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="=2+2",
        )
        other_student = User(
            email="other-student-results@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
        )
        session.add_all([teacher, other_teacher, student, other_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="RES-101",
            name="Result Evaluation",
        )
        session.add(course)
        session.commit()
        exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Final Exam",
            duration_minutes=60,
            pass_mark=5,
            status="closed",
        )
        session.add(exam)
        session.commit()

        source_question = Question(
            created_by=teacher.id,
            question_text="Select the correct answer.",
            question_type="mcq",
            marks=10,
        )
        session.add(source_question)
        session.commit()

        first_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            grading_status="complete",
            max_score=10,
            started_at=now,
            expires_at=now + timedelta(hours=1),
            submitted_at=now + timedelta(minutes=30),
        )
        second_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=other_student.id,
            attempt_number=1,
            status="submitted",
            grading_status="complete",
            max_score=10,
            started_at=first_attempt.started_at,
            expires_at=first_attempt.expires_at,
            submitted_at=first_attempt.submitted_at,
        )
        pending_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=2,
            status="submitted",
            grading_status="pending",
            max_score=10,
            started_at=first_attempt.started_at,
            expires_at=first_attempt.expires_at,
            submitted_at=first_attempt.submitted_at,
        )
        session.add_all([first_attempt, second_attempt, pending_attempt])
        session.commit()

        first_result = ExamResult(
            attempt_id=first_attempt.id,
            exam_id=exam.id,
            student_id=student.id,
            max_score=10,
            obtained_score=8,
            percentage=Decimal("80.00"),
            passed=True,
            grading_status="complete",
            publication_status="published",
        )
        second_result = ExamResult(
            attempt_id=second_attempt.id,
            exam_id=exam.id,
            student_id=other_student.id,
            max_score=10,
            obtained_score=4,
            percentage=Decimal("40.00"),
            passed=False,
            grading_status="complete",
            publication_status="published",
        )
        pending_result = ExamResult(
            attempt_id=pending_attempt.id,
            exam_id=exam.id,
            student_id=student.id,
            max_score=10,
            obtained_score=3,
            percentage=Decimal("30.00"),
            grading_status="pending",
            publication_status="pending",
        )
        session.add_all([first_result, second_result, pending_result])
        session.commit()

        question_snapshots = [
            AttemptQuestion(
                attempt_id=first_attempt.id,
                source_question_id=source_question.id,
                question_text=source_question.question_text,
                question_type="mcq",
                position=1,
                marks=10,
            ),
            AttemptQuestion(
                attempt_id=second_attempt.id,
                source_question_id=source_question.id,
                question_text=source_question.question_text,
                question_type="mcq",
                position=1,
                marks=10,
            ),
            AttemptQuestion(
                attempt_id=pending_attempt.id,
                source_question_id=source_question.id,
                question_text=source_question.question_text,
                question_type="mcq",
                position=1,
                marks=10,
            ),
        ]
        session.add_all(question_snapshots)
        session.commit()
        session.add_all(
            [
                StudentAnswer(
                    attempt_question_id=question_snapshots[0].id,
                    grading_status="complete",
                    is_correct=True,
                    awarded_marks=8,
                ),
                StudentAnswer(
                    attempt_question_id=question_snapshots[1].id,
                    grading_status="complete",
                    is_correct=False,
                    awarded_marks=4,
                ),
                StudentAnswer(
                    attempt_question_id=question_snapshots[2].id,
                    grading_status="pending",
                    awarded_marks=None,
                ),
            ]
        )
        session.commit()

        results = list_exam_results(session, exam.id, page=1, page_size=20)
        assert results.total == 3
        student_results = get_student_exam_results(
            session,
            exam.id,
            student.id,
        )
        assert student_results is not None
        assert len(student_results.results) == 2
        assert get_student_exam_results(
            session,
            exam.id,
            other_teacher.id,
        ) is None

        analytics = get_exam_analytics(session, exam.id)
        assert analytics.total_attempts == 3
        assert analytics.total_results == 3
        assert analytics.completed_results == 2
        assert analytics.pending_grading_results == 1
        assert analytics.class_average == Decimal("60.00")
        assert analytics.highest_score == Decimal("80.00")
        assert analytics.lowest_score == Decimal("40.00")
        assert len(analytics.question_performance) == 1
        assert analytics.question_performance[0].attempts_graded == 2
        assert analytics.question_performance[0].total_marks_awarded == 12
        assert analytics.question_performance[0].score_percentage == Decimal(
            "60.00"
        )

        csv_export = export_exam_results_csv(session, exam.id)
        assert "student_name" in csv_export
        assert "'=2+2" in csv_export
        assert "pending" in csv_export

        adjustment_data = TeacherResultAdjustmentRequest(
            obtained_marks=3,
            reason="Corrected after review.",
        )
        adjusted = adjust_exam_result(
            session,
            first_result.id,
            teacher.id,
            adjustment_data.obtained_marks,
            adjustment_data.reason,
        )
        assert adjusted.result.obtained_marks == 3
        assert adjusted.result.percentage == Decimal("30.00")
        assert adjusted.result.passed is False
        assert adjusted.adjustment.previous_score == 8
        assert adjusted.adjustment.adjusted_score == 3
        assert adjusted.adjustment.adjusted_by == teacher.id
        assert len(session.exec(
            select(ResultAdjustment).where(
                ResultAdjustment.result_id == first_result.id
            )
        ).all()) == 1

        with pytest.raises(ValueError, match="cannot exceed"):
            adjust_exam_result(
                session,
                first_result.id,
                teacher.id,
                11,
                "Out of bounds.",
            )
        with pytest.raises(TeacherResultStateError):
            adjust_exam_result(
                session,
                pending_result.id,
                teacher.id,
                5,
                "Pending grading.",
            )
        with pytest.raises(TeacherResultNotFoundError):
            adjust_exam_result(
                session,
                first_result.id,
                other_teacher.id,
                5,
                "Not owned.",
            )

    engine.dispose()
