"""Restore score-bound triggers after the M04 rubric_scores batch rebuild.

Revision ID: e391b4f7026c
Revises: d6e40a9f01b7
"""
from typing import Sequence, Union

from alembic import op


revision: str = "e391b4f7026c"
down_revision: Union[str, Sequence[str], None] = "d6e40a9f01b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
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


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_bounded_update")
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_scores_bounded_insert")
