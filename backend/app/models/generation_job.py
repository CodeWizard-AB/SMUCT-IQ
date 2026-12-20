# Import datetime for tracking request completion.
from datetime import datetime

# Import UUID tools for unique identifiers.
from uuid import UUID, uuid4

# Import SQLAlchemy Text for storing long text.
from sqlalchemy import Text

# Import SQLModel and Field for database model definitions.
from sqlmodel import Field

# Import the existing timestamp mixin.
from backend.app.models.base import TimestampMixin


# Define the GenerationJob database table.
class GenerationJob(TimestampMixin, table=True):

    # Set the PostgreSQL table name.
    __tablename__ = "generation_jobs"

    # Generate a unique UUID for every generation request.
    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    # Identify the teacher who submitted the request.
    teacher_id: UUID = Field(
        foreign_key="users.id",
        index=True,
    )

    # Store the input method used by the teacher.
    # Supported sources include topic, text, existing questions, and files.
    input_type: str = Field(
        max_length=20,
        index=True,
    )

    # Store the topic when topic-based generation is used.
    topic: str | None = Field(
        default=None,
        max_length=255,
    )

    # Store pasted or extracted learning material.
    # This field is optional because topic-based generation
    # does not require source text.
    source_text: str | None = Field(
        default=None,
        sa_type=Text,
    )

    # Store the teacher's additional directions for the AI.
    instructions: str | None = Field(
        default=None,
        sa_type=Text,
    )

    # Store the original uploaded filename, if applicable.
    source_filename: str | None = Field(
        default=None,
        max_length=255,
    )

    # Store the uploaded file's MIME type, if applicable.
    source_mime_type: str | None = Field(
        default=None,
        max_length=100,
    )

    # Store how many questions the teacher requested.
    question_count: int = Field(
        ge=1,
        le=50,
    )

    # Store the requested question difficulty.
    difficulty: str = Field(
        default="medium",
        max_length=20,
    )

    # Store the requested question type.
    question_type: str = Field(
        default="mcq",
        max_length=20,
    )

    # Store the requested educational level.
    educational_level: str | None = Field(
        default=None,
        max_length=100,
    )

    # Store marks requested for every generated question.
    marks: int = Field(
        default=1,
        ge=1,
        le=100,
    )

    # Store the requested output language.
    language: str = Field(
        default="English",
        max_length=50,
    )

    # Store the number of options requested for MCQs.
    mcq_options_count: int = Field(
        default=4,
        ge=2,
        le=10,
    )

    # Track the generation process.
    # New requests start as pending.
    status: str = Field(
        default="pending",
        max_length=20,
        index=True,
    )

    # Store how many questions were successfully generated.
    generated_count: int = Field(
        default=0,
        ge=0,
    )

    # Store an error message if generation fails.
    error_message: str | None = Field(
        default=None,
        sa_type=Text,
    )

    # Store when the generation request finishes.
    # It remains None while generation is pending.
    completed_at: datetime | None = Field(
        default=None,
    )