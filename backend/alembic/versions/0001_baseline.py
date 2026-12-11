"""Create the baseline application schema.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.core.database import Base
from app.models import audit, maintenance, organization, router, settings, site, user

revision: str = "0001_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_missing_columns(table_name: str, columns: dict[str, sa.Column]) -> None:
    inspector = inspect(op.get_bind())
    existing = {column["name"] for column in inspector.get_columns(table_name)}
    for name, column in columns.items():
        if name not in existing:
            op.add_column(table_name, column)


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    inspector = inspect(bind)
    if inspector.has_table("users"):
        _add_missing_columns(
            "users",
            {
                "organization_id": sa.Column("organization_id", sa.Integer(), nullable=True),
                "email": sa.Column("email", sa.String(length=160), nullable=True),
                "phone": sa.Column("phone", sa.String(length=40), nullable=True),
                "email_verified": sa.Column("email_verified", sa.Boolean(), server_default=sa.true(), nullable=False),
                "verification_token": sa.Column("verification_token", sa.String(length=128), nullable=True),
                "reset_token": sa.Column("reset_token", sa.String(length=128), nullable=True),
                "token_expires_at": sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
            },
        )

    if inspector.has_table("sites"):
        _add_missing_columns(
            "sites",
            {
                "organization_id": sa.Column("organization_id", sa.Integer(), nullable=True),
                "mikrotik_host": sa.Column("mikrotik_host", sa.String(length=100), nullable=True),
                "mikrotik_port": sa.Column("mikrotik_port", sa.Integer(), server_default="8728", nullable=True),
                "mikrotik_user": sa.Column("mikrotik_user", sa.String(length=64), nullable=True),
                "mikrotik_password": sa.Column("mikrotik_password", sa.String(length=128), nullable=True),
                "agent_token": sa.Column("agent_token", sa.String(length=128), nullable=True),
            },
        )

    if inspector.has_table("routers"):
        _add_missing_columns(
            "routers",
            {
                "purchase_cost": sa.Column("purchase_cost", sa.Float(), nullable=True),
                "installed_at": sa.Column("installed_at", sa.String(length=20), nullable=True),
            },
        )

    if inspector.has_table("app_settings"):
        _add_missing_columns(
            "app_settings",
            {
                "organization_id": sa.Column("organization_id", sa.Integer(), nullable=True),
                "smtp_host": sa.Column("smtp_host", sa.String(length=120), nullable=True),
                "smtp_port": sa.Column("smtp_port", sa.Integer(), server_default="587", nullable=True),
                "smtp_user": sa.Column("smtp_user", sa.String(length=120), nullable=True),
                "smtp_password": sa.Column("smtp_password", sa.String(length=200), nullable=True),
                "alert_emails": sa.Column("alert_emails", sa.String(length=500), nullable=True),
                "sms_provider": sa.Column("sms_provider", sa.String(length=32), nullable=True),
                "sms_username": sa.Column("sms_username", sa.String(length=120), nullable=True),
                "sms_api_key": sa.Column("sms_api_key", sa.String(length=200), nullable=True),
                "sms_sender_id": sa.Column("sms_sender_id", sa.String(length=40), nullable=True),
                "alert_phones": sa.Column("alert_phones", sa.String(length=500), nullable=True),
                "whatsapp_provider": sa.Column("whatsapp_provider", sa.String(length=32), nullable=True),
                "whatsapp_phone_id": sa.Column("whatsapp_phone_id", sa.String(length=120), nullable=True),
                "whatsapp_token": sa.Column("whatsapp_token", sa.String(length=300), nullable=True),
                "whatsapp_to": sa.Column("whatsapp_to", sa.String(length=500), nullable=True),
                "webhook_url": sa.Column("webhook_url", sa.String(length=500), nullable=True),
            },
        )

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'SUPER_ADMIN'")


def downgrade() -> None:
    raise RuntimeError("The baseline migration cannot be downgraded.")
