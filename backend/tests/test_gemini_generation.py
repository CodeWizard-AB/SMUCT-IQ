# Import the MCQ generation function.
from backend.app.ai.question_generator import generate_mcq_questions


# Test actual Gemini MCQ generation.
def test_generate_mcq_questions():

    # Generate two easy questions about database normalization.
    result = generate_mcq_questions(
        topic="Database normalization",
        source_text=None,
        question_count=2,
        difficulty="easy",
    )

    # Verify that Gemini generated exactly two questions.
    assert len(result.questions) == 2

    # Validate every generated question.
    for question in result.questions:

        # Verify that question text exists.
        assert question.question_text.strip()

        # Verify that explanation exists.
        assert question.explanation.strip()

        # Verify the requested difficulty.
        assert question.difficulty == "easy"

        # Verify exactly four options.
        assert len(question.options) == 4

        # Verify exactly one correct answer.
        correct_options = [
            option for option in question.options
            if option.is_correct
        ]

        assert len(correct_options) == 1

        # Verify every option contains text.
        for option in question.options:
            assert option.option_text.strip()

    # Print the generated response as readable JSON.
    print("\nGenerated MCQ Response:")
    print(result.model_dump_json(indent=2))

    # Confirm successful generation.
    print("\nGemini MCQ generation test passed!")
