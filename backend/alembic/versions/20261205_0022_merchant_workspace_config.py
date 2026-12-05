"""Add merchant-owned configurable workspace settings.

Revision ID: 20261205_0022
Revises: 20261130_0021
"""
from alembic import op
import sqlalchemy as sa

revision = "20261205_0022"
down_revision = "20261130_0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_workspace_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("merchant_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_merchant_workspace_configs_id", "merchant_workspace_configs", ["id"])
    op.create_index("ix_merchant_workspace_configs_merchant_id", "merchant_workspace_configs", ["merchant_id"])


def downgrade() -> None:
    op.drop_index("ix_merchant_workspace_configs_merchant_id", table_name="merchant_workspace_configs")
    op.drop_index("ix_merchant_workspace_configs_id", table_name="merchant_workspace_configs")
    op.drop_table("merchant_workspace_configs")
