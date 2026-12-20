# Import UUID and Literal types for exam URLs and query filters.
from typing import Literal
from uuid import UUID

# Import FastAPI endpoint and dependency tools.
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status

# Import database sessions and integrity errors.
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

# Import authentication and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session

# Import models used for teacher authorization and response assembly.
from backend.app.models.exam import Exam
from backend.app.models.role import Role
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import exam request and response schemas.
from backend.app.schemas.exam import (
    ExamCreate,
    ExamDuplicateRequest,
    ExamListRead,
    ExamQuestionAdd,
    ExamQuestionOptionRead,
    ExamQuestionRead,
    ExamQuestionUpdate,
    ExamRead,
    ExamUpdate,
    PublishExamRequest,
)
from backend.app.services.exam_result_service import release_due_exam_results

# Import exam business operations.
from backend.app.services.exam_service import (
    ExamStateError,
    add_exam_question,
    archive_exam,
    close_exam,
    create_exam,
    delete_draft_exam,
    duplicate_exam,
    get_exam_questions,
    get_teacher_exam,
    list_teacher_exams,
    publish_exam,
    remove_exam_question,
    synchronize_exam_lifecycle,
    update_exam,
    update_exam_question,
)
from backend.app.services.question_bank_service import get_question_options

# Group exam creation and publication endpoints.
router = APIRouter(prefix="/exams", tags=["Exams"])


# Require a verified, active user with the teacher role.
def require_teacher(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> User:
    role_query = select(Role).join(
        UserRole,
        UserRole.role_id == Role.id,
    ).where(
        UserRole.user_id == current_user.id,
        Role.name == "teacher",
    )
    if session.exec(role_query).first() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher role required.",
        )
    return current_user


# Return an exam with its ordered question list and calculated marks.
def build_exam_read(session: Session, exam: Exam) -> ExamRead:
    question_rows = get_exam_questions(session, exam.id)
    questions = [
        ExamQuestionRead(
            question_id=link.question_id,
            question_text=question.question_text,
            question_type=question.question_type,
            position=link.position,
            marks=link.marks,
            explanation=question.explanation,
            correct_answer=question.correct_answer,
            options=[
                ExamQuestionOptionRead(
                    id=option.id,
                    position=option.position,
                    option_text=option.option_text,
                    is_correct=option.is_correct,
                )
                for option in get_question_options(session, question.id)
            ],
        )
        for link, question in question_rows
    ]
    return ExamRead(
        id=exam.id,
        teacher_id=exam.teacher_id,
        course_id=exam.course_id,
        title=exam.title,
        description=exam.description,
        duration_minutes=exam.duration_minutes,
        instructions=exam.instructions,
        pass_mark=exam.pass_mark,
        result_release_policy=exam.result_release_policy,
        show_correct_answers_after_release=(
            exam.show_correct_answers_after_release
        ),
        status=exam.status,
        starts_at=exam.starts_at,
        ends_at=exam.ends_at,
        published_at=exam.published_at,
        closed_at=exam.closed_at,
        archived_at=exam.archived_at,
        created_at=exam.created_at,
        updated_at=exam.updated_at,
        total_marks=sum(item.marks for item in questions),
        questions=questions,
    )


# Create a draft exam in one of the teacher's active courses.
@router.post(
    "",
    response_model=ExamRead,
    status_code=status.HTTP_201_CREATED,
)
def create_teacher_exam(
    data: ExamCreate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    try:
        exam = create_exam(session, current_user.id, data)
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The exam could not be saved because of a data conflict.",
        ) from error
    return build_exam_read(session, exam)


# List teacher-owned exams and synchronize schedules that are due.
@router.get("", response_model=ExamListRead)
def get_teacher_exams(
    status_filter: Literal[
        "draft",
        "scheduled",
        "published",
        "closed",
        "archived",
    ] | None = Query(default=None, alias="status"),
    course_id: UUID | None = Query(default=None),
    search: str | None = Query(default=None, min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamListRead:
    exams, total = list_teacher_exams(
        session,
        current_user.id,
        status_filter,
        course_id,
        search,
        page,
        page_size,
    )
    return ExamListRead(
        items=[build_exam_read(session, exam) for exam in exams],
        total=total,
        page=page,
        page_size=page_size,
    )


# Retrieve an exam owned by the authenticated teacher.
@router.get("/{exam_id}", response_model=ExamRead)
def get_exam(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    synchronize_exam_lifecycle(session)
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return build_exam_read(session, exam)


# Update an exam before it is published or scheduled.
@router.patch("/{exam_id}", response_model=ExamRead)
def patch_exam(
    exam_id: UUID,
    data: ExamUpdate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        updated_exam = update_exam(session, exam, data)
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The exam could not be updated because of a data conflict.",
        ) from error
    return build_exam_read(session, updated_exam)


# Publish an exam immediately or schedule it for a future time.
@router.post("/{exam_id}/publish", response_model=ExamRead)
def publish_teacher_exam(
    exam_id: UUID,
    data: PublishExamRequest = Body(default=PublishExamRequest()),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        published_exam = publish_exam(session, exam, data)
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    return build_exam_read(session, published_exam)


# Close an active or scheduled exam early.
@router.post("/{exam_id}/close", response_model=ExamRead)
def close_teacher_exam(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    synchronize_exam_lifecycle(session)
    exam = get_teacher_exam(session, exam_id, current_user.id)
    try:
        closed_exam = close_exam(session, exam)
        release_due_exam_results(session, closed_exam.id)
        return build_exam_read(session, closed_exam)
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


# Archive a finished or no-longer-needed exam without deleting its records.
@router.post("/{exam_id}/archive", response_model=ExamRead)
def archive_teacher_exam(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        return build_exam_read(session, archive_exam(session, exam))
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


# Add a teacher-owned question to a draft exam at the requested position.
@router.post(
    "/{exam_id}/questions",
    response_model=ExamRead,
    status_code=status.HTTP_201_CREATED,
)
def add_question_to_exam(
    exam_id: UUID,
    data: ExamQuestionAdd,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        exam = add_exam_question(session, exam, data)
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The question could not be added because of a data conflict.",
        ) from error
    return build_exam_read(session, exam)


# Change marks or position for a question assigned to a draft exam.
@router.patch(
    "/{exam_id}/questions/{question_id}",
    response_model=ExamRead,
)
def patch_exam_question(
    exam_id: UUID,
    question_id: UUID,
    data: ExamQuestionUpdate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        exam = update_exam_question(session, exam, question_id, data)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    return build_exam_read(session, exam)


# Remove a question from a draft exam.
@router.delete(
    "/{exam_id}/questions/{question_id}",
    response_model=ExamRead,
)
def delete_exam_question(
    exam_id: UUID,
    question_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        exam = remove_exam_question(session, exam, question_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return build_exam_read(session, exam)


# Duplicate a teacher-owned exam into a new unscheduled draft.
@router.post(
    "/{exam_id}/duplicate",
    response_model=ExamRead,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_teacher_exam(
    exam_id: UUID,
    data: ExamDuplicateRequest = Body(default=ExamDuplicateRequest()),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> ExamRead:
    source_exam = get_teacher_exam(session, exam_id, current_user.id)
    if source_exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        duplicate = duplicate_exam(session, source_exam, data)
    except ValueError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The exam could not be duplicated because of a data conflict.",
        ) from error
    return build_exam_read(session, duplicate)


# Delete a draft exam without deleting its question-bank records.
@router.delete(
    "/{exam_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_teacher_exam(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> Response:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    try:
        delete_draft_exam(session, exam)
    except ExamStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
