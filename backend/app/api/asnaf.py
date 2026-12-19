from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import CalculZakat, CategorieAsnaf, RepartitionAsnaf, User

router = APIRouter(prefix="/asnaf", tags=["asnaf"])

CANONICAL_ASNAF = [
    {
        "id": 1,
        "code_arabe": "الفقراء",
        "libelle_fr": "Al-Fuqara (Les pauvres / indigents)",
        "libelle_en": "Al-Fuqara (The poor)",
        "description": "Personnes ne disposant pas de ressources suffisantes pour couvrir leurs besoins essentiels.",
    },
    {
        "id": 2,
        "code_arabe": "المساكين",
        "libelle_fr": "Al-Masakin (Les nécessiteux)",
        "libelle_en": "Al-Masakin (The needy)",
        "description": "Personnes en situation de précarité dont les revenus restent insuffisants.",
    },
    {
        "id": 3,
        "code_arabe": "العاملون عليها",
        "libelle_fr": "Al-Amilina Alayha (Collecteurs & gestionnaires)",
        "libelle_en": "Al-Amilina Alayha (Zakat administrators)",
        "description": "Personnes ou institutions mandatées pour la collecte et la distribution de la Zakat.",
    },
    {
        "id": 4,
        "code_arabe": "المؤلفة قلوبهم",
        "libelle_fr": "Al-Mu'allafati Qulubuhum (Cœurs à rallier)",
        "libelle_en": "Al-Mu'allafati Qulubuhum (Hearts to be reconciled)",
        "description": "Personnes soutenues pour consolider la cohésion et l'entraide.",
    },
    {
        "id": 5,
        "code_arabe": "في الرقاب",
        "libelle_fr": "Fi al-Riqab (Affranchissement / libération)",
        "libelle_en": "Fi al-Riqab (Freeing captives)",
        "description": "Actions d'émancipation et de libération de personnes contraintes.",
    },
    {
        "id": 6,
        "code_arabe": "الغارمون",
        "libelle_fr": "Al-Gharimin (Endettés insolvables)",
        "libelle_en": "Al-Gharimin (Debtors)",
        "description": "Personnes accablées par des dettes licites qu'elles ne peuvent rembourser.",
    },
    {
        "id": 7,
        "code_arabe": "في سبيل الله",
        "libelle_fr": "Fi Sabilillah (Cause d'intérêt général)",
        "libelle_en": "Fi Sabilillah (In the cause of God)",
        "description": "Œuvres d'utilité publique et d'intérêt collectif conformes à l'éthique islamique.",
    },
    {
        "id": 8,
        "code_arabe": "ابن السبيل",
        "libelle_fr": "Ibn al-Sabil (Voyageurs en détresse)",
        "libelle_en": "Ibn al-Sabil (Wayfarers)",
        "description": "Voyageurs isolés privés de ressources loin de leur foyer.",
    },
]

RECOMMENDATION_PRESETS: dict[str, dict[int, Decimal]] = {
    "social_urgency": {
        1: Decimal("40.00"),
        2: Decimal("30.00"),
        6: Decimal("20.00"),
        8: Decimal("10.00"),
    },
    "balanced": {
        1: Decimal("25.00"),
        2: Decimal("25.00"),
        6: Decimal("20.00"),
        7: Decimal("15.00"),
        8: Decimal("15.00"),
    },
    "debt_relief": {
        1: Decimal("25.00"),
        2: Decimal("20.00"),
        6: Decimal("45.00"),
        8: Decimal("10.00"),
    },
}


class AsnafCategoryOut(BaseModel):
    id: int
    code_arabe: str
    libelle_fr: str
    libelle_en: str | None = None
    description: str | None = None


class RecommendRequest(BaseModel):
    montant_zakat: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    mode: str = Field(default="social_urgency")


class AllocationLine(BaseModel):
    asnaf_id: int = Field(ge=1, le=8)
    pourcentage_attribue: Decimal = Field(ge=0, le=100, decimal_places=2)
    montant_alloue: Decimal = Field(ge=0, decimal_places=3)


class SaveAllocationsRequest(BaseModel):
    calcul_id: UUID
    allocations: list[AllocationLine] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_sum_100(self) -> "SaveAllocationsRequest":
        total = sum((a.pourcentage_attribue for a in self.allocations), Decimal("0.00"))
        if total != Decimal("100.00"):
            raise ValueError("La somme des pourcentages doit être exactement égale à 100.00%.")
        return self


async def _ensure_asnaf_seeded(db: AsyncSession) -> list[CategorieAsnaf]:
    res = await db.execute(select(CategorieAsnaf).order_by(CategorieAsnaf.id.asc()))
    rows = list(res.scalars().all())
    if len(rows) == 8:
        return rows
    existing_ids = {r.id for r in rows}
    for c in CANONICAL_ASNAF:
        if c["id"] not in existing_ids:
            db.add(
                CategorieAsnaf(
                    id=c["id"],
                    code_arabe=c["code_arabe"],
                    libelle_fr=c["libelle_fr"],
                    libelle_en=c["libelle_en"],
                    description=c["description"],
                )
            )
    await db.flush()
    await db.commit()
    res2 = await db.execute(select(CategorieAsnaf).order_by(CategorieAsnaf.id.asc()))
    return list(res2.scalars().all())


@router.get("", response_model=list[AsnafCategoryOut])
async def list_asnaf_categories(db: AsyncSession = Depends(get_db)) -> list[AsnafCategoryOut]:
    rows = await _ensure_asnaf_seeded(db)
    if len(rows) == 8:
        return [
            AsnafCategoryOut(
                id=r.id,
                code_arabe=r.code_arabe,
                libelle_fr=r.libelle_fr,
                libelle_en=r.libelle_en,
                description=r.description,
            )
            for r in rows
        ]
    return [AsnafCategoryOut(**c) for c in CANONICAL_ASNAF]


@router.post("/recommend")
async def recommend_asnaf_split(
    payload: RecommendRequest,
    _user: User = Depends(get_current_user),
) -> dict:
    preset = RECOMMENDATION_PRESETS.get(payload.mode, RECOMMENDATION_PRESETS["social_urgency"])
    lines = []
    for cat in CANONICAL_ASNAF:
        pct = preset.get(cat["id"], Decimal("0.00"))
        if pct <= 0:
            continue
        amount = ((payload.montant_zakat * pct) / Decimal("100")).quantize(
            Decimal("0.001"), rounding=ROUND_HALF_UP
        )
        lines.append(
            {
                "asnaf_id": cat["id"],
                "code_arabe": cat["code_arabe"],
                "libelle_fr": cat["libelle_fr"],
                "libelle_en": cat["libelle_en"],
                "pourcentage_attribue": str(pct),
                "montant_alloue": str(amount),
            }
        )
    return {
        "mode": payload.mode,
        "montant_zakat": str(payload.montant_zakat),
        "requires_user_validation": True,
        "source": "Sourate At-Tawbah (9:60)",
        "disclaimer": (
            "Proposition indicative d'aide à l'orientation. "
            "Aucune distribution n'est décidée sans votre validation explicite."
        ),
        "allocations": lines,
    }


@router.post("/allocations", status_code=status.HTTP_201_CREATED)
async def save_asnaf_allocations(
    payload: SaveAllocationsRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    calc_res = await db.execute(
        select(CalculZakat).where(
            CalculZakat.id == payload.calcul_id,
            CalculZakat.utilisateur_id == user.id,
        )
    )
    calc = calc_res.scalar_one_or_none()
    if calc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")

    await _ensure_asnaf_seeded(db)

    await db.execute(
        delete(RepartitionAsnaf).where(RepartitionAsnaf.calcul_id == payload.calcul_id)
    )
    saved = []
    for line in payload.allocations:
        if line.pourcentage_attribue <= 0:
            continue
        row = RepartitionAsnaf(
            calcul_id=payload.calcul_id,
            asnaf_id=line.asnaf_id,
            pourcentage_attribue=line.pourcentage_attribue,
            montant_alloue=line.montant_alloue,
        )
        db.add(row)
        saved.append(
            {
                "asnaf_id": line.asnaf_id,
                "pourcentage_attribue": str(line.pourcentage_attribue),
                "montant_alloue": str(line.montant_alloue),
            }
        )
    await db.commit()
    return {"calcul_id": str(payload.calcul_id), "status": "validated_by_user", "allocations": saved}


@router.get("/allocations/{calcul_id}")
async def get_asnaf_allocations(
    calcul_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    calc_res = await db.execute(
        select(CalculZakat).where(
            CalculZakat.id == calcul_id,
            CalculZakat.utilisateur_id == user.id,
        )
    )
    if calc_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")
    res = await db.execute(
        select(RepartitionAsnaf).where(RepartitionAsnaf.calcul_id == calcul_id)
    )
    rows = list(res.scalars().all())
    return {
        "calcul_id": str(calcul_id),
        "allocations": [
            {
                "asnaf_id": r.asnaf_id,
                "pourcentage_attribue": str(r.pourcentage_attribue),
                "montant_alloue": str(r.montant_alloue),
            }
            for r in rows
        ],
    }
