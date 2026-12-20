# Import answer timestamps, text storage, and UUID helpers.
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Text
from sqlmodel import Field

from backend.app.models.base import TimestampMixin


# Keep one current answer and grading record for each attempt question.
class StudentAnswer(TimestampMixin, table=True):
    __tablename__ = "student_answers"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    attempt_question_id: UUID = Field(
        foreign_key="attempt_questions.id",
        unique=True,
        index=True,
        ondelete="CASCADE",
    )
    selected_option_id: UUID | None = Field(
        default=None,
        foreign_key="attempt_question_options.id",
        ondelete="SET NULL",
    )
    answer_text: str | None = Field(default=None, sa_type=Text)
    grading_status: str = Field(default="unanswered", max_length=20, index=True)
    is_correct: bool | None = Field(default=None)
    awarded_marks: int | None = Field(default=None, ge=0, le=100)
    feedback: str | None = Field(default=None, sa_type=Text)
    answered_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    graded_by: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        ondelete="SET NULL",
    )
    graded_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
