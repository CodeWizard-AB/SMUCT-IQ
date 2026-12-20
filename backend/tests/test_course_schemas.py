# Import pytest and Pydantic validation errors.
import pytest
from pydantic import ValidationError

# Import course request schemas.
from backend.app.schemas.course import CourseCreate, CourseUpdate


# Normalize course names and codes for consistent storage.
def test_course_create_normalizes_name_and_code():
    course = CourseCreate(name="  Database Systems ", course_code=" cs-101 ")

    assert course.name == "Database Systems"
    assert course.course_code == "CS-101"
    assert course.is_active is True


# Reject whitespace-only course names.
def test_course_create_rejects_blank_name():
    with pytest.raises(ValidationError):
        CourseCreate(name="   ")


# Require PATCH requests to contain at least one field.
def test_course_update_rejects_empty_patch():
    with pytest.raises(ValidationError):
        CourseUpdate()


# Allow teachers to deactivate a course with a partial update.
def test_course_update_accepts_active_state_change():
    update = CourseUpdate(is_active=False)

    assert update.model_dump(exclude_unset=True) == {"is_active": False}


# Reject explicit null for the required course name.
def test_course_update_rejects_null_name():
    with pytest.raises(ValidationError):
        CourseUpdate(name=None)