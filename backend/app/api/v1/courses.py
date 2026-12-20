# Import UUID values for course resource URLs.
from uuid import UUID

# Import FastAPI routing and dependency tools.
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

# Import database sessions and exception handling.
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

# Import application authentication and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session
from backend.app.models.exam import Exam

# Import models used for teacher role checks and course ownership.
from backend.app.models.role import Role
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import request and response schemas.
from backend.app.schemas.course import (
    CourseCreate,
    CourseListRead,
    CourseRead,
    CourseUpdate,
)

# Import course operations.
from backend.app.services.course_service import (
    create_course,
    delete_course,
    get_teacher_course,
    list_teacher_courses,
    update_course,
)

# Group teacher course-management endpoints.
router = APIRouter(prefix="/courses", tags=["Courses"])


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


# Create a course for the authenticated teacher.
@router.post(
    "",
    response_model=CourseRead,
    status_code=status.HTTP_201_CREATED,
)
def create_teacher_course(
    data: CourseCreate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> CourseRead:
    try:
        course = create_course(session, current_user.id, data)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A course with this code already exists for your account.",
        ) from error
    return CourseRead.model_validate(course)


# List the authenticated teacher's courses.
@router.get("", response_model=CourseListRead)
def get_teacher_courses(
    search: str | None = Query(default=None, min_length=1, max_length=150),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> CourseListRead:
    courses, total = list_teacher_courses(
        session,
        current_user.id,
        search,
        is_active,
        page,
        page_size,
    )
    return CourseListRead(
        items=[CourseRead.model_validate(course) for course in courses],
        total=total,
        page=page,
        page_size=page_size,
    )


# Retrieve a course only if the authenticated teacher owns it.
@router.get("/{course_id}", response_model=CourseRead)
def get_course(
    course_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> CourseRead:
    course = get_teacher_course(session, course_id, current_user.id)
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found.",
        )
    return CourseRead.model_validate(course)


# Update an owned course and report duplicate course codes as a conflict.
@router.patch("/{course_id}", response_model=CourseRead)
def patch_course(
    course_id: UUID,
    data: CourseUpdate,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> CourseRead:
    course = get_teacher_course(session, course_id, current_user.id)
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found.",
        )
    try:
        updated_course = update_course(session, course, data)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A course with this code already exists for your account.",
        ) from error
    return CourseRead.model_validate(updated_course)


# Delete an owned course.
@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_course(
    course_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> Response:
    course = get_teacher_course(session, course_id, current_user.id)
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found.",
        )
    existing_exam = session.exec(
        select(Exam.id).where(Exam.course_id == course_id)
    ).first()
    if existing_exam is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Courses with exams cannot be deleted. Deactivate the course instead.",
        )
    delete_course(session, course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)