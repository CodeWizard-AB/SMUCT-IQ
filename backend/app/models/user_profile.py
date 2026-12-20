# Import UUID helpers and SQLModel field definitions.
from uuid import UUID

from sqlmodel import Field

from backend.app.models.base import TimestampMixin


# Store optional contact and institution-specific profile information.
class UserProfile(TimestampMixin, table=True):
    __tablename__ = "user_profiles"

    user_id: UUID = Field(
        foreign_key="users.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    phone_number: str | None = Field(default=None, max_length=32)
    avatar_url: str | None = Field(default=None, max_length=2048)
    institution_name: str | None = Field(default=None, max_length=200)
    department: str | None = Field(default=None, max_length=150)
    student_number: str | None = Field(
        default=None,
        unique=True,
        index=True,
        max_length=80,
    )
    employee_number: str | None = Field(
        default=None,
        unique=True,
        index=True,
        max_length=80,
    )
    program: str | None = Field(default=None, max_length=150)
    academic_year: str | None = Field(default=None, max_length=30)
    timezone_name: str = Field(default="UTC", max_length=64)
