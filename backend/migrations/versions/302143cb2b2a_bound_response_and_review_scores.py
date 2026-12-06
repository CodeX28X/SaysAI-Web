"""Bound rubric, response, and teacher review values

Revision ID: 302143cb2b2a
Revises: c99c8cea30d4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "302143cb2b2a"
down_revision: Union[str, Sequence[str], None] = "c99c8cea30d4"
branch_labels = None
depends_on = None


MAX_POINTS_TRIGGERS = [
    "CREATE TRIGGER trg_rubric_criteria_points_insert BEFORE INSERT ON rubric_criteria WHEN NEW.max_points < 1 OR NEW.max_points > 100 BEGIN SELECT RAISE(ABORT, 'criterion points must be between 1 and 100'); END",
    "CREATE TRIGGER trg_rubric_criteria_points_update BEFORE UPDATE ON rubric_criteria WHEN NEW.max_points < 1 OR NEW.max_points > 100 BEGIN SELECT RAISE(ABORT, 'criterion points must be between 1 and 100'); END",
]



def upgrade() -> None:
    with op.batch_alter_table("student_responses", naming_convention={"ck": "%(constraint_name)s"}) as batch:
        batch.create_check_constraint("ck_student_responses_duration_nonnegative", "duration_seconds IS NULL OR duration_seconds >= 0")
        batch.create_check_constraint("ck_student_responses_transcription_status_valid", "transcription_status IN ('not_started', 'processing', 'complete', 'failed')")
    with op.batch_alter_table("teacher_reviews", naming_convention={"ck": "%(constraint_name)s"}) as batch:
        batch.create_check_constraint("ck_teacher_reviews_total_points_nonnegative", "total_points >= 0")
        batch.create_check_constraint("ck_teacher_reviews_final_score_bounded", "final_score BETWEEN 0 AND total_points")
    for trigger in MAX_POINTS_TRIGGERS:
        op.execute(trigger)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_criteria_points_update")
    op.execute("DROP TRIGGER IF EXISTS trg_rubric_criteria_points_insert")
    with op.batch_alter_table("teacher_reviews", naming_convention={"ck": "%(constraint_name)s"}) as batch:
        batch.drop_constraint("ck_teacher_reviews_final_score_bounded", type_="check")
        batch.drop_constraint("ck_teacher_reviews_total_points_nonnegative", type_="check")
    with op.batch_alter_table("student_responses", naming_convention={"ck": "%(constraint_name)s"}) as batch:
        batch.drop_constraint("ck_student_responses_transcription_status_valid", type_="check")
        batch.drop_constraint("ck_student_responses_duration_nonnegative", type_="check")
