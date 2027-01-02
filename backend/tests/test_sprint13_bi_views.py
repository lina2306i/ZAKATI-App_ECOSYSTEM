"""Tests for Sprint 13 BI views (0008), k<5 masking, metabase_ro read-only SQL, and loader."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_migration_0008_views_anonymized_and_k5_masked():
    mig = (ROOT_DIR / "backend" / "alembic" / "versions" / "0008_sprint13_bi_views.py").read_text(
        encoding="utf-8"
    )
    assert 'down_revision: str | None = "0007"' in mig
    for view in (
        "bi.v_revenus_depenses_mensuels",
        "bi.v_actifs_repartition",
        "bi.v_zakat_par_asnaf",
        "bi.v_anomalies_resume",
    ):
        assert view in mig
    # k < 5 masking enforced on every view
    assert mig.count("HAVING COUNT(DISTINCT") == 4
    assert ">= 5" in mig
    # No raw email, nom, or unhashed user id exposed in SELECT
    sql_section = mig.split('BI_VIEWS_SQL = """', 1)[1].split('"""', 1)[0]
    for forbidden in ("email", "u.nom", "rd.utilisateur_id AS", "a.utilisateur_id AS"):
        assert forbidden not in sql_section
    assert "md5(" in mig


def test_bi_setup_sql_read_only_role():
    sql = (ROOT_DIR / "scripts" / "bi_setup.sql").read_text(encoding="utf-8")
    assert "metabase_ro" in sql
    assert "REVOKE ALL ON SCHEMA public FROM metabase_ro" in sql
    assert "GRANT SELECT ON ALL TABLES IN SCHEMA bi TO metabase_ro" in sql
    assert "GRANT SELECT ON ALL TABLES IN SCHEMA bi_synth TO metabase_ro" in sql
    assert "GRANT INSERT" not in sql.upper()
    assert "GRANT UPDATE" not in sql.upper()
    assert "GRANT DELETE" not in sql.upper()


def test_bi_questions_and_loader_exist():
    for q in (
        "user_cashflow.sql",
        "user_zakat_evolution.sql",
        "admin_monthly_flux.sql",
        "admin_asnaf_breakdown.sql",
    ):
        assert (ROOT_DIR / "bi" / "questions" / q).exists()
    loader = (ROOT_DIR / "ml" / "scripts" / "load_synth_to_pg.py").read_text(encoding="utf-8")
    assert "bi_synth." in loader
    assert "DROP TABLE IF EXISTS bi_synth." in loader
