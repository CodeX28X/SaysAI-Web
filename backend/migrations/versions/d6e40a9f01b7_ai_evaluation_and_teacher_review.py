"""Add validated AI evaluation evidence and immutable teacher review data.

Revision ID: d6e40a9f01b7
Revises: f70ab81c4d20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d6e40a9f01b7"
down_revision: Union[str, Sequence[str], None] = "f70ab81c4d20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "teacher_feedback_draft" not in {item["name"] for item in inspector.get_columns("assessment_sessions")}:
        with op.batch_alter_table("assessment_sessions") as batch:
            batch.add_column(sa.Column("teacher_feedback_draft", sa.Text(), nullable=True))

    inspector = sa.inspect(op.get_bind())
    if "transcript_corrected_at" not in {item["name"] for item in inspector.get_columns("student_responses")}:
        with op.batch_alter_table("student_responses") as batch:
            batch.add_column(sa.Column("transcript_corrected_at", sa.DateTime(timezone=True), nullable=True))

    inspector = sa.inspect(op.get_bind())
    ai_columns = {item["name"] for item in inspector.get_columns("ai_evaluations")}
    ai_checks = {item.get("name") for item in inspector.get_check_constraints("ai_evaluations")}
    ai_uniques = {item.get("name") for item in inspector.get_unique_constraints("ai_evaluations")}
    with op.batch_alter_table("ai_evaluations") as batch:
        if op.f("ck_ai_evaluations_status_valid") in ai_checks:
            batch.drop_constraint(op.f("ck_ai_evaluations_status_valid"), type_="check")
        if op.f("ck_ai_evaluations_draft_score_bounded") in ai_checks:
            batch.drop_constraint(op.f("ck_ai_evaluations_draft_score_bounded"), type_="check")
        if not next(item for item in inspector.get_columns("ai_evaluations") if item["name"] == "draft_score")["nullable"]:
            batch.alter_column("draft_score", existing_type=sa.Integer(), nullable=True)
        additions = [
            sa.Column("strengths", sa.JSON(), nullable=False, server_default="[]"),
            sa.Column("areas_for_improvement", sa.JSON(), nullable=False, server_default="[]"),
            sa.Column("model_identifier", sa.String(length=120), nullable=True),
            sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("source_transcript_version", sa.String(length=30), nullable=False, server_default="original"),
            sa.Column("insufficient_evidence", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("failure_code", sa.String(length=80), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        ]
        for column in additions:
            if column.name not in ai_columns:
                batch.add_column(column)
        batch.create_check_constraint("status_valid", "status IN ('processing', 'draft', 'failed')")
        batch.create_check_constraint("draft_score_bounded", "draft_score IS NULL OR draft_score BETWEEN 0 AND total_points")
        if op.f("uq_ai_evaluations_session_id") not in ai_uniques:
            batch.create_unique_constraint(op.f("uq_ai_evaluations_session_id"), ["session_id", "attempt_number"])
    if "uq_ai_evaluations_one_processing" not in {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("ai_evaluations")}:
        op.create_index("uq_ai_evaluations_one_processing", "ai_evaluations", ["session_id"], unique=True, sqlite_where=sa.text("status = 'processing'"))

    inspector = sa.inspect(op.get_bind())
    rubric_columns = {item["name"] for item in inspector.get_columns("rubric_scores")}
    rubric_checks = {item.get("name") for item in inspector.get_check_constraints("rubric_scores")}
    rubric_fks = {item.get("name") for item in inspector.get_foreign_keys("rubric_scores")}
    with op.batch_alter_table("rubric_scores") as batch:
        if op.f("ck_rubric_scores_ai_score_nonnegative") in rubric_checks:
            batch.drop_constraint(op.f("ck_rubric_scores_ai_score_nonnegative"), type_="check")
        if not next(item for item in inspector.get_columns("rubric_scores") if item["name"] == "ai_recommended_points")["nullable"]:
            batch.alter_column("ai_recommended_points", existing_type=sa.Integer(), nullable=True)
        if "evidence_response_id" not in rubric_columns:
            batch.add_column(sa.Column("evidence_response_id", sa.Integer(), nullable=True))
        if op.f("fk_rubric_scores_evidence_response_id_student_responses") not in rubric_fks:
            batch.create_foreign_key(op.f("fk_rubric_scores_evidence_response_id_student_responses"), "student_responses", ["evidence_response_id"], ["id"], ondelete="RESTRICT")
        if "insufficient_evidence" not in rubric_columns:
            batch.add_column(sa.Column("insufficient_evidence", sa.Boolean(), nullable=False, server_default=sa.false()))
        if "teacher_feedback" not in rubric_columns:
            batch.add_column(sa.Column("teacher_feedback", sa.Text(), nullable=True))
        batch.create_check_constraint("ai_score_nonnegative", "ai_recommended_points IS NULL OR ai_recommended_points >= 0")
    if "ix_rubric_scores_evidence_response_id" not in {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("rubric_scores")}:
        op.create_index("ix_rubric_scores_evidence_response_id", "rubric_scores", ["evidence_response_id"])

    # SQLite batch table replacement removes table-bound triggers from prior migrations.
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_bounded_insert")
    op.execute("""CREATE TRIGGER trg_rubric_scores_bounded_insert BEFORE INSERT ON rubric_scores
        WHEN (NEW.ai_recommended_points IS NOT NULL AND NEW.ai_recommended_points > (SELECT max_points FROM rubric_criteria WHERE id = NEW.criterion_id))
          OR (NEW.teacher_confirmed_points IS NOT NULL AND NEW.teacher_confirmed_points > (SELECT max_points FROM rubric_criteria WHERE id = NEW.criterion_id))
        BEGIN SELECT RAISE(ABORT, 'rubric score exceeds criterion maximum'); END""")
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_bounded_update")
    op.execute("""CREATE TRIGGER trg_rubric_scores_bounded_update BEFORE UPDATE ON rubric_scores
        WHEN (NEW.ai_recommended_points IS NOT NULL AND NEW.ai_recommended_points > (SELECT max_points FROM rubric_criteria WHERE id = NEW.criterion_id))
          OR (NEW.teacher_confirmed_points IS NOT NULL AND NEW.teacher_confirmed_points > (SELECT max_points FROM rubric_criteria WHERE id = NEW.criterion_id))
        BEGIN SELECT RAISE(ABORT, 'rubric score exceeds criterion maximum'); END""")

    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_ai_evidence_immutable")
    op.execute("""
        CREATE TRIGGER trg_rubric_scores_ai_evidence_immutable
        BEFORE UPDATE ON rubric_scores
        WHEN NEW.evaluation_id != OLD.evaluation_id
          OR NEW.criterion_id != OLD.criterion_id
          OR NEW.ai_recommended_points IS NOT OLD.ai_recommended_points
          OR NEW.explanation != OLD.explanation
          OR NEW.transcript_evidence != OLD.transcript_evidence
          OR NEW.evidence_response_id IS NOT OLD.evidence_response_id
          OR NEW.insufficient_evidence != OLD.insufficient_evidence
        BEGIN SELECT RAISE(ABORT, 'original AI evaluation evidence is immutable'); END
    """)
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_finalized_immutable")
    op.execute("""
        CREATE TRIGGER trg_rubric_scores_finalized_immutable
        BEFORE UPDATE ON rubric_scores
        WHEN (NEW.teacher_confirmed_points IS NOT OLD.teacher_confirmed_points OR NEW.teacher_feedback IS NOT OLD.teacher_feedback)
          AND EXISTS (
              SELECT 1 FROM ai_evaluations e JOIN assessment_sessions s ON s.id = e.session_id
              WHERE e.id = OLD.evaluation_id AND s.status = 'finalized'
          )
        BEGIN SELECT RAISE(ABORT, 'finalized teacher scores are immutable'); END
    """)
    op.execute("DROP TRIGGER IF EXISTS trg_teacher_reviews_immutable_update")
    op.execute("""
        CREATE TRIGGER trg_teacher_reviews_immutable_update
        BEFORE UPDATE ON teacher_reviews
        BEGIN SELECT RAISE(ABORT, 'finalized teacher review is immutable'); END
    """)
    op.execute("DROP TRIGGER IF EXISTS trg_teacher_reviews_immutable_delete")
    op.execute("""
        CREATE TRIGGER trg_teacher_reviews_immutable_delete
        BEFORE DELETE ON teacher_reviews
        BEGIN SELECT RAISE(ABORT, 'finalized teacher review is immutable'); END
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_teacher_reviews_immutable_delete")
    op.execute("DROP TRIGGER IF EXISTS trg_teacher_reviews_immutable_update")
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_finalized_immutable")
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_ai_evidence_immutable")
    op.drop_index("ix_rubric_scores_evidence_response_id", table_name="rubric_scores")
    with op.batch_alter_table("rubric_scores") as batch:
        batch.drop_constraint(op.f("ck_rubric_scores_ai_score_nonnegative"), type_="check")
        batch.drop_constraint(op.f("fk_rubric_scores_evidence_response_id_student_responses"), type_="foreignkey")
        batch.drop_column("teacher_feedback")
        batch.drop_column("insufficient_evidence")
        batch.drop_column("evidence_response_id")
        batch.alter_column("ai_recommended_points", existing_type=sa.Integer(), nullable=False)
        batch.create_check_constraint("ai_score_nonnegative", "ai_recommended_points >= 0")
    op.drop_index("uq_ai_evaluations_one_processing", table_name="ai_evaluations")
    with op.batch_alter_table("ai_evaluations") as batch:
        batch.drop_constraint(op.f("uq_ai_evaluations_session_id"), type_="unique")
        batch.drop_constraint(op.f("ck_ai_evaluations_status_valid"), type_="check")
        batch.drop_constraint(op.f("ck_ai_evaluations_draft_score_bounded"), type_="check")
        for name in ("completed_at", "started_at", "failure_code", "insufficient_evidence", "source_transcript_version", "attempt_number", "model_identifier", "areas_for_improvement", "strengths"):
            batch.drop_column(name)
        batch.alter_column("draft_score", existing_type=sa.Integer(), nullable=False, server_default="0")
        batch.create_check_constraint("status_valid", "status IN ('draft', 'failed')")
        batch.create_check_constraint("draft_score_bounded", "draft_score >= 0 AND draft_score <= total_points")
    with op.batch_alter_table("student_responses") as batch:
        batch.drop_column("transcript_corrected_at")
    with op.batch_alter_table("assessment_sessions") as batch:
        batch.drop_column("teacher_feedback_draft")
