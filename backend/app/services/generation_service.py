# Import timezone-aware date and time utilities.
from datetime import UTC, datetime

# Import UUID to identify teachers and generation jobs.
from uuid import UUID

# Import SQLModel Session for database operations.
from sqlmodel import Session

# Import the Gemini question generation function.
from backend.app.ai.question_generator import generate_questions

# Import the GenerationJob database model.
from backend.app.models.generation_job import GenerationJob
from backend.app.models.generation_job_file import GenerationJobFile
from backend.app.schemas.generation import GenerationJobFileCreate

# Import the question persistence service.
from backend.app.services.question_service import save_generated_questions


# Replace NUL bytes before storing or passing user-provided text downstream.
def _sanitize_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.replace("\x00", " ")


# Coordinate the complete AI question generation workflow.
def generate_questions_for_job(
    session: Session,
    teacher_id: UUID,
    input_type: str,
    topic: str | None,
    source_text: str | None,
    question_count: int,
    difficulty: str,
    question_type: str = "mcq",
    educational_level: str | None = None,
    marks: int = 1,
    language: str = "English",
    mcq_options_count: int = 4,
    existing_questions: str | None = None,
    source_filename: str | None = None,
    source_mime_type: str | None = None,
    image_data_url: str | None = None,
    image_data_urls: list[str] | None = None,
    teacher_instructions: str | None = None,
    uploaded_files: list[GenerationJobFileCreate] | None = None,
) -> GenerationJob:
    topic = _sanitize_text(topic)
    source_text = _sanitize_text(source_text)
    teacher_instructions = _sanitize_text(teacher_instructions)
    existing_questions = _sanitize_text(existing_questions)
    source_filename = _sanitize_text(source_filename)
    source_mime_type = _sanitize_text(source_mime_type)
    educational_level = _sanitize_text(educational_level)
    language = _sanitize_text(language) or "English"

    # Create a new generation job.
    job = GenerationJob(
        teacher_id=teacher_id,
        input_type=input_type,
        topic=topic,
        source_text=source_text,
        instructions=teacher_instructions,
        question_count=question_count,
        difficulty=difficulty,
        question_type=question_type,
        educational_level=educational_level,
        marks=marks,
        language=language,
        mcq_options_count=mcq_options_count,
        source_filename=source_filename,
        source_mime_type=source_mime_type,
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
    for uploaded_file in uploaded_files or []:
        session.add(
            GenerationJobFile(
                generation_job_id=job_id,
                imagekit_file_id=uploaded_file.imagekit_file_id,
                url=uploaded_file.url,
                filename=_sanitize_text(uploaded_file.filename) or "upload",
                mime_type=uploaded_file.mime_type,
                size_bytes=uploaded_file.size_bytes,
            )
        )
    session.commit()

    try:

        # Ask Gemini to generate the requested MCQs.
        generated_response = generate_questions(
            topic=topic,
            source_text=source_text,
            question_count=question_count,
            difficulty=difficulty,
            question_type=question_type,
            educational_level=educational_level,
            marks=marks,
            language=language,
            mcq_options_count=mcq_options_count,
            existing_questions=existing_questions,
            image_data_url=image_data_url,
            image_data_urls=image_data_urls,
            teacher_instructions=teacher_instructions,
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
        job.completed_at = datetime.now(UTC)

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
            failed_job.error_message = str(error).replace("\x00", " ")[:5000]

            # Record when the failure occurred.
            failed_job.completed_at = datetime.now(UTC)

            # Save the failed job status.
            session.commit()

        # Re-raise the original error for the API layer.
        raise
