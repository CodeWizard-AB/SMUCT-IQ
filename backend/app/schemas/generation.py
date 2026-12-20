# Import Literal to restrict generated values.
from datetime import datetime
from typing import Literal
from uuid import UUID

# Import Pydantic validation tools.
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# Define the structure of one MCQ option.
class GeneratedOption(BaseModel):

    # Store the text displayed to the student.
    option_text: str

    # Indicate whether this option is correct.
    is_correct: bool

    # Validate option text locally.
    @field_validator("option_text")
    @classmethod
    def validate_option_text(cls, value: str) -> str:

        # Reject empty or whitespace-only options.
        if not value.strip():
            raise ValueError("Option text cannot be empty.")

        # Return the validated text.
        return value


# Define the structure of one generated MCQ.
class GeneratedQuestion(BaseModel):

    # Store the actual question.
    question_text: str

    # Restrict difficulty to supported levels.
    difficulty: Literal["easy", "medium", "hard"]

    # Store the explanation.
    explanation: str

    # Store answer options for MCQ and true/false questions.
    options: list[GeneratedOption] = Field(default_factory=list)

    # Identify the question type.
    question_type: Literal["mcq", "true_false", "short_answer"] = "mcq"

    # Store the topic associated with the question.
    topic: str | None = None

    # Store marks awarded for this question.
    marks: int = Field(default=1, ge=1, le=100)

    # Store the educational level.
    educational_level: str | None = None

    # Store the output language.
    language: str = "English"

    # Store the direct answer for short-answer questions.
    correct_answer: str | None = None

    # Validate the question text.
    @field_validator("question_text")
    @classmethod
    def validate_question_text(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Question text cannot be empty.")

        return value

    # Validate the explanation.
    @field_validator("explanation")
    @classmethod
    def validate_explanation(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Explanation cannot be empty.")

        return value

    # Validate MCQ business rules.
    @model_validator(mode="after")
    def validate_question(self):
        if self.question_type == "mcq":
            if len(self.options) < 2 or len(self.options) > 10:
                raise ValueError("An MCQ must contain between 2 and 10 options.")
            if sum(option.is_correct for option in self.options) != 1:
                raise ValueError("An MCQ must contain exactly one correct option.")
        elif self.question_type == "true_false":
            if len(self.options) != 2:
                raise ValueError("A true/false question must contain exactly two options.")
            if sum(option.is_correct for option in self.options) != 1:
                raise ValueError("A true/false question must contain exactly one correct option.")
            if {option.option_text.strip().lower() for option in self.options} != {
                "true",
                "false",
            }:
                raise ValueError("True/false options must be 'True' and 'False'.")
        elif not self.correct_answer or not self.correct_answer.strip():
            raise ValueError("A short-answer question requires a correct answer.")
        return self


# Define the complete generation response.
class GeneratedQuestionResponse(BaseModel):

    # Store all generated questions.
    questions: list[GeneratedQuestion]

    # Validate the question collection.
    @model_validator(mode="after")
    def validate_questions(self):

        if not self.questions:
            raise ValueError("At least one question is required.")

        if len(self.questions) > 50:
            raise ValueError("Maximum 50 questions are allowed.")

        return self


# Describe a JSON generation request for all text-based inputs.
class GenerationRequest(BaseModel):

    # Identify topic, text, or existing-question input mode.
    input_type: Literal["topic", "text", "existing"] = "topic"

    # Store the topic or subject.
    topic: str | None = Field(default=None, max_length=255)

    # Store pasted lecture material or existing questions.
    source_text: str | None = None

    # Give the AI extra teacher-authored directions for the generated questions.
    instructions: str | None = Field(default=None, max_length=10000)

    # Restrict the requested question count.
    question_count: int = Field(default=10, ge=1, le=50)

    # Restrict the requested question type.
    question_type: Literal["mcq", "true_false", "short_answer"] = "mcq"

    # Restrict the requested difficulty.
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    # Store an optional educational level.
    educational_level: str | None = Field(default=None, max_length=100)

    # Restrict marks per question.
    marks: int = Field(default=1, ge=1, le=100)

    # Store the requested language.
    language: str = Field(default="English", max_length=50)

    # Restrict the number of MCQ options.
    mcq_options_count: int = Field(default=4, ge=2, le=10)

    # Require source text for text and existing-question modes.
    @model_validator(mode="after")
    def validate_input(self):
        if self.input_type in {"text", "existing"}:
            if not self.source_text or not self.source_text.strip():
                raise ValueError(
                    f"{self.input_type} input requires source_text."
                )
        if self.question_type != "mcq":
            self.mcq_options_count = 0
        return self


# Describe one uploaded file stored in ImageKit.
class GenerationJobFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    imagekit_file_id: str
    url: str
    filename: str
    mime_type: str
    size_bytes: int


# Return generation job state and uploaded asset metadata to the frontend.
class GenerationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    teacher_id: UUID
    input_type: str
    topic: str | None
    instructions: str | None
    question_count: int
    question_type: str
    difficulty: str
    educational_level: str | None
    marks: int
    language: str
    mcq_options_count: int
    status: str
    generated_count: int
    error_message: str | None
    completed_at: datetime | None
    created_at: datetime
    files: list[GenerationJobFileRead] = Field(default_factory=list)


# Describe trusted metadata returned by ImageKit after an upload.
class GenerationJobFileCreate(BaseModel):
    imagekit_file_id: str
    url: str
    filename: str = Field(max_length=255)
    mime_type: str = Field(max_length=100)
    size_bytes: int = Field(ge=0)
