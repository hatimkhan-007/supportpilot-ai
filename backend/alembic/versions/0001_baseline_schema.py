"""Baseline schema: users, businesses, knowledge_bases.

This revision describes the schema that already exists in deployed
development databases (created by ``Base.metadata.create_all``). Each table is
created only when it is missing, so applying it to an existing database keeps
all current data intact and simply records the revision.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-25
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("firebase_uid", sa.String(128), nullable=False),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("full_name", sa.String(150), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_firebase_uid", "users", ["firebase_uid"], unique=True)
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "businesses" not in existing:
        op.create_table(
            "businesses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("slug", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_businesses_id", "businesses", ["id"])
        op.create_index("ix_businesses_slug", "businesses", ["slug"], unique=True)
        op.create_index("ix_businesses_owner_id", "businesses", ["owner_id"])

    if "knowledge_bases" not in existing:
        op.create_table(
            "knowledge_bases",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("business_id", sa.Integer(), sa.ForeignKey("businesses.id"), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("source_type", sa.String(50), nullable=False),
            sa.Column("source_reference", sa.Text(), nullable=True),
            sa.Column("status", sa.String(50), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_knowledge_bases_id", "knowledge_bases", ["id"])
        op.create_index("ix_knowledge_bases_business_id", "knowledge_bases", ["business_id"])


def downgrade() -> None:
    # Reverting the baseline would drop users and every business record.
    raise RuntimeError(
        "The baseline migration cannot be downgraded: it would destroy user data."
    )
