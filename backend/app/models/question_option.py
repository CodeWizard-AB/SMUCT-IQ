# Import UUID for unique identifiers.
from uuid import UUID, uuid4

# Import SQLAlchemy constraints for database-level validation.
from sqlalchemy import UniqueConstraint, Text

# Import SQLModel field definitions.
from sqlmodel import Field, SQLModel


# Define the QuestionOption database table.
class QuestionOption(SQLModel, table=True):

    # Set the PostgreSQL table name.
    __tablename__ = "question_options"

    # Prevent duplicate option positions within the same question.
    __table_args__ = (
        UniqueConstraint(
            "question_id",
            "position",
            name="uq_question_option_position",
        ),
    )

    # Generate a unique UUID for every option.
    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    # Connect this option to its parent question.
    # Deleting the question will also delete its options.
    question_id: UUID = Field(
        foreign_key="questions.id",
        index=True,
        ondelete="CASCADE",
    )

    # Store the actual answer option.
    option_text: str = Field(
        sa_type=Text,
    )

    # Define the option's display position.
    # Our service will validate that positions are 1 through 4.
    position: int = Field(
        ge=1,
        le=4,
    )

    # Identify whether this option is the correct answer.
    # The default is False to prevent accidental correct answers.
    is_correct: bool = Field(
        default=False,
    )
