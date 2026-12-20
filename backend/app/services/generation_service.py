# Import timezone-aware date and time utilities.
from datetime import datetime, timezone

# Import UUID to identify teachers and generation jobs.
from uuid import UUID

# Import SQLModel Session for database operations.
from sqlmodel import Session

# Import the Gemini question generation function.
from backend.app.ai.question_generator import generate_mcq_questions

# Import the GenerationJob database model.
from backend.app.models.generation_job import GenerationJob

# Import the question persistence service.
from backend.app.services.question_service import save_generated_questions


# Coordinate the complete AI question generation workflow.
def generate_questions_for_job(
    session: Session,
    teacher_id: UUID,
    input_type: str,
    topic: str | None,
    source_text: str | None,
    question_count: int,
    difficulty: str,
) -> GenerationJob:

    # Create a new generation job.
    job = GenerationJob(
        teacher_id=teacher_id,
        input_type=input_type,
        topic=topic,
        source_text=source_text,
        question_count=question_count,
        difficulty=difficulty,
        status="processing",
    )

    # Add the generation job to the database session.
    session.add(job)

    # Save the job before calling Gemini.
    # This makes the processing status visible in the database.
    session.commit()

    # Refresh the job to load its database-generated values.
    session.refresh(job)

    # Preserve the job ID for reliable error handling.
    job_id = job.id

    try:

        # Ask Gemini to generate the requested MCQs.
        generated_response = generate_mcq_questions(
            topic=topic,
            source_text=source_text,
            question_count=question_count,
            difficulty=difficulty,
        )

        # Save the generated questions and their options.
        # These changes remain inside the current transaction.
        saved_questions = save_generated_questions(
            session=session,
            generated_response=generated_response,
            teacher_id=teacher_id,
            generation_job_id=job_id,
            topic=topic,
            source_type=input_type,
        )

        # Update the generation job with its final status.
        job.status = "completed"

        # Store the number of successfully generated questions.
        job.generated_count = len(saved_questions)

        # Record when generation completed.
        job.completed_at = datetime.now(timezone.utc)

        # Commit questions, options, and job status together.
        session.commit()

        # Refresh the job with its latest database state.
        session.refresh(job)

        # Return the completed generation job.
        return job

    except Exception as error:

        # Roll back any partially saved questions and options.
        session.rollback()

        # Retrieve the generation job after rollback.
        failed_job = session.get(GenerationJob, job_id)

        # Update the job only if it still exists.
        if failed_job is not None:

            # Mark the generation job as failed.
            failed_job.status = "failed"

            # Store the error message for debugging.
            failed_job.error_message = str(error)[:5000]

            # Record when the failure occurred.
            failed_job.completed_at = datetime.now(timezone.utc)

            # Save the failed job status.
            session.commit()

        # Re-raise the original error for the API layer.
        raise
