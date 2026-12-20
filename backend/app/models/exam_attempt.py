# Import timezone-aware timestamps, constraints, and UUID helpers.
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import Field

from backend.app.models.base import TimestampMixin


# Store one student's numbered attempt and the server-calculated deadline.
class ExamAttempt(TimestampMixin, table=True):
    __tablename__ = "exam_attempts"
    __table_args__ = (
        UniqueConstraint(
            "exam_id",
            "student_id",
            "attempt_number",
            name="uq_exam_attempt_number",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    exam_id: UUID = Field(foreign_key="exams.id", index=True)
    student_id: UUID = Field(foreign_key="users.id", index=True)
    course_enrollment_id: UUID | None = Field(
        default=None,
        foreign_key="course_enrollments.id",
        index=True,
        ondelete="SET NULL",
    )
    attempt_number: int = Field(default=1, ge=1)
    status: str = Field(default="in_progress", max_length=20, index=True)
    grading_status: str = Field(default="pending", max_length=20, index=True)
    max_score: int = Field(ge=0)
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_type=DateTime(timezone=True),
    )
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    submitted_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    time_spent_seconds: int | None = Field(default=None, ge=0)
