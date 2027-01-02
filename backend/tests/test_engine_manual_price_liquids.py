"""Point 3 — with manual gold price, adding liquids must never reduce zakat.

PROPOSED NISAB RULE (awaiting user approval — do not change engine until agreed):

When a manual gold price is provided, the monetary nisab used for eligibility MUST be
derived as: nisab_cash_effective = nisab_gold_grams × manual_price_per_gram.

Do NOT keep using the official published nisab_cash (which was computed from a different
gold price). Mixing a manual gold valuation of assets with an official nisab_cash from
another price can make adding cash *reduce* eligibility/zakat inconsistently
(gold-only above gold-gram nisab → eligible; gold+cash valued with high manual price
against a lower official cash nisab can flip edge cases, or conversely gold valued low
against high official nisab).

Rule summary:
  if manual_gold_price_per_gram is set:
      nisab_cash_for_calc = nisab_gold_grams * manual_price
  else:
      nisab_cash_for_calc = official nisab_cash (or derived if null)

Invariant to enforce once approved:
  for any portfolio G (gold) and cash C >= 0 with the same manual price,
  zakat(G ∪ {C}) >= zakat(G).
"""

from pathlib import Path

from app.zakat_engine import calculate
from app.zakat_engine.rules_loader import load_rule_profile

RULES = Path(__file__).resolve().parents[1] / "rules" / "tunisia.json"


def test_adding_liquidity_never_reduces_zakat_under_manual_price():
    tn = load_rule_profile(RULES)
    # Edge case: gold grams below official cash nisab when priced low, but still near threshold
    gold_only = calculate(
        {"pays_residence": "TN"},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "50", "precision_sous_type": "24K"}],
        tn,
        manual_gold_price_per_gram="100",  # 50*100=5000 << official nisab 34369
    )
    with_cash = calculate(
        {"pays_residence": "TN"},
        [
            {"type_actif": "gold_stored", "quantite_ou_poids": "50", "precision_sous_type": "24K"},
            {"type_actif": "cash", "valeur_monetaire": "30000"},
        ],
        tn,
        manual_gold_price_per_gram="100",
    )
    # Invariant: adding non-negative cash must not reduce zakat
    assert with_cash.montant_zakat_total >= gold_only.montant_zakat_total

    # Stronger case that currently can break if nisab stays official while assets use manual price:
    # gold alone eligible via grams (>=85), zakat on gold value; adding cash should not shrink zakat
    gold_eligible = calculate(
        {"pays_residence": "TN"},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "90", "precision_sous_type": "24K"}],
        tn,
        manual_gold_price_per_gram="50",  # 90g eligible by grams; value=4500; official nisab=34369
    )
    gold_plus_cash = calculate(
        {"pays_residence": "TN"},
        [
            {"type_actif": "gold_stored", "quantite_ou_poids": "90", "precision_sous_type": "24K"},
            {"type_actif": "cash", "valeur_monetaire": "1000"},
        ],
        tn,
        manual_gold_price_per_gram="50",
    )
    assert gold_plus_cash.montant_zakat_total >= gold_eligible.montant_zakat_total
