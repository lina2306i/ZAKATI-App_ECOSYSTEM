import hashlib
import secrets
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.asnaf import CANONICAL_ASNAF
from app.api.deps import client_meta, get_current_user, require_roles
from app.core.rate_limit import RateLimiter
from app.db.session import get_db
from app.models import (
    CalculZakat,
    InstitutionProfile,
    PartnerApiKey,
    RepartitionAsnaf,
    User,
    ZakatShare,
)
from app.models.enums import AuditAction, UserRole
from app.services.audit import write_audit

router = APIRouter(prefix="/partner", tags=["partner"])

partner_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)


class ShareCreateRequest(BaseModel):
    institution_id: UUID
    calcul_id: UUID
    consentement_explicite: bool


class CreateApiKeyRequest(BaseModel):
    label: str = Field(min_length=2, max_length=100)


def _hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


@router.get("/institutions")
async def list_partner_institutions(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(InstitutionProfile).order_by(InstitutionProfile.nom_institution.asc()))
    return [
        {
            "id": str(inst.id),
            "nom_institution": inst.nom_institution,
            "pays_iso": inst.pays_iso,
            "agrement_ref": inst.agrement_ref,
        }
        for inst in res.scalars().all()
    ]


@router.post("/shares", status_code=status.HTTP_201_CREATED)
async def share_zakat_with_institution(
    payload: ShareCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """US-040: Transmit validated Zakat amount & Asnaf split with explicit revocable consent."""
    if not payload.consentement_explicite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le consentement explicite est obligatoire avant tout partage.",
        )

    inst_res = await db.execute(
        select(InstitutionProfile).where(InstitutionProfile.id == payload.institution_id)
    )
    inst = inst_res.scalar_one_or_none()
    if inst is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution introuvable.")

    calc_res = await db.execute(
        select(CalculZakat).where(
            CalculZakat.id == payload.calcul_id,
            CalculZakat.utilisateur_id == user.id,
        )
    )
    calc = calc_res.scalar_one_or_none()
    if calc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")

    rep_res = await db.execute(
        select(RepartitionAsnaf).where(RepartitionAsnaf.calcul_id == calc.id)
    )
    snapshot = [
        {
            "asnaf_id": r.asnaf_id,
            "pourcentage_attribue": str(r.pourcentage_attribue),
            "montant_alloue": str(r.montant_alloue),
        }
        for r in rep_res.scalars().all()
    ]

    ref = f"ZKT-{str(calc.id)[:8].upper()}-{inst.pays_iso}"
    share = ZakatShare(
        utilisateur_id=user.id,
        institution_id=inst.id,
        calcul_id=calc.id,
        montant_zakat=calc.montant_zakat_total,
        repartition_snapshot=snapshot,
        consentement_explicite=True,
        statut="shared",
        reference_canal=ref,
    )
    db.add(share)
    await db.flush()

    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.CALCULATION_UPDATE,
        utilisateur_id=user.id,
        details={"action": "partner_share", "share_id": str(share.id), "institution_id": str(inst.id)},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    await db.refresh(share)

    return {
        "id": str(share.id),
        "institution_id": str(inst.id),
        "institution_name": inst.nom_institution,
        "montant_zakat": str(share.montant_zakat),
        "repartition_snapshot": share.repartition_snapshot,
        "statut": share.statut,
        "reference_canal": share.reference_canal,
        "payment_notice": "Aucun paiement réalisé par Zakati : transmettez cette référence via le canal officiel de l'institution.",
    }


@router.get("/shares")
async def list_my_shares(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(
        select(ZakatShare)
        .where(ZakatShare.utilisateur_id == user.id)
        .order_by(ZakatShare.created_at.desc())
    )
    return [
        {
            "id": str(s.id),
            "institution_id": str(s.institution_id),
            "calcul_id": str(s.calcul_id),
            "montant_zakat": str(s.montant_zakat),
            "repartition_snapshot": s.repartition_snapshot,
            "statut": s.statut,
            "reference_canal": s.reference_canal,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in res.scalars().all()
    ]


@router.post("/shares/{share_id}/revoke")
async def revoke_share(
    share_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    res = await db.execute(
        select(ZakatShare).where(ZakatShare.id == share_id, ZakatShare.utilisateur_id == user.id)
    )
    share = res.scalar_one_or_none()
    if share is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Partage introuvable.")
    share.statut = "revoked"
    share.consentement_explicite = False
    share.revoked_at = datetime.now(UTC)
    await db.commit()
    return {"id": str(share.id), "statut": share.statut}


# --- US-041: Partner API Keys & Read-Only Aggregated Endpoint ---
async def _get_user_institution(db: AsyncSession, user: User) -> InstitutionProfile:
    res = await db.execute(select(InstitutionProfile).where(InstitutionProfile.user_id == user.id))
    inst = res.scalar_one_or_none()
    if inst is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution introuvable.")
    return inst


@router.get("/api-keys")
async def list_partner_api_keys(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.INSTITUTION)),
) -> list[dict]:
    inst = await _get_user_institution(db, user)
    res = await db.execute(
        select(PartnerApiKey)
        .where(PartnerApiKey.institution_id == inst.id)
        .order_by(PartnerApiKey.created_at.desc())
    )
    return [
        {
            "id": str(k.id),
            "label": k.label,
            "key_prefix": k.key_prefix,
            "is_active": k.is_active,
            "created_at": k.created_at.isoformat() if k.created_at else None,
        }
        for k in res.scalars().all()
    ]


@router.post("/api-keys", status_code=status.HTTP_201_CREATED)
async def create_partner_api_key(
    payload: CreateApiKeyRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.INSTITUTION)),
) -> dict:
    inst = await _get_user_institution(db, user)
    raw_key = f"zkt_live_{secrets.token_urlsafe(24)}"
    row = PartnerApiKey(
        institution_id=inst.id,
        key_prefix=raw_key[:14],
        key_hash=_hash_api_key(raw_key),
        label=payload.label.strip(),
        is_active=True,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "label": row.label,
        "key_prefix": row.key_prefix,
        "api_key": raw_key,
    }


@router.delete("/api-keys/{key_id}")
async def revoke_partner_api_key(
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(UserRole.INSTITUTION)),
) -> dict:
    inst = await _get_user_institution(db, user)
    res = await db.execute(
        select(PartnerApiKey).where(
            PartnerApiKey.id == key_id,
            PartnerApiKey.institution_id == inst.id,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clé API introuvable.")
    row.is_active = False
    row.revoked_at = datetime.now(UTC)
    await db.commit()
    return {"id": str(row.id), "is_active": False}


@router.get("/v1/aggregated")
async def partner_readonly_aggregated_export(
    x_partner_api_key: str = Header(..., alias="X-Partner-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """US-041: Read-only, rate-limited, anonymized aggregated endpoint for partner institutions."""
    key_hash = _hash_api_key(x_partner_api_key)
    res = await db.execute(
        select(PartnerApiKey).where(PartnerApiKey.key_hash == key_hash, PartnerApiKey.is_active.is_(True))
    )
    key_obj = res.scalar_one_or_none()
    if key_obj is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Clé API partenaire invalide ou révoquée.")

    partner_rate_limiter.check(f"partner:{key_obj.id}")

    shares_res = await db.execute(
        select(ZakatShare).where(
            ZakatShare.institution_id == key_obj.institution_id,
            ZakatShare.statut == "shared",
        )
    )
    shares = list(shares_res.scalars().all())
    total_amount = sum((s.montant_zakat for s in shares), Decimal("0.000"))

    by_asnaf: dict[int, Decimal] = {c["id"]: Decimal("0.000") for c in CANONICAL_ASNAF}
    for s in shares:
        for line in s.repartition_snapshot or []:
            aid = int(line.get("asnaf_id", 0))
            if aid in by_asnaf:
                by_asnaf[aid] += Decimal(str(line.get("montant_alloue", "0")))

    return {
        "institution_id": str(key_obj.institution_id),
        "shared_declarations_count": len(shares),
        "total_shared_zakat": str(total_amount.quantize(Decimal("0.001"))),
        "asnaf_aggregated": [
            {
                "asnaf_id": c["id"],
                "code_arabe": c["code_arabe"],
                "montant_total": str(by_asnaf[c["id"]].quantize(Decimal("0.001"))),
            }
            for c in CANONICAL_ASNAF
        ],
    }
