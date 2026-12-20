# Import precise percentage storage and UUID identifiers.
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Numeric
from sqlmodel import Field

from backend.app.models.base import TimestampMixin


# Store a calculated and releasable result for one exam attempt.
class ExamResult(TimestampMixin, table=True):
    __tablename__ = "exam_results"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    attempt_id: UUID = Field(
        foreign_key="exam_attempts.id",
        unique=True,
        index=True,
    )
    exam_id: UUID = Field(foreign_key="exams.id", index=True)
    student_id: UUID = Field(foreign_key="users.id", index=True)
    max_score: int = Field(ge=0)
    obtained_score: int = Field(default=0, ge=0)
    percentage: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        le=100,
        sa_type=Numeric(5, 2),
    )
    passed: bool | None = Field(default=None)
    grading_status: str = Field(default="pending", max_length=20, index=True)
    publication_status: str = Field(default="pending", max_length=20, index=True)
    calculated_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
    published_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )
