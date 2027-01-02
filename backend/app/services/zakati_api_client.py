"""Zakati API HTTP client with Redis cache and resilient fallbacks (US-016)."""

import json
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


class ZakatiApiMalSection(BaseModel):
    nisab_cash: float | None = None
    nisab_gold_grams: float = Field(gt=0)
    nisab_silver_grams: float = Field(gt=0)
    percentage_rate: float = Field(gt=0)


class ZakatiApiCategories(BaseModel):
    zakat_al_mal: ZakatiApiMalSection


class ZakatiApiCountryPayload(BaseModel):
    hijri_year: int = Field(ge=1400)
    last_updated: str
    status: str
    country_code: str = Field(min_length=2, max_length=2)
    country_name_ar: str
    country_name_en: str
    currency: str = Field(min_length=3, max_length=3)
    official_source_url: str
    zakat_categories: ZakatiApiCategories


class ZakatiApiClient:
    """Fetches official country Zakat datasets from Zakati API CDN with Redis caching."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        redis_client: Any = None,
        http_client: httpx.AsyncClient | None = None,
        cache_ttl_seconds: int = 21600,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.zakati_api_base_url).rstrip("/")
        self.redis = redis_client
        self._http = http_client
        self.cache_ttl_seconds = cache_ttl_seconds

    def _cache_key(self, hijri_year: int, country_code: str) -> str:
        return f"zakati:api:{hijri_year}:{country_code.lower()}"

    def _stale_key(self, hijri_year: int, country_code: str) -> str:
        return f"zakati:api:stale:{hijri_year}:{country_code.lower()}"

    async def _read_redis(self, key: str) -> ZakatiApiCountryPayload | None:
        if self.redis is None:
            return None
        try:
            raw = await self.redis.get(key)
            if not raw:
                return None
            text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            return ZakatiApiCountryPayload.model_validate_json(text)
        except Exception:
            return None

    async def _write_redis(self, hijri_year: int, country_code: str, payload: ZakatiApiCountryPayload) -> None:
        if self.redis is None:
            return
        serialized = payload.model_dump_json()
        try:
            await self.redis.set(self._cache_key(hijri_year, country_code), serialized, ex=self.cache_ttl_seconds)
            await self.redis.set(self._stale_key(hijri_year, country_code), serialized)
        except Exception:
            return None

    def _load_local_fallback(self, country_code: str) -> ZakatiApiCountryPayload | None:
        if country_code.lower() != "tn":
            return None
        mirror = RULES_DIR / "tn_1448.summary.json"
        if not mirror.exists():
            return None
        raw = json.loads(mirror.read_text(encoding="utf-8"))
        return ZakatiApiCountryPayload(
            hijri_year=raw["hijri_year"],
            last_updated="2026-10-16",
            status="complete",
            country_code=raw["country_code"],
            country_name_ar="تونس",
            country_name_en="Tunisia",
            currency=raw["currency"],
            official_source_url=raw["source_cdn"],
            zakat_categories=ZakatiApiCategories(
                zakat_al_mal=ZakatiApiMalSection(
                    nisab_cash=raw.get("nisab_cash"),
                    nisab_gold_grams=raw["nisab_gold_grams"],
                    nisab_silver_grams=raw["nisab_silver_grams"],
                    percentage_rate=raw["percentage_rate"],
                )
            ),
        )

    async def get_country_rules(self, country_code: str, hijri_year: int = 1448) -> ZakatiApiCountryPayload:
        cc = country_code.lower()
        cached = await self._read_redis(self._cache_key(hijri_year, cc))
        if cached is not None:
            return cached

        url = f"{self.base_url}/data/{hijri_year}/{cc}.json"
        try:
            if self._http is not None:
                resp = await self._http.get(url, timeout=8.0)
            else:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(url)
            resp.raise_for_status()
            payload = ZakatiApiCountryPayload.model_validate(resp.json())
            await self._write_redis(hijri_year, cc, payload)
            return payload
        except Exception:
            stale = await self._read_redis(self._stale_key(hijri_year, cc))
            if stale is not None:
                return stale
            local = self._load_local_fallback(cc)
            if local is not None:
                return local
            raise


async def create_default_client() -> ZakatiApiClient:
    import redis.asyncio as aioredis

    settings = get_settings()
    redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
    return ZakatiApiClient(redis_client=redis_client)
