"""Reminder evaluation engine and outbox dispatcher (US-045..US-048)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import ALGORITHM
from app.models import (
    Actif,
    CalculZakat,
    NotificationChannelLink,
    NotificationOutbox,
    NotificationPreference,
    ReminderLog,
    RepartitionAsnaf,
    RevenuDepense,
    User,
)
from app.models.enums import FluxType
from app.services.doc_crypto import decrypt_document_bytes, encrypt_document_bytes
from app.services.notifications.channels import (
    NotificationChannel,
    NotificationMessage,
    build_default_channels,
)
from app.services.notifications.templates import render_message
from app.zakat_engine import calculate
from app.zakat_engine.rules_loader import load_rule_profile

RULES_DIR = Path(__file__).resolve().parents[3] / "rules"


def encrypt_destination(value: str) -> str:
    return encrypt_document_bytes(value.encode("utf-8")).decode("ascii")


def decrypt_destination(token: str) -> str:
    return decrypt_document_bytes(token.encode("ascii")).decode("utf-8")


def create_unsubscribe_token(user_id: UUID, channel: str) -> str:
    settings = get_settings()
    exp = datetime.now(UTC) + timedelta(days=30)
    return jwt.encode(
        {"sub": str(user_id), "channel": channel, "type": "unsubscribe", "exp": exp},
        settings.secret_key,
        algorithm=ALGORITHM,
    )


async def evaluate_user_reminders(
    db: AsyncSession,
    user: User,
    *,
    today: date | None = None,
) -> list[str]:
    """Reuse zakat_engine to determine which reminder types apply to a user."""
    ref_date = today or date.today()
    triggered: list[str] = []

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
    debts = [{"montant": d.montant, "due_within_hawl": d.est_deductible} for d in debts_res.scalars().all()]

    rules = load_rule_profile(RULES_DIR / "tunisia.json")
    calc = calculate(
        {"pays_residence": user.pays_residence},
        assets,
        rules,
        debts=debts,
        calculation_date=ref_date,
    )

    nisab_ratio = float((calc.assiette_nette / calc.nisab_cash) * 100) if calc.nisab_cash > 0 else 0.0
    if not calc.is_eligible and nisab_ratio >= 80.0:
        triggered.append("nisab_approaching")

    # Hawl due check: any asset held >= hawl_days
    for a in assets_rows:
        if a.date_acquisition and (ref_date - a.date_acquisition).days >= rules.hawl_days:
            triggered.append("hawl_due")
            break

    if calc.montant_zakat_total > Decimal("0.000"):
        triggered.append("monthly_savings")

    # Check latest calculation for unvalidated Asnaf split
    calc_res = await db.execute(
        select(CalculZakat)
        .where(CalculZakat.utilisateur_id == user.id)
        .order_by(CalculZakat.date_calcul.desc())
    )
    calcs = list(calc_res.scalars().all())
    if calcs:
        latest = calcs[0]
        rep_res = await db.execute(
            select(RepartitionAsnaf).where(RepartitionAsnaf.calcul_id == latest.id)
        )
        if not list(rep_res.scalars().all()):
            triggered.append("allocation_not_validated")

    return triggered


async def enqueue_and_dispatch_for_user(
    db: AsyncSession,
    user: User,
    *,
    lang: str = "fr",
    channels_map: dict[str, NotificationChannel] | None = None,
    today: date | None = None,
    base_unsubscribe_url: str = "http://localhost:8000/notifications/unsubscribe",
) -> list[dict]:
    """Evaluate reminders, enforce ReminderLog uniqueness, queue Outbox, and send via channels."""
    ref_date = today or date.today()
    due_period = ref_date.strftime("%Y-%m")
    channels_map = channels_map or build_default_channels()

    reminder_types = await evaluate_user_reminders(db, user, today=ref_date)
    if not reminder_types:
        return []

    prefs_res = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.utilisateur_id == user.id,
            NotificationPreference.enabled.is_(True),
        )
    )
    prefs = list(prefs_res.scalars().all())
    if not prefs:
        return []

    links_res = await db.execute(
        select(NotificationChannelLink).where(
            NotificationChannelLink.utilisateur_id == user.id,
            NotificationChannelLink.revoked_at.is_(None),
        )
    )
    links = {lk.channel: lk for lk in links_res.scalars().all()}

    logs_res = await db.execute(
        select(ReminderLog).where(
            ReminderLog.utilisateur_id == user.id,
            ReminderLog.due_period == due_period,
        )
    )
    already_sent_types = {lg.reminder_type for lg in logs_res.scalars().all()}

    dispatched: list[dict] = []
    for rtype in reminder_types:
        if rtype in already_sent_types:
            continue

        matching_prefs = [p for p in prefs if p.reminder_type == rtype and p.channel in links]
        if not matching_prefs:
            continue

        db.add(ReminderLog(utilisateur_id=user.id, reminder_type=rtype, due_period=due_period))
        already_sent_types.add(rtype)

        for pref in matching_prefs:
            link = links[pref.channel]
            unsub_url = None
            if pref.channel == "email":
                tok = create_unsubscribe_token(user.id, "email")
                unsub_url = f"{base_unsubscribe_url}?token={tok}"

            rendered = render_message(rtype, lang=lang, unsubscribe_url=unsub_url)
            outbox = NotificationOutbox(
                utilisateur_id=user.id,
                reminder_type=rtype,
                channel=pref.channel,
                lang=lang,
                subject=rendered["subject"],
                body=rendered["body"],
                status="pending",
                attempts=0,
            )
            db.add(outbox)
            await db.flush()

            adapter = channels_map.get(pref.channel)
            if adapter is None:
                outbox.status = "failed"
                outbox.last_error = "Canal non supporté"
                outbox.attempts += 1
            else:
                dest = decrypt_destination(link.encrypted_destination)
                res = adapter.send(
                    NotificationMessage(
                        destination=dest,
                        subject=outbox.subject,
                        body=outbox.body,
                        lang=lang,
                        reminder_type=rtype,
                    )
                )
                outbox.attempts += 1
                if res.ok:
                    outbox.status = "sent"
                    outbox.sent_at = datetime.now(UTC)
                else:
                    outbox.status = "failed"
                    outbox.last_error = res.detail

            dispatched.append(
                {
                    "outbox_id": str(outbox.id),
                    "reminder_type": rtype,
                    "channel": pref.channel,
                    "status": outbox.status,
                }
            )

    await db.commit()
    return dispatched
