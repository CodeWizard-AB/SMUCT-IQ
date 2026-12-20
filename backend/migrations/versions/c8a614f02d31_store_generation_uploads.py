"""store generation instructions and uploaded files

Revision ID: c8a614f02d31
Revises: bd6a31d8e742
Create Date: 2026-12-20 13:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "c8a614f02d31"
down_revision: str | Sequence[str] | None = "bd6a31d8e742"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "generation_jobs",
        sa.Column("instructions", sa.Text(), nullable=True),
    )
    op.create_table(
        "generation_job_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("generation_job_id", sa.Uuid(), nullable=False),
        sa.Column(
            "imagekit_file_id",
            sqlmodel.sql.sqltypes.AutoString(length=100),
            nullable=False,
        ),
        sa.Column(
            "url",
            sqlmodel.sql.sqltypes.AutoString(length=2048),
            nullable=False,
        ),
        sa.Column(
            "filename",
            sqlmodel.sql.sqltypes.AutoString(length=255),
            nullable=False,
        ),
        sa.Column(
            "mime_type",
            sqlmodel.sql.sqltypes.AutoString(length=100),
            nullable=False,
        ),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["generation_job_id"],
            ["generation_jobs.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("imagekit_file_id"),
    )
    op.create_index(
        op.f("ix_generation_job_files_generation_job_id"),
        "generation_job_files",
        ["generation_job_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_generation_job_files_generation_job_id"),
        table_name="generation_job_files",
    )
    op.drop_table("generation_job_files")
    op.drop_column("generation_jobs", "instructions")
