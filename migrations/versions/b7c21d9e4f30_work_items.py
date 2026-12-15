"""Persistent work items and bounded idle reviews.

Revision ID: b7c21d9e4f30
Revises: c2f4a91b7d10
Create Date: 2026-11-26

只增加列、表和索引；不清库、不改写历史 Mission/Run/Delegation。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b7c21d9e4f30"
down_revision: str | Sequence[str] | None = "c2f4a91b7d10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "app"
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.add_column(
        "missions",
        sa.Column("idle_rounds", sa.Integer(), nullable=False, server_default="0"),
        schema=SCHEMA,
    )
    op.create_table(
        "work_items",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("mission_id", UUID, sa.ForeignKey(f"{SCHEMA}.missions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", UUID, sa.ForeignKey(f"{SCHEMA}.sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("background", sa.Text(), nullable=False, server_default=""),
        sa.Column("origin_kind", sa.String(length=24), nullable=False, server_default="worker"),
        sa.Column("origin_delegation_id", UUID, nullable=True),
        sa.Column("source_work_item_id", UUID, nullable=True),
        sa.Column("evidence_refs", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("request_digest", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("claimed_by_delegation_id", UUID, nullable=True),
        sa.Column("claim_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("claim_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_operations", sa.Integer(), nullable=False, server_default="32"),
        sa.Column("operations_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("reuse_source_context", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("notify_main_on_completion", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("result_artifact_id", UUID, nullable=True),
        sa.Column("result_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_work_items_origin_delegation_id_agent_delegations", "work_items", "agent_delegations",
        ["origin_delegation_id"], ["id"], source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_work_items_claimed_by_delegation_id_agent_delegations", "work_items", "agent_delegations",
        ["claimed_by_delegation_id"], ["id"], source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_work_items_source_work_item_id_work_items", "work_items", "work_items",
        ["source_work_item_id"], ["id"], source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_work_item_idempotency", "work_items", ["mission_id", "idempotency_key"], schema=SCHEMA
    )
    op.create_index(
        "ix_work_items_mission_state", "work_items", ["mission_id", "state", "created_at"], schema=SCHEMA
    )
    op.create_check_constraint(
        "ck_work_items_work_item_operations_nonnegative", "work_items", "operations_used >= 0", schema=SCHEMA
    )
    op.create_check_constraint(
        "ck_work_items_work_item_max_operations_positive", "work_items", "max_operations >= 1", schema=SCHEMA
    )
    op.add_column("agent_delegations", sa.Column("work_item_id", UUID, nullable=True), schema=SCHEMA)
    op.create_foreign_key(
        "fk_agent_delegations_work_item_id_work_items", "agent_delegations", "work_items",
        ["work_item_id"], ["id"], source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_index(
        "ix_agent_delegations_work_item", "agent_delegations", ["work_item_id", "state"], schema=SCHEMA
    )


def downgrade() -> None:
    op.drop_index("ix_agent_delegations_work_item", table_name="agent_delegations", schema=SCHEMA)
    op.drop_constraint(
        "fk_agent_delegations_work_item_id_work_items", "agent_delegations", schema=SCHEMA, type_="foreignkey"
    )
    op.drop_column("agent_delegations", "work_item_id", schema=SCHEMA)
    op.drop_index("ix_work_items_mission_state", table_name="work_items", schema=SCHEMA)
    op.drop_constraint("ck_work_items_work_item_max_operations_positive", "work_items", schema=SCHEMA, type_="check")
    op.drop_constraint("ck_work_items_work_item_operations_nonnegative", "work_items", schema=SCHEMA, type_="check")
    op.drop_constraint("uq_work_item_idempotency", "work_items", schema=SCHEMA, type_="unique")
    op.drop_constraint("fk_work_items_source_work_item_id_work_items", "work_items", schema=SCHEMA, type_="foreignkey")
    op.drop_constraint(
        "fk_work_items_claimed_by_delegation_id_agent_delegations", "work_items", schema=SCHEMA, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_work_items_origin_delegation_id_agent_delegations", "work_items", schema=SCHEMA, type_="foreignkey"
    )
    op.drop_table("work_items", schema=SCHEMA)
    op.drop_column("missions", "idle_rounds", schema=SCHEMA)
