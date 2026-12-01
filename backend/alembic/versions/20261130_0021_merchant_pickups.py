"""Add merchant pickup scheduling and lifecycle events.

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
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("merchant_pickup_requests"):
        op.create_table(
            "merchant_pickup_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("parcel_id", sa.Integer(), sa.ForeignKey("parcels.id", ondelete="CASCADE"), nullable=False),
            sa.Column("merchant_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("partner_id", sa.Integer(), sa.ForeignKey("delivery_partners.id", ondelete="SET NULL"), nullable=True),
            sa.Column("pickup_date", sa.Date(), nullable=False),
            sa.Column("window_start", sa.Time(), nullable=False),
            sa.Column("window_end", sa.Time(), nullable=False),
            sa.Column("pickup_address", sa.String(255), nullable=False),
            sa.Column("pickup_city", sa.String(100), nullable=False),
            sa.Column("pickup_state", sa.String(100), nullable=False),
            sa.Column("pickup_pincode", sa.String(6), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="requested"),
            sa.Column("merchant_note", sa.String(500), nullable=True),
            sa.Column("partner_note", sa.String(500), nullable=True),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    indexes = {item["name"] for item in sa.inspect(bind).get_indexes("merchant_pickup_requests")}
    for name, columns in (
        ("ix_merchant_pickup_requests_id", ["id"]),
        ("ix_merchant_pickup_requests_parcel_id", ["parcel_id"]),
        ("ix_merchant_pickup_requests_merchant_id", ["merchant_id"]),
        ("ix_merchant_pickup_requests_partner_id", ["partner_id"]),
        ("ix_merchant_pickup_requests_pickup_date", ["pickup_date"]),
        ("ix_merchant_pickup_requests_status", ["status"]),
    ):
        if name not in indexes:
            op.create_index(name, "merchant_pickup_requests", columns, unique=False)
    if not sa.inspect(bind).has_table("merchant_pickup_events"):
        op.create_table(
            "merchant_pickup_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("pickup_request_id", sa.Integer(), sa.ForeignKey("merchant_pickup_requests.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("event_type", sa.String(32), nullable=False),
            sa.Column("from_status", sa.String(24), nullable=True),
            sa.Column("to_status", sa.String(24), nullable=False),
            sa.Column("note", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    indexes = {item["name"] for item in sa.inspect(bind).get_indexes("merchant_pickup_events")}
    for name, columns in (
        ("ix_merchant_pickup_events_id", ["id"]),
        ("ix_merchant_pickup_events_pickup_request_id", ["pickup_request_id"]),
        ("ix_merchant_pickup_events_actor_id", ["actor_id"]),
    ):
        if name not in indexes:
            op.create_index(name, "merchant_pickup_events", columns, unique=False)


def downgrade() -> None:
    op.drop_index("ix_merchant_pickup_events_actor_id", table_name="merchant_pickup_events")
    op.drop_index("ix_merchant_pickup_events_pickup_request_id", table_name="merchant_pickup_events")
    op.drop_index("ix_merchant_pickup_events_id", table_name="merchant_pickup_events")
    op.drop_table("merchant_pickup_events")
    op.drop_index("ix_merchant_pickup_requests_status", table_name="merchant_pickup_requests")
    op.drop_index("ix_merchant_pickup_requests_pickup_date", table_name="merchant_pickup_requests")
    op.drop_index("ix_merchant_pickup_requests_partner_id", table_name="merchant_pickup_requests")
    op.drop_index("ix_merchant_pickup_requests_merchant_id", table_name="merchant_pickup_requests")
    op.drop_index("ix_merchant_pickup_requests_parcel_id", table_name="merchant_pickup_requests")
    op.drop_index("ix_merchant_pickup_requests_id", table_name="merchant_pickup_requests")
    op.drop_table("merchant_pickup_requests")
