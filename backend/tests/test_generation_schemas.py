# Import pytest for testing validation errors.
import pytest

# Import the Pydantic validation error class.
from pydantic import ValidationError

# Import our AI generation response schema.
from backend.app.schemas.generation import GeneratedQuestionResponse


# Create a valid sample AI response.
def create_valid_response():

    # Return one complete MCQ with four options.
    return {
        "questions": [
            {
                "question_text": "What is database normalization?",
                "difficulty": "easy",
                "explanation": "It reduces data redundancy.",
                "options": [
                    {
                        "option_text": "Reducing data redundancy",
                        "is_correct": True,
                    },
                    {
                        "option_text": "Duplicating data",
                        "is_correct": False,
                    },
                    {
                        "option_text": "Deleting all tables",
                        "is_correct": False,
                    },
                    {
                        "option_text": "Encrypting records",
                        "is_correct": False,
                    },
                ],
            }
        ]
    }


# Test that a valid AI response passes validation.
def test_valid_generation_response():

    # Validate the sample response using our schema.
    result = GeneratedQuestionResponse.model_validate(
        create_valid_response()
    )

    # Confirm that exactly one question was returned.
    assert len(result.questions) == 1

    # Confirm that the question contains four options.
    assert len(result.questions[0].options) == 4


# Test that a question with no correct option is rejected.
def test_question_without_correct_option():

    # Create a valid response first.
    data = create_valid_response()

    # Mark every option as incorrect.
    for option in data["questions"][0]["options"]:
        option["is_correct"] = False

    # Confirm that Pydantic rejects the invalid response.
    with pytest.raises(ValidationError):
        GeneratedQuestionResponse.model_validate(data)


# Test that a question with multiple correct options is rejected.
def test_question_with_multiple_correct_options():

    # Create a valid response first.
    data = create_valid_response()

    # Mark another option as correct.
    data["questions"][0]["options"][1]["is_correct"] = True

    # Confirm that Pydantic rejects the invalid response.
    with pytest.raises(ValidationError):
        GeneratedQuestionResponse.model_validate(data)


# Test that a question with fewer than two options is rejected.
def test_question_with_one_option():

    # Create a valid response first.
    data = create_valid_response()

    # Remove all but the first option.
    data["questions"][0]["options"].pop()
    data["questions"][0]["options"].pop()
    data["questions"][0]["options"].pop()

    # Confirm that Pydantic rejects the invalid response.
    with pytest.raises(ValidationError):
        GeneratedQuestionResponse.model_validate(data)
