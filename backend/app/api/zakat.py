from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import client_meta, get_current_user
from app.db.session import get_db
from app.models import (
    Actif,
    BankAccount,
    CalculZakat,
    RevenuDepense,
    UploadedDocument,
    User,
)
from app.models.enums import AuditAction, FluxType
from app.services.audit import write_audit
from app.services.pdf_export import build_zakat_summary_pdf
from app.services.rules_resolver import resolve_rules
from app.zakat_engine import LEGAL_DISCLAIMER_FR, calculate

router = APIRouter(prefix="/zakat", tags=["zakat"])


class CalculateZakatRequest(BaseModel):
    manual_gold_price_per_gram: Decimal | None = Field(default=None, gt=0)
    hijri_year: int | None = Field(
        default=None,
        ge=1400,
        description="Hijri year for Zakati API rules (e.g. 1447 or 1448). Defaults to settings.",
    )
    debts_scenario: Literal["conservative", "deduct_short_term"] | None = None
    jewelry_scenario: Literal["conservative", "include_jewelry"] | None = None


class ZakatHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code_pays: str
    annee_hegire: int
    region_etat: str
    assiette_brute: Decimal
    deductions_totales: Decimal
    assiette_nette: Decimal
    taux_applique: Decimal
    montant_zakat_total: Decimal
    details_calcul: dict
    date_calcul: datetime


@router.post("/calculate", response_model=ZakatHistoryItem, status_code=status.HTTP_201_CREATED)
async def calculate_zakat(
    request: Request,
    payload: CalculateZakatRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CalculZakat:
    assets_res = await db.execute(select(Actif).where(Actif.utilisateur_id == user.id))
    assets_rows = list(assets_res.scalars().all())
    assets = [
        {
            "type_actif": a.type_actif.value,
            "precision_sous_type": a.precision_sous_type,
            "quantite_ou_poids": a.quantite_ou_poids,
            "valeur_monetaire": a.valeur_monetaire,
            "soumis_uruf": a.soumis_uruf,
            "date_acquisition": a.date_acquisition,
        }
        for a in assets_rows
    ]

    debts_res = await db.execute(
        select(RevenuDepense).where(
            RevenuDepense.utilisateur_id == user.id,
            RevenuDepense.type_flux == FluxType.DETTE,
        )
    )
    debts = [
        {"montant": d.montant, "due_within_hawl": d.est_deductible}
        for d in debts_res.scalars().all()
    ]

    hijri_year = payload.hijri_year if payload else None
    try:
        rules = await resolve_rules(user.pays_residence or "TN", hijri_year)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to load Zakat rules from Zakati API or local fallback: {exc}",
        ) from exc

    manual_price = payload.manual_gold_price_per_gram if payload else None
    if rules.nisab_cash is None and manual_price is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"nisab_cash is null for {rules.country_code} / {rules.hijri_year} AH. "
                "Provide manual_gold_price_per_gram or wait for an official Nisab update."
            ),
        )

    debts_scenario = payload.debts_scenario if payload else None
    jewelry_scenario = payload.jewelry_scenario if payload else None

    effective_rules = rules
    updates: dict = {}
    if debts_scenario == "deduct_short_term":
        updates["debts_deductible_rule"] = "deduct_short_term"
    elif debts_scenario == "conservative":
        updates["debts_deductible_rule"] = "conservative"
    if jewelry_scenario == "include_jewelry":
        updates["jewelry_worn_rule"] = "uruf_excess"
        updates["jewelry_uruf_grams"] = 0
    elif jewelry_scenario == "conservative":
        updates["jewelry_worn_rule"] = "conservative"
    if updates:
        effective_rules = rules.model_copy(update=updates)

    result = calculate(
        {"pays_residence": user.pays_residence, "region_etat": user.region_etat},
        assets,
        effective_rules,
        debts=debts,
        manual_gold_price_per_gram=manual_price,
    )

    hawl_dates = [
        a.date_acquisition + timedelta(days=rules.hawl_days)
        for a in assets_rows
        if a.date_acquisition is not None and a.type_actif.value in {"cash", "bank", "savings"}
    ]
    hawl_due_date = min(hawl_dates).isoformat() if hawl_dates else None

    selected_scenario_label = None
    if debts_scenario or jewelry_scenario:
        if debts_scenario == "deduct_short_term" or jewelry_scenario == "include_jewelry":
            selected_scenario_label = "Scénario alternatif"
        else:
            selected_scenario_label = "Scénario conservateur"

    user_curr = (user.devise_preferee or result.currency or "TND").upper()
    unresolved_currencies: list[str] = []
    for a in assets_rows:
        u = (a.unite or "").strip().upper()
        if u and u not in {user_curr, "G", "GRAMME", "GRAMMES"} and u not in unresolved_currencies:
            unresolved_currencies.append(u)

    docs_res = await db.execute(select(UploadedDocument).where(UploadedDocument.utilisateur_id == user.id))
    ocr_validated_count = sum(1 for d in docs_res.scalars().all() if d.status == "validated")

    bank_res = await db.execute(select(BankAccount).where(BankAccount.utilisateur_id == user.id))
    bank_imported_count = sum(1 for b in bank_res.scalars().all() if b.zakat_imported)

    details = {
        "authority": result.authority,
        "currency": result.currency,
        "is_eligible": result.is_eligible,
        "nisab_gold_grams": str(result.nisab_gold_grams),
        "nisab_cash": str(result.nisab_cash),
        "official_nisab_cash": str(rules.nisab_cash) if rules.nisab_cash is not None else None,
        "nisab_cash_derived_from_manual_price": result.nisab_cash_derived_from_manual_price,
        "gold_price_per_gram": str(result.gold_price_per_gram),
        "gold_price_used": str(result.gold_price_per_gram),
        "gold_price_source": "manual" if manual_price is not None else result.gold_price_source,
        "gold_price_last_updated": rules.last_updated,
        "gold_stored_pure_grams": str(result.gold_stored_pure_grams),
        "gold_stored_value": str(result.gold_stored_value),
        "gold_worn_pure_grams": str(result.gold_worn_pure_grams),
        "liquid_assets_eligible": str(result.liquid_assets_eligible),
        "liquid_assets_pending_hawl": str(result.liquid_assets_pending_hawl),
        "short_term_debts": str(result.short_term_debts),
        "to_validate_fields": result.to_validate_fields,
        "snapshot_status": "to_validate" if result.to_validate_fields else "snapshot",
        "debts_scenario": debts_scenario,
        "jewelry_scenario": jewelry_scenario,
        "selected_scenario": selected_scenario_label,
        "hawl_due_date": hawl_due_date,
        "ocr_imported_count": ocr_validated_count,
        "bank_accounts_imported_count": bank_imported_count,
        "unresolved_currency_alerts": unresolved_currencies,
        "scenarios": [
            {
                "name": s.name,
                "description": s.description,
                "assiette_nette": str(s.assiette_nette),
                "zakat_amount": str(s.zakat_amount),
            }
            for s in result.scenarios
        ],
        "steps": result.steps,
        "source_url": result.source_url,
        "legal_disclaimer": result.legal_disclaimer,
    }

    calc = CalculZakat(
        utilisateur_id=user.id,
        code_pays=result.country_code,
        annee_hegire=result.hijri_year,
        region_etat=user.region_etat or "",
        assiette_brute=result.assiette_brute,
        deductions_totales=result.deductions,
        assiette_nette=result.assiette_nette,
        taux_applique=result.taux_applique if hasattr(result, "taux_applique") else result.taux_pourcentage,
        montant_zakat_total=result.montant_zakat_total,
        details_calcul=details,
    )
    db.add(calc)
    await db.flush()

    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.CALCULATION_CREATE,
        utilisateur_id=user.id,
        details={"calcul_id": str(calc.id), "montant_zakat_total": str(calc.montant_zakat_total)},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    await db.refresh(calc)
    return calc


@router.get("/history", response_model=list[ZakatHistoryItem])
async def list_zakat_history(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[CalculZakat]:
    res = await db.execute(
        select(CalculZakat)
        .where(CalculZakat.utilisateur_id == user.id)
        .order_by(CalculZakat.date_calcul.desc())
    )
    return list(res.scalars().all())


@router.get("/history/{calc_id}", response_model=ZakatHistoryItem)
async def get_zakat_calculation(
    calc_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CalculZakat:
    res = await db.execute(
        select(CalculZakat).where(CalculZakat.id == calc_id, CalculZakat.utilisateur_id == user.id)
    )
    calc = res.scalar_one_or_none()
    if calc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")
    return calc


@router.get("/history/{calc_id}/pdf")
async def export_zakat_pdf(
    calc_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    res = await db.execute(
        select(CalculZakat).where(CalculZakat.id == calc_id, CalculZakat.utilisateur_id == user.id)
    )
    calc = res.scalar_one_or_none()
    if calc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calcul introuvable.")

    d = calc.details_calcul or {}
    currency = d.get("currency", "TND")
    selected_sc = d.get("selected_scenario") or "Par défaut (conservateur)"
    to_val_fields = d.get("to_validate_fields") or []
    to_val_status = (
        f"Arbitré ({selected_sc})"
        if d.get("selected_scenario")
        else (", ".join(to_val_fields) if to_val_fields else "Aucun point en attente")
    )
    lines = [
        "ZAKATI - Recapitulatif officiel de calcul de Zakat",
        f"Snapshot ID : {str(calc.id)[:8]}",
        f"Utilisateur : {user.nom} ({user.email})",
        f"Pays / Annee hegire : {calc.code_pays} / {calc.annee_hegire} H",
        f"Autorite : {d.get('authority', '')}",
        f"Date du calcul : {calc.date_calcul.strftime('%Y-%m-%d %H:%M')}",
        f"Prix de l'or : {d.get('gold_price_per_gram', '')} {currency}/g ({d.get('gold_price_source', '')}, maj {d.get('gold_price_last_updated', '')})",
        "------------------------------------------------------------",
        f"Assiette brute : {calc.assiette_brute} {currency}",
        f"Deductions : {calc.deductions_totales} {currency}",
        f"Assiette nette : {calc.assiette_nette} {currency}",
        f"Nisab (or / monetaire) : {d.get('nisab_gold_grams', 85)} g / {d.get('nisab_cash', '')} {currency}",
        f"Taux applique : {calc.taux_applique}%",
        f"Scenario retenu : {selected_sc}",
        f"Statut des points a valider : {to_val_status}",
        f"MONTANT ZAKAT ESTIME : {calc.montant_zakat_total} {currency}",
        "------------------------------------------------------------",
        "Etapes :",
        *[f"- {s}" for s in d.get("steps", [])],
        "------------------------------------------------------------",
        f"Source : {d.get('source_url', '')}",
        d.get("legal_disclaimer", LEGAL_DISCLAIMER_FR),
    ]
    pdf_bytes = build_zakat_summary_pdf(lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="zakati-{calc.id}.pdf"'},
    )


@router.get("/dashboard/summary")
async def get_dashboard_summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    flux_res = await db.execute(select(RevenuDepense).where(RevenuDepense.utilisateur_id == user.id))
    fluxes = list(flux_res.scalars().all())
    total_incomes = sum((f.montant for f in fluxes if f.type_flux == FluxType.REVENU), Decimal("0.000"))
    total_expenses = sum((f.montant for f in fluxes if f.type_flux == FluxType.DEPENSE), Decimal("0.000"))
    total_debts = sum((f.montant for f in fluxes if f.type_flux == FluxType.DETTE), Decimal("0.000"))

    assets_res = await db.execute(select(Actif).where(Actif.utilisateur_id == user.id))
    assets_rows = list(assets_res.scalars().all())
    assets = [
        {
            "type_actif": a.type_actif.value,
            "precision_sous_type": a.precision_sous_type,
            "quantite_ou_poids": a.quantite_ou_poids,
            "valeur_monetaire": a.valeur_monetaire,
            "soumis_uruf": a.soumis_uruf,
            "date_acquisition": a.date_acquisition,
        }
        for a in assets_rows
    ]
    debts = [
        {"montant": f.montant, "due_within_hawl": f.est_deductible}
        for f in fluxes
        if f.type_flux == FluxType.DETTE
    ]
    rules = await resolve_rules(user.pays_residence or "TN")
    calc = calculate(
        {"pays_residence": user.pays_residence},
        assets,
        rules,
        debts=debts,
    )

    nisab_ratio = float((calc.assiette_nette / calc.nisab_cash) * 100) if calc.nisab_cash > 0 else 0.0
    nisab_alert = "none"
    if calc.is_eligible:
        nisab_alert = "reached"
    elif nisab_ratio >= 80.0:
        nisab_alert = "approaching"

    monthly_provision = (calc.montant_zakat_total / Decimal("12")).quantize(Decimal("0.001"))

    return {
        "currency": calc.currency,
        "total_incomes": str(total_incomes.quantize(Decimal("0.001"))),
        "total_expenses": str(total_expenses.quantize(Decimal("0.001"))),
        "total_debts": str(total_debts.quantize(Decimal("0.001"))),
        "total_assets_value": str(calc.assiette_brute),
        "assiette_nette": str(calc.assiette_nette),
        "nisab_cash": str(calc.nisab_cash),
        "nisab_progress_pct": round(min(nisab_ratio, 100.0), 1),
        "nisab_alert": nisab_alert,
        "estimated_zakat_annual": str(calc.montant_zakat_total),
        "estimated_zakat_monthly": str(monthly_provision),
        "monthly_note": "Estimation mensuelle indicative pour planifier votre épargne zakat (non contraignante).",
        "legal_disclaimer": calc.legal_disclaimer,
    }
