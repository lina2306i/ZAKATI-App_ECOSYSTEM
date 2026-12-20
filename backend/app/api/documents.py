from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import RevenuDepense, UploadedDocument, User
from app.models.enums import FluxType
from app.services.doc_crypto import decrypt_document_bytes, encrypt_document_bytes
from app.services.ocr_service import extract_receipt_fields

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

    doc = UploadedDocument(
        utilisateur_id=user.id,
        filename=(file.filename or "document")[:255],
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
) -> dict:
    """US-043: Run OCR extraction on encrypted receipt without persisting any financial entry."""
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
    extracted = extract_receipt_fields(raw, doc.filename)
    doc.extracted_data = extracted
    doc.status = "extracted"
    await db.commit()
    return {"id": str(doc.id), "status": doc.status, "extracted_data": extracted}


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

    flux_type = FluxType.DEPENSE if payload.type_flux == "depense" else FluxType.REVENU
    entry = RevenuDepense(
        utilisateur_id=user.id,
        type_flux=flux_type,
        categorie=payload.categorie,
        montant=payload.montant,
        est_deductible=payload.est_deductible if flux_type == FluxType.DEPENSE else False,
        date_operation=payload.date_operation,
        notes=payload.notes or f"Import OCR ({doc.filename})",
    )
    db.add(entry)
    doc.status = "validated"
    await db.commit()
    await db.refresh(entry)

    return {
        "document_id": str(doc.id),
        "document_status": doc.status,
        "imported_entry_id": str(entry.id),
        "type_flux": entry.type_flux.value,
        "montant": str(entry.montant),
    }
