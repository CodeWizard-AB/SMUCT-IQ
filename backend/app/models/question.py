# Import UUID to define unique identifiers for questions and their owners.
from uuid import UUID, uuid4

# Import Text to store long question and explanation content.
from sqlalchemy import Text

# Import Field to define database columns and their constraints.
from sqlmodel import Field

# Import our existing timestamp mixin for created_at and updated_at.
from backend.app.models.base import TimestampMixin


# Define the Question database table.
class Question(TimestampMixin, table=True):

    # Set the actual PostgreSQL table name.
    __tablename__ = "questions"

    # Generate a unique UUID automatically for every question.
    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    # Store the ID of the teacher who owns this question.
    # The foreign key connects this column to users.id.
    created_by: UUID = Field(
        foreign_key="users.id",
        index=True,
    )

    # Link this question to the AI generation request that created it.
    # Nullable because teachers can also create questions manually.
    generation_job_id: UUID | None = Field(
        default=None,
        foreign_key="generation_jobs.id",
        index=True,
    )

    # Store the actual question text.
    # Text allows long questions without a fixed character limit.
    question_text: str = Field(
        sa_type=Text,
    )

    # Identify the question format.
    # Our initial MVP supports multiple-choice questions.
    question_type: str = Field(
        default="mcq",
        max_length=20,
        index=True,
    )

    # Store the difficulty level of the question.
    # Allowed application values: easy, medium, hard.
    difficulty: str = Field(
        default="medium",
        max_length=20,
        index=True,
    )

    # Store an optional explanation of the correct answer.
    # Teachers can use this when reviewing generated questions.
    explanation: str | None = Field(
        default=None,
        sa_type=Text,
    )

    # Track the question's review and publication state.
    # New questions start as drafts.
    status: str = Field(
        default="draft",
        max_length=20,
        index=True,
    )

    # Identify where the question originated.
    # Possible values: manual, topic, text, file.
    source_type: str = Field(
        default="manual",
        max_length=20,
    )

    # Store the topic associated with the question, when available.
    topic: str | None = Field(
        default=None,
        max_length=255,
    )

    # Store the marks awarded for this question.
    marks: int = Field(
        default=1,
        ge=1,
        le=100,
    )

    # Store the educational level or course level targeted by the question.
    educational_level: str | None = Field(
        default=None,
        max_length=100,
    )

    # Store the language used for the question text and answers.
    language: str = Field(
        default="English",
        max_length=50,
    )

    # Store the direct answer for short-answer questions.
    correct_answer: str | None = Field(
        default=None,
        sa_type=Text,
    )