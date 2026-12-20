# Import UUID helpers and option-position constraints.
from uuid import UUID, uuid4

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


# Preserve an option snapshot and its answer key for server-side grading.
class AttemptQuestionOption(SQLModel, table=True):
    __tablename__ = "attempt_question_options"
    __table_args__ = (
        UniqueConstraint(
            "attempt_question_id",
            "position",
            name="uq_attempt_option_position",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    attempt_question_id: UUID = Field(
        foreign_key="attempt_questions.id",
        index=True,
        ondelete="CASCADE",
    )
    source_option_id: UUID | None = Field(
        default=None,
        foreign_key="question_options.id",
        ondelete="SET NULL",
    )
    option_text: str
    position: int = Field(ge=1)
    is_correct: bool = Field(default=False)
