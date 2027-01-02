from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import RevenuDepense, UploadedDocument, User
from app.models.enums import AuditAction, FluxType
from app.services.audit import write_audit
from app.services.doc_crypto import decrypt_document_bytes, encrypt_document_bytes
from app.services.i18n_labels import localize_payload, translate_label
from app.services.ocr_service import extract_receipt_fields, sanitize_json_value, sanitize_text

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_CONTENT_TYPES = {"application/pdf", "image/jpeg", "image/png", "text/plain"}
MAX_FILE_BYTES = 5 * 1024 * 1024


class ValidateImportRequest(BaseModel):
    type_flux: Literal["depense", "revenu"] = "depense"
    categorie: str = Field(min_length=2, max_length=100)
    montant: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    date_operation: date
    notes: str | None = Field(default=None, max_length=500)
    est_deductible: bool = False
    detected_currency: str | None = Field(default=None, max_length=6)
    currency_action: Literal["keep_original", "convert"] = "keep_original"
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=6)
    rate_date: date | None = None
    rate_source: str | None = Field(default=None, max_length=120)
    confirm_duplicate: bool = False


async def _find_potential_duplicates(
    db: AsyncSession,
    user_id: UUID,
    target_date: str | None,
    target_amount: str | None,
    merchant: str | None,
) -> list[dict]:
    if not target_date or not target_amount:
        return []
    try:
        d_op = date.fromisoformat(target_date)
        amt = Decimal(target_amount)
    except (ValueError, ArithmeticError):
        return []

    res = await db.execute(
        select(RevenuDepense).where(
            RevenuDepense.utilisateur_id == user_id,
            RevenuDepense.date_operation == d_op,
        )
    )
    matches = []
    merch_low = (merchant or "").strip().lower()
    for row in res.scalars().all():
        if abs(row.montant - amt) <= Decimal("0.010"):
            note_low = (row.notes or "").lower()
            if not merch_low or merch_low in note_low or row.montant == amt:
                matches.append(
                    {
                        "id": str(row.id),
                        "date_operation": row.date_operation.isoformat(),
                        "montant": str(row.montant),
                        "categorie": row.categorie,
                        "notes": row.notes,
                    }
                )
    return matches


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """US-042: Securely upload and encrypt a PDF/JPG/PNG receipt (owner-only)."""
    ctype = (file.content_type or "").lower()
    if ctype not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format non supporté. Formats acceptés : PDF, JPG, PNG.",
        )

    raw = await file.read()
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Fichier vide ou dépassant la taille maximale autorisée (5 Mo).",
        )

    safe_name = sanitize_text(file.filename or "document", max_length=255) or "document"
    doc = UploadedDocument(
        utilisateur_id=user.id,
        filename=safe_name,
        content_type=ctype,
        size_bytes=len(raw),
        encrypted_blob=encrypt_document_bytes(raw),
        status="uploaded",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "content_type": doc.content_type,
        "size_bytes": doc.size_bytes,
        "status": doc.status,
    }


@router.get("")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(
        select(UploadedDocument)
        .where(UploadedDocument.utilisateur_id == user.id)
        .order_by(UploadedDocument.created_at.desc())
    )
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "content_type": d.content_type,
            "size_bytes": d.size_bytes,
            "status": d.status,
            "extracted_data": d.extracted_data,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in res.scalars().all()
    ]


@router.get("/{doc_id}/preview")
async def preview_document(
    doc_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    res = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.utilisateur_id == user.id,
        )
    )
    doc = res.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable.")
    raw = decrypt_document_bytes(doc.encrypted_blob)
    return Response(content=raw, media_type=doc.content_type)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    res = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.utilisateur_id == user.id,
        )
    )
    doc = res.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable.")
    await db.delete(doc)
    await db.commit()


@router.post("/{doc_id}/extract")
async def extract_document_ocr(
    doc_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    accept_language: str | None = Header(default="fr"),
) -> dict:
    """US-043: Run sanitized OCR extraction without persisting any financial entry."""
    res = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.utilisateur_id == user.id,
        )
    )
    doc = res.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable.")

    raw = decrypt_document_bytes(doc.encrypted_blob)
    extracted = sanitize_json_value(extract_receipt_fields(raw, doc.filename))
    doc.extracted_data = extracted
    doc.status = "needs_review" if extracted.get("needs_review") else "extracted"
    await db.commit()

    dups = await _find_potential_duplicates(
        db,
        user.id,
        extracted.get("date_operation"),
        extracted.get("montant"),
        extracted.get("commercant"),
    )
    user_currency = (user.devise_preferee or "TND").upper()
    detected_currency = (extracted.get("detected_currency") or "").upper() or None
    currency_mismatch = bool(detected_currency and detected_currency != user_currency)

    lang = (accept_language or "fr").split(",")[0].strip()
    return localize_payload(
        {
            "id": str(doc.id),
            "status": doc.status,
            "extracted_data": extracted,
            "potential_duplicates": dups,
            "currency_mismatch": currency_mismatch,
            "user_currency": user_currency,
            "message": translate_label(
                "document_status",
                str(doc.status),
                lang,
            ),
        },
        lang=lang,
    )


@router.post("/{doc_id}/validate", status_code=status.HTTP_201_CREATED)
async def validate_and_import_document(
    doc_id: UUID,
    payload: ValidateImportRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """US-044: User reviews/edits extracted fields and explicitly validates import."""
    res = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.utilisateur_id == user.id,
        )
    )
    doc = res.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable.")

    user_currency = (user.devise_preferee or "TND").upper()
    detected_curr = (payload.detected_currency or "").strip().upper() or None
    final_amount = payload.montant
    currency_note = ""

    included_in_totals = True
    stored_currency = user_currency

    if detected_curr and detected_curr != user_currency:
        if payload.currency_action == "convert":
            if not payload.exchange_rate or not payload.rate_date or not (payload.rate_source or "").strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=translate_label("error", "currency_conversion_required_fields", "fr"),
                )
            final_amount = (payload.montant * payload.exchange_rate).quantize(Decimal("0.001"))
            currency_note = (
                f" [Conv {payload.montant} {detected_curr} -> {final_amount} {user_currency}"
                f" @ {payload.exchange_rate} ({payload.rate_date}, {sanitize_text(payload.rate_source or '', max_length=60)})]"
            )
            stored_currency = user_currency
            included_in_totals = True
        else:
            # keep_original: store foreign currency explicitly — never treat/sum as TND
            currency_note = f" [PENDING_FX:{detected_curr}]"
            stored_currency = detected_curr
            included_in_totals = False

    flux_type = FluxType.DEPENSE if payload.type_flux == "depense" else FluxType.REVENU
    base_notes = sanitize_text(payload.notes or f"Import OCR ({doc.filename})", max_length=400)
    categorie = sanitize_text(payload.categorie, max_length=100)
    if not included_in_totals:
        categorie = f"pending_fx:{categorie}"[:100]
    entry = RevenuDepense(
        utilisateur_id=user.id,
        type_flux=flux_type,
        categorie=categorie,
        montant=final_amount,
        est_deductible=payload.est_deductible if flux_type == FluxType.DEPENSE else False,
        date_operation=payload.date_operation,
        notes=f"{base_notes}{currency_note} [CCY:{stored_currency}]"[:500],
    )
    db.add(entry)
    doc.status = "validated"

    if detected_curr and detected_curr != user_currency:
        await write_audit(
            db,
            action=AuditAction.CALCULATION_CREATE,
            utilisateur_id=user.id,
            details={
                "source": "ocr_import",
                "document_id": str(doc.id),
                "detected_currency": detected_curr,
                "user_currency": user_currency,
                "currency_action": payload.currency_action,
                "stored_currency": stored_currency,
                "included_in_totals": included_in_totals,
                "exchange_rate": str(payload.exchange_rate) if payload.exchange_rate else None,
                "rate_date": payload.rate_date.isoformat() if payload.rate_date else None,
                "rate_source": sanitize_text(payload.rate_source or "", max_length=80) or None,
            },
        )

    await db.commit()
    await db.refresh(entry)

    return {
        "document_id": str(doc.id),
        "document_status": doc.status,
        "imported_entry_id": str(entry.id),
        "type_flux": entry.type_flux.value,
        "montant": str(entry.montant),
        "currency_action": payload.currency_action,
        "detected_currency": detected_curr,
        "stored_currency": stored_currency,
        "included_in_totals": included_in_totals,
    }
