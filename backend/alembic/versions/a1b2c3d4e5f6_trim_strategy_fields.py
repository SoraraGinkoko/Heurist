"""trim strategy fields

Revision ID: a1b2c3d4e5f6
Revises: 4082225a3c9e
Create Date: 2026-11-24

把策略表瘦身到核心字段：
- core_principle 合并进 core_strategy
- limitations / non_applicability 合并进 applicability_conditions
- common_misuse 合并进 pitfalls
- 删除 supporting_cases（改用题目关联）、counterexamples、confidence、verification_records
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "4082225a3c9e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1) 先合并同义字段，避免丢失内容
    op.execute(
        "UPDATE techniques SET core_strategy = COALESCE(core_strategy,'') || '；核心原理：' || core_principle "
        "WHERE core_principle IS NOT NULL AND core_principle != ''"
    )
    op.execute(
        "UPDATE techniques SET applicability_conditions = COALESCE(applicability_conditions,'') || '；限制：' || limitations "
        "WHERE limitations IS NOT NULL AND limitations != ''"
    )
    op.execute(
        "UPDATE techniques SET applicability_conditions = COALESCE(applicability_conditions,'') || '；不适用：' || non_applicability "
        "WHERE non_applicability IS NOT NULL AND non_applicability != ''"
    )
    op.execute(
        "UPDATE techniques SET pitfalls = COALESCE(pitfalls,'') || '；常见错误：' || common_misuse "
        "WHERE common_misuse IS NOT NULL AND common_misuse != ''"
    )

    # 2) 删除冗余列
    with op.batch_alter_table("techniques") as batch_op:
        batch_op.drop_column("core_principle")
        batch_op.drop_column("non_applicability")
        batch_op.drop_column("supporting_cases")
        batch_op.drop_column("counterexamples")
        batch_op.drop_column("common_misuse")
        batch_op.drop_column("limitations")
        batch_op.drop_column("confidence")
        batch_op.drop_column("verification_records")


def downgrade() -> None:
    with op.batch_alter_table("techniques") as batch_op:
        batch_op.add_column(sa.Column("core_principle", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("non_applicability", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("supporting_cases", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("counterexamples", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("common_misuse", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("limitations", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("confidence", sa.Float(), nullable=False, server_default="0.5"))
        batch_op.add_column(sa.Column("verification_records", sa.Text(), nullable=True))
