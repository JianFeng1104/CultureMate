"""Add invitation cancellation and partner removal states

Revision ID: cm_20260815_lifecycle
Revises: cm_20260815_baseline
Create Date: 2026-08-15 16:14:04.764185

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'cm_20260815_lifecycle'
down_revision = 'cm_20260815_baseline'
branch_labels = None
depends_on = None


def _replace_status_constraint(condition):
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("partner_request", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_partner_request_status", type_="check")
            batch_op.create_check_constraint(
                "ck_partner_request_status", condition
            )
        return

    op.drop_constraint(
        "ck_partner_request_status", "partner_request", type_="check"
    )
    op.create_check_constraint(
        "ck_partner_request_status", "partner_request", condition
    )


def upgrade():
    # Profiles created before language levels became mandatory can contain
    # NULL for LEARNING rows. Backfill the least-advanced valid level.
    op.execute(
        "UPDATE user_language SET level = 'BEGINNER' "
        "WHERE type = 'LEARNING' AND level IS NULL"
    )
    _replace_status_constraint(
        "status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'CANCELLED', 'REMOVED')"
    )


def downgrade():
    _replace_status_constraint("status IN ('PENDING', 'ACCEPTED', 'REJECTED')")
