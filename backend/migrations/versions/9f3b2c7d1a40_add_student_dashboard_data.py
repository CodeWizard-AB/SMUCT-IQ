"""add student dashboard data

Revision ID: 9f3b2c7d1a40
Revises: b17c6d9a24ef
Create Date: 2026-12-22 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "9f3b2c7d1a40"
down_revision: str | Sequence[str] | None = "b17c6d9a24ef"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "exams",
        sa.Column("pass_mark", sa.Integer(), nullable=True),
    )
    op.add_column(
        "exams",
        sa.Column(
            "max_attempts",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "exams",
        sa.Column(
            "result_release_policy",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
            server_default="after_close",
        ),
    )
    op.add_column(
        "exams",
        sa.Column(
            "show_correct_answers_after_release",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "exams",
        sa.Column(
            "shuffle_questions",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "exams",
        sa.Column(
            "shuffle_options",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("exams", "max_attempts", server_default=None)
    op.alter_column("exams", "result_release_policy", server_default=None)
    op.alter_column(
        "exams",
        "show_correct_answers_after_release",
        server_default=None,
    )
    op.alter_column("exams", "shuffle_questions", server_default=None)
    op.alter_column("exams", "shuffle_options", server_default=None)

    op.create_table(
        "course_enrollments",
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
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("enrolled_by", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["enrolled_by"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "course_id",
            "student_id",
            name="uq_course_enrollment_student",
        ),
    )
    op.create_index(
        op.f("ix_course_enrollments_course_id"),
        "course_enrollments",
        ["course_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_enrollments_status"),
        "course_enrollments",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_course_enrollments_student_id"),
        "course_enrollments",
        ["student_id"],
        unique=False,
    )

    op.create_table(
        "activity_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("subject_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "action",
            sqlmodel.sql.sqltypes.AutoString(length=80),
            nullable=False,
        ),
        sa.Column(
            "entity_type",
            sqlmodel.sql.sqltypes.AutoString(length=50),
            nullable=True,
        ),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["subject_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_activity_logs_action"),
        "activity_logs",
        ["action"],
        unique=False,
    )
    op.create_index(
        op.f("ix_activity_logs_actor_user_id"),
        "activity_logs",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_activity_logs_entity_id"),
        "activity_logs",
        ["entity_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_activity_logs_entity_type"),
        "activity_logs",
        ["entity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_activity_logs_occurred_at"),
        "activity_logs",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_activity_logs_subject_user_id"),
        "activity_logs",
        ["subject_user_id"],
        unique=False,
    )

    op.create_table(
        "exam_attempts",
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
        sa.Column("exam_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("course_enrollment_id", sa.Uuid(), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column(
            "grading_status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column("max_score", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("time_spent_seconds", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["course_enrollment_id"],
            ["course_enrollments.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"]),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "exam_id",
            "student_id",
            "attempt_number",
            name="uq_exam_attempt_number",
        ),
    )
    op.create_index(
        op.f("ix_exam_attempts_course_enrollment_id"),
        "exam_attempts",
        ["course_enrollment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_attempts_exam_id"),
        "exam_attempts",
        ["exam_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_attempts_grading_status"),
        "exam_attempts",
        ["grading_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_attempts_status"),
        "exam_attempts",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_attempts_student_id"),
        "exam_attempts",
        ["student_id"],
        unique=False,
    )

    op.create_table(
        "exam_results",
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
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("exam_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("max_score", sa.Integer(), nullable=False),
        sa.Column("obtained_score", sa.Integer(), nullable=False),
        sa.Column("percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column(
            "grading_status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column(
            "publication_status",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
        ),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["attempt_id"], ["exam_attempts.id"]),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"]),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_exam_results_attempt_id"),
        "exam_results",
        ["attempt_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_exam_results_exam_id"),
        "exam_results",
        ["exam_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_results_grading_status"),
        "exam_results",
        ["grading_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_results_publication_status"),
        "exam_results",
        ["publication_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_exam_results_student_id"),
        "exam_results",
        ["student_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_exam_results_student_id"), table_name="exam_results")
    op.drop_index(
        op.f("ix_exam_results_publication_status"),
        table_name="exam_results",
    )
    op.drop_index(
        op.f("ix_exam_results_grading_status"),
        table_name="exam_results",
    )
    op.drop_index(op.f("ix_exam_results_exam_id"), table_name="exam_results")
    op.drop_index(
        op.f("ix_exam_results_attempt_id"),
        table_name="exam_results",
    )
    op.drop_table("exam_results")

    op.drop_index(
        op.f("ix_exam_attempts_student_id"),
        table_name="exam_attempts",
    )
    op.drop_index(
        op.f("ix_exam_attempts_status"),
        table_name="exam_attempts",
    )
    op.drop_index(
        op.f("ix_exam_attempts_grading_status"),
        table_name="exam_attempts",
    )
    op.drop_index(op.f("ix_exam_attempts_exam_id"), table_name="exam_attempts")
    op.drop_index(
        op.f("ix_exam_attempts_course_enrollment_id"),
        table_name="exam_attempts",
    )
    op.drop_table("exam_attempts")

    op.drop_index(
        op.f("ix_activity_logs_subject_user_id"),
        table_name="activity_logs",
    )
    op.drop_index(
        op.f("ix_activity_logs_occurred_at"),
        table_name="activity_logs",
    )
    op.drop_index(
        op.f("ix_activity_logs_entity_type"),
        table_name="activity_logs",
    )
    op.drop_index(
        op.f("ix_activity_logs_entity_id"),
        table_name="activity_logs",
    )
    op.drop_index(
        op.f("ix_activity_logs_actor_user_id"),
        table_name="activity_logs",
    )
    op.drop_index(op.f("ix_activity_logs_action"), table_name="activity_logs")
    op.drop_table("activity_logs")

    op.drop_index(
        op.f("ix_course_enrollments_student_id"),
        table_name="course_enrollments",
    )
    op.drop_index(
        op.f("ix_course_enrollments_status"),
        table_name="course_enrollments",
    )
    op.drop_index(
        op.f("ix_course_enrollments_course_id"),
        table_name="course_enrollments",
    )
    op.drop_table("course_enrollments")

    op.drop_column("exams", "shuffle_options")
    op.drop_column("exams", "shuffle_questions")
    op.drop_column("exams", "show_correct_answers_after_release")
    op.drop_column("exams", "result_release_policy")
    op.drop_column("exams", "max_attempts")
    op.drop_column("exams", "pass_mark")
