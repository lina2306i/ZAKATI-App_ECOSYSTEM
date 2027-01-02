"""Tests for Sprint 13 synthetic data generator (determinism, profiles, distributions, data_card)."""

import csv
import sys
from pathlib import Path

ML_SRC = Path(__file__).resolve().parents[2] / "ml" / "src"
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from zakati_ml.synth import PROFILES, generate_synthetic_dataset  # noqa: E402


def test_synth_generator_deterministic_and_plausible(tmp_path):
    d1 = tmp_path / "run1"
    d2 = tmp_path / "run2"

    r1 = generate_synthetic_dataset(d1, users=30, months=12, seed=42)
    r2 = generate_synthetic_dataset(d2, users=30, months=12, seed=42)

    assert r1.dataset_hash == r2.dataset_hash
    assert r1.counts == r2.counts
    assert r1.counts["users.csv"] == 30
    assert r1.counts["incomes.csv"] == 30 * 12
    assert r1.counts["zakat_history.csv"] == 30
    assert r1.counts["anomalies.csv"] >= 1

    # All 5 profiles represented or valid
    with (d1 / "users.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    seen_profiles = {row["profile"] for row in rows}
    assert seen_profiles.issubset(set(PROFILES))
    assert len(seen_profiles) >= 4

    # data_card.md contains required notice and hash
    card = (d1 / "data_card.md").read_text(encoding="utf-8")
    assert "DONNÉES SYNTHÉTIQUES" in card
    assert r1.dataset_hash in card
