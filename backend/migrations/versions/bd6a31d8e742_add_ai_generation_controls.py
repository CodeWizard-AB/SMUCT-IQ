"""add ai generation controls

Revision ID: bd6a31d8e742
Revises: 4d7e2c1a9f10
Create Date: 2026-12-20 12:50:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision: str = "bd6a31d8e742"
down_revision: Union[str, Sequence[str], None] = "4d7e2c1a9f10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generation_jobs",
        sa.Column(
            "question_type",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
            server_default="mcq",
        ),
    )
    op.add_column(
        "generation_jobs",
        sa.Column(
            "educational_level",
            sqlmodel.sql.sqltypes.AutoString(length=100),
            nullable=True,
        ),
    )
    op.add_column(
        "generation_jobs",
        sa.Column(
            "marks",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "generation_jobs",
        sa.Column(
            "language",
            sqlmodel.sql.sqltypes.AutoString(length=50),
            nullable=False,
            server_default="English",
        ),
    )
    op.add_column(
        "generation_jobs",
        sa.Column(
            "mcq_options_count",
            sa.Integer(),
            nullable=False,
            server_default="4",
        ),
    )
    op.alter_column("generation_jobs", "question_type", server_default=None)
    op.alter_column("generation_jobs", "marks", server_default=None)
    op.alter_column("generation_jobs", "language", server_default=None)
    op.alter_column("generation_jobs", "mcq_options_count", server_default=None)


def downgrade() -> None:
    op.drop_column("generation_jobs", "mcq_options_count")
    op.drop_column("generation_jobs", "language")
    op.drop_column("generation_jobs", "marks")
    op.drop_column("generation_jobs", "educational_level")
    op.drop_column("generation_jobs", "question_type")
