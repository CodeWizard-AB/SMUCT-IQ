from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import DateTime
from sqlmodel import Field
from backend.app.models.base import TimestampMixin


class EmailVerificationToken(TimestampMixin, table=True):
    __tablename__ = "email_verification_tokens"

    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    user_id: UUID = Field(
        foreign_key="users.id",
        index=True,
    )

    token_hash: str = Field(
        unique=True,
        index=True,
        max_length=64,
    )

    expires_at: datetime = Field(
        sa_type=DateTime(timezone=True),
    )

    used_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
