"""Phase 4: other official rates (reduced, zero, higher) on each tax rule.

Stored as JSON text: [{"rate": "2.6", "label": "Reduced rate (e.g. food, medicines)"}, ...].
Rates stay strings so they are exact. Only rates stated by the rule's official source are stored.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tax_rules") as batch:
        batch.add_column(sa.Column("other_rates", sa.Text, nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("tax_rules") as batch:
        batch.drop_column("other_rates")
