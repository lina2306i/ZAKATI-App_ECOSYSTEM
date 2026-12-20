"""add institution role, anomalies_zakat, institutions, and institution_receipts

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'institution'")
    op.execute("ALTER TYPE audit_action ADD VALUE IF NOT EXISTS 'admin_action'")

    op.create_table(
        "anomalies_zakat",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "utilisateur_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("categorie_anomalie", sa.String(80), nullable=False),
        sa.Column("severite", sa.String(20), nullable=False, server_default="warn"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("statut", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "institutions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("nom_institution", sa.String(160), nullable=False),
        sa.Column("pays_iso", sa.String(2), nullable=False, server_default="TN"),
        sa.Column("agrement_ref", sa.String(120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "institution_receipts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "asnaf_id",
            sa.Integer(),
            sa.ForeignKey("categories_asnaf.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("montant", sa.Numeric(14, 3), nullable=False),
        sa.Column("devise", sa.String(3), nullable=False, server_default="TND"),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("institution_receipts")
    op.drop_table("institutions")
    op.drop_table("anomalies_zakat")
