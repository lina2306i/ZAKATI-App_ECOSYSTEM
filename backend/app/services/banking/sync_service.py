"""Banking sync, rule-based categorization, CSV statement parser, and Zakat bridge."""

import csv
import hashlib
import io
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Actif, BankAccount, BankConnection, BankTransaction, RevenuDepense, User
from app.models.enums import AssetType, AuditAction, FluxType
from app.services.audit import write_audit
from app.services.banking.provider import BankingProvider, MockBankingProvider
from app.services.doc_crypto import decrypt_document_bytes, encrypt_document_bytes
from app.services.ocr_service import sanitize_text

CATEGORY_RULES: dict[str, tuple[str, ...]] = {
    "salaire": ("salaire", "paie", "salary", "payroll", "راتب"),
    "loyer": ("loyer", "bail", "rent", "كراء", "إيجار"),
    "alimentation": ("carrefour", "monoprix", "aziza", "mg", "supermarché", "مغازة"),
    "transport": ("bolt", "uber", "taxi", "sncft", "carburant", "نقل"),
    "sante": ("pharmacie", "clinique", "médecin", "santé", "صيدلية"),
    "education": ("école", "université", "librairie", "مدرسة", "جامعة"),
}


def encrypt_bank_token(token: str) -> str:
    return encrypt_document_bytes(token.encode("utf-8")).decode("ascii")


def decrypt_bank_token(encrypted: str) -> str:
    return decrypt_document_bytes(encrypted.encode("ascii")).decode("utf-8")


def categorize_transaction(merchant: str, direction: str) -> str:
    low = merchant.lower()
    for cat, kws in CATEGORY_RULES.items():
        if any(kw in low for kw in kws):
            return cat
    return "salaire" if direction == "credit" else "autre"


async def sync_connection(
    db: AsyncSession,
    conn: BankConnection,
    provider: BankingProvider | None = None,
) -> dict:
    """Idempotently sync accounts and transactions (handles pending -> posted reconciliation)."""
    if conn.status == "revoked":
        raise ValueError("Cette connexion bancaire est révoquée.")
    if conn.status in {"reauth_required", "MFA_REQUIRED", "LOGIN_ERROR"}:
        raise ValueError(f"Reconnexion requise ({conn.status}).")

    provider = provider or MockBankingProvider()
    access_token = decrypt_bank_token(conn.encrypted_access_token) if conn.encrypted_access_token else ""

    ext_accounts = provider.fetch_accounts(access_token)
    acc_res = await db.execute(
        select(BankAccount).where(BankAccount.connection_id == conn.id)
    )
    existing_accounts = {a.external_id: a for a in acc_res.scalars().all()}

    synced_accounts = 0
    for ext_acc in ext_accounts:
        acc = existing_accounts.get(ext_acc.external_id)
        if acc is None:
            acc = BankAccount(
                utilisateur_id=conn.utilisateur_id,
                connection_id=conn.id,
                external_id=ext_acc.external_id,
                name=ext_acc.name,
                account_type=ext_acc.account_type,
                currency=ext_acc.currency,
                balance=ext_acc.balance,
            )
            db.add(acc)
            await db.flush()
            existing_accounts[ext_acc.external_id] = acc
        else:
            acc.name = ext_acc.name
            acc.balance = ext_acc.balance
        synced_accounts += 1

    ext_txs = provider.fetch_transactions(access_token)
    account_ids = [a.id for a in existing_accounts.values()]
    existing_txs: dict[tuple, BankTransaction] = {}
    if account_ids:
        tx_res = await db.execute(
            select(BankTransaction).where(BankTransaction.utilisateur_id == conn.utilisateur_id)
        )
        for tx in tx_res.scalars().all():
            existing_txs[(tx.account_id, tx.external_id)] = tx

    created_txs = 0
    updated_txs = 0
    for ext_tx in ext_txs:
        acc = existing_accounts.get(ext_tx.account_external_id)
        if acc is None:
            continue
        key = (acc.id, ext_tx.external_id)
        tx = existing_txs.get(key)
        if tx is None:
            db.add(
                BankTransaction(
                    utilisateur_id=conn.utilisateur_id,
                    account_id=acc.id,
                    external_id=ext_tx.external_id,
                    tx_date=ext_tx.tx_date,
                    merchant=ext_tx.merchant,
                    amount=ext_tx.amount,
                    currency=ext_tx.currency,
                    direction=ext_tx.direction,
                    status=ext_tx.status,
                    category=categorize_transaction(ext_tx.merchant, ext_tx.direction),
                )
            )
            created_txs += 1
        else:
            # Reconcile pending -> posted or updated amount/date without creating duplicates
            if tx.status != ext_tx.status or tx.amount != ext_tx.amount or tx.tx_date != ext_tx.tx_date:
                tx.status = ext_tx.status
                tx.amount = ext_tx.amount
                tx.tx_date = ext_tx.tx_date
                updated_txs += 1

    conn.last_synced_at = datetime.now(UTC)
    conn.last_error = None
    await db.commit()

    return {
        "connection_id": str(conn.id),
        "accounts_synced": synced_accounts,
        "transactions_created": created_txs,
        "transactions_updated": updated_txs,
        "last_synced_at": conn.last_synced_at.isoformat(),
    }


async def import_csv_statement(
    db: AsyncSession,
    user: User,
    csv_text: str,
) -> dict:
    """US-049: Parse CSV bank statement (date,merchant,amount,direction) with duplicate detection."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    existing_res = await db.execute(
        select(BankTransaction).where(BankTransaction.utilisateur_id == user.id)
    )
    existing_ext_ids = {tx.external_id for tx in existing_res.scalars().all()}

    imported = 0
    duplicates = 0
    user_curr = (user.devise_preferee or "TND").upper()
    detected_currencies: set[str] = set()
    currency_mismatches = 0
    for row in reader:
        raw_date = (row.get("date") or row.get("tx_date") or "").strip()
        merchant = sanitize_text(row.get("merchant") or row.get("label") or row.get("libelle") or "", max_length=160)
        raw_amt = (row.get("amount") or row.get("montant") or "").strip().replace(",", ".")
        row_curr = sanitize_text(row.get("currency") or row.get("devise") or "", max_length=6).upper() or user_curr
        if not raw_date or not merchant or not raw_amt:
            continue

        detected_currencies.add(row_curr)
        if row_curr != user_curr:
            currency_mismatches += 1

        amt_val = Decimal(raw_amt)
        direction = (row.get("direction") or ("credit" if amt_val > 0 and row.get("direction") == "credit" else "debit")).strip().lower()
        if amt_val < 0:
            amt_val = abs(amt_val)
            direction = "debit"

        sig = hashlib.sha256(f"{raw_date}|{merchant.lower()}|{amt_val}|{row_curr}|{direction}".encode("utf-8")).hexdigest()[:24]
        ext_id = f"csv_{sig}"
        if ext_id in existing_ext_ids:
            duplicates += 1
            continue

        existing_ext_ids.add(ext_id)
        db.add(
            BankTransaction(
                utilisateur_id=user.id,
                account_id=None,
                external_id=ext_id,
                tx_date=date.fromisoformat(raw_date),
                merchant=merchant[:160],
                amount=amt_val.quantize(Decimal("0.001")),
                currency=row_curr,
                direction=direction if direction in {"credit", "debit"} else "debit",
                status="posted",
                category=categorize_transaction(merchant, direction),
            )
        )
        imported += 1

    await db.commit()
    return {
        "imported": imported,
        "duplicates_skipped": duplicates,
        "detected_currencies": sorted(detected_currencies),
        "currency_mismatches": currency_mismatches,
        "user_currency": user_curr,
    }


async def bridge_account_to_zakat(
    db: AsyncSession,
    user: User,
    account: BankAccount,
    *,
    currency_action: str = "keep_original",
    exchange_rate: Decimal | None = None,
    rate_date: date | None = None,
    rate_source: str | None = None,
) -> dict:
    """Explicit bridge: import a bank account balance into Actif or RevenuDepense (debt) without overwriting manual entries."""
    user_curr = (user.devise_preferee or "TND").upper()
    acc_curr = (account.currency or user_curr).upper()
    final_amount = account.balance
    target_currency = acc_curr
    included_in_totals = True
    currency_converted = True

    if acc_curr != user_curr and currency_action == "convert":
        if not exchange_rate or exchange_rate <= 0 or not rate_date or not (rate_source or "").strip():
            raise ValueError("Taux de change, date et source obligatoires pour convertir la devise.")
        final_amount = (account.balance * exchange_rate).quantize(Decimal("0.001"))
        target_currency = user_curr
        included_in_totals = True
        currency_converted = True
    elif acc_curr != user_curr and currency_action == "keep_original":
        # Keep original currency — never silently treat/sum as TND
        target_currency = acc_curr
        included_in_totals = False
        currency_converted = False

    if acc_curr != user_curr:
        await write_audit(
            db,
            action=AuditAction.CALCULATION_CREATE,
            utilisateur_id=user.id,
            details={
                "source": "banking_zakat_bridge",
                "account_id": str(account.id),
                "detected_currency": acc_curr,
                "user_currency": user_curr,
                "currency_action": currency_action,
                "exchange_rate": str(exchange_rate) if exchange_rate else None,
                "rate_date": rate_date.isoformat() if rate_date else None,
                "rate_source": sanitize_text(rate_source or "", max_length=80) or None,
            },
        )

    if account.account_type == "loan":
        debt = RevenuDepense(
            utilisateur_id=user.id,
            type_flux=FluxType.DETTE,
            categorie="court_terme",
            montant=final_amount,
            est_deductible=True,
            date_operation=date.today(),
            notes=f"Import bancaire ({account.name}) [{target_currency}]",
        )
        db.add(debt)
        account.zakat_imported = True
        await db.commit()
        await db.refresh(debt)
        return {
            "target": "debt",
            "id": str(debt.id),
            "montant": str(debt.montant),
            "currency": target_currency,
            "currency_action": currency_action,
            "included_in_totals": included_in_totals,
            "currency_converted": currency_converted,
        }

    asset_type = AssetType.SAVINGS if account.account_type == "savings" else AssetType.BANK
    asset = Actif(
        utilisateur_id=user.id,
        type_actif=asset_type,
        precision_sous_type=account.name if currency_converted else f"{account.name}|unconverted",
        unite=target_currency,
        valeur_monetaire=final_amount,
        soumis_uruf=False,
        date_acquisition=None,
    )
    # Non-persisted flag for callers/tests; engine also keys off unite != user currency
    asset.currency_converted = currency_converted  # type: ignore[attr-defined]
    db.add(asset)
    account.zakat_imported = True
    await db.commit()
    await db.refresh(asset)
    return {
        "target": "asset",
        "id": str(asset.id),
        "type_actif": asset.type_actif.value,
        "valeur_monetaire": str(asset.valeur_monetaire),
        "currency": target_currency,
        "currency_action": currency_action,
        "included_in_totals": included_in_totals,
        "currency_converted": currency_converted,
    }
