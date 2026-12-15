"""Mission shared operation budget and work item result trust.

Revision ID: d4a8f1c26b73
Revises: b7c21d9e4f30
Create Date: 2026-11-26

只增加列并放宽一项 CHECK；不清库、不改写历史记录。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4a8f1c26b73"
down_revision: str | Sequence[str] | None = "b7c21d9e4f30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "app"


def upgrade() -> None:
    op.add_column("missions", sa.Column("operations_budget", sa.Integer(), nullable=True), schema=SCHEMA)
    op.add_column(
        "missions",
        sa.Column("operations_allocated", sa.Integer(), nullable=False, server_default="0"),
        schema=SCHEMA,
    )
    op.add_column(
        "missions",
        sa.Column("operations_used", sa.Integer(), nullable=False, server_default="0"),
        schema=SCHEMA,
    )
    op.add_column(
        "work_items",
        sa.Column("budget_state", sa.String(length=24), nullable=False, server_default="per_item"),
        schema=SCHEMA,
    )
    op.add_column(
        "work_items",
        sa.Column("result_trust", sa.String(length=16), nullable=False, server_default="pending"),
        schema=SCHEMA,
    )
    op.drop_constraint(
        "ck_work_items_work_item_max_operations_positive", "work_items", schema=SCHEMA, type_="check"
    )
    op.create_check_constraint(
        "ck_work_items_work_item_max_operations_nonnegative",
        "work_items",
        "max_operations >= 0",
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_work_items_work_item_max_operations_nonnegative", "work_items", schema=SCHEMA, type_="check"
    )
    op.create_check_constraint(
        "ck_work_items_work_item_max_operations_positive",
        "work_items",
        "max_operations >= 1",
        schema=SCHEMA,
    )
    op.drop_column("work_items", "result_trust", schema=SCHEMA)
    op.drop_column("work_items", "budget_state", schema=SCHEMA)
    op.drop_column("missions", "operations_used", schema=SCHEMA)
    op.drop_column("missions", "operations_allocated", schema=SCHEMA)
    op.drop_column("missions", "operations_budget", schema=SCHEMA)
