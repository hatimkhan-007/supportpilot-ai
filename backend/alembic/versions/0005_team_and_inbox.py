"""Support team members, conversation assignment and handoff tracking.

Revision ID: 0005_team_inbox
Revises: 0004_conversations
Create Date: 2026-11-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_team_inbox"
down_revision: Union[str, Sequence[str], None] = "0004_conversations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "team_members",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_id", sa.Integer(), sa.ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("label", sa.String(150), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("invite_token_hash", sa.String(64), nullable=True),
        sa.Column("invite_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("business_id", "user_id", name="uq_team_member_business_user"),
    )
    op.create_index("ix_team_members_id", "team_members", ["id"])
    op.create_index("ix_team_members_business_id", "team_members", ["business_id"])
    op.create_index("ix_team_members_user_id", "team_members", ["user_id"])
    op.create_index("ix_team_members_invite_token_hash", "team_members", ["invite_token_hash"], unique=True)

    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("assigned_to_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("handoff_requested_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key(
            "fk_conversations_assigned_to_id_users", "users", ["assigned_to_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_conversations_assigned_to_id", ["assigned_to_id"])

    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("author_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_messages_author_id_users", "users", ["author_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("messages") as batch:
        batch.drop_constraint("fk_messages_author_id_users", type_="foreignkey")
        batch.drop_column("author_id")
    with op.batch_alter_table("conversations") as batch:
        batch.drop_index("ix_conversations_assigned_to_id")
        batch.drop_constraint("fk_conversations_assigned_to_id_users", type_="foreignkey")
        batch.drop_column("handoff_requested_at")
        batch.drop_column("assigned_to_id")
    op.drop_table("team_members")
