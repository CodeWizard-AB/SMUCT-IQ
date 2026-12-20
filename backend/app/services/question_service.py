# Import UUID to identify the teacher and generation job.
from uuid import UUID

# Import SQLModel Session for database operations.
from sqlmodel import Session

# Import our Question database model.
from backend.app.models.question import Question

# Import our QuestionOption database model.
from backend.app.models.question_option import QuestionOption

# Import the validated Gemini response schema.
from backend.app.schemas.generation import GeneratedQuestionResponse


# Add generated MCQs and their options to the current database transaction.
def save_generated_questions(
    session: Session,
    generated_response: GeneratedQuestionResponse,
    teacher_id: UUID,
    generation_job_id: UUID,
    topic: str | None,
    source_type: str,
) -> list[Question]:

    # Store all newly created questions.
    saved_questions: list[Question] = []

    # Process every generated MCQ.
    for generated_question in generated_response.questions:

        # Create a Question database object.
        question = Question(
            created_by=teacher_id,
            generation_job_id=generation_job_id,
            question_text=generated_question.question_text,
            question_type=generated_question.question_type,
            difficulty=generated_question.difficulty,
            explanation=generated_question.explanation,
            status="draft",
            source_type=source_type,
            topic=generated_question.topic or topic,
            marks=generated_question.marks,
            educational_level=generated_question.educational_level,
            language=generated_question.language,
            correct_answer=generated_question.correct_answer,
        )

        # Add the question to the current database session.
        session.add(question)

        # Flush sends the INSERT and assigns the question UUID.
        # It does not commit the transaction.
        session.flush()

        # Process the generated answer options.
        for position, generated_option in enumerate(
            generated_question.options,
            start=1,
        ):

            # Create a QuestionOption database object.
            option = QuestionOption(
                question_id=question.id,
                option_text=generated_option.option_text,
                position=position,
                is_correct=generated_option.is_correct,
            )

            # Add the option to the current database session.
            session.add(option)

        # Keep track of the created question.
        saved_questions.append(question)

    # Return the questions without committing the transaction.
    # The orchestration service will manage commit and rollback.
    return saved_questions
