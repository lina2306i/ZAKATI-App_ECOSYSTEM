from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.asnaf import CANONICAL_ASNAF
from app.api.deps import require_roles
from app.db.session import get_db
from app.models import InstitutionProfile, InstitutionReceipt, User
from app.models.enums import UserRole

router = APIRouter(prefix="/institution", tags=["institution"])


class ReceiptCreateRequest(BaseModel):
    asnaf_id: int = Field(ge=1, le=8)
    montant: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    devise: str = Field(default="TND", min_length=3, max_length=3)
    reference: str | None = Field(default=None, max_length=120)


async def _get_own_institution(db: AsyncSession, user: User) -> InstitutionProfile:
    res = await db.execute(select(InstitutionProfile).where(InstitutionProfile.user_id == user.id))
    inst = res.scalar_one_or_none()
    if inst is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profil institution introuvable pour ce compte.",
        )
    return inst


@router.get("/summary")
async def get_institution_summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.INSTITUTION)),
) -> dict:
    """US-039: Partner institution dashboard scoped strictly to its own receipts."""
    inst = await _get_own_institution(db, user)
    res = await db.execute(
        select(InstitutionReceipt)
        .where(InstitutionReceipt.institution_id == inst.id)
        .order_by(InstitutionReceipt.created_at.desc())
    )
    receipts = list(res.scalars().all())
    total_received = sum((r.montant for r in receipts), Decimal("0.000"))

    by_asnaf: dict[int, Decimal] = {c["id"]: Decimal("0.000") for c in CANONICAL_ASNAF}
    for r in receipts:
        by_asnaf[r.asnaf_id] = by_asnaf.get(r.asnaf_id, Decimal("0.000")) + r.montant

    return {
        "institution": {
            "id": str(inst.id),
            "nom_institution": inst.nom_institution,
            "pays_iso": inst.pays_iso,
            "agrement_ref": inst.agrement_ref,
        },
        "total_received": str(total_received.quantize(Decimal("0.001"))),
        "currency": user.devise_preferee or "TND",
        "asnaf_breakdown": [
            {
                "asnaf_id": c["id"],
                "code_arabe": c["code_arabe"],
                "libelle_fr": c["libelle_fr"],
                "montant": str(by_asnaf[c["id"]].quantize(Decimal("0.001"))),
            }
            for c in CANONICAL_ASNAF
        ],
        "receipts": [
            {
                "id": str(r.id),
                "asnaf_id": r.asnaf_id,
                "montant": str(r.montant),
                "devise": r.devise,
                "reference": r.reference,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in receipts
        ],
    }


@router.post("/receipts", status_code=status.HTTP_201_CREATED)
async def create_institution_receipt(
    payload: ReceiptCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.INSTITUTION)),
) -> dict:
    inst = await _get_own_institution(db, user)
    row = InstitutionReceipt(
        institution_id=inst.id,
        asnaf_id=payload.asnaf_id,
        montant=payload.montant,
        devise=payload.devise.upper(),
        reference=payload.reference,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "asnaf_id": row.asnaf_id,
        "montant": str(row.montant),
        "devise": row.devise,
        "reference": row.reference,
    }
