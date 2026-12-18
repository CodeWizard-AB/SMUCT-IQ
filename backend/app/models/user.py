from uuid import UUID, uuid4
from sqlmodel import Field
from backend.app.models.base import TimestampMixin

class User(TimestampMixin, table=True):
    __tablename__ = "users"

    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    email: str = Field(
        unique=True,
        index=True,
        max_length=320,
    )

    password_hash: str = Field(
        max_length=255,
    )

    full_name: str = Field(
        max_length=150,
    )

    is_active: bool = Field(
        default=True,
    )

    is_verified: bool = Field(
        default=False,
    )
