# Import JSON storage, timestamp types, and UUID helpers.
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, Text
from sqlmodel import Field, SQLModel


# Record user-visible and administrative actions for activity feeds and audit.
class ActivityLog(SQLModel, table=True):
    __tablename__ = "activity_logs"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    actor_user_id: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
        ondelete="SET NULL",
    )
    subject_user_id: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
        ondelete="SET NULL",
    )
    action: str = Field(max_length=80, index=True)
    entity_type: str | None = Field(default=None, max_length=50, index=True)
    entity_id: UUID | None = Field(default=None, index=True)
    summary: str = Field(sa_type=Text)
    details: dict[str, Any] | None = Field(default=None, sa_type=JSON)
    occurred_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_type=DateTime(timezone=True),
        index=True,
    )
