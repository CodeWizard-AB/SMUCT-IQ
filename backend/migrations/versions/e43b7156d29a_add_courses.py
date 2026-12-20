"""add teacher courses

Revision ID: e43b7156d29a
Revises: c8a614f02d31
Create Date: 2026-12-20 15:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "e43b7156d29a"
down_revision: str | Sequence[str] | None = "c8a614f02d31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.Column("updated_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("teacher_id", sa.Uuid(), nullable=False),
        sa.Column("course_code", sqlmodel.sql.sqltypes.AutoString(length=32)),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=150), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column(
            "educational_level",
            sqlmodel.sql.sqltypes.AutoString(length=100),
        ),
        sa.Column(
            "academic_year",
            sqlmodel.sql.sqltypes.AutoString(length=30),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "teacher_id",
            "course_code",
            name="uq_course_teacher_code",
        ),
    )
    op.create_index(
        op.f("ix_courses_teacher_id"),
        "courses",
        ["teacher_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_courses_teacher_id"), table_name="courses")
    op.drop_table("courses")