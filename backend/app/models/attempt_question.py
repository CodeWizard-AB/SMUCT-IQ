# Import UUID helpers, text types, and snapshot ordering constraints.
from uuid import UUID, uuid4

from sqlalchemy import Text, UniqueConstraint
from sqlmodel import Field, SQLModel


# Preserve the exact question content and answer key shown in an attempt.
class AttemptQuestion(SQLModel, table=True):
    __tablename__ = "attempt_questions"
    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            "position",
            name="uq_attempt_question_position",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    attempt_id: UUID = Field(
        foreign_key="exam_attempts.id",
        index=True,
        ondelete="CASCADE",
    )
    source_question_id: UUID | None = Field(
        default=None,
        foreign_key="questions.id",
        ondelete="SET NULL",
    )
    question_text: str = Field(sa_type=Text)
    question_type: str = Field(max_length=20)
    difficulty: str | None = Field(default=None, max_length=20)
    topic: str | None = Field(default=None, max_length=255)
    explanation: str | None = Field(default=None, sa_type=Text)
    correct_answer: str | None = Field(default=None, sa_type=Text)
    position: int = Field(ge=1)
    marks: int = Field(ge=1, le=100)
