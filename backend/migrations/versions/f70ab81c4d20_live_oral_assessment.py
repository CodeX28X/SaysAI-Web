"""Add secure spoken response and adaptive question metadata.

Revision ID: f70ab81c4d20
Revises: 302143cb2b2a
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f70ab81c4d20"
down_revision: Union[str, None] = "302143cb2b2a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("uq_sessions_one_active_student_assessment", table_name="assessment_sessions")
    op.create_index(
        "uq_sessions_one_active_student_assessment",
        "assessment_sessions",
        ["assessment_id", "student_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('in_progress', 'processing_failed')"),
    )

    with op.batch_alter_table("session_questions") as batch:
        batch.add_column(sa.Column("generation_key", sa.String(length=180), nullable=True))
        batch.add_column(sa.Column("generation_model", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("generation_rationale", sa.Text(), nullable=True))
    op.create_index("uq_session_questions_generation_key", "session_questions", ["generation_key"], unique=True)

    with op.batch_alter_table("student_responses") as batch:
        batch.add_column(sa.Column("audio_mime_type", sa.String(length=100), nullable=True))
        batch.add_column(sa.Column("audio_size_bytes", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("audio_sha256", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("transcription_model", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("transcription_language", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("transcription_error", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("transcription_started_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("advancement_status", sa.String(length=24), server_default="not_started", nullable=False))
        batch.add_column(sa.Column("advancement_error", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("advancement_started_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_check_constraint("advancement_status_valid", "advancement_status IN ('not_started', 'processing', 'complete', 'failed')")
        batch.create_check_constraint("audio_size_bounded", "audio_size_bytes IS NULL OR audio_size_bytes BETWEEN 1 AND 15000000")
    op.create_index("uq_student_responses_session_question", "student_responses", ["session_question_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_student_responses_session_question", table_name="student_responses")
    with op.batch_alter_table("student_responses") as batch:
        batch.drop_constraint("audio_size_bounded", type_="check")
        batch.drop_constraint("advancement_status_valid", type_="check")
        for column in ("advancement_started_at", "advancement_error", "advancement_status", "transcription_started_at", "transcription_error", "transcription_language", "transcription_model", "audio_sha256", "audio_size_bytes", "audio_mime_type"):
            batch.drop_column(column)

    op.drop_index("uq_session_questions_generation_key", table_name="session_questions")
    with op.batch_alter_table("session_questions") as batch:
        for column in ("generation_rationale", "generation_model", "generation_key"):
            batch.drop_column(column)

    op.drop_index("uq_sessions_one_active_student_assessment", table_name="assessment_sessions")
    op.create_index(
        "uq_sessions_one_active_student_assessment",
        "assessment_sessions",
        ["assessment_id", "student_id"],
        unique=True,
        sqlite_where=sa.text("status = 'in_progress'"),
    )
