"""drop strategy source

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-24

策略层的单来源字段是伪需求：策略天然多来源，来源记在关联的题目（案例）层。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("techniques") as batch_op:
        batch_op.drop_column("source")


def downgrade() -> None:
    with op.batch_alter_table("techniques") as batch_op:
        batch_op.add_column(sa.Column("source", sa.Text(), nullable=True))
