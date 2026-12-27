"""Sprint 11 US-054: add allowed_reminder_types to mcp_client_grants and MCP pre-consent fields on users."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "mcp_client_grants",
        sa.Column(
            "allowed_reminder_types",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text(
                "'[\"nisab_approaching\", \"hawl_due\", \"monthly_savings\", \"allocation_not_validated\"]'::jsonb"
            ),
        ),
    )
    op.add_column(
        "users",
        sa.Column("mcp_preconsent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("mcp_default_reminder_types", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "mcp_default_reminder_types")
    op.drop_column("users", "mcp_preconsent_at")
    op.drop_column("mcp_client_grants", "allowed_reminder_types")
