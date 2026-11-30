"""Create merchant pickup request lifecycle.

Revision ID: 20261130_0021
Revises: 20261122_0020
"""
from alembic import op
import sqlalchemy as sa

revision = "20261130_0021"
down_revision = "20261122_0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_pickup_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parcel_id", sa.Integer(), sa.ForeignKey("parcels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("merchant_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("partner_id", sa.Integer(), sa.ForeignKey("delivery_partners.id", ondelete="SET NULL"), nullable=True),
        sa.Column("pickup_date", sa.Date(), nullable=False),
        sa.Column("window_start", sa.Time(), nullable=False),
        sa.Column("window_end", sa.Time(), nullable=False),
        sa.Column("pickup_address", sa.String(length=255), nullable=False),
        sa.Column("pickup_city", sa.String(length=100), nullable=False),
        sa.Column("pickup_state", sa.String(length=100), nullable=False),
        sa.Column("pickup_pincode", sa.String(length=6), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="requested"),
        sa.Column("partner_note", sa.String(length=300), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("parcel_id", name="uq_merchant_pickup_parcel"),
    )
    for name, columns in (
        ("ix_merchant_pickup_requests_id", ["id"]),
        ("ix_merchant_pickup_requests_parcel_id", ["parcel_id"]),
        ("ix_merchant_pickup_requests_merchant_id", ["merchant_id"]),
        ("ix_merchant_pickup_requests_partner_id", ["partner_id"]),
        ("ix_merchant_pickup_requests_pickup_date", ["pickup_date"]),
        ("ix_merchant_pickup_requests_status", ["status"]),
    ):
        op.create_index(name, "merchant_pickup_requests", columns, unique=False)


def downgrade() -> None:
    for name in (
        "ix_merchant_pickup_requests_status",
        "ix_merchant_pickup_requests_pickup_date",
        "ix_merchant_pickup_requests_partner_id",
        "ix_merchant_pickup_requests_merchant_id",
        "ix_merchant_pickup_requests_parcel_id",
        "ix_merchant_pickup_requests_id",
    ):
        op.drop_index(name, table_name="merchant_pickup_requests")
    op.drop_table("merchant_pickup_requests")
