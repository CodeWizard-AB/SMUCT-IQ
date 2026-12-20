# Import timezone-aware dates and exact decimals for performance assertions.
from datetime import UTC, datetime, timedelta
from decimal import Decimal

# Use an in-memory database for isolated student performance tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import models required for course attempts, results, and answer snapshots.
from backend.app.models import (
    AttemptQuestion,
    Course,
    Exam,
    ExamAttempt,
    ExamResult,
    StudentAnswer,
    User,
)
from backend.app.services.student_performance_service import (
    get_student_performance,
    list_student_exam_history,
    list_student_topic_performance,
)


# Verify score release, history, subject aggregates, and topic aggregates.
def test_student_performance_uses_only_released_scores():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="performance-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Performance Teacher",
        )
        student = User(
            email="performance-student@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Performance Student",
        )
        other_student = User(
            email="performance-other@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
        )
        session.add_all([teacher, student, other_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="CS-101",
            name="Computer Science",
        )
        session.add(course)
        session.commit()

        exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Database Midterm",
            duration_minutes=60,
            status="closed",
        )
        session.add(exam)
        session.commit()

        visible_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            grading_status="complete",
            max_score=20,
            started_at=now - timedelta(days=3),
            expires_at=now - timedelta(days=3, minutes=-60),
            submitted_at=now - timedelta(days=3, minutes=-30),
        )
        pending_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=2,
            status="submitted",
            grading_status="complete",
            max_score=10,
            started_at=now - timedelta(days=2),
            expires_at=now - timedelta(days=2, minutes=-60),
            submitted_at=now - timedelta(days=2, minutes=-30),
        )
        active_attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student.id,
            attempt_number=3,
            status="in_progress",
            max_score=10,
            started_at=now - timedelta(hours=1),
            expires_at=now + timedelta(hours=1),
        )
        session.add_all([visible_attempt, pending_attempt, active_attempt])
        session.commit()

        visible_result = ExamResult(
            attempt_id=visible_attempt.id,
            exam_id=exam.id,
            student_id=student.id,
            max_score=20,
            obtained_score=12,
            percentage=Decimal("60.00"),
            grading_status="complete",
            publication_status="published",
            calculated_at=now - timedelta(days=3),
            published_at=now - timedelta(days=2),
        )
        pending_result = ExamResult(
            attempt_id=pending_attempt.id,
            exam_id=exam.id,
            student_id=student.id,
            max_score=10,
            obtained_score=9,
            percentage=Decimal("90.00"),
            grading_status="complete",
            publication_status="pending",
            calculated_at=now - timedelta(days=2),
        )
        session.add_all([visible_result, pending_result])
        session.commit()

        normalization_question = AttemptQuestion(
            attempt_id=visible_attempt.id,
            question_text="Normalize a relation.",
            question_type="short_answer",
            topic="Normalization",
            position=1,
            marks=10,
        )
        sql_question = AttemptQuestion(
            attempt_id=visible_attempt.id,
            question_text="Describe a join.",
            question_type="short_answer",
            topic="SQL",
            position=2,
            marks=10,
        )
        hidden_question = AttemptQuestion(
            attempt_id=pending_attempt.id,
            question_text="Hidden question.",
            question_type="short_answer",
            topic="Hidden Topic",
            position=1,
            marks=10,
        )
        session.add_all(
            [normalization_question, sql_question, hidden_question]
        )
        session.commit()
        session.add_all(
            [
                StudentAnswer(
                    attempt_question_id=normalization_question.id,
                    answer_text="A normalized relation.",
                    grading_status="complete",
                    awarded_marks=5,
                ),
                StudentAnswer(
                    attempt_question_id=sql_question.id,
                    answer_text="A join combines rows.",
                    grading_status="complete",
                    awarded_marks=7,
                ),
                StudentAnswer(
                    attempt_question_id=hidden_question.id,
                    answer_text="Not released.",
                    grading_status="complete",
                    awarded_marks=9,
                ),
            ]
        )
        session.commit()

        overview = get_student_performance(session, student.id)
        assert overview.total_exams_attempted == 3
        assert overview.total_exams_completed == 2
        assert overview.average_score == Decimal("60.00")
        assert overview.highest_score == Decimal("60.00")
        assert overview.lowest_score == Decimal("60.00")
        assert len(overview.recent_performance) == 1
        assert overview.recent_performance[0].percentage == Decimal("60.00")
        assert overview.subject_performance[0].subject == "Computer Science"
        assert overview.subject_performance[0].exams_completed == 1

        history = list_student_exam_history(
            session,
            student.id,
            page=1,
            page_size=20,
        )
        assert history.total == 3
        visible_history_item = next(
            item for item in history.items if item.attempt_id == visible_attempt.id
        )
        pending_history_item = next(
            item for item in history.items if item.attempt_id == pending_attempt.id
        )
        active_history_item = next(
            item for item in history.items if item.attempt_id == active_attempt.id
        )
        assert visible_history_item.obtained_marks == 12
        assert visible_history_item.percentage == Decimal("60.00")
        assert pending_history_item.obtained_marks is None
        assert pending_history_item.percentage is None
        assert active_history_item.obtained_marks is None

        topic_performance = list_student_topic_performance(
            session,
            student.id,
            page=1,
            page_size=20,
        )
        assert topic_performance.total == 2
        topic_items = {item.topic: item for item in topic_performance.items}
        assert set(topic_items) == {"Normalization", "SQL"}
        assert topic_items["Normalization"].obtained_marks == 5
        assert topic_items["Normalization"].average_score == Decimal("50.00")
        assert topic_items["SQL"].obtained_marks == 7
        assert topic_items["SQL"].average_score == Decimal("70.00")

        empty_overview = get_student_performance(session, other_student.id)
        assert empty_overview.total_exams_attempted == 0
        assert empty_overview.total_exams_completed == 0
        assert empty_overview.average_score is None
        assert empty_overview.recent_performance == []

    engine.dispose()
