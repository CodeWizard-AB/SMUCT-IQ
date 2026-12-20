from uuid import UUID

# Import FastAPI request and upload tools.
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

# Import SQLModel database session.
from sqlmodel import Session, select

# Import authentication and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session
from backend.app.models.generation_job import GenerationJob
from backend.app.models.generation_job_file import GenerationJobFile
from backend.app.models.role import Role

# Import database models and role authorization.
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import generation request validation.
from backend.app.schemas.generation import (
    GenerationJobRead,
    GenerationRequest,
)

# Import generation orchestration.
from backend.app.services.generation_files import (
    ImageKitConfigurationError,
    ImageKitUploadError,
    process_generation_files,
)
from backend.app.services.generation_service import generate_questions_for_job

# Create the AI generation router.
router = APIRouter(prefix="/generation", tags=["AI Question Generation"])


# Require the authenticated user to have the teacher role.
def require_teacher(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> User:
    statement = select(Role).join(
        UserRole,
        UserRole.role_id == Role.id,
    ).where(
        UserRole.user_id == current_user.id,
        Role.name == "teacher",
    )
    if session.exec(statement).first() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher role required.",
        )
    return current_user


# Generate questions from topic, text, or existing-question text.
@router.post("/questions")
def generate_questions_json(
    data: GenerationRequest,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> GenerationJobRead:
    existing_questions = (
        data.source_text if data.input_type == "existing" else None
    )
    source_text = (
        data.source_text if data.input_type == "text" else None
    )
    try:
        job = generate_questions_for_job(
            session=session,
            teacher_id=current_user.id,
            input_type=data.input_type,
            topic=data.topic,
            source_text=source_text,
            question_count=data.question_count,
            difficulty=data.difficulty,
            question_type=data.question_type,
            educational_level=data.educational_level,
            marks=data.marks,
            language=data.language,
            mcq_options_count=data.mcq_options_count or 4,
            existing_questions=existing_questions,
            teacher_instructions=data.instructions,
        )
        return build_generation_job_read(session, job)
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI question generation failed: {error}",
        ) from error


# Extract text from a supported file or send an image directly to Gemini.
@router.post("/questions/file")
def generate_questions_file(
    files: list[UploadFile] = File(...),
    topic: str | None = Form(default=None, max_length=255),
    instructions: str | None = Form(default=None, max_length=10000),
    question_count: int = Form(default=10),
    question_type: str = Form(default="mcq"),
    difficulty: str = Form(default="medium"),
    educational_level: str | None = Form(default=None, max_length=100),
    marks: int = Form(default=1),
    language: str = Form(default="English", max_length=50),
    mcq_options_count: int = Form(default=4),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> GenerationJobRead:
    if question_count < 1 or question_count > 50:
        raise HTTPException(status_code=422, detail="question_count must be between 1 and 50.")
    if marks < 1 or marks > 100:
        raise HTTPException(status_code=422, detail="marks must be between 1 and 100.")
    if question_type not in {"mcq", "true_false", "short_answer"}:
        raise HTTPException(status_code=422, detail="Unsupported question_type.")
    if difficulty not in {"easy", "medium", "hard"}:
        raise HTTPException(status_code=422, detail="Unsupported difficulty.")
    if question_type == "mcq" and (
        mcq_options_count < 2 or mcq_options_count > 10
    ):
        raise HTTPException(status_code=422, detail="mcq_options_count must be between 2 and 10.")

    try:
        processed_files = process_generation_files(
            files=files,
            teacher_id=current_user.id,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except ImageKitConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except ImageKitUploadError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unexpected file processing failure.",
        ) from error

    try:
        job = generate_questions_for_job(
            session=session,
            teacher_id=current_user.id,
            input_type="file",
            topic=topic,
            source_text=processed_files.source_text or None,
            question_count=question_count,
            difficulty=difficulty,
            question_type=question_type,
            educational_level=educational_level,
            marks=marks,
            language=language,
            mcq_options_count=mcq_options_count if question_type == "mcq" else 4,
            image_data_urls=processed_files.image_data_urls,
            teacher_instructions=instructions,
            uploaded_files=processed_files.uploaded_files,
        )
        return build_generation_job_read(session, job)
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI question generation failed: {error}",
        ) from error


# List generation jobs for the authenticated teacher.
@router.get("/jobs", response_model=list[GenerationJobRead])
def list_generation_jobs(
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> list[GenerationJobRead]:
    statement = select(GenerationJob).where(
        GenerationJob.teacher_id == current_user.id
    ).order_by(GenerationJob.created_at.desc())
    return [
        build_generation_job_read(session, job)
        for job in session.exec(statement).all()
    ]


# Retrieve one generation job owned by the authenticated teacher.
@router.get("/jobs/{job_id}", response_model=GenerationJobRead)
def get_generation_job(
    job_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> GenerationJobRead:
    job = session.get(GenerationJob, job_id)
    if job is None or job.teacher_id != current_user.id:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    return build_generation_job_read(session, job)


# Include all persisted upload details in generation responses.
def build_generation_job_read(
    session: Session,
    job: GenerationJob,
) -> GenerationJobRead:
    response = GenerationJobRead.model_validate(job)
    statement = select(GenerationJobFile).where(
        GenerationJobFile.generation_job_id == job.id
    ).order_by(GenerationJobFile.filename)
    response.files = list(session.exec(statement).all())
    return response
