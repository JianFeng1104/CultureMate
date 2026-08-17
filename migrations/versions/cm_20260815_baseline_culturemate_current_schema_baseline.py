"""CultureMate current schema baseline

Revision ID: cm_20260815_baseline
Revises:
Create Date: 2026-08-15 15:39:03.975275

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'cm_20260815_baseline'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=40), nullable=False),
        sa.Column("bio", sa.String(length=500), nullable=False),
        sa.Column("interests", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_email", "user", ["email"], unique=True)
    op.create_index("ix_user_username", "user", ["username"], unique=True)

    op.create_table(
        "language",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name_zh", sa.String(length=30), nullable=False),
        sa.Column("name_en", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_language_code", "language", ["code"], unique=True)

    op.create_table(
        "user_language",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("language_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=True),
        sa.CheckConstraint(
            "level IS NULL OR level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')",
            name="ck_user_language_level",
        ),
        sa.CheckConstraint(
            "type IN ('NATIVE', 'LEARNING')",
            name="ck_user_language_type",
        ),
        sa.ForeignKeyConstraint(["language_id"], ["language.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "language_id",
            "type",
            name="uq_user_language_type",
        ),
    )
    op.create_index(
        "ix_user_language_language_id",
        "user_language",
        ["language_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_language_type", "user_language", ["type"], unique=False
    )
    op.create_index(
        "ix_user_language_user_id", "user_language", ["user_id"], unique=False
    )

    op.create_table(
        "partner_request",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=False),
        sa.Column("receiver_id", sa.Integer(), nullable=False),
        sa.Column("pair_low_id", sa.Integer(), nullable=False),
        sa.Column("pair_high_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "pair_low_id < pair_high_id",
            name="ck_partner_pair_order",
        ),
        sa.CheckConstraint(
            "sender_id != receiver_id",
            name="ck_partner_not_self",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REJECTED')",
            name="ck_partner_request_status",
        ),
        sa.ForeignKeyConstraint(["pair_high_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["pair_low_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["receiver_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["sender_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pair_low_id", "pair_high_id", name="uq_partner_pair"),
    )
    op.create_index(
        "ix_partner_request_pair_high_id",
        "partner_request",
        ["pair_high_id"],
        unique=False,
    )
    op.create_index(
        "ix_partner_request_pair_low_id",
        "partner_request",
        ["pair_low_id"],
        unique=False,
    )
    op.create_index(
        "ix_partner_request_receiver_id",
        "partner_request",
        ["receiver_id"],
        unique=False,
    )
    op.create_index(
        "ix_partner_request_sender_id",
        "partner_request",
        ["sender_id"],
        unique=False,
    )
    op.create_index(
        "ix_partner_request_status", "partner_request", ["status"], unique=False
    )


def downgrade():
    op.drop_index("ix_partner_request_status", table_name="partner_request")
    op.drop_index("ix_partner_request_sender_id", table_name="partner_request")
    op.drop_index("ix_partner_request_receiver_id", table_name="partner_request")
    op.drop_index("ix_partner_request_pair_low_id", table_name="partner_request")
    op.drop_index("ix_partner_request_pair_high_id", table_name="partner_request")
    op.drop_table("partner_request")
    op.drop_index("ix_user_language_user_id", table_name="user_language")
    op.drop_index("ix_user_language_type", table_name="user_language")
    op.drop_index("ix_user_language_language_id", table_name="user_language")
    op.drop_table("user_language")
    op.drop_index("ix_language_code", table_name="language")
    op.drop_table("language")
    op.drop_index("ix_user_username", table_name="user")
    op.drop_index("ix_user_email", table_name="user")
    op.drop_table("user")
