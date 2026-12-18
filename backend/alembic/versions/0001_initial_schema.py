"""initial schema from Zakati ERD

Revision ID: 0001
Revises:
Create Date: 2026-12-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role = sa.Enum("user", "admin", "expert", name="user_role")
    flux_type = sa.Enum("revenu", "depense", "dette", name="flux_type")
    asset_type = sa.Enum(
        "cash",
        "bank",
        "savings",
        "gold_stored",
        "gold_worn",
        "silver",
        "investment",
        "stock",
        "other",
        name="asset_type",
    )
    audit_action = sa.Enum(
        "login",
        "logout",
        "register",
        "profile_update",
        "calculation_create",
        "calculation_update",
        "account_delete",
        name="audit_action",
    )

    #user_role.create(op.get_bind(), checkfirst=True)
    #flux_type.create(op.get_bind(), checkfirst=True)
    #asset_type.create(op.get_bind(), checkfirst=True)
    #audit_action.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("nom", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="user"),
        sa.Column("pays_residence", sa.String(2), nullable=True),
        sa.Column("region_etat", sa.String(100), nullable=True),
        sa.Column("devise_preferee", sa.String(3), nullable=True),
        sa.Column("ecole_autorite", sa.String(120), nullable=True),
        sa.Column("consentement_rgpd", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("date_consentement", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("date_mise_a_jour", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "pays_regles",
        sa.Column("code_iso", sa.String(2), nullable=False),
        sa.Column("nom_pays", sa.String(120), nullable=False),
        sa.Column("region_etat", sa.String(100), nullable=False, server_default=""),
        sa.Column("annee_hegire", sa.Integer(), nullable=False),
        sa.Column("nisab_or_grammes", sa.Numeric(10, 3), nullable=True),
        sa.Column("nisab_argent_grammes", sa.Numeric(10, 3), nullable=True),
        sa.Column("nisab_cash", sa.Numeric(14, 3), nullable=True),
        sa.Column("taux_pourcentage", sa.Numeric(5, 2), nullable=False, server_default="2.50"),
        sa.Column("seuil_uruf_bijoux", sa.Numeric(10, 3), nullable=True),
        sa.Column("methode_uruf", sa.String(120), nullable=True),
        sa.Column("devise", sa.String(3), nullable=False),
        sa.Column("url_decret_officiel", sa.Text(), nullable=True),
        sa.Column("statut", sa.String(20), nullable=False, server_default="to_validate"),
        sa.PrimaryKeyConstraint("code_iso", "annee_hegire", "region_etat"),
    )

    op.create_table(
        "categories_asnaf",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code_arabe", sa.String(80), nullable=False, unique=True),
        sa.Column("libelle_fr", sa.String(120), nullable=False),
        sa.Column("libelle_en", sa.String(120), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.create_table(
        "revenus_depenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("utilisateur_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type_flux", flux_type, nullable=False),
        sa.Column("montant", sa.Numeric(14, 3), nullable=False),
        sa.Column("categorie", sa.String(100), nullable=False),
        sa.Column("est_deductible", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("date_operation", sa.Date(), nullable=False),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("montant > 0", name="ck_revenus_depenses_montant_positif"),
    )
    op.create_index("ix_revenus_depenses_utilisateur_id", "revenus_depenses", ["utilisateur_id"])

    op.create_table(
        "actifs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("utilisateur_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type_actif", asset_type, nullable=False),
        sa.Column("precision_sous_type", sa.String(120), nullable=True),
        sa.Column("quantite_ou_poids", sa.Numeric(14, 3), nullable=True),
        sa.Column("unite", sa.String(20), nullable=True),
        sa.Column("valeur_monetaire", sa.Numeric(14, 3), nullable=True),
        sa.Column("soumis_uruf", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("date_acquisition", sa.Date(), nullable=True),
        sa.Column("date_creation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantite_ou_poids IS NULL OR quantite_ou_poids >= 0", name="ck_actifs_quantite"),
        sa.CheckConstraint("valeur_monetaire IS NULL OR valeur_monetaire >= 0", name="ck_actifs_valeur"),
    )
    op.create_index("ix_actifs_utilisateur_id", "actifs", ["utilisateur_id"])

    op.create_table(
        "calculs_zakat",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("utilisateur_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_pays", sa.String(2), nullable=False),
        sa.Column("annee_hegire", sa.Integer(), nullable=False),
        sa.Column("region_etat", sa.String(100), nullable=False, server_default=""),
        sa.Column("assiette_brute", sa.Numeric(14, 3), nullable=False),
        sa.Column("deductions_totales", sa.Numeric(14, 3), nullable=False, server_default="0"),
        sa.Column("assiette_nette", sa.Numeric(14, 3), nullable=False),
        sa.Column("taux_applique", sa.Numeric(5, 2), nullable=False),
        sa.Column("montant_zakat_total", sa.Numeric(14, 3), nullable=False),
        sa.Column("details_calcul", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("date_calcul", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_calculs_zakat_utilisateur_id", "calculs_zakat", ["utilisateur_id"])
    op.create_index("ix_calculs_zakat_code_pays", "calculs_zakat", ["code_pays"])

    op.create_table(
        "repartitions_asnaf",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("calcul_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("calculs_zakat.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asnaf_id", sa.Integer(), sa.ForeignKey("categories_asnaf.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pourcentage_attribue", sa.Numeric(5, 2), nullable=False),
        sa.Column("montant_alloue", sa.Numeric(14, 3), nullable=False),
        sa.CheckConstraint("pourcentage_attribue >= 0 AND pourcentage_attribue <= 100", name="ck_repart_pct"),
        sa.CheckConstraint("montant_alloue >= 0", name="ck_repart_montant"),
    )
    op.create_index("ix_repartitions_asnaf_calcul_id", "repartitions_asnaf", ["calcul_id"])

    op.create_table(
        "journal_audit",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("utilisateur_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", audit_action, nullable=False),
        sa.Column("details", postgresql.JSONB(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_journal_audit_utilisateur_id", "journal_audit", ["utilisateur_id"])


def downgrade() -> None:
    op.drop_table("journal_audit")
    op.drop_table("repartitions_asnaf")
    op.drop_table("calculs_zakat")
    op.drop_table("actifs")
    op.drop_table("revenus_depenses")
    op.drop_table("categories_asnaf")
    op.drop_table("pays_regles")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    sa.Enum(name="audit_action").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="asset_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="flux_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="user_role").drop(op.get_bind(), checkfirst=True)
