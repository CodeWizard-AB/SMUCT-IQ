"""add question bank metadata

Revision ID: 4d7e2c1a9f10
Revises: 0ac12f254800
Create Date: 2026-12-20 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision: str = "4d7e2c1a9f10"
down_revision: Union[str, Sequence[str], None] = "0ac12f254800"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("marks", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "questions",
        sa.Column(
            "educational_level",
            sqlmodel.sql.sqltypes.AutoString(length=100),
            nullable=True,
        ),
    )
    op.add_column(
        "questions",
        sa.Column(
            "language",
            sqlmodel.sql.sqltypes.AutoString(length=50),
            nullable=False,
            server_default="English",
        ),
    )
    op.add_column(
        "questions",
        sa.Column("correct_answer", sa.Text(), nullable=True),
    )
    op.alter_column("questions", "marks", server_default=None)
    op.alter_column("questions", "language", server_default=None)


def downgrade() -> None:
    op.drop_column("questions", "correct_answer")
    op.drop_column("questions", "language")
    op.drop_column("questions", "educational_level")
    op.drop_column("questions", "marks")
