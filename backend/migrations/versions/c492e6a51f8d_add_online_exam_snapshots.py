"""add online exam snapshots and saved answers

Revision ID: c492e6a51f8d
Revises: 9f3b2c7d1a40
Create Date: 2026-12-20 19:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "c492e6a51f8d"
down_revision: str | Sequence[str] | None = "9f3b2c7d1a40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "attempt_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("source_question_id", sa.Uuid(), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column(
            "question_type",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column(
            "difficulty",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=True,
        ),
        sa.Column(
            "topic",
            sqlmodel.sql.sqltypes.AutoString(length=255),
            nullable=True,
        ),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("correct_answer", sa.Text(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("marks", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["exam_attempts.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_question_id"],
            ["questions.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "attempt_id",
            "position",
            name="uq_attempt_question_position",
        ),
    )
    op.create_index(
        op.f("ix_attempt_questions_attempt_id"),
        "attempt_questions",
        ["attempt_id"],
        unique=False,
    )

    op.create_table(
        "attempt_question_options",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_question_id", sa.Uuid(), nullable=False),
        sa.Column("source_option_id", sa.Uuid(), nullable=True),
        sa.Column(
            "option_text",
            sqlmodel.sql.sqltypes.AutoString(),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["attempt_question_id"],
            ["attempt_questions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_option_id"],
            ["question_options.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "attempt_question_id",
            "position",
            name="uq_attempt_option_position",
        ),
    )
    op.create_index(
        op.f("ix_attempt_question_options_attempt_question_id"),
        "attempt_question_options",
        ["attempt_question_id"],
        unique=False,
    )

    op.create_table(
        "student_answers",
        sa.Column(
            "created_at",
            sqlmodel.sql.sqltypes.UTCDateTime(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sqlmodel.sql.sqltypes.UTCDateTime(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_question_id", sa.Uuid(), nullable=False),
        sa.Column("selected_option_id", sa.Uuid(), nullable=True),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column(
            "grading_status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("awarded_marks", sa.Integer(), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("graded_by", sa.Uuid(), nullable=True),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["attempt_question_id"],
            ["attempt_questions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["graded_by"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["selected_option_id"],
            ["attempt_question_options.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_student_answers_attempt_question_id"),
        "student_answers",
        ["attempt_question_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_student_answers_grading_status"),
        "student_answers",
        ["grading_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_student_answers_grading_status"),
        table_name="student_answers",
    )
    op.drop_index(
        op.f("ix_student_answers_attempt_question_id"),
        table_name="student_answers",
    )
    op.drop_table("student_answers")

    op.drop_index(
        op.f("ix_attempt_question_options_attempt_question_id"),
        table_name="attempt_question_options",
    )
    op.drop_table("attempt_question_options")

    op.drop_index(
        op.f("ix_attempt_questions_attempt_id"),
        table_name="attempt_questions",
    )
    op.drop_table("attempt_questions")
