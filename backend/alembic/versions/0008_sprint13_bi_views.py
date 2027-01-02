"""Sprint 13: create `bi` schema with anonymized k>=5 views (no raw email, name, or user_id)."""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


BI_VIEWS_SQL = """
CREATE SCHEMA IF NOT EXISTS bi;

CREATE OR REPLACE VIEW bi.v_revenus_depenses_mensuels AS
SELECT
    to_char(date_trunc('month', rd.date_operation), 'YYYY-MM') AS mois,
    rd.type_flux::text AS type_flux,
    rd.categorie AS categorie,
    COUNT(DISTINCT md5(rd.utilisateur_id::text || ':zakati_bi_salt')) AS nb_individus,
    SUM(rd.montant) AS total_montant
FROM revenus_depenses rd
GROUP BY 1, 2, 3
HAVING COUNT(DISTINCT rd.utilisateur_id) >= 5;

CREATE OR REPLACE VIEW bi.v_actifs_repartition AS
SELECT
    a.type_actif::text AS type_actif,
    COALESCE(NULLIF(a.unite, ''), 'TND') AS unite,
    COUNT(DISTINCT md5(a.utilisateur_id::text || ':zakati_bi_salt')) AS nb_individus,
    SUM(a.valeur_monetaire) AS total_valeur
FROM actifs a
GROUP BY 1, 2
HAVING COUNT(DISTINCT a.utilisateur_id) >= 5;

CREATE OR REPLACE VIEW bi.v_zakat_par_asnaf AS
SELECT
    ca.code AS asnaf_code,
    ca.nom_fr AS asnaf_nom,
    COUNT(DISTINCT md5(cz.utilisateur_id::text || ':zakati_bi_salt')) AS nb_individus,
    SUM(ra.montant_alloue) AS total_alloue
FROM repartitions_asnaf ra
JOIN categories_asnaf ca ON ca.id = ra.asnaf_id
JOIN calculs_zakat cz ON cz.id = ra.calcul_id
GROUP BY 1, 2
HAVING COUNT(DISTINCT cz.utilisateur_id) >= 5;

CREATE OR REPLACE VIEW bi.v_anomalies_resume AS
SELECT
    aa.type_anomalie AS type_anomalie,
    aa.statut AS statut,
    COUNT(DISTINCT md5(aa.utilisateur_id::text || ':zakati_bi_salt')) AS nb_individus,
    COUNT(*) AS nb_alertes
FROM anomaly_alerts aa
GROUP BY 1, 2
HAVING COUNT(DISTINCT aa.utilisateur_id) >= 5;
"""

DROP_BI_VIEWS_SQL = """
DROP VIEW IF EXISTS bi.v_anomalies_resume;
DROP VIEW IF EXISTS bi.v_zakat_par_asnaf;
DROP VIEW IF EXISTS bi.v_actifs_repartition;
DROP VIEW IF EXISTS bi.v_revenus_depenses_mensuels;
DROP SCHEMA IF EXISTS bi;
"""


def upgrade() -> None:
    op.execute(BI_VIEWS_SQL)


def downgrade() -> None:
    op.execute(DROP_BI_VIEWS_SQL)
