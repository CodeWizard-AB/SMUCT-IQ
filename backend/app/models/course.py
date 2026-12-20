# Import UUID helpers for course identifiers.
from uuid import UUID, uuid4

# Import text storage, uniqueness constraints, and SQLModel fields.
from sqlalchemy import Text, UniqueConstraint
from sqlmodel import Field

# Reuse the common timestamps on business records.
from backend.app.models.base import TimestampMixin


# Store courses owned and managed by teachers.
class Course(TimestampMixin, table=True):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint(
            "teacher_id",
            "course_code",
            name="uq_course_teacher_code",
        ),
    )

    # Identify the course and its owning teacher.
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    teacher_id: UUID = Field(foreign_key="users.id", index=True)

    # Store basic course details.
    course_code: str | None = Field(default=None, max_length=32)
    name: str = Field(max_length=150)
    description: str | None = Field(default=None, sa_type=Text)

    # Keep optional classification information for future exam workflows.
    educational_level: str | None = Field(default=None, max_length=100)
    academic_year: str | None = Field(default=None, max_length=30)

    # Allow teachers to deactivate a course without deleting it.
    is_active: bool = Field(default=True)