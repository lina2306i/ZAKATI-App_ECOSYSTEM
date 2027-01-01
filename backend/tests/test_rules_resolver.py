"""Phase 5 — ZakatiApp prefers Zakati API nisab; supports null + year 1447."""

from __future__ import annotations

import asyncio

import httpx

from app.services.rules_resolver import profile_from_api_payload, resolve_rules
from app.services.zakati_api_client import (
    ZakatiApiCategories,
    ZakatiApiCountryPayload,
    ZakatiApiMalSection,
)


def test_profile_allows_null_nisab_cash():
    payload = ZakatiApiCountryPayload(
        hijri_year=1448,
        last_updated="2027-01-02",
        status="partial",
        country_code="TN",
        country_name_ar="تونس",
        country_name_en="Tunisia",
        currency="TND",
        official_source_url="https://example.com/x",
        zakat_categories=ZakatiApiCategories(
            zakat_al_mal=ZakatiApiMalSection(
                nisab_cash=None,
                nisab_gold_grams=85,
                nisab_silver_grams=595,
                percentage_rate=2.5,
            )
        ),
    )
    profile = profile_from_api_payload(payload)
    assert profile.nisab_cash is None
    assert profile.hijri_year == 1448


def test_resolve_rules_uses_api_not_hardcoded_tunisia_json():
    sample = {
        "hijri_year": 1447,
        "last_updated": "2027-01-02",
        "status": "complete",
        "country_code": "TN",
        "country_name_ar": "تونس",
        "country_name_en": "Tunisia",
        "currency": "TND",
        "official_source_url": "https://lina2306i.github.io/zakati-api/data/1447/tn.json",
        "zakat_categories": {
            "zakat_al_mal": {
                "nisab_cash": 27002.976,
                "nisab_gold_grams": 85,
                "nisab_silver_grams": 595,
                "percentage_rate": 2.5,
            }
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/data/1447/tn.json" in str(request.url)
        return httpx.Response(200, json=sample)

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            rules = await resolve_rules("TN", 1447, http_client=http)
        assert rules.hijri_year == 1447
        assert rules.nisab_cash == 27002.976
        assert rules.nisab_cash != 34369.356

    asyncio.run(_run())
