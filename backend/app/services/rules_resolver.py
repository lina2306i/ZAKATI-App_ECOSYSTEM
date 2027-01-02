"""Resolve country Zakat rules from Zakati API CDN first, local JSON fallback."""

from __future__ import annotations

from pathlib import Path

import httpx

from app.core.config import get_settings
from app.services.zakati_api_client import ZakatiApiClient, ZakatiApiCountryPayload
from app.zakat_engine.rules_loader import CountryRuleProfile, RuleSource, load_rule_profile

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


_RELIGIOUS_AUTHORITIES: dict[str, str] = {
    "TN": "Diwan de l'Ifta — Tunisie",
    "MY": "JAWHAR / Lembaga Zakat",
    "MA": "Conseil Supérieur des Oulémas",
    "DZ": "Ministère des Affaires Religieuses",
    "SA": "ZATCA",
    "AE": "Zakat Fund UAE",
    "EG": "Dar al-Ifta — Égypte",
    "ID": "BAZNAS",
}


def profile_from_api_payload(payload: ZakatiApiCountryPayload) -> CountryRuleProfile:
    mal = payload.zakat_categories.zakat_al_mal
    cc = payload.country_code.upper()
    sources = [
        RuleSource(
            label=f"Zakati API CDN ({payload.hijri_year} / {payload.country_code})",
            url=payload.official_source_url
            or f"{get_settings().zakati_api_base_url}/data/{payload.hijri_year}/{payload.country_code.lower()}.json",
        )
    ]
    return CountryRuleProfile(
        country_code=cc,
        country_name_fr=payload.country_name_en,
        country_name_en=payload.country_name_en,
        hijri_year=payload.hijri_year,
        authority=_RELIGIOUS_AUTHORITIES.get(cc, payload.country_name_en),
        school="to_validate",
        currency=payload.currency,
        nisab_gold_grams=mal.nisab_gold_grams,
        nisab_silver_grams=mal.nisab_silver_grams,
        nisab_cash=mal.nisab_cash,  # may be null — engine requires manual gold price then
        percentage_rate=mal.percentage_rate,
        last_updated=payload.last_updated,
        note_maj=f"status={payload.status}",
        sources=sources,
    )


async def resolve_rules(
    country_code: str,
    hijri_year: int | None = None,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> CountryRuleProfile:
    """Prefer live Zakati API; fall back to local rules/*.json (never invent amounts)."""
    settings = get_settings()
    year = hijri_year or settings.zakati_default_hijri_year
    cc = (country_code or settings.zakati_default_country).lower()

    client = ZakatiApiClient(http_client=http_client)
    try:
        payload = await client.get_country_rules(cc, year)
        return profile_from_api_payload(payload)
    except Exception:
        # Local fallback — TN mirror or tunisia.json
        for candidate in (
            RULES_DIR / f"{cc}_{year}.summary.json",
            RULES_DIR / f"{cc}.json",
            RULES_DIR / "tunisia.json" if cc == "tn" else None,
        ):
            if candidate and candidate.exists():
                return load_rule_profile(candidate)
        raise
