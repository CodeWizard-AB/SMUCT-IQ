# Import timezone-aware dates for exam windows and completed attempts.
from datetime import UTC, datetime, timedelta

# Use an in-memory database for isolated student exam tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

# Import models required for course access, exams, and attempts.
from backend.app.models import (
    Course,
    CourseEnrollment,
    Exam,
    ExamAttempt,
    ExamQuestion,
    Question,
    User,
)
from backend.app.services.student_exam_service import (
    get_available_student_exam,
    list_available_student_exams,
    list_completed_student_exams,
)


# Verify all-course exam discovery and student-scoped attempt history.
def test_student_exam_views_are_available_without_course_enrollment():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    now = datetime.now(UTC)
    with Session(engine) as session:
        teacher = User(
            email="student-exams-teacher@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Exam Teacher",
            is_verified=True,
        )
        student = User(
            email="student-exams-user@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Exam Student",
            is_verified=True,
        )
        other_student = User(
            email="other-student-exams@example.edu",
            password_hash="not-a-real-password-hash",
            full_name="Other Student",
            is_verified=True,
        )
        session.add_all([teacher, student, other_student])
        session.commit()

        course = Course(
            teacher_id=teacher.id,
            course_code="SE-101",
            name="Student Exam Course",
        )
        other_course = Course(
            teacher_id=teacher.id,
            course_code="SE-102",
            name="Unenrolled Course",
        )
        session.add_all([course, other_course])
        session.commit()
        session.add(
            CourseEnrollment(
                course_id=course.id,
                student_id=student.id,
                enrolled_by=teacher.id,
            )
        )

        question = Question(
            created_by=teacher.id,
            question_text="What is a database transaction?",
            question_type="short_answer",
            marks=5,
            correct_answer="A unit of work performed as a whole.",
        )
        session.add(question)
        session.commit()

        active_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Active Databases",
            description="An active exam.",
            duration_minutes=60,
            instructions="Answer all questions.",
            status="published",
            starts_at=now - timedelta(minutes=30),
            ends_at=now + timedelta(hours=1),
        )
        upcoming_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Upcoming Systems",
            duration_minutes=45,
            instructions="Read each question carefully.",
            status="scheduled",
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
        )
        exhausted_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Already Attempted",
            duration_minutes=30,
            status="published",
            starts_at=now - timedelta(minutes=10),
            ends_at=now + timedelta(hours=1),
            max_attempts=1,
        )
        completed_exam = Exam(
            teacher_id=teacher.id,
            course_id=course.id,
            title="Completed Databases",
            duration_minutes=30,
            instructions="Historical instructions.",
            status="closed",
            starts_at=now - timedelta(days=3),
            ends_at=now - timedelta(days=2),
        )
        unenrolled_exam = Exam(
            teacher_id=teacher.id,
            course_id=other_course.id,
            title="Private Course Exam",
            duration_minutes=30,
            status="published",
            starts_at=now + timedelta(hours=2),
            ends_at=now + timedelta(hours=3),
        )
        session.add_all(
            [
                active_exam,
                upcoming_exam,
                exhausted_exam,
                completed_exam,
                unenrolled_exam,
            ]
        )
        session.commit()
        session.add_all(
            [
                ExamQuestion(
                    exam_id=active_exam.id,
                    question_id=question.id,
                    position=1,
                    marks=7,
                ),
                ExamQuestion(
                    exam_id=upcoming_exam.id,
                    question_id=question.id,
                    position=1,
                    marks=5,
                ),
                ExamQuestion(
                    exam_id=completed_exam.id,
                    question_id=question.id,
                    position=1,
                    marks=5,
                ),
            ]
        )
        exhausted_attempt = ExamAttempt(
            exam_id=exhausted_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=5,
            expires_at=now - timedelta(minutes=1),
            submitted_at=now - timedelta(minutes=1),
        )
        older_completed_attempt = ExamAttempt(
            exam_id=completed_exam.id,
            student_id=student.id,
            attempt_number=1,
            status="submitted",
            max_score=5,
            expires_at=now - timedelta(days=2),
            submitted_at=now - timedelta(days=2),
        )
        latest_completed_attempt = ExamAttempt(
            exam_id=completed_exam.id,
            student_id=student.id,
            attempt_number=2,
            status="timed_out",
            max_score=5,
            expires_at=now - timedelta(days=1),
            submitted_at=now - timedelta(days=1),
        )
        other_student_attempt = ExamAttempt(
            exam_id=completed_exam.id,
            student_id=other_student.id,
            attempt_number=1,
            status="submitted",
            max_score=5,
            expires_at=now - timedelta(days=1),
            submitted_at=now - timedelta(days=1),
        )
        session.add_all(
            [
                exhausted_attempt,
                older_completed_attempt,
                latest_completed_attempt,
                other_student_attempt,
            ]
        )
        session.commit()

        all_available = list_available_student_exams(
            session,
            student.id,
            search=None,
            availability=None,
            page=1,
            page_size=20,
        )
        assert all_available.total == 3
        assert {exam.title for exam in all_available.items} == {
            "Active Databases",
            "Upcoming Systems",
            "Private Course Exam",
        }

        active_only = list_available_student_exams(
            session,
            student.id,
            search="databases",
            availability="active",
            page=1,
            page_size=20,
        )
        assert active_only.total == 1
        active = active_only.items[0]
        assert active.teacher_name == "Exam Teacher"
        assert active.teacher_email == "student-exams-teacher@example.edu"
        assert active.instructions == "Answer all questions."
        assert active.total_marks == 7
        assert active.duration_minutes == 60
        assert active.availability == "active"

        upcoming = list_available_student_exams(
            session,
            student.id,
            search=None,
            availability="upcoming",
            page=1,
            page_size=20,
        )
        assert [exam.title for exam in upcoming.items] == [
            "Private Course Exam",
            "Upcoming Systems",
        ]

        detail = get_available_student_exam(session, student.id, active_exam.id)
        assert detail is not None
        assert detail.starts_at == active_exam.starts_at
        unenrolled_detail = get_available_student_exam(
            session,
            student.id,
            unenrolled_exam.id,
        )
        assert unenrolled_detail is not None

        completed = list_completed_student_exams(
            session,
            student.id,
            search=None,
            page=1,
            page_size=20,
        )
        assert completed.total == 2
        completed_record = next(
            exam for exam in completed.items if exam.exam_id == completed_exam.id
        )
        assert completed_record.attempt_id == latest_completed_attempt.id
        assert completed_record.attempt_status == "timed_out"
        assert completed_record.attempt_number == 2
        assert completed_record.total_marks == 5

        searched_completed = list_completed_student_exams(
            session,
            student.id,
            search="completed databases",
            page=1,
            page_size=20,
        )
        assert searched_completed.total == 1

    engine.dispose()
