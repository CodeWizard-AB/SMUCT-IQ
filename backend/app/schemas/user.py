# Import datetime to represent timestamps.
from datetime import datetime
from typing import Self

# Import UUID to represent user and role identifiers.
from uuid import UUID

# Import BaseModel to define API response schemas.
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


# Define the public information returned about a user.
class UserRead(BaseModel):

    # Allow Pydantic to read values directly from SQLModel objects.
    model_config = ConfigDict(from_attributes=True)

    # Return the user's unique identifier.
    id: UUID

    # Return the user's email address.
    email: EmailStr

    # Return the user's full name.
    full_name: str

    # Indicate whether the account is active.
    is_active: bool

    # Indicate whether the email address has been verified.
    is_verified: bool

    # Return the user's assigned role names.
    roles: list[str] = Field(default_factory=list)

    # Return when the user account was created.
    created_at: datetime


# Allow an authenticated user to update their display name.
class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least two characters.")
        return normalized

    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one user field must be provided.")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("Full name cannot be null.")
        return self
