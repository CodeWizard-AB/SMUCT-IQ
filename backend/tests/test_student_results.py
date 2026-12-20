# Import timezone-aware dates for result release scenarios.
from datetime import UTC, datetime, timedelta
from decimal import Decimal

# Use an in-memory database for isolated result service tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import models used to build completed attempts and answer snapshots.
from backend.app.models import (
    AttemptQuestion,
    AttemptQuestionOption,
    Course,
    Exam,
    ExamAttempt,
    StudentAnswer,
    User,
)
from backend.app.services.exam_result_service import (
    create_attempt_result,
    release_due_exam_results,
)
from backend.app.services.student_result_service import (
    get_attempt_result,
    get_student_result,
    list_student_results,
)


# Verify score withholding, answer release, grading, and student ownership.
def test_student_results_obey_grading_and_release_policies():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="results-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Results Teacher",
            is_verified=True,
        )
        student = User(
            email="results-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Results Student",
            is_verified=True,
        )
        other_student = User(
            email="results-other-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
            is_verified=True,
        )
        session.add_all([teacher, student, other_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="ER-101",
            name="Exam Results",
        )
        session.add(course)
        session.commit()

        after_close_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="After Close Results",
            duration_minutes=60,
            status="published",
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
            pass_mark=6,
            result_release_policy="after_close",
            show_correct_answers_after_release=True,
        )
        immediate_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Immediate Results",
            duration_minutes=30,
            status="published",
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
            pass_mark=4,
            result_release_policy="immediate",
            show_correct_answers_after_release=False,
        )
        manual_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Manual Grading",
            duration_minutes=30,
            status="published",
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
            result_release_policy="immediate",
            show_correct_answers_after_release=True,
        )
        session.add_all([after_close_exam, immediate_exam, manual_exam])
        session.commit()

        after_close_attempt = ExamAttempt(
            exam_id=after_close_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=10,
            started_at=now - timedelta(minutes=45),
            expires_at=now - timedelta(minutes=1),
            submitted_at=now - timedelta(minutes=20),
        )
        immediate_attempt = ExamAttempt(
            exam_id=immediate_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=5,
            started_at=now - timedelta(minutes=30),
            expires_at=now - timedelta(minutes=1),
            submitted_at=now - timedelta(minutes=10),
        )
        manual_attempt = ExamAttempt(
            exam_id=manual_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=5,
            started_at=now - timedelta(minutes=30),
            expires_at=now - timedelta(minutes=1),
            submitted_at=now - timedelta(minutes=5),
        )
        session.add_all(
            [after_close_attempt, immediate_attempt, manual_attempt]
        )
        session.commit()

        correct_question = AttemptQuestion(
            attempt_id=after_close_attempt.id,
            question_text="Which option is correct?",
            question_type="mcq",
            explanation="The first option is the correct choice.",
            position=1,
            marks=5,
        )
        incorrect_question = AttemptQuestion(
            attempt_id=after_close_attempt.id,
            question_text="Which option is also correct?",
            question_type="mcq",
            explanation="The second option is the correct choice.",
            position=2,
            marks=5,
        )
        immediate_question = AttemptQuestion(
            attempt_id=immediate_attempt.id,
            question_text="Choose the correct option.",
            question_type="mcq",
            explanation="This feedback is not released.",
            position=1,
            marks=5,
        )
        manual_question = AttemptQuestion(
            attempt_id=manual_attempt.id,
            question_text="Explain the transaction.",
            question_type="short_answer",
            correct_answer="A unit of database work.",
            explanation="A transaction is a unit of work.",
            position=1,
            marks=5,
        )
        session.add_all(
            [
                correct_question,
                incorrect_question,
                immediate_question,
                manual_question,
            ]
        )
        session.commit()

        correct_option = AttemptQuestionOption(
            attempt_question_id=correct_question.id,
            option_text="Correct choice",
            position=1,
            is_correct=True,
        )
        incorrect_option = AttemptQuestionOption(
            attempt_question_id=correct_question.id,
            option_text="Wrong choice",
            position=2,
        )
        incorrect_selected_option = AttemptQuestionOption(
            attempt_question_id=incorrect_question.id,
            option_text="Wrong choice",
            position=1,
        )
        actual_correct_option = AttemptQuestionOption(
            attempt_question_id=incorrect_question.id,
            option_text="Correct choice",
            position=2,
            is_correct=True,
        )
        immediate_correct_option = AttemptQuestionOption(
            attempt_question_id=immediate_question.id,
            option_text="Immediate answer",
            position=1,
            is_correct=True,
        )
        session.add_all(
            [
                correct_option,
                incorrect_option,
                incorrect_selected_option,
                actual_correct_option,
                immediate_correct_option,
            ]
        )
        session.commit()
        session.add_all(
            [
                StudentAnswer(
                    attempt_question_id=correct_question.id,
                    selected_option_id=correct_option.id,
                    grading_status="pending",
                    answered_at=now - timedelta(minutes=25),
                ),
                StudentAnswer(
                    attempt_question_id=incorrect_question.id,
                    selected_option_id=incorrect_selected_option.id,
                    grading_status="pending",
                    answered_at=now - timedelta(minutes=24),
                ),
                StudentAnswer(
                    attempt_question_id=immediate_question.id,
                    selected_option_id=immediate_correct_option.id,
                    grading_status="pending",
                    answered_at=now - timedelta(minutes=8),
                ),
                StudentAnswer(
                    attempt_question_id=manual_question.id,
                    answer_text="A set of database operations.",
                    grading_status="pending",
                    answered_at=now - timedelta(minutes=4),
                ),
            ]
        )
        session.commit()

        after_close_result = create_attempt_result(
            session,
            after_close_attempt,
            now,
        )
        immediate_result = create_attempt_result(
            session,
            immediate_attempt,
            now,
        )
        manual_result = create_attempt_result(
            session,
            manual_attempt,
            now,
        )
        session.commit()

        assert after_close_result.grading_status == "complete"
        assert after_close_result.publication_status == "pending"
        assert after_close_result.obtained_score == 5
        assert after_close_result.percentage == Decimal("50.00")
        assert after_close_result.passed is False
        assert immediate_result.publication_status == "published"
        assert manual_result.grading_status == "pending"
        assert manual_result.publication_status == "pending"

        pending_detail = get_student_result(
            session,
            student.id,
            after_close_result.id,
        )
        assert pending_detail is not None
        assert pending_detail.obtained_marks is None
        assert pending_detail.percentage is None
        assert pending_detail.answer_review_available is False
        assert pending_detail.questions == []

        assert release_due_exam_results(session) == 0
        active_attempt = ExamAttempt(
            exam_id=after_close_exam.id,
            student_id=other_student.id,
            attempt_number=1,
            status="in_progress",
            max_score=10,
            started_at=now - timedelta(minutes=10),
            expires_at=now + timedelta(minutes=10),
        )
        session.add(active_attempt)
        session.commit()
        after_close_exam.status = "closed"
        after_close_exam.closed_at = now
        session.add(after_close_exam)
        session.commit()
        assert release_due_exam_results(session) == 0
        active_attempt.status = "timed_out"
        active_attempt.submitted_at = now
        session.add(active_attempt)
        session.commit()
        assert release_due_exam_results(session) == 1

        released_detail = get_student_result(
            session,
            student.id,
            after_close_result.id,
        )
        assert released_detail is not None
        assert released_detail.obtained_marks == 5
        assert released_detail.total_marks == 10
        assert released_detail.percentage == Decimal("50.00")
        assert released_detail.passed is False
        assert released_detail.answer_review_available is True
        assert released_detail.questions[0].is_correct is True
        assert released_detail.questions[0].correct_answer == "Correct choice"
        assert released_detail.questions[1].is_correct is False
        assert released_detail.questions[1].correct_answer == "Correct choice"
        assert released_detail.questions[0].explanation == (
            "The first option is the correct choice."
        )

        immediate_detail = get_student_result(
            session,
            student.id,
            immediate_result.id,
        )
        assert immediate_detail is not None
        assert immediate_detail.obtained_marks == 5
        assert immediate_detail.answer_review_available is False
        assert immediate_detail.questions == []
        assert get_student_result(
            session,
            other_student.id,
            after_close_result.id,
        ) is None
        assert get_attempt_result(
            session,
            student.id,
            after_close_attempt.id,
        ) is not None

        results = list_student_results(
            session,
            student.id,
            page=1,
            page_size=20,
        )
        assert results.total == 3
        assert all(
            result.obtained_marks is not None
            for result in results.items
            if result.publication_status == "published"
        )

    engine.dispose()
