from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import AssetType, FluxType

EXPENSE_CATEGORIES = ("loyer", "alimentation", "transport", "sante", "education", "autre")
INCOME_CATEGORIES = ("salaire", "primes", "freelance", "passif", "autre")
DEBT_CATEGORIES = ("court_terme", "long_terme")

CARAT_PURITY_MAP: dict[str, Decimal] = {
    "24K": Decimal("1.0000"),
    "22K": Decimal("0.9167"),
    "21K": Decimal("0.8750"),
    "18K": Decimal("0.7500"),
    "14K": Decimal("0.5833"),
    "9K": Decimal("0.3750"),
}


def compute_pure_metal_grams(
    type_actif: AssetType,
    weight_grams: Decimal | None,
    precision_sous_type: str | None,
) -> Decimal | None:
    """Compute pure gold/silver grams when weight and purity/carat are provided."""
    if weight_grams is None or type_actif not in {
        AssetType.GOLD_STORED,
        AssetType.GOLD_WORN,
        AssetType.SILVER,
    }:
        return None
    if not precision_sous_type:
        return weight_grams.quantize(Decimal("0.001"))

    key = precision_sous_type.strip().upper()
    if key in CARAT_PURITY_MAP:
        return (weight_grams * CARAT_PURITY_MAP[key]).quantize(Decimal("0.001"))

    # Accept numeric carat like "18" or "24" or silver fineness like "925" or "999"
    digits = "".join(ch for ch in key if ch.isdigit())
    if digits:
        val = Decimal(digits)
        if type_actif in {AssetType.GOLD_STORED, AssetType.GOLD_WORN} and Decimal("1") <= val <= Decimal("24"):
            return (weight_grams * (val / Decimal("24"))).quantize(Decimal("0.001"))
        if type_actif == AssetType.SILVER and Decimal("1") <= val <= Decimal("1000"):
            return (weight_grams * (val / Decimal("1000"))).quantize(Decimal("0.001"))

    return weight_grams.quantize(Decimal("0.001"))


class IncomeCreate(BaseModel):
    categorie: Literal["salaire", "primes", "freelance", "passif", "autre"] = "salaire"
    montant: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    date_operation: date
    notes: str | None = Field(default=None, max_length=500)


class IncomeUpdate(BaseModel):
    categorie: Literal["salaire", "primes", "freelance", "passif", "autre"] | None = None
    montant: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=3)
    date_operation: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class ExpenseCreate(BaseModel):
    categorie: Literal["loyer", "alimentation", "transport", "sante", "education", "autre"] = "autre"
    montant: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    est_deductible: bool = False
    date_operation: date
    notes: str | None = Field(default=None, max_length=500)


class ExpenseUpdate(BaseModel):
    categorie: Literal["loyer", "alimentation", "transport", "sante", "education", "autre"] | None = None
    montant: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=3)
    est_deductible: bool | None = None
    date_operation: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class DebtCreate(BaseModel):
    categorie: Literal["court_terme", "long_terme"] = "court_terme"
    montant: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    due_within_hawl: bool = True
    date_operation: date
    notes: str | None = Field(default=None, max_length=500)


class DebtUpdate(BaseModel):
    categorie: Literal["court_terme", "long_terme"] | None = None
    montant: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=3)
    due_within_hawl: bool | None = None
    date_operation: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class FluxOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type_flux: FluxType
    categorie: str
    montant: Decimal
    est_deductible: bool
    date_operation: date
    notes: str | None = None
    date_creation: datetime


class AssetCreate(BaseModel):
    type_actif: AssetType
    precision_sous_type: str | None = Field(default=None, max_length=120)
    quantite_ou_poids: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=3)
    unite: str | None = Field(default="TND", max_length=20)
    valeur_monetaire: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=3)
    soumis_uruf: bool = False
    date_acquisition: date | None = None

    @model_validator(mode="after")
    def validate_precious_metals(self) -> "AssetCreate":
        is_gold = self.type_actif in {AssetType.GOLD_STORED, AssetType.GOLD_WORN}
        if is_gold and self.precision_sous_type:
            digits = "".join(ch for ch in self.precision_sous_type if ch.isdigit())
            if digits and int(digits) > 24:
                raise ValueError("Le carat de l'or ne peut pas dépasser 24.")
        if self.type_actif in {AssetType.GOLD_STORED, AssetType.GOLD_WORN, AssetType.SILVER}:
            if self.quantite_ou_poids is None or self.quantite_ou_poids <= 0:
                raise ValueError("Le poids en grammes doit être supérieur à 0.")
        elif self.valeur_monetaire is None:
            raise ValueError("La valeur monétaire est requise pour cet actif.")
        return self


class AssetUpdate(BaseModel):
    type_actif: AssetType | None = None
    precision_sous_type: str | None = Field(default=None, max_length=120)
    quantite_ou_poids: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=3)
    unite: str | None = Field(default=None, max_length=20)
    valeur_monetaire: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=3)
    soumis_uruf: bool | None = None
    date_acquisition: date | None = None

    @model_validator(mode="after")
    def validate_carat(self) -> "AssetUpdate":
        if self.precision_sous_type and self.type_actif in {
            AssetType.GOLD_STORED,
            AssetType.GOLD_WORN,
            None,
        }:
            digits = "".join(ch for ch in self.precision_sous_type if ch.isdigit())
            if digits and int(digits) > 24 and "K" in self.precision_sous_type.upper():
                raise ValueError("Le carat de l'or ne peut pas dépasser 24.")
        return self


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type_actif: AssetType
    precision_sous_type: str | None = None
    quantite_ou_poids: Decimal | None = None
    unite: str | None = None
    valeur_monetaire: Decimal | None = None
    soumis_uruf: bool
    date_acquisition: date | None = None
    date_creation: datetime
    poids_pur_grammes: Decimal | None = None
