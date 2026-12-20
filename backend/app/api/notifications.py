import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import ALGORITHM
from app.db.session import get_db
from app.models import (
    NotificationChannelLink,
    NotificationOutbox,
    NotificationPreference,
    TelegramLinkCode,
    User,
)
from app.services.notifications.engine import (
    encrypt_destination,
    enqueue_and_dispatch_for_user,
)
from app.services.notifications.templates import CHANNELS, REMINDER_TYPES

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PreferenceItem(BaseModel):
    reminder_type: Literal[
        "nisab_approaching",
        "hawl_due",
        "monthly_savings",
        "allocation_not_validated",
    ]
    channel: Literal["email", "telegram", "whatsapp"]
    enabled: bool


class PreferencesUpdateRequest(BaseModel):
    preferences: list[PreferenceItem] = Field(min_length=1)


class ChannelConsentRequest(BaseModel):
    destination: str | None = Field(default=None, max_length=120)
    consentement_explicite: bool


class TelegramWebhookPayload(BaseModel):
    chat_id: str | int
    text: str


class RunOnceRequest(BaseModel):
    lang: Literal["fr", "en", "ar"] = "fr"


@router.get("/preferences")
async def get_notification_preferences(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    settings = get_settings()
    prefs_res = await db.execute(
        select(NotificationPreference).where(NotificationPreference.utilisateur_id == user.id)
    )
    existing = {(p.reminder_type, p.channel): p.enabled for p in prefs_res.scalars().all()}

    matrix = [
        {
            "reminder_type": rtype,
            "channel": ch,
            "enabled": existing.get((rtype, ch), False),
        }
        for rtype in REMINDER_TYPES
        for ch in CHANNELS
    ]

    links_res = await db.execute(
        select(NotificationChannelLink).where(NotificationChannelLink.utilisateur_id == user.id)
    )
    links = {
        lk.channel: {
            "consented": lk.revoked_at is None,
            "consented_at": lk.consented_at.isoformat() if lk.consented_at else None,
            "revoked_at": lk.revoked_at.isoformat() if lk.revoked_at else None,
        }
        for lk in links_res.scalars().all()
    }

    return {
        "preferences": matrix,
        "channels": {
            ch: links.get(ch, {"consented": False, "consented_at": None, "revoked_at": None})
            for ch in CHANNELS
        },
        "whatsapp_mode": settings.whatsapp_mode,
        "telegram_bot_username": settings.telegram_bot_username,
    }


@router.put("/preferences")
async def update_notification_preferences(
    payload: PreferencesUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    prefs_res = await db.execute(
        select(NotificationPreference).where(NotificationPreference.utilisateur_id == user.id)
    )
    existing = {(p.reminder_type, p.channel): p for p in prefs_res.scalars().all()}

    for item in payload.preferences:
        key = (item.reminder_type, item.channel)
        if key in existing:
            existing[key].enabled = item.enabled
        else:
            db.add(
                NotificationPreference(
                    utilisateur_id=user.id,
                    reminder_type=item.reminder_type,
                    channel=item.channel,
                    enabled=item.enabled,
                )
            )
    await db.commit()
    return {"status": "updated", "count": len(payload.preferences)}


@router.post("/consent/{channel}")
async def grant_channel_consent(
    channel: Literal["email", "telegram", "whatsapp"],
    payload: ChannelConsentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not payload.consentement_explicite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le consentement explicite est obligatoire pour activer ce canal.",
        )

    dest = payload.destination.strip() if payload.destination else ""
    if channel == "email" and not dest:
        dest = user.email
    if not dest:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Identifiant de destination requis pour ce canal.",
        )

    now = datetime.now(UTC)
    res = await db.execute(
        select(NotificationChannelLink).where(
            NotificationChannelLink.utilisateur_id == user.id,
            NotificationChannelLink.channel == channel,
        )
    )
    link = res.scalar_one_or_none()
    if link is None:
        link = NotificationChannelLink(
            utilisateur_id=user.id,
            channel=channel,
            encrypted_destination=encrypt_destination(dest),
            consented_at=now,
            revoked_at=None,
        )
        db.add(link)
    else:
        link.encrypted_destination = encrypt_destination(dest)
        link.consented_at = now
        link.revoked_at = None

    await db.commit()
    return {"channel": channel, "consented": True, "consented_at": now.isoformat()}


@router.post("/revoke/{channel}")
async def revoke_channel_consent(
    channel: Literal["email", "telegram", "whatsapp"],
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    now = datetime.now(UTC)
    res = await db.execute(
        select(NotificationChannelLink).where(
            NotificationChannelLink.utilisateur_id == user.id,
            NotificationChannelLink.channel == channel,
        )
    )
    link = res.scalar_one_or_none()
    if link is not None:
        link.revoked_at = now

    prefs_res = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.utilisateur_id == user.id,
            NotificationPreference.channel == channel,
        )
    )
    for pref in prefs_res.scalars().all():
        pref.enabled = False

    await db.commit()
    return {"channel": channel, "consented": False, "revoked_at": now.isoformat()}


@router.get("/unsubscribe")
async def one_click_email_unsubscribe(
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("type") != "unsubscribe":
            raise ValueError("invalid type")
        user_id = UUID(payload["sub"])
        channel = str(payload.get("channel", "email"))
    except (JWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lien de désinscription invalide ou expiré.",
        ) from exc

    now = datetime.now(UTC)
    res = await db.execute(
        select(NotificationChannelLink).where(
            NotificationChannelLink.utilisateur_id == user_id,
            NotificationChannelLink.channel == channel,
        )
    )
    link = res.scalar_one_or_none()
    if link is not None:
        link.revoked_at = now

    prefs_res = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.utilisateur_id == user_id,
            NotificationPreference.channel == channel,
        )
    )
    for pref in prefs_res.scalars().all():
        pref.enabled = False

    await db.commit()
    return {"status": "unsubscribed", "channel": channel}


@router.post("/telegram/link-code", status_code=status.HTTP_201_CREATED)
async def create_telegram_link_code(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    code = secrets.token_hex(4).upper()
    expires_at = datetime.now(UTC) + timedelta(minutes=15)
    db.add(TelegramLinkCode(utilisateur_id=user.id, code=code, expires_at=expires_at, used=False))
    await db.commit()
    settings = get_settings()
    return {
        "code": code,
        "command": f"/start {code}",
        "expires_at": expires_at.isoformat(),
        "bot_username": settings.telegram_bot_username,
    }


@router.post("/telegram/webhook")
async def handle_telegram_webhook(
    payload: TelegramWebhookPayload,
    db: AsyncSession = Depends(get_db),
) -> dict:
    text = payload.text.strip()
    chat_id_str = str(payload.chat_id)
    now = datetime.now(UTC)

    if text.lower().startswith("/stop"):
        links_res = await db.execute(
            select(NotificationChannelLink).where(NotificationChannelLink.channel == "telegram")
        )
        # Revoke all active telegram links matching chat_id
        from app.services.notifications.engine import decrypt_destination

        revoked_count = 0
        for lk in links_res.scalars().all():
            if lk.revoked_at is None and decrypt_destination(lk.encrypted_destination) == chat_id_str:
                lk.revoked_at = now
                revoked_count += 1
        await db.commit()
        return {"action": "unsubscribed", "revoked": revoked_count}

    if text.lower().startswith("/start"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            return {"action": "ignored", "reason": "missing_code"}
        code = parts[1].strip().upper()
        res = await db.execute(
            select(TelegramLinkCode).where(
                TelegramLinkCode.code == code,
                TelegramLinkCode.used.is_(False),
            )
        )
        entry = res.scalar_one_or_none()
        if entry is None or entry.expires_at < now:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Code Telegram invalide ou expiré.",
            )
        entry.used = True

        link_res = await db.execute(
            select(NotificationChannelLink).where(
                NotificationChannelLink.utilisateur_id == entry.utilisateur_id,
                NotificationChannelLink.channel == "telegram",
            )
        )
        link = link_res.scalar_one_or_none()
        if link is None:
            db.add(
                NotificationChannelLink(
                    utilisateur_id=entry.utilisateur_id,
                    channel="telegram",
                    encrypted_destination=encrypt_destination(chat_id_str),
                    consented_at=now,
                    revoked_at=None,
                )
            )
        else:
            link.encrypted_destination = encrypt_destination(chat_id_str)
            link.consented_at = now
            link.revoked_at = None

        await db.commit()
        return {"action": "linked", "channel": "telegram"}

    return {"action": "ignored"}


@router.post("/run-once")
async def trigger_user_reminders_once(
    payload: RunOnceRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    lang = payload.lang if payload else "fr"
    dispatched = await enqueue_and_dispatch_for_user(db, user, lang=lang)
    return {"dispatched_count": len(dispatched), "dispatched": dispatched}


@router.get("/outbox")
async def list_user_outbox(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(
        select(NotificationOutbox)
        .where(NotificationOutbox.utilisateur_id == user.id)
        .order_by(NotificationOutbox.created_at.desc())
    )
    return [
        {
            "id": str(o.id),
            "reminder_type": o.reminder_type,
            "channel": o.channel,
            "lang": o.lang,
            "subject": o.subject,
            "status": o.status,
            "attempts": o.attempts,
            "last_error": o.last_error,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "sent_at": o.sent_at.isoformat() if o.sent_at else None,
        }
        for o in res.scalars().all()
    ]
