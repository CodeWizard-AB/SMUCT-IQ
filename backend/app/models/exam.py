# Import datetime and UUID types for exam fields.
from datetime import datetime
from uuid import UUID, uuid4

# Import timezone-aware datetime and text column types.
from sqlalchemy import DateTime, Text
from sqlmodel import Field

# Reuse the standard business-record timestamps.
from backend.app.models.base import TimestampMixin


# Store teacher-created examinations and their publication lifecycle.
class Exam(TimestampMixin, table=True):
    __tablename__ = "exams"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    teacher_id: UUID = Field(foreign_key="users.id", index=True)
    course_id: UUID = Field(foreign_key="courses.id", index=True)

    title: str = Field(max_length=200)
    description: str | None = Field(default=None, sa_type=Text)
    duration_minutes: int = Field(ge=1, le=600)
    instructions: str | None = Field(default=None, sa_type=Text)
    pass_mark: int | None = Field(default=None, ge=0)
    max_attempts: int | None = Field(default=1, ge=1, le=50)
    result_release_policy: str = Field(default="after_close", max_length=20)
    show_correct_answers_after_release: bool = Field(default=False)
    shuffle_questions: bool = Field(default=False)
    shuffle_options: bool = Field(default=False)

    status: str = Field(default="draft", max_length=20, index=True)
    starts_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    ends_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    published_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    closed_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    archived_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
