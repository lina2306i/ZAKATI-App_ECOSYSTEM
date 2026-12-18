"""Sprint 3 tests: Zakati API client, rules loader, and pure zakat_engine (US-016..US-021)."""

import json
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.services.zakati_api_client import ZakatiApiClient
from app.zakat_engine import calculate, resolve_gold_price_per_gram
from app.zakat_engine.rules_loader import load_rule_profile

RULES_FILE = Path(__file__).resolve().parents[1] / "rules" / "tunisia.json"


class FakeRedis:
    def __init__(self):
        self.data: dict[str, str] = {}

    async def get(self, key: str):
        return self.data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None):
        self.data[key] = value


def test_load_tunisia_rule_and_extensibility(tmp_path):
    tn = load_rule_profile(RULES_FILE)
    assert tn.country_code == "TN"
    assert tn.nisab_gold_grams == 85
    assert tn.nisab_cash == 34369.356
    assert tn.jewelry_worn_rule == "to_validate"
    assert tn.debts_deductible_rule == "to_validate"

    # Missing required field fails validation
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps({"country_code": "XX"}), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_rule_profile(bad_file)

    # Adding a new country JSON works without touching engine code
    custom_file = tmp_path / "custom.json"
    custom_file.write_text(
        json.dumps(
            {
                "country_code": "MY",
                "country_name_fr": "Malaisie",
                "country_name_en": "Malaysia",
                "hijri_year": 1448,
                "authority": "Lembaga Zakat Selangor",
                "school": "Shafi'i",
                "currency": "MYR",
                "nisab_gold_grams": 85,
                "nisab_silver_grams": 595,
                "nisab_cash": 25500.0,
                "percentage_rate": 2.5,
                "hawl_days": 354,
                "jewelry_worn_rule": "uruf_excess",
                "jewelry_uruf_grams": 800,
                "debts_deductible_rule": "deduct_short_term",
                "last_updated": "2026-10-16",
                "sources": [{"label": "LZS", "url": "https://www.zakatselangor.com.my/"}],
            }
        ),
        encoding="utf-8",
    )
    my = load_rule_profile(custom_file)
    res = calculate(
        {"pays_residence": "MY"},
        [
            {"type_actif": "gold_worn", "quantite_ou_poids": "900", "precision_sous_type": "24K"},
        ],
        my,
    )
    # 900 - 800 = 100 g taxable * 300 MYR/g = 30000 * 2.5% = 750.000
    assert res.country_code == "MY"
    assert res.is_eligible is True
    assert res.montant_zakat_total == Decimal("750.000")


def test_gold_stored_reference_cases_and_performance():
    tn = load_rule_profile(RULES_FILE)
    price = resolve_gold_price_per_gram(tn)
    assert price.price_per_gram == Decimal("404.345")

    start = time.perf_counter()
    # 100 g 24K -> eligible
    r100 = calculate(
        {},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "100", "precision_sous_type": "24K"}],
        tn,
    )
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert elapsed_ms < 200
    assert r100.is_eligible is True
    assert r100.gold_stored_pure_grams == Decimal("100.000")
    assert r100.montant_zakat_total == Decimal("1010.863")

    # 84 g 24K -> below nisab -> 0
    r84 = calculate(
        {},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "84", "precision_sous_type": "24K"}],
        tn,
    )
    assert r84.is_eligible is False
    assert r84.montant_zakat_total == Decimal("0.000")

    # 85 g 24K -> exactly at nisab -> eligible
    r85 = calculate(
        {},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "85", "precision_sous_type": "24K"}],
        tn,
    )
    assert r85.is_eligible is True
    assert r85.montant_zakat_total > Decimal("0.000")


def test_liquid_assets_hawl_and_manual_gold_price():
    tn = load_rule_profile(RULES_FILE)
    today = date(2026, 12, 19)
    old_date = today - timedelta(days=360)
    recent_date = today - timedelta(days=100)

    res = calculate(
        {},
        [
            {"type_actif": "cash", "valeur_monetaire": "40000.000", "date_acquisition": old_date},
            {"type_actif": "savings", "valeur_monetaire": "10000.000", "date_acquisition": recent_date},
        ],
        tn,
        manual_gold_price_per_gram=Decimal("420.000"),
        calculation_date=today,
    )
    assert res.gold_price_per_gram == Decimal("420.000")
    assert res.liquid_assets_eligible == Decimal("40000.000")
    assert res.liquid_assets_pending_hawl == Decimal("10000.000")
    assert res.montant_zakat_total == Decimal("1000.000")


def test_to_validate_worn_gold_and_debts_scenarios():
    tn = load_rule_profile(RULES_FILE)
    res = calculate(
        {},
        [
            {"type_actif": "cash", "valeur_monetaire": "40000.000"},
            {"type_actif": "gold_worn", "quantite_ou_poids": "50", "precision_sous_type": "18K"},
        ],
        tn,
        debts=[{"montant": "10000.000", "due_within_hawl": True}],
    )
    assert "jewelry_worn_rule" in res.to_validate_fields
    assert "debts_deductible_rule" in res.to_validate_fields
    assert len(res.scenarios) == 2


@pytest.mark.asyncio
async def test_zakati_api_client_cache_and_fallback():
    sample = {
        "hijri_year": 1448,
        "last_updated": "2026-10-16",
        "status": "complete",
        "country_code": "TN",
        "country_name_ar": "تونس",
        "country_name_en": "Tunisia",
        "currency": "TND",
        "official_source_url": "https://lina2306i.github.io/zakati-api/data/1448/tn.json",
        "zakat_categories": {
            "zakat_al_mal": {
                "nisab_cash": 34369.356,
                "nisab_gold_grams": 85,
                "nisab_silver_grams": 595,
                "percentage_rate": 2.5,
            }
        },
    }

    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=sample)

    redis = FakeRedis()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = ZakatiApiClient(redis_client=redis, http_client=http)
        first = await client.get_country_rules("tn", 1448)
        second = await client.get_country_rules("tn", 1448)
        assert first.country_code == "TN"
        assert second.zakat_categories.zakat_al_mal.nisab_cash == 34369.356
        assert calls == 1  # second call served from Redis cache

    # Offline fallback when HTTP fails (uses stale cache or local mirror)
    def fail_handler(request):
        raise httpx.ConnectError("offline")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail_handler)) as fail_http:
        fallback_client = ZakatiApiClient(redis_client=None, http_client=fail_http)
        local_tn = await fallback_client.get_country_rules("tn", 1448)
        assert local_tn.country_code == "TN"
        assert local_tn.zakat_categories.zakat_al_mal.nisab_cash == 34369.356
