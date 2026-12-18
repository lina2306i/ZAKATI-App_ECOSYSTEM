"""Pure zakat rule loader and schema validator (zero web/DB dependencies)."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class RuleSource(BaseModel):
    label: str
    url: str


class CountryRuleProfile(BaseModel):
    country_code: str = Field(min_length=2, max_length=2)
    country_name_fr: str
    country_name_en: str
    hijri_year: int = Field(ge=1400)
    authority: str
    school: str
    currency: str = Field(min_length=3, max_length=3)
    nisab_gold_grams: float = Field(gt=0)
    nisab_silver_grams: float = Field(gt=0)
    nisab_cash: float | None = Field(default=None, gt=0)
    percentage_rate: float = Field(gt=0, le=100)
    hawl_days: int = Field(default=354, ge=1)
    jewelry_worn_rule: Literal["exempt", "uruf_excess", "uruf_full", "to_validate"] = "to_validate"
    jewelry_uruf_grams: float | None = Field(default=None, ge=0)
    debts_deductible_rule: Literal["deduct_short_term", "no_deduction", "to_validate"] = "to_validate"
    last_updated: str
    note_maj: str | None = None
    sources: list[RuleSource] = Field(min_length=1)


def load_rule_profile(path: str | Path) -> CountryRuleProfile:
    """Load and validate a country rule JSON file without any hardcoded country logic."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return CountryRuleProfile.model_validate(raw)
