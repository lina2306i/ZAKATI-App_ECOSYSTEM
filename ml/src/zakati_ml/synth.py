"""Deterministic synthetic dataset generator for Zakati BI & ML (Sprint 13).

Generates CSVs for:
- users.csv (particulier, famille, freelance, agriculteur, petite_entreprise)
- incomes.csv
- expenses.csv (FR/AR/EN merchant labels with realistic typos/noise, log-normal amounts)
- net_worth_monthly.csv (gold_grams, cash_tnd)
- zakat_history.csv (annual summary, with to_validate cases preserved)
- anomalies.csv (labeled injected anomalies)
- data_card.md (assumptions, limits, DONNEES SYNTHETIQUES notice, SHA-256 dataset hash)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import random
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PROFILES = ("particulier", "famille", "freelance", "agriculteur", "petite_entreprise")
PROFILE_WEIGHTS = (0.35, 0.25, 0.20, 0.10, 0.10)

CATEGORIES = ("alimentation", "loyer", "transport", "sante", "education", "autre")

MERCHANTS_BY_CAT: dict[str, list[str]] = {
    "alimentation": [
        "Carrefour Tunis",
        "Monoprix Lac",
        "Aziza Market",
        "MG Express",
        "مغازة التوفير",
        "سوق الخضر",
        "Fresh Groceries",
    ],
    "loyer": [
        "Agence Immobiliere El Manar",
        "Syndic Residence",
        "كراء شقة",
        "Loyer Mensuel",
        "Property Rent",
    ],
    "transport": [
        "Bolt Tunis",
        "Station Agil",
        "SNCFT",
        "نقل حضري",
        "Taxi Course",
        "Fuel Station",
    ],
    "sante": [
        "Pharmacie Centrale",
        "Clinique El Amen",
        "صيدلية النور",
        "Cabinet Medical",
        "Health Pharmacy",
    ],
    "education": [
        "Librairie Al Kitab",
        "Universite Privee",
        "مكتبة النجاح",
        "Frais Scolaires",
        "Bookstore",
    ],
    "autre": [
        "Tunisie Telecom",
        "STEG Facture",
        "SONEDE",
        "متجر متنوع",
        "Online Service",
    ],
}

CAT_LOGNORMAL_PARAMS: dict[str, tuple[float, float]] = {
    "alimentation": (4.0, 0.55),
    "loyer": (6.6, 0.35),
    "transport": (3.4, 0.60),
    "sante": (4.2, 0.65),
    "education": (4.7, 0.70),
    "autre": (3.8, 0.65),
}


def _inject_typo(label: str, rng: random.Random) -> str:
    if len(label) < 5 or rng.random() > 0.25:
        return label
    idx = rng.randint(1, len(label) - 2)
    op = rng.choice(("drop", "swap", "upper"))
    if op == "drop":
        return label[:idx] + label[idx + 1 :]
    if op == "swap":
        return label[:idx] + label[idx + 1] + label[idx] + label[idx + 2 :]
    return label.upper()


def _lognormal_amount(mu: float, sigma: float, rng: random.Random) -> float:
    return round(math.exp(rng.gauss(mu, sigma)), 3)


def _seasonality_factor(month: int) -> float:
    # Ramadan-like & rentrée (Sept) spikes
    if month in (3, 4):
        return 1.28
    if month == 9:
        return 1.22
    return 1.0


@dataclass(frozen=True)
class SynthResult:
    output_dir: Path
    dataset_hash: str
    counts: dict[str, int]


def generate_synthetic_dataset(
    output_dir: Path,
    *,
    users: int = 300,
    months: int = 36,
    seed: int = 42,
) -> SynthResult:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    start_year, start_month = 2024, 1

    user_rows: list[list] = []
    income_rows: list[list] = []
    expense_rows: list[list] = []
    net_worth_rows: list[list] = []
    zakat_rows: list[list] = []
    anomaly_rows: list[list] = []

    for u_idx in range(1, users + 1):
        uid = f"SYNTH_{u_idx:04d}"
        profile = rng.choices(PROFILES, weights=PROFILE_WEIGHTS, k=1)[0]
        household_size = rng.randint(3, 6) if profile == "famille" else 1
        base_income = {
            "particulier": rng.uniform(1200, 3200),
            "famille": rng.uniform(2200, 5500),
            "freelance": rng.uniform(1500, 6500),
            "agriculteur": rng.uniform(1000, 4500),
            "petite_entreprise": rng.uniform(3500, 12000),
        }[profile]
        cash_tnd = rng.uniform(2000, 45000)
        gold_grams = rng.uniform(0, 140)
        user_rows.append([uid, profile, household_size, "TN", "TND"])

        for m_idx in range(months):
            y = start_year + (start_month - 1 + m_idx) // 12
            m = (start_month - 1 + m_idx) % 12 + 1
            ym = f"{y:04d}-{m:02d}"
            inflation = (1.06) ** (m_idx / 12.0)
            seasonal = _seasonality_factor(m)

            # Income
            inc_amt = round(base_income * inflation * rng.uniform(0.85, 1.20), 3)
            if profile == "freelance" and rng.random() < 0.15:
                inc_amt = round(inc_amt * 0.4, 3)
            income_rows.append([uid, ym, f"{y:04d}-{m:02d}-01", f"{inc_amt:.3f}", profile])

            # Expenses (3 to 6 per month)
            n_exp = rng.randint(3, 6)
            month_exp_total = 0.0
            for e_idx in range(n_exp):
                cat = rng.choices(CATEGORIES, weights=(0.30, 0.15, 0.18, 0.12, 0.10, 0.15), k=1)[0]
                mu, sigma = CAT_LOGNORMAL_PARAMS[cat]
                amt = round(_lognormal_amount(mu, sigma, rng) * inflation * seasonal, 3)
                is_anom = False
                anom_type = ""
                if rng.random() < 0.015:
                    amt = round(amt * rng.uniform(6.0, 12.0), 3)
                    is_anom = True
                    anom_type = "amount_spike"
                merchant = _inject_typo(rng.choice(MERCHANTS_BY_CAT[cat]), rng)
                day = rng.randint(1, 28)
                tx_date = f"{y:04d}-{m:02d}-{day:02d}"
                expense_rows.append([uid, ym, tx_date, merchant, f"{amt:.3f}", cat])
                month_exp_total += amt
                if is_anom:
                    anomaly_rows.append([uid, ym, tx_date, "expense", f"{amt:.3f}", anom_type, 1])

            cash_tnd = max(0.0, cash_tnd + (inc_amt - month_exp_total) * 0.35)
            gold_grams = max(0.0, gold_grams + rng.uniform(-1.5, 2.5))
            net_worth_rows.append([uid, ym, f"{gold_grams:.3f}", f"{cash_tnd:.3f}"])

            # Annual zakat snapshot every 12 months
            if (m_idx + 1) % 12 == 0:
                gold_price = 404.345 * inflation
                nisab_tnd = 85.0 * gold_price * (household_size if profile == "famille" else 1)
                total_wealth = cash_tnd + gold_grams * gold_price
                eligible = total_wealth >= nisab_tnd
                zakat_due = round(total_wealth * 0.025, 3) if eligible else 0.0
                rule_status = "to_validate" if profile in ("agriculteur", "petite_entreprise") else "ok"
                zakat_rows.append(
                    [
                        uid,
                        y,
                        f"{total_wealth:.3f}",
                        f"{nisab_tnd:.3f}",
                        f"{zakat_due:.3f}",
                        rule_status,
                    ]
                )

    files_spec = [
        ("users.csv", ["user_id", "profile", "household_size", "country_code", "currency"], user_rows),
        ("incomes.csv", ["user_id", "ym", "tx_date", "amount_tnd", "source_profile"], income_rows),
        ("expenses.csv", ["user_id", "ym", "tx_date", "merchant_label", "amount_tnd", "true_category"], expense_rows),
        ("net_worth_monthly.csv", ["user_id", "ym", "gold_grams", "cash_tnd"], net_worth_rows),
        ("zakat_history.csv", ["user_id", "year", "total_wealth_tnd", "nisab_tnd", "zakat_due_tnd", "rule_status"], zakat_rows),
        ("anomalies.csv", ["user_id", "ym", "tx_date", "flux_type", "amount_tnd", "anomaly_type", "is_anomaly"], anomaly_rows),
    ]

    hasher = hashlib.sha256()
    counts: dict[str, int] = {}
    for fname, header, rows in files_spec:
        fpath = output_dir / fname
        with fpath.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            writer.writerows(rows)
        hasher.update(fpath.read_bytes())
        counts[fname] = len(rows)

    dataset_hash = hasher.hexdigest()
    data_card = f"""# Data Card — Zakati Synthétique (Sprint 13)

> **DONNÉES SYNTHÉTIQUES UNIQUEMENT** — Aucune donnée personnelle ni bancaire réelle.

- **Seed :** `{seed}`
- **Utilisateurs :** `{users}` (profils : `particulier`, `famille`, `freelance`, `agriculteur`, `petite_entreprise`)
- **Horizon :** `{months}` mois (à partir de `2024-01`, saisonnalité Ramadan/rentrée, inflation 6 %/an)
- **Hash SHA-256 du jeu :** `{dataset_hash}`
- **Volumes :**
  - `users.csv` : {counts['users.csv']}
  - `incomes.csv` : {counts['incomes.csv']}
  - `expenses.csv` : {counts['expenses.csv']}
  - `net_worth_monthly.csv` : {counts['net_worth_monthly.csv']}
  - `zakat_history.csv` : {counts['zakat_history.csv']}
  - `anomalies.csv` : {counts['anomalies.csv']}

## Limites
- Les montants et libellés sont générés statistiquement (log-normal + bruit/fautes FR/AR/EN) pour entraîner et tester les pipelines BI/ML sans exposer de données réelles.
- Les profils `agriculteur` et `petite_entreprise` conservent le statut `to_validate` (aucune règle religieuse nouvelle inventée).
"""
    (output_dir / "data_card.md").write_text(data_card, encoding="utf-8")
    return SynthResult(output_dir=output_dir, dataset_hash=dataset_hash, counts=counts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Zakati BI/ML dataset.")
    parser.add_argument("--users", type=int, default=300)
    parser.add_argument("--months", type=int, default=36)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "data",
    )
    args = parser.parse_args()
    res = generate_synthetic_dataset(args.out, users=args.users, months=args.months, seed=args.seed)
    print(f"Generated synthetic dataset in {res.output_dir} (sha256={res.dataset_hash[:12]})")


if __name__ == "__main__":
    main()
