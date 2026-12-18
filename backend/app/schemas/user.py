from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserPublic(BaseModel):
    id: UUID
    nom: str
    email: EmailStr
    role: str
    pays_residence: str | None = None
    region_etat: str | None = None
    devise_preferee: str | None = None
    ecole_autorite: str | None = None
    consentement_rgpd: bool
    date_consentement: datetime | None = None
    is_active: bool
    date_creation: datetime

    model_config = {"from_attributes": True}

    @field_validator("role", mode="before")
    @classmethod
    def role_to_str(cls, value: object) -> str:
        return getattr(value, "value", value)  # type: ignore[return-value]


class ProfileUpdateRequest(BaseModel):
    nom: str | None = Field(default=None, min_length=2, max_length=120)
    pays_residence: str | None = Field(default=None, min_length=2, max_length=2)
    region_etat: str | None = Field(default=None, max_length=100)
    devise_preferee: str | None = Field(default=None, min_length=3, max_length=3)
    ecole_autorite: str | None = Field(default=None, max_length=120)

    @field_validator("pays_residence")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @field_validator("devise_preferee")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class CountryOption(BaseModel):
    code: str
    name_fr: str
    name_en: str
    currency: str
    rules_available: bool
    source: str


class MessageResponse(BaseModel):
    detail: str
