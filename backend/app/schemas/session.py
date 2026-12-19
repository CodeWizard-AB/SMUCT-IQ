# Import datetime to represent session timestamps.
from datetime import datetime

# Import UUID to represent session identifiers.
from uuid import UUID

# Import BaseModel and ConfigDict to define the response schema.
from pydantic import BaseModel, ConfigDict


# Define the public information returned about a login session.
class SessionRead(BaseModel):

    # Allow Pydantic to read values from SQLModel objects.
    model_config = ConfigDict(from_attributes=True)

    # Return the session's unique identifier.
    id: UUID

    # Return when this session was created.
    created_at: datetime

    # Return when this session expires.
    expires_at: datetime

    # Return the last time this session was used.
    last_used_at: datetime | None

    # Return the device's user-agent information when available.
    user_agent: str | None

    # Return the client's IP address when available.
    ip_address: str | None

    # Indicate whether this is the current session.
    is_current: bool = False
