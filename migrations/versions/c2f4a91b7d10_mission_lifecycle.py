"""Mission lifecycle and persistent Main wakeups.

Revision ID: c2f4a91b7d10
Revises: ab71c0d28e44
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c2f4a91b7d10"
down_revision: str | Sequence[str] | None = "ab71c0d28e44"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "app"
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "missions",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("session_id", UUID, sa.ForeignKey(f"{SCHEMA}.sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column("main_state", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("execution_run_id", UUID, nullable=True),
        sa.Column("execution_owner_generation", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("execution_control_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("decision_run_id", UUID, nullable=True),
        sa.Column("decision_ref", sa.String(length=160), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idle_signature", sa.String(length=64), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema=SCHEMA,
    )
    op.create_index("ix_missions_session_created", "missions", ["session_id", "created_at"], schema=SCHEMA)
    op.create_index("ix_missions_dispatch", "missions", ["status", "next_review_at"], schema=SCHEMA)
    op.add_column("runs", sa.Column("mission_id", UUID, nullable=True), schema=SCHEMA)
    op.create_foreign_key(
        "fk_runs_mission_id_missions", "runs", "missions", ["mission_id"], ["id"],
        source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_index("ix_runs_mission_created", "runs", ["mission_id", "created_at"], schema=SCHEMA)
    op.add_column("agent_delegations", sa.Column("mission_id", UUID, nullable=True), schema=SCHEMA)
    op.create_foreign_key(
        "fk_agent_delegations_mission_id_missions", "agent_delegations", "missions",
        ["mission_id"], ["id"], source_schema=SCHEMA, referent_schema=SCHEMA, ondelete="SET NULL",
    )
    op.create_table(
        "mission_events",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("mission_id", UUID, sa.ForeignKey(f"{SCHEMA}.missions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", UUID, sa.ForeignKey(f"{SCHEMA}.sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("source_delegation_id", UUID, sa.ForeignKey(f"{SCHEMA}.agent_delegations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_run_id", UUID, nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_run_id", UUID, nullable=True),
        sa.Column("delivery_message_id", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_mission_events_dispatch", "mission_events", ["mission_id", "delivered_at", "available_at"], schema=SCHEMA
    )
    op.create_index(
        "ix_mission_events_claim", "mission_events", ["claimed_run_id", "delivered_at"], schema=SCHEMA
    )


def downgrade() -> None:
    op.drop_table("mission_events", schema=SCHEMA)
    op.drop_constraint("fk_agent_delegations_mission_id_missions", "agent_delegations", schema=SCHEMA, type_="foreignkey")
    op.drop_column("agent_delegations", "mission_id", schema=SCHEMA)
    op.drop_index("ix_runs_mission_created", table_name="runs", schema=SCHEMA)
    op.drop_constraint("fk_runs_mission_id_missions", "runs", schema=SCHEMA, type_="foreignkey")
    op.drop_column("runs", "mission_id", schema=SCHEMA)
    op.drop_table("missions", schema=SCHEMA)
