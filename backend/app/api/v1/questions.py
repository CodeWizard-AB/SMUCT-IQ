# Import FastAPI routing and dependency utilities.
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

# Import authentication and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session
from backend.app.models.role import Role

# Import the authenticated user model.
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import response and request schemas.
from backend.app.schemas.question import (
    BulkQuestionDeleteRead,
    BulkQuestionDeleteRequest,
    QuestionCreate,
    QuestionRead,
    QuestionUpdate,
)

# Import question-bank operations.
from backend.app.services.question_bank_service import (
    QuestionInUseError,
    QuestionStateError,
    approve_question,
    archive_question,
    bulk_delete_questions,
    create_manual_question,
    delete_question,
    get_owned_question,
    get_question_options,
    list_questions,
    update_question,
)

# Create the question-bank router.
router = APIRouter(prefix="/questions", tags=["Question Bank"])


# Require that the authenticated user has the teacher role.
def require_teacher(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> User:
    statement = select(Role).join(UserRole, UserRole.role_id == Role.id).where(
        UserRole.user_id == current_user.id,
        Role.name == "teacher",
    )
    role = session.exec(statement).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher role required.")
    return current_user


# Convert a question and its options into an API response.
def build_question_read(session: Session, question) -> QuestionRead:
    response = QuestionRead.model_validate(question)
    response.options = [
        {
            "id": option.id,
            "position": option.position,
            "option_text": option.option_text,
            "is_correct": option.is_correct,
        }
        for option in get_question_options(session, question.id)
    ]
    return response


# Create a manual question.
@router.post("", status_code=status.HTTP_201_CREATED, response_model=QuestionRead)
def create_question(
    data: QuestionCreate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = create_manual_question(session, current_user.id, data)
    return build_question_read(session, question)


# List the teacher's questions.
@router.get("", response_model=dict)
def get_questions(
    question_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    topic: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
):
    questions, total = list_questions(
        session, current_user.id, question_type, difficulty,
        status_filter, topic, search, page, page_size,
    )
    return {
        "items": [build_question_read(session, question) for question in questions],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# Retrieve one question owned by the current teacher.
@router.get("/{question_id}", response_model=QuestionRead)
def get_question(
    question_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = get_owned_question(session, question_id, current_user.id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    return build_question_read(session, question)


# Update a question owned by the current teacher.
@router.patch("/{question_id}", response_model=QuestionRead)
def patch_question(
    question_id: UUID,
    data: QuestionUpdate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = get_owned_question(session, question_id, current_user.id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    try:
        question = update_question(session, question, data)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    return build_question_read(session, question)


# Permanently delete a question owned by the current teacher.
@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_question(
    question_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> None:
    question = get_owned_question(session, question_id, current_user.id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    try:
        delete_question(session, question)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question is assigned to an exam and cannot be deleted.",
        ) from error


# Approve a complete draft question for use in exams.
@router.patch("/{question_id}/approve", response_model=QuestionRead)
def approve_draft_question(
    question_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = get_owned_question(session, question_id, current_user.id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found.",
        )
    try:
        question = approve_question(session, question)
    except QuestionStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    return build_question_read(session, question)


# Archive a question while retaining its history and exam references.
@router.patch("/{question_id}/archive", response_model=QuestionRead)
def archive_teacher_question(
    question_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = get_owned_question(session, question_id, current_user.id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found.",
        )
    try:
        question = archive_question(session, question)
    except QuestionStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return build_question_read(session, question)


# Delete a selected set atomically, unless any question belongs to an exam.
@router.post(
    "/bulk-delete",
    response_model=BulkQuestionDeleteRead,
)
def remove_questions(
    data: BulkQuestionDeleteRequest,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> BulkQuestionDeleteRead:
    try:
        deleted_ids = bulk_delete_questions(
            session,
            current_user.id,
            data,
        )
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except QuestionInUseError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more selected questions are assigned to an exam.",
        ) from error
    return BulkQuestionDeleteRead(
        deleted_count=len(deleted_ids),
        deleted_ids=deleted_ids,
    )
