# Import datetime to represent timestamps.
from datetime import datetime

# Import UUID to represent user and role identifiers.
from uuid import UUID

# Import BaseModel to define API response schemas.
from pydantic import BaseModel, ConfigDict, EmailStr, Field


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
