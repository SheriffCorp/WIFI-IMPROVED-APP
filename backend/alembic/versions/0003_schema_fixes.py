"""Widen encrypted secret columns, drop global bssid_2ghz unique, and add FK cascades.

Revision ID: 0003_schema_fixes
Revises: 0002_auth_hardening
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0003_schema_fixes"
down_revision: Union[str, Sequence[str], None] = "0002_auth_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    with op.batch_alter_table("sites") as batch_op:
        batch_op.alter_column(
            "mikrotik_password",
            existing_type=sa.String(length=128),
            type_=sa.Text(),
            existing_nullable=True,
        )

    with op.batch_alter_table("app_settings") as batch_op:
        for col_name, old_len in (
            ("telegram_bot_token", 200),
            ("smtp_password", 200),
            ("sms_api_key", 200),
            ("whatsapp_token", 300),
        ):
            batch_op.alter_column(
                col_name,
                existing_type=sa.String(length=old_len),
                type_=sa.Text(),
                existing_nullable=True,
            )

    unique_constraints = inspector.get_unique_constraints("routers")
    bssid_uq_names = [
        uq["name"]
        for uq in unique_constraints
        if uq.get("column_names") == ["bssid_2ghz"] and uq.get("name")
    ]
    bssid_indexes = [
        idx["name"]
        for idx in inspector.get_indexes("routers")
        if idx.get("column_names") == ["bssid_2ghz"] and idx.get("unique") and idx.get("name")
    ]

    with op.batch_alter_table("routers") as batch_op:
        for uq_name in bssid_uq_names:
            batch_op.drop_constraint(uq_name, type_="unique")
        for idx_name in bssid_indexes:
            batch_op.drop_index(idx_name)

        if bind.dialect.name != "sqlite":
            for fk in inspector.get_foreign_keys("routers"):
                if fk.get("constrained_columns") == ["upstream_router_id"] and fk.get("name"):
                    batch_op.drop_constraint(fk["name"], type_="foreignkey")
            batch_op.create_foreign_key(
                "fk_routers_upstream_router_id",
                "routers",
                ["upstream_router_id"],
                ["id"],
                ondelete="SET NULL",
            )

    existing_router_indexes = {idx["name"] for idx in inspector.get_indexes("routers")}
    if "ix_routers_bssid_2ghz" not in existing_router_indexes:
        op.create_index("ix_routers_bssid_2ghz", "routers", ["bssid_2ghz"], unique=False)

    if bind.dialect.name != "sqlite":
        with op.batch_alter_table("uptime_events") as batch_op:
            for fk in inspector.get_foreign_keys("uptime_events"):
                if fk.get("constrained_columns") == ["router_id"] and fk.get("name"):
                    batch_op.drop_constraint(fk["name"], type_="foreignkey")
            batch_op.create_foreign_key(
                "fk_uptime_events_router_id",
                "routers",
                ["router_id"],
                ["id"],
                ondelete="CASCADE",
            )


def downgrade() -> None:
    pass
