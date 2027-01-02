from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import BankAccount, BankConnection, BankTransaction, User
from app.services.banking.provider import MockBankingProvider
from app.services.banking.sync_service import (
    bridge_account_to_zakat,
    encrypt_bank_token,
    import_csv_statement,
    sync_connection,
)
from app.services.i18n_labels import localize_payload, translate_label

router = APIRouter(prefix="/banking", tags=["banking"])


class LinkConnectionRequest(BaseModel):
    institution_name: str = Field(min_length=2, max_length=120)
    mode: Literal["mock", "sandbox", "live"] = "mock"
    consentement_explicite: bool
    simulate_status: Literal["active", "reauth_required", "MFA_REQUIRED", "LOGIN_ERROR"] = "active"


class TransactionUpdateRequest(BaseModel):
    category: str | None = Field(default=None, max_length=60)
    excluded: bool | None = None


class ImportAccountToZakatRequest(BaseModel):
    currency_action: Literal["keep_original", "convert"] = "keep_original"
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=6)
    rate_date: date | None = None
    rate_source: str | None = Field(default=None, max_length=120)


def _serialize_connection(c: BankConnection, lang: str = "fr") -> dict:
    # Never expose encrypted_access_token or encrypted_refresh_token
    return localize_payload(
        {
            "id": str(c.id),
            "provider_name": c.provider_name,
            "mode": c.mode,
            "institution_name": c.institution_name,
            "status": c.status,
            "status_label": translate_label("banking_status", c.status, lang),
            "consentement_explicite": c.consentement_explicite,
            "consent_expires_at": c.consent_expires_at.isoformat() if c.consent_expires_at else None,
            "last_synced_at": c.last_synced_at.isoformat() if c.last_synced_at else None,
            "last_error": c.last_error,
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        },
        lang=lang,
    )


async def _get_owned_connection(db: AsyncSession, conn_id: UUID, user_id: UUID) -> BankConnection:
    res = await db.execute(
        select(BankConnection).where(
            BankConnection.id == conn_id,
            BankConnection.utilisateur_id == user_id,
        )
    )
    conn = res.scalar_one_or_none()
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_label("error", "bank_connection_not_found", "fr"),
        )
    return conn


@router.get("/connections")
async def list_connections(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    accept_language: str | None = Header(default="fr"),
) -> list[dict]:
    lang = (accept_language or "fr").split(",")[0].strip()
    res = await db.execute(
        select(BankConnection)
        .where(BankConnection.utilisateur_id == user.id)
        .order_by(BankConnection.created_at.desc())
    )
    return [_serialize_connection(c, lang=lang) for c in res.scalars().all()]


@router.post("/connections/link", status_code=status.HTTP_201_CREATED)
async def link_bank_connection(
    payload: LinkConnectionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not payload.consentement_explicite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le consentement explicite est obligatoire pour lier un compte bancaire.",
        )
    if payload.mode == "live":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Le mode live Open Banking nécessite la configuration d'un agrégateur certifié.",
        )

    provider = MockBankingProvider()
    tokens = provider.link(payload.institution_name, simulate_status=payload.simulate_status)
    now = datetime.now(UTC)
    conn = BankConnection(
        utilisateur_id=user.id,
        provider_name=provider.name,
        mode=payload.mode,
        institution_name=payload.institution_name.strip(),
        status=tokens.status,
        encrypted_access_token=encrypt_bank_token(tokens.access_token),
        encrypted_refresh_token=encrypt_bank_token(tokens.refresh_token),
        consentement_explicite=True,
        consent_expires_at=now + timedelta(days=90),
    )
    db.add(conn)
    await db.commit()
    await db.refresh(conn)
    return _serialize_connection(conn)


@router.post("/connections/{conn_id}/reconnect")
async def reconnect_bank_connection(
    conn_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    conn = await _get_owned_connection(db, conn_id, user.id)
    if conn.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connexion révoquée : créez une nouvelle liaison.",
        )
    provider = MockBankingProvider()
    tokens = provider.link(conn.institution_name, simulate_status="active")
    conn.status = "active"
    conn.encrypted_access_token = encrypt_bank_token(tokens.access_token)
    conn.encrypted_refresh_token = encrypt_bank_token(tokens.refresh_token)
    conn.last_error = None
    conn.consent_expires_at = datetime.now(UTC) + timedelta(days=90)
    await db.commit()
    await db.refresh(conn)
    return _serialize_connection(conn)


@router.post("/connections/{conn_id}/sync")
async def sync_bank_connection(
    conn_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    conn = await _get_owned_connection(db, conn_id, user.id)
    try:
        return await sync_connection(db, conn)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/connections/{conn_id}")
async def revoke_bank_connection(
    conn_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    conn = await _get_owned_connection(db, conn_id, user.id)
    now = datetime.now(UTC)
    conn.status = "revoked"
    conn.consentement_explicite = False
    conn.encrypted_access_token = None
    conn.encrypted_refresh_token = None
    conn.revoked_at = now
    await db.commit()
    await db.refresh(conn)
    return _serialize_connection(conn)


@router.get("/accounts")
async def list_bank_accounts(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(
        select(BankAccount)
        .where(BankAccount.utilisateur_id == user.id)
        .order_by(BankAccount.created_at.desc())
    )
    return [
        {
            "id": str(a.id),
            "connection_id": str(a.connection_id),
            "name": a.name,
            "account_type": a.account_type,
            "currency": a.currency,
            "balance": str(a.balance),
            "zakat_imported": a.zakat_imported,
        }
        for a in res.scalars().all()
    ]


@router.post("/accounts/{account_id}/import-to-zakat", status_code=status.HTTP_201_CREATED)
async def import_account_to_zakat(
    account_id: UUID,
    payload: ImportAccountToZakatRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    res = await db.execute(
        select(BankAccount).where(
            BankAccount.id == account_id,
            BankAccount.utilisateur_id == user.id,
        )
    )
    acc = res.scalar_one_or_none()
    if acc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compte bancaire introuvable.")
    opts = payload or ImportAccountToZakatRequest()
    try:
        return await bridge_account_to_zakat(
            db,
            user,
            acc,
            currency_action=opts.currency_action,
            exchange_rate=opts.exchange_rate,
            rate_date=opts.rate_date,
            rate_source=opts.rate_source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/transactions")
async def list_bank_transactions(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    category: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    stmt = (
        select(BankTransaction)
        .where(BankTransaction.utilisateur_id == user.id)
        .order_by(BankTransaction.tx_date.desc())
    )
    if category:
        stmt = stmt.where(BankTransaction.category == category)
    stmt = stmt.offset(offset).limit(limit)
    res = await db.execute(stmt)
    return [
        {
            "id": str(tx.id),
            "account_id": str(tx.account_id) if tx.account_id else None,
            "tx_date": tx.tx_date.isoformat(),
            "merchant": tx.merchant,
            "amount": str(tx.amount),
            "currency": tx.currency,
            "direction": tx.direction,
            "status": tx.status,
            "category": tx.category,
            "excluded": tx.excluded,
        }
        for tx in res.scalars().all()
    ]


@router.patch("/transactions/{tx_id}")
async def update_bank_transaction(
    tx_id: UUID,
    payload: TransactionUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    res = await db.execute(
        select(BankTransaction).where(
            BankTransaction.id == tx_id,
            BankTransaction.utilisateur_id == user.id,
        )
    )
    tx = res.scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction introuvable.")
    if payload.category is not None:
        tx.category = payload.category
    if payload.excluded is not None:
        tx.excluded = payload.excluded
    await db.commit()
    return {"id": str(tx.id), "category": tx.category, "excluded": tx.excluded}


@router.post("/statements/import-csv", status_code=status.HTTP_201_CREATED)
async def import_bank_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """US-049: Upload and import a CSV bank statement with duplicate detection."""
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fichier CSV vide.")
    return await import_csv_statement(db, user, raw.decode("utf-8", errors="ignore"))
