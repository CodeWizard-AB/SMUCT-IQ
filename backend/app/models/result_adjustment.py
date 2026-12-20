# Import adjustment timestamps, text storage, and UUID helpers.
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel


# Preserve an audit trail whenever a teacher changes a calculated result.
class ResultAdjustment(SQLModel, table=True):
    __tablename__ = "result_adjustments"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    result_id: UUID = Field(
        foreign_key="exam_results.id",
        index=True,
        ondelete="CASCADE",
    )
    adjusted_by: UUID | None = Field(
        default=None,
        foreign_key="users.id",
        ondelete="SET NULL",
    )
    previous_score: int = Field(ge=0)
    adjusted_score: int = Field(ge=0)
    reason: str = Field(sa_type=Text)
    adjusted_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_type=DateTime(timezone=True),
    )
