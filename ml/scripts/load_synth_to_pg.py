"""Idempotent loader for synthetic CSVs into PostgreSQL schema `bi_synth` (never touches app tables)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import psycopg2

DDL_BI_SYNTH = """
CREATE SCHEMA IF NOT EXISTS bi_synth;

DROP TABLE IF EXISTS bi_synth.anomalies;
DROP TABLE IF EXISTS bi_synth.zakat_history;
DROP TABLE IF EXISTS bi_synth.net_worth_monthly;
DROP TABLE IF EXISTS bi_synth.expenses;
DROP TABLE IF EXISTS bi_synth.incomes;
DROP TABLE IF EXISTS bi_synth.users;

CREATE TABLE bi_synth.users (
    user_id TEXT PRIMARY KEY,
    profile TEXT NOT NULL,
    household_size INTEGER NOT NULL,
    country_code TEXT NOT NULL,
    currency TEXT NOT NULL
);

CREATE TABLE bi_synth.incomes (
    user_id TEXT NOT NULL,
    ym TEXT NOT NULL,
    tx_date DATE NOT NULL,
    amount_tnd NUMERIC(14, 3) NOT NULL,
    source_profile TEXT NOT NULL
);

CREATE TABLE bi_synth.expenses (
    user_id TEXT NOT NULL,
    ym TEXT NOT NULL,
    tx_date DATE NOT NULL,
    merchant_label TEXT NOT NULL,
    amount_tnd NUMERIC(14, 3) NOT NULL,
    true_category TEXT NOT NULL
);

CREATE TABLE bi_synth.net_worth_monthly (
    user_id TEXT NOT NULL,
    ym TEXT NOT NULL,
    gold_grams NUMERIC(14, 3) NOT NULL,
    cash_tnd NUMERIC(14, 3) NOT NULL
);

CREATE TABLE bi_synth.zakat_history (
    user_id TEXT NOT NULL,
    year INTEGER NOT NULL,
    total_wealth_tnd NUMERIC(14, 3) NOT NULL,
    nisab_tnd NUMERIC(14, 3) NOT NULL,
    zakat_due_tnd NUMERIC(14, 3) NOT NULL,
    rule_status TEXT NOT NULL
);

CREATE TABLE bi_synth.anomalies (
    user_id TEXT NOT NULL,
    ym TEXT NOT NULL,
    tx_date DATE NOT NULL,
    flux_type TEXT NOT NULL,
    amount_tnd NUMERIC(14, 3) NOT NULL,
    anomaly_type TEXT NOT NULL,
    is_anomaly INTEGER NOT NULL
);
"""

TABLES_FILES = (
    ("bi_synth.users", "users.csv"),
    ("bi_synth.incomes", "incomes.csv"),
    ("bi_synth.expenses", "expenses.csv"),
    ("bi_synth.net_worth_monthly", "net_worth_monthly.csv"),
    ("bi_synth.zakat_history", "zakat_history.csv"),
    ("bi_synth.anomalies", "anomalies.csv"),
)


def load_synth_directory(data_dir: Path, dsn: str) -> dict[str, int]:
    """Load synthetic CSVs into `bi_synth` idempotently (replaces schema tables cleanly)."""
    counts: dict[str, int] = {}
    with psycopg2.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(DDL_BI_SYNTH)
            for table, fname in TABLES_FILES:
                fpath = data_dir / fname
                with fpath.open("r", encoding="utf-8") as fh:
                    cur.copy_expert(f"COPY {table} FROM STDIN WITH CSV HEADER", fh)
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                counts[table] = int(cur.fetchone()[0])
        conn.commit()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Load ml/data CSVs into PostgreSQL bi_synth schema.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get("DATABASE_URL_SYNC", "postgresql://zakati:zakati@localhost:5432/zakati"),
    )
    args = parser.parse_args()
    counts = load_synth_directory(args.data_dir, args.dsn)
    for tbl, cnt in counts.items():
        print(f"{tbl}: {cnt} rows")


if __name__ == "__main__":
    main()
