# Import pytest for validation-error assertions.
import pytest

# Import Pydantic validation errors.
from pydantic import ValidationError

# Import question-bank request schemas.
from backend.app.schemas.question import QuestionCreate


# Test that a valid MCQ passes question-bank validation.
def test_valid_mcq_question():
    question = QuestionCreate(
        question_text="What is normalization?",
        question_type="mcq",
        difficulty="medium",
        topic="Database systems",
        marks=2,
        options=[
            {"option_text": "Removing redundancy", "is_correct": True},
            {"option_text": "Duplicating records", "is_correct": False},
        ],
    )
    assert question.question_type == "mcq"
    assert question.marks == 2


# Test that an MCQ cannot have more than one correct option.
def test_mcq_requires_exactly_one_correct_option():
    with pytest.raises(ValidationError):
        QuestionCreate(
            question_text="Which are database constraints?",
            question_type="mcq",
            options=[
                {"option_text": "Primary key", "is_correct": True},
                {"option_text": "Foreign key", "is_correct": True},
            ],
        )


# Test that a short-answer question requires a direct answer.
def test_short_answer_requires_correct_answer():
    with pytest.raises(ValidationError):
        QuestionCreate(
            question_text="Define a primary key.",
            question_type="short_answer",
        )


# Test that a valid true/false question passes validation.
def test_valid_true_false_question():
    question = QuestionCreate(
        question_text="Normalization removes redundancy.",
        question_type="true_false",
        options=[
            {"option_text": "True", "is_correct": True},
            {"option_text": "False", "is_correct": False},
        ],
    )
    assert len(question.options) == 2
