# Import SQLAlchemy constraints and SQLModel fields.
# Import UUID helpers for question references.
from uuid import UUID

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


# Connect exam question-bank entries with exam-specific marks and order.
class ExamQuestion(SQLModel, table=True):
    __tablename__ = "exam_questions"
    __table_args__ = (
        UniqueConstraint(
            "exam_id",
            "position",
            name="uq_exam_question_position",
        ),
    )

    exam_id: UUID = Field(
        foreign_key="exams.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    question_id: UUID = Field(
        foreign_key="questions.id",
        primary_key=True,
    )
    position: int = Field(ge=1)
    marks: int = Field(ge=1, le=100)
