"""Pure zakat calculation engine — no web / DB imports allowed here."""

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.zakat_engine.rules_loader import CountryRuleProfile

LEGAL_DISCLAIMER_FR = (
    "Estimation d'aide à la décision. Elle ne remplace pas l'avis d'une institution de zakat ou d'un mufti."
)

CARAT_FACTORS: dict[str, Decimal] = {
    "24K": Decimal("1.0000"),
    "22K": Decimal("0.9167"),
    "21K": Decimal("0.8750"),
    "18K": Decimal("0.7500"),
    "14K": Decimal("0.5833"),
    "9K": Decimal("0.3750"),
}


def _q3(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def pure_gold_grams(weight_grams: Decimal, carat_or_purity: str | None) -> Decimal:
    """Convert raw gold weight into pure 24K equivalent grams."""
    if not carat_or_purity:
        return _q3(weight_grams)
    key = carat_or_purity.strip().upper()
    if key in CARAT_FACTORS:
        return _q3(weight_grams * CARAT_FACTORS[key])
    digits = "".join(ch for ch in key if ch.isdigit())
    if digits:
        carat = Decimal(digits)
        if Decimal("1") <= carat <= Decimal("24"):
            return _q3(weight_grams * (carat / Decimal("24")))
    return _q3(weight_grams)


@dataclass(frozen=True)
class GoldPriceResolution:
    price_per_gram: Decimal
    source: str
    is_manual: bool
    last_updated: str


def resolve_gold_price_per_gram(
    rules: CountryRuleProfile,
    manual_price_per_gram: Decimal | float | str | None = None,
) -> GoldPriceResolution:
    """Resolve gold price/g in rule currency from manual override or official Nisab."""
    if manual_price_per_gram is not None:
        price = _q3(Decimal(str(manual_price_per_gram)))
        if price <= 0:
            raise ValueError("Le prix manuel de l'or doit être supérieur à 0.")
        return GoldPriceResolution(
            price_per_gram=price,
            source="Saisie manuelle utilisateur",
            is_manual=True,
            last_updated=rules.last_updated,
        )

    if rules.nisab_cash is None:
        raise ValueError(
            "Le nisab monétaire officiel n'est pas renseigné pour ce pays ; veuillez fournir un prix manuel de l'or."
        )

    derived = _q3(Decimal(str(rules.nisab_cash)) / Decimal(str(rules.nisab_gold_grams)))
    source_url = rules.sources[0].url if rules.sources else rules.authority
    return GoldPriceResolution(
        price_per_gram=derived,
        source=f"{rules.authority} ({source_url})",
        is_manual=False,
        last_updated=rules.last_updated,
    )


@dataclass
class ZakatScenario:
    name: str
    description: str
    assiette_nette: Decimal
    zakat_amount: Decimal


@dataclass
class ZakatCalculationResult:
    country_code: str
    authority: str
    currency: str
    hijri_year: int
    calculation_date: date
    gold_stored_pure_grams: Decimal
    gold_stored_value: Decimal
    gold_worn_pure_grams: Decimal
    liquid_assets_eligible: Decimal
    liquid_assets_pending_hawl: Decimal
    short_term_debts: Decimal
    assiette_brute: Decimal
    deductions: Decimal
    assiette_nette: Decimal
    nisab_gold_grams: Decimal
    nisab_cash: Decimal
    taux_pourcentage: Decimal
    gold_price_per_gram: Decimal
    gold_price_source: str
    montant_zakat_total: Decimal
    is_eligible: bool
    to_validate_fields: list[str] = field(default_factory=list)
    scenarios: list[ZakatScenario] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    source_url: str = ""
    legal_disclaimer: str = LEGAL_DISCLAIMER_FR
    nisab_cash_derived_from_manual_price: bool = False


def calculate(
    profile: dict[str, Any],
    assets: list[dict[str, Any]],
    rules: CountryRuleProfile,
    *,
    debts: list[dict[str, Any]] | None = None,
    manual_gold_price_per_gram: Decimal | float | str | None = None,
    calculation_date: date | None = None,
) -> ZakatCalculationResult:
    """Pure function computing Zakat across gold_stored, cash/savings, gold_worn, and debts."""
    calc_date = calculation_date or date.today()
    debts = debts or []
    rate = Decimal(str(rules.percentage_rate)) / Decimal("100")
    nisab_gold_g = Decimal(str(rules.nisab_gold_grams))

    gold_res = resolve_gold_price_per_gram(rules, manual_gold_price_per_gram)
    nisab_cash = (
        _q3(nisab_gold_g * gold_res.price_per_gram)
        if (gold_res.is_manual or rules.nisab_cash is None)
        else _q3(Decimal(str(rules.nisab_cash)))
    )

    gold_stored_g = Decimal("0.000")
    gold_worn_g = Decimal("0.000")
    liquid_eligible = Decimal("0.000")
    liquid_pending_hawl = Decimal("0.000")

    for asset in assets:
        atype = str(asset.get("type_actif", "")).lower()
        if atype == "gold_stored":
            w = Decimal(str(asset.get("quantite_ou_poids") or 0))
            gold_stored_g += pure_gold_grams(w, asset.get("precision_sous_type"))
        elif atype == "gold_worn":
            w = Decimal(str(asset.get("quantite_ou_poids") or 0))
            gold_worn_g += pure_gold_grams(w, asset.get("precision_sous_type"))
        elif atype in {"cash", "bank", "savings"}:
            # Exclude foreign-currency lines until explicitly converted to rules.currency
            unite = str(asset.get("unite") or rules.currency).upper()
            converted = asset.get("currency_converted")
            if converted is False or (
                unite in {"EUR", "USD", "SAR", "AED", "MAD", "DZD", "MYR", "GBP", "CHF"}
                and unite != str(rules.currency).upper()
            ):
                continue
            val = Decimal(str(asset.get("valeur_monetaire") or 0))
            acq = asset.get("date_acquisition")
            if isinstance(acq, str) and acq:
                acq = date.fromisoformat(acq)
            if isinstance(acq, date):
                held_days = (calc_date - acq).days
                if held_days >= rules.hawl_days:
                    liquid_eligible += val
                else:
                    liquid_pending_hawl += val
            else:
                liquid_eligible += val

    gold_stored_val = _q3(gold_stored_g * gold_res.price_per_gram)
    gold_worn_val = _q3(gold_worn_g * gold_res.price_per_gram)
    liquid_eligible = _q3(liquid_eligible)
    liquid_pending_hawl = _q3(liquid_pending_hawl)

    short_term_debts = _q3(
        sum(
            (Decimal(str(d.get("montant") or 0)) for d in debts if d.get("due_within_hawl", True)),
            Decimal("0.000"),
        )
    )

    to_validate: list[str] = []
    scenarios: list[ZakatScenario] = []
    steps: list[str] = []

    assiette_brute = _q3(gold_stored_val + liquid_eligible)
    deductions = Decimal("0.000")

    if rules.debts_deductible_rule == "deduct_short_term":
        deductions = min(assiette_brute, short_term_debts)
        steps.append(f"Déduction des dettes à court terme : -{deductions} {rules.currency}.")
    elif rules.debts_deductible_rule == "to_validate" and short_term_debts > 0:
        to_validate.append("debts_deductible_rule")
        steps.append(
            f"Dettes à court terme ({short_term_debts} {rules.currency}) : règle marquée to_validate."
        )

    # Worn gold handling
    worn_taxable_val = Decimal("0.000")
    if gold_worn_g > 0:
        if rules.jewelry_worn_rule == "uruf_excess" and rules.jewelry_uruf_grams is not None:
            uruf = Decimal(str(rules.jewelry_uruf_grams))
            if gold_worn_g > uruf:
                worn_taxable_val = _q3((gold_worn_g - uruf) * gold_res.price_per_gram)
                steps.append(f"Bijoux portés au-delà de l'uruf ({uruf} g) : +{worn_taxable_val} {rules.currency}.")
        elif rules.jewelry_worn_rule == "to_validate":
            to_validate.append("jewelry_worn_rule")
            steps.append(f"Bijoux portés ({gold_worn_g} g pur) : règle locale marquée to_validate.")

    assiette_nette = _q3(max(Decimal("0.000"), assiette_brute + worn_taxable_val - deductions))

    # Eligibility: combined monetary value >= nisab_cash (or pure stored gold >= nisab_gold_grams)
    is_eligible = assiette_nette >= nisab_cash or (
        gold_stored_g >= nisab_gold_g and liquid_eligible == 0 and deductions == 0
    )
    zakat_total = _q3(assiette_nette * rate) if is_eligible else Decimal("0.000")

    steps.insert(
        0,
        f"Or conservé : {gold_stored_g} g pur ({gold_stored_val} {rules.currency} à {gold_res.price_per_gram} {rules.currency}/g).",
    )
    steps.insert(
        1,
        f"Liquidités/épargne éligibles au hawl (≥ {rules.hawl_days} j) : {liquid_eligible} {rules.currency}.",
    )
    if liquid_pending_hawl > 0:
        steps.append(
            f"Liquidités en attente de hawl : {liquid_pending_hawl} {rules.currency} (exclues pour cette période)."
        )
    steps.append(
        f"Assiette nette = {assiette_nette} {rules.currency} vs Nisab = {nisab_cash} {rules.currency} → Zakat = {zakat_total} {rules.currency}."
    )

    if to_validate:
        base_no_extras = _q3(max(Decimal("0.000"), assiette_brute))
        base_with_all = _q3(max(Decimal("0.000"), assiette_brute + gold_worn_val - short_term_debts))
        scenarios.append(
            ZakatScenario(
                name="Scénario conservateur (hors bijoux portés / sans déduction dettes)",
                description="Appliqué par défaut tant que la règle locale est to_validate.",
                assiette_nette=base_no_extras,
                zakat_amount=_q3(base_no_extras * rate) if base_no_extras >= nisab_cash else Decimal("0.000"),
            )
        )
        scenarios.append(
            ZakatScenario(
                name="Scénario alternatif (avec bijoux portés et déduction dettes)",
                description="À retenir uniquement après confirmation de l'autorité religieuse.",
                assiette_nette=base_with_all,
                zakat_amount=_q3(base_with_all * rate) if base_with_all >= nisab_cash else Decimal("0.000"),
            )
        )

    return ZakatCalculationResult(
        country_code=rules.country_code,
        authority=rules.authority,
        currency=rules.currency,
        hijri_year=rules.hijri_year,
        calculation_date=calc_date,
        gold_stored_pure_grams=gold_stored_g,
        gold_stored_value=gold_stored_val,
        gold_worn_pure_grams=gold_worn_g,
        liquid_assets_eligible=liquid_eligible,
        liquid_assets_pending_hawl=liquid_pending_hawl,
        short_term_debts=short_term_debts,
        assiette_brute=assiette_brute,
        deductions=deductions,
        assiette_nette=assiette_nette,
        nisab_gold_grams=nisab_gold_g,
        nisab_cash=nisab_cash,
        taux_pourcentage=Decimal(str(rules.percentage_rate)),
        gold_price_per_gram=gold_res.price_per_gram,
        gold_price_source=gold_res.source,
        montant_zakat_total=zakat_total,
        is_eligible=is_eligible,
        to_validate_fields=to_validate,
        scenarios=scenarios,
        steps=steps,
        source_url=rules.sources[0].url if rules.sources else "",
        nisab_cash_derived_from_manual_price=gold_res.is_manual,
    )
