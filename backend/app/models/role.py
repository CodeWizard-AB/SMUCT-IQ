from uuid import UUID, uuid4
from sqlmodel import Field
from backend.app.models.base import TimestampMixin


class Role(TimestampMixin, table=True):
    __tablename__ = "roles"

    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    name: str = Field(
        unique=True,
        index=True,
        max_length=50,
    )

    description: str | None = Field(
        default=None,
        max_length=255,
    )
