# Import UUID types and FastAPI response helpers.
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

# Import database sessions and integrity errors.
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

# Reuse student authorization and the shared database session.
from backend.app.api.v1.student_dashboard import require_student
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import attempt schemas and service operations.
from backend.app.schemas.exam_attempt import (
    AttemptAnswerRead,
    ExamAttemptRead,
    SaveAttemptAnswerRequest,
)
from backend.app.services.exam_attempt_service import (
    AttemptNotFoundError,
    AttemptStateError,
    AttemptUnavailableError,
    InvalidAttemptAnswer,
    get_attempt_answers,
    get_exam_attempt,
    save_attempt_answer,
    start_exam_attempt,
    submit_exam_attempt,
)

# Register online-examination routes at their documented API paths.
router = APIRouter(tags=["Online Examination"])


# Start or resume an exam that is available to the authenticated student.
@router.post(
    "/exams/{exam_id}/attempts",
    response_model=ExamAttemptRead,
)
def start_attempt(
    exam_id: UUID,
    response: Response,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> ExamAttemptRead:
    try:
        attempt, created = start_exam_attempt(
            session,
            exam_id,
            current_user.id,
        )
    except AttemptNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except AttemptUnavailableError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An attempt could not be started because of a data conflict.",
        ) from error
    response.status_code = (
        status.HTTP_201_CREATED if created else status.HTTP_200_OK
    )
    return attempt


# Return a student's attempt and its answer-safe question snapshots.
@router.get("/attempts/{attempt_id}", response_model=ExamAttemptRead)
def get_attempt(
    attempt_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> ExamAttemptRead:
    try:
        return get_exam_attempt(session, attempt_id, current_user.id)
    except AttemptNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


# Save or clear one answer before submission or timeout.
@router.put(
    "/attempts/{attempt_id}/answers/{question_id}",
    response_model=AttemptAnswerRead,
)
def put_attempt_answer(
    attempt_id: UUID,
    question_id: UUID,
    data: SaveAttemptAnswerRequest,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> AttemptAnswerRead:
    try:
        return save_attempt_answer(
            session,
            attempt_id,
            question_id,
            current_user.id,
            data,
        )
    except AttemptNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except AttemptStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except InvalidAttemptAnswer as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error


# Return saved and unanswered states for every question in the attempt.
@router.get(
    "/attempts/{attempt_id}/answers",
    response_model=list[AttemptAnswerRead],
)
def get_answers(
    attempt_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> list[AttemptAnswerRead]:
    try:
        return get_attempt_answers(session, attempt_id, current_user.id)
    except AttemptNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


# Submit the attempt, or return its existing final state on a retry.
@router.post("/attempts/{attempt_id}/submit", response_model=ExamAttemptRead)
def submit_attempt(
    attempt_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> ExamAttemptRead:
    try:
        return submit_exam_attempt(session, attempt_id, current_user.id)
    except AttemptNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except AttemptStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
