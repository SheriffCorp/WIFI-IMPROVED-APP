"""Add auth hardening fields and persisted rate-limit attempts.

Revision ID: 0002_auth_hardening
Revises: 0001_baseline
Create Date: 2026-12-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0002_auth_hardening"
down_revision: Union[str, Sequence[str], None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_users = {column["name"] for column in inspector.get_columns("users")}
    if "verification_attempts" not in existing_users:
        op.add_column("users", sa.Column("verification_attempts", sa.Integer(), server_default="0", nullable=False))
    if "must_change_password" not in existing_users:
        op.add_column("users", sa.Column("must_change_password", sa.Boolean(), server_default=sa.false(), nullable=False))
    if "token_version" not in existing_users:
        op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))

    if not inspector.has_table("auth_attempts"):
        op.create_table(
            "auth_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("key", sa.String(length=255), nullable=False),
            sa.Column("attempted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_auth_attempts_id", "auth_attempts", ["id"])
        op.create_index("ix_auth_attempts_key", "auth_attempts", ["key"])
        op.create_index("ix_auth_attempts_attempted_at", "auth_attempts", ["attempted_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_attempts_attempted_at", table_name="auth_attempts")
    op.drop_index("ix_auth_attempts_key", table_name="auth_attempts")
    op.drop_index("ix_auth_attempts_id", table_name="auth_attempts")
    op.drop_table("auth_attempts")
    op.drop_column("users", "token_version")
    op.drop_column("users", "must_change_password")
    op.drop_column("users", "verification_attempts")
