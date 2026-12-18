from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import DateTime
from sqlmodel import Field
from backend.app.models.base import TimestampMixin


class RefreshSession(TimestampMixin, table=True):
    __tablename__ = "refresh_sessions"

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

    revoked_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )

    last_used_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )

    user_agent: str | None = Field(
        default=None,
        max_length=512,
    )

    ip_address: str | None = Field(
        default=None,
        max_length=45,
    )

    replaced_by_session_id: UUID | None = Field(
        default=None,
        foreign_key="refresh_sessions.id",
    )
