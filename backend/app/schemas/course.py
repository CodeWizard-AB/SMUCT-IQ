# Import timestamps and UUIDs returned by the course API.
from datetime import datetime
from typing import Self
from uuid import UUID

# Import Pydantic validation tools.
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# Validate fields required to create a course.
class CourseCreate(BaseModel):
    course_code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10000)
    educational_level: str | None = Field(default=None, max_length=100)
    academic_year: str | None = Field(default=None, max_length=30)
    is_active: bool = True

    # Normalize course codes for consistent uniqueness checks.
    @field_validator("course_code")
    @classmethod
    def normalize_course_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Course code cannot be blank.")
        return normalized

    # Reject blank names and remove accidental surrounding whitespace.
    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Course name cannot be blank.")
        return normalized


# Validate fields that teachers may change after course creation.
class CourseUpdate(BaseModel):
    course_code: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10000)
    educational_level: str | None = Field(default=None, max_length=100)
    academic_year: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None

    @field_validator("course_code")
    @classmethod
    def normalize_course_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Course code cannot be blank.")
        return normalized

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Course name cannot be blank.")
        return normalized

    # Reject an empty PATCH request rather than returning a false success.
    @model_validator(mode="after")
    def require_update_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one course field must be provided.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Course name cannot be null.")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("Course active state cannot be null.")
        return self


# Return the full course details to the owning teacher.
class CourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    teacher_id: UUID
    course_code: str | None
    name: str
    description: str | None
    educational_level: str | None
    academic_year: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Return course results with pagination metadata.
class CourseListRead(BaseModel):
    items: list[CourseRead]
    total: int
    page: int
    page_size: int