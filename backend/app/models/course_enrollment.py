# Import UUID helpers and timestamp column types.
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import Field

from backend.app.models.base import TimestampMixin


# Record a student's current or historical enrollment in a course.
class CourseEnrollment(TimestampMixin, table=True):
    __tablename__ = "course_enrollments"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "student_id",
            name="uq_course_enrollment_student",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    course_id: UUID = Field(
        foreign_key="courses.id",
        index=True,
        ondelete="CASCADE",
    )
    student_id: UUID = Field(
        foreign_key="users.id",
        index=True,
        ondelete="CASCADE",
    )
    enrolled_by: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        ondelete="SET NULL",
    )
    status: str = Field(default="active", max_length=20, index=True)
    enrolled_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_type=DateTime(timezone=True),
    )
    withdrawn_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
