
# Import UUID support for primary keys.
from uuid import UUID, uuid4
from sqlmodel import Field
from backend.app.models.base import TimestampMixin


class Permission(TimestampMixin, table=True):
    __tablename__ = "permissions"

    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    code: str = Field(
        unique=True,
        index=True,
        max_length=100,
    )

    description: str | None = Field(
        default=None,
        max_length=255,
    )
