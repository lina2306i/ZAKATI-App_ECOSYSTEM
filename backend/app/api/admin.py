import csv
import io
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.asnaf import CANONICAL_ASNAF
from app.api.deps import client_meta, require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models import (
    Actif,
    AnomalyAlert,
    CalculZakat,
    InstitutionProfile,
    RepartitionAsnaf,
    User,
)
from app.models.enums import AuditAction, UserRole
from app.services.audit import write_audit
from app.zakat_engine.rules_loader import load_rule_profile

router = APIRouter(prefix="/admin", tags=["admin"])

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


class UserStatusUpdate(BaseModel):
    is_active: bool


class CreateInstitutionRequest(BaseModel):
    nom_institution: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    pays_iso: str = Field(default="TN", min_length=2, max_length=2)
    agrement_ref: str | None = Field(default=None, max_length=120)


class AnomalyReviewRequest(BaseModel):
    statut: Literal["validated", "rejected"]


@router.get("/users")
async def list_users_admin(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[dict]:
    """US-036: List users with role and status only (no financial data exposed)."""
    res = await db.execute(select(User).order_by(User.date_creation.desc()))
    return [
        {
            "id": str(u.id),
            "nom": u.nom,
            "email": u.email,
            "role": u.role.value,
            "pays_residence": u.pays_residence,
            "is_active": u.is_active,
            "date_creation": u.date_creation.isoformat() if u.date_creation else None,
        }
        for u in res.scalars().all()
    ]


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: UUID,
    payload: UserStatusUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    res = await db.execute(select(User).where(User.id == user_id))
    target = res.scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utilisateur introuvable.")

    target.is_active = payload.is_active
    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.ADMIN_ACTION,
        utilisateur_id=admin.id,
        details={"action": "toggle_user_status", "target_user_id": str(user_id), "is_active": payload.is_active},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    return {"id": str(target.id), "is_active": target.is_active}


@router.post("/institutions", status_code=status.HTTP_201_CREATED)
async def create_institution_account(
    payload: CreateInstitutionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """US-039: Admin creates a partner institution account (no free public signup)."""
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cet e-mail existe déjà.")

    user = User(
        nom=payload.nom_institution.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.INSTITUTION,
        pays_residence=payload.pays_iso.upper(),
        devise_preferee="TND" if payload.pays_iso.upper() == "TN" else "USD",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    inst = InstitutionProfile(
        user_id=user.id,
        nom_institution=payload.nom_institution.strip(),
        pays_iso=payload.pays_iso.upper(),
        agrement_ref=payload.agrement_ref,
    )
    db.add(inst)
    await db.flush()

    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.ADMIN_ACTION,
        utilisateur_id=admin.id,
        details={"action": "create_institution", "institution_id": str(inst.id), "email": user.email},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    return {
        "institution_id": str(inst.id),
        "user_id": str(user.id),
        "nom_institution": inst.nom_institution,
        "email": user.email,
        "role": user.role.value,
        "pays_iso": inst.pays_iso,
    }


@router.get("/rules")
async def list_rule_profiles_admin(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[dict]:
    """US-036: Inspect rule profiles and their validation status."""
    profiles = []
    for file in sorted(RULES_DIR.glob("*.json")):
        if file.name.endswith(".summary.json"):
            continue
        profile = load_rule_profile(file)
        has_to_validate = (
            profile.jewelry_worn_rule == "to_validate"
            or profile.debts_deductible_rule == "to_validate"
        )
        profiles.append(
            {
                "file": file.name,
                "country_code": profile.country_code,
                "country_name_fr": profile.country_name_fr,
                "authority": profile.authority,
                "hijri_year": profile.hijri_year,
                "currency": profile.currency,
                "nisab_cash": profile.nisab_cash,
                "jewelry_worn_rule": profile.jewelry_worn_rule,
                "debts_deductible_rule": profile.debts_deductible_rule,
                "statut": "to_validate" if has_to_validate else "validé",
                "last_updated": profile.last_updated,
            }
        )
    return profiles


async def _compute_aggregated_dashboard(
    db: AsyncSession,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    users_res = await db.execute(select(User))
    users = list(users_res.scalars().all())
    active_users = sum(1 for u in users if u.is_active)

    calcs_res = await db.execute(select(CalculZakat))
    calcs = list(calcs_res.scalars().all())
    if date_from:
        calcs = [c for c in calcs if c.date_calcul.date() >= date_from]
    if date_to:
        calcs = [c for c in calcs if c.date_calcul.date() <= date_to]

    calc_ids = {c.id for c in calcs}
    total_zakat = sum((c.montant_zakat_total for c in calcs), Decimal("0.000"))

    rep_res = await db.execute(select(RepartitionAsnaf))
    reps = [r for r in rep_res.scalars().all() if not calc_ids or r.calcul_id in calc_ids]

    by_asnaf: dict[int, Decimal] = {c["id"]: Decimal("0.000") for c in CANONICAL_ASNAF}
    for r in reps:
        by_asnaf[r.asnaf_id] = by_asnaf.get(r.asnaf_id, Decimal("0.000")) + r.montant_alloue

    breakdown = [
        {
            "asnaf_id": c["id"],
            "code_arabe": c["code_arabe"],
            "libelle_fr": c["libelle_fr"],
            "montant_total": str(by_asnaf[c["id"]].quantize(Decimal("0.001"))),
        }
        for c in CANONICAL_ASNAF
    ]

    return {
        "active_users": active_users,
        "total_users": len(users),
        "total_calculations": len(calcs),
        "total_zakat_calculated": str(total_zakat.quantize(Decimal("0.001"))),
        "asnaf_breakdown": breakdown,
    }


@router.get("/dashboard")
async def admin_dashboard(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """US-037: Aggregated & anonymized collection/distribution KPIs."""
    return await _compute_aggregated_dashboard(db, date_from=date_from, date_to=date_to)


@router.get("/dashboard/export.csv")
async def export_admin_dashboard_csv(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Response:
    """US-037: CSV export of aggregated indicators."""
    summary = await _compute_aggregated_dashboard(db, date_from=date_from, date_to=date_to)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["indicator", "value"])
    writer.writerow(["active_users", summary["active_users"]])
    writer.writerow(["total_calculations", summary["total_calculations"]])
    writer.writerow(["total_zakat_calculated_tnd", summary["total_zakat_calculated"]])
    writer.writerow([])
    writer.writerow(["asnaf_id", "code_arabe", "libelle_fr", "montant_total"])
    for row in summary["asnaf_breakdown"]:
        writer.writerow([row["asnaf_id"], row["code_arabe"], row["libelle_fr"], row["montant_total"]])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="zakati-admin-kpi.csv"'},
    )


@router.get("/anomalies")
async def list_anomalies_and_priorities(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """US-038: Anonymized anomaly alerts + Asnaf priority ranking."""
    existing_res = await db.execute(select(AnomalyAlert).order_by(AnomalyAlert.created_at.desc()))
    alerts = list(existing_res.scalars().all())

    # Scan assets for obvious inconsistencies if no alerts recorded yet
    if not alerts:
        assets_res = await db.execute(select(Actif))
        for a in assets_res.scalars().all():
            if a.quantite_ou_poids is not None and a.quantite_ou_poids > Decimal("5000"):
                alert = AnomalyAlert(
                    utilisateur_id=None,
                    categorie_anomalie="high_gold_weight",
                    severite="warn",
                    description=f"Poids d'or/argent élevé détecté ({a.quantite_ou_poids} {a.unite or 'g'}). À vérifier.",
                    statut="pending",
                )
                db.add(alert)
                alerts.append(alert)
        if alerts:
            await db.commit()

    rep_res = await db.execute(select(RepartitionAsnaf))
    totals: dict[int, Decimal] = {c["id"]: Decimal("0.000") for c in CANONICAL_ASNAF}
    for r in rep_res.scalars().all():
        totals[r.asnaf_id] = totals.get(r.asnaf_id, Decimal("0.000")) + r.montant_alloue

    priorities = sorted(
        [
            {
                "asnaf_id": c["id"],
                "code_arabe": c["code_arabe"],
                "libelle_fr": c["libelle_fr"],
                "montant_demande": str(totals[c["id"]].quantize(Decimal("0.001"))),
            }
            for c in CANONICAL_ASNAF
        ],
        key=lambda x: Decimal(x["montant_demande"]),
        reverse=True,
    )

    return {
        "anomalies": [
            {
                "id": str(al.id),
                "categorie_anomalie": al.categorie_anomalie,
                "severite": al.severite,
                "description": al.description,
                "statut": al.statut,
                "created_at": al.created_at.isoformat() if al.created_at else None,
            }
            for al in alerts
        ],
        "asnaf_priorities": priorities,
    }


@router.patch("/anomalies/{anomaly_id}")
async def review_anomaly_alert(
    anomaly_id: UUID,
    payload: AnomalyReviewRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    """US-038: Admin explicitly validates or rejects an anomaly alert."""
    res = await db.execute(select(AnomalyAlert).where(AnomalyAlert.id == anomaly_id))
    alert = res.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alerte introuvable.")

    alert.statut = payload.statut
    alert.reviewed_by = admin.id
    alert.reviewed_at = datetime.now(UTC)

    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.ADMIN_ACTION,
        utilisateur_id=admin.id,
        details={"action": "review_anomaly", "anomaly_id": str(anomaly_id), "statut": payload.statut},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    return {"id": str(alert.id), "statut": alert.statut}
