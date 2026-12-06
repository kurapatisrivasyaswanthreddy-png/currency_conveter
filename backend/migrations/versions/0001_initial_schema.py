"""Initial schema: data sources, currencies, countries, tax rules, seed state.

Revision ID: 0001
Revises:
Create Date: 2026-12-06
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("published", sa.String(40)),
        sa.Column("version", sa.String(40)),
        sa.Column("retrieved_from", sa.String(500)),
    )
    op.create_table(
        "currencies",
        sa.Column("code", sa.String(3), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("minor_units", sa.Integer),
    )
    op.create_table(
        "countries",
        sa.Column("code", sa.String(2), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("iso_name", sa.String(120)),
    )
    op.create_table(
        "country_currencies",
        sa.Column("country_code", sa.String(2), sa.ForeignKey("countries.code"), primary_key=True),
        sa.Column("currency_code", sa.String(3), sa.ForeignKey("currencies.code"), primary_key=True),
        sa.Column("position", sa.Integer, nullable=False),
    )
    op.create_table(
        "tax_rules",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("country_code", sa.String(2), sa.ForeignKey("countries.code"), nullable=False),
        sa.Column("tax_name", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("rate", sa.String(40)),  # exact decimal as text, e.g. "8.1"
        sa.Column("effective_from", sa.Date),
        sa.Column("valid_until", sa.Date),
        sa.Column("coverage", sa.String(10), nullable=False),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="verified"),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("data_sources.id"), nullable=False),
        sa.Column("verified_on", sa.Date, nullable=False),
        sa.CheckConstraint("kind IN ('standard', 'none')", name="ck_tax_rules_kind"),
        sa.CheckConstraint("status IN ('verified')", name="ck_tax_rules_status"),
        sa.CheckConstraint(
            "(kind = 'standard' AND rate IS NOT NULL) OR (kind = 'none' AND rate IS NULL)",
            name="ck_tax_rules_rate",
        ),
        sa.CheckConstraint("coverage IN ('complete', 'partial')", name="ck_tax_rules_coverage"),
    )
    op.create_index("ix_tax_rules_country_code", "tax_rules", ["country_code"])
    op.create_table(
        "seed_state",
        sa.Column("key", sa.String(50), primary_key=True),
        sa.Column("value", sa.String(200), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("seed_state")
    op.drop_index("ix_tax_rules_country_code", table_name="tax_rules")
    op.drop_table("tax_rules")
    op.drop_table("country_currencies")
    op.drop_table("countries")
    op.drop_table("currencies")
    op.drop_table("data_sources")
