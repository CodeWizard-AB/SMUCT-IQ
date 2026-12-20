# Import UTC timestamps for updates.
from datetime import UTC, datetime
from uuid import UUID

# Import SQL aggregation and session query helpers.
from sqlalchemy import func, or_
from sqlmodel import Session, select

# Import the course database model and API schemas.
from backend.app.models.course import Course
from backend.app.schemas.course import CourseCreate, CourseUpdate


# Create a course owned by the authenticated teacher.
def create_course(
    session: Session,
    teacher_id: UUID,
    data: CourseCreate,
) -> Course:
    course = Course(teacher_id=teacher_id, **data.model_dump())
    session.add(course)
    session.commit()
    session.refresh(course)
    return course


# Return a course only when it belongs to the requesting teacher.
def get_teacher_course(
    session: Session,
    course_id: UUID,
    teacher_id: UUID,
) -> Course | None:
    statement = select(Course).where(
        Course.id == course_id,
        Course.teacher_id == teacher_id,
    )
    return session.exec(statement).first()


# List a teacher's courses with optional search and active-state filters.
def list_teacher_courses(
    session: Session,
    teacher_id: UUID,
    search: str | None,
    is_active: bool | None,
    page: int,
    page_size: int,
) -> tuple[list[Course], int]:
    filters = [Course.teacher_id == teacher_id]
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Course.name.ilike(pattern),
                Course.course_code.ilike(pattern),
            )
        )
    if is_active is not None:
        filters.append(Course.is_active == is_active)

    statement = select(Course).where(*filters)
    count_statement = select(func.count()).select_from(Course).where(*filters)
    courses = session.exec(
        statement.order_by(Course.name, Course.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    total = session.exec(count_statement).one()
    return list(courses), total


# Update a course after confirming ownership in the API layer.
def update_course(
    session: Session,
    course: Course,
    data: CourseUpdate,
) -> Course:
    for field_name, value in data.model_dump(exclude_unset=True).items():
        setattr(course, field_name, value)
    course.updated_at = datetime.now(UTC)
    session.add(course)
    session.commit()
    session.refresh(course)
    return course


# Delete a course owned by the authenticated teacher.
def delete_course(session: Session, course: Course) -> None:
    session.delete(course)
    session.commit()