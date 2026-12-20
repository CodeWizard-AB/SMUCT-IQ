# Import Literal to restrict difficulty values.
from typing import Literal

# Import Pydantic validation tools.
from pydantic import BaseModel, Field, field_validator, model_validator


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

    # Store the four answer options.
    options: list[GeneratedOption]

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
    def validate_mcq(self):

        # Every MCQ must have exactly four options.
        if len(self.options) != 4:
            raise ValueError("An MCQ must have exactly four options.")

        # Count the correct options.
        correct_count = sum(
            option.is_correct for option in self.options
        )

        # Exactly one option must be correct.
        if correct_count != 1:
            raise ValueError(
                "An MCQ must have exactly one correct option."
            )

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
