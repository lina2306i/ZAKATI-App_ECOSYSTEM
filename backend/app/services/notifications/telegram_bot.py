"""Shared Telegram command processing (/start CODE, /stop) for webhook and polling."""

from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import NotificationChannelLink, NotificationPreference, TelegramLinkCode
from app.services.notifications.engine import decrypt_destination, encrypt_destination


async def process_telegram_command(db: AsyncSession, *, chat_id: str, text: str) -> dict:
    """Handle Telegram bot commands. Returns an action payload for API / worker replies."""
    cleaned = (text or "").strip()
    chat_id_str = str(chat_id)
    now = datetime.now(UTC)

    if cleaned.lower().startswith("/stop"):
        links_res = await db.execute(
            select(NotificationChannelLink).where(NotificationChannelLink.channel == "telegram")
        )
        revoked_count = 0
        for link in links_res.scalars().all():
            if link.revoked_at is None and decrypt_destination(link.encrypted_destination) == chat_id_str:
                link.revoked_at = now
                revoked_count += 1
                prefs_res = await db.execute(
                    select(NotificationPreference).where(
                        NotificationPreference.utilisateur_id == link.utilisateur_id,
                        NotificationPreference.channel == "telegram",
                    )
                )
                for pref in prefs_res.scalars().all():
                    pref.enabled = False
        await db.commit()
        return {
            "action": "unsubscribed",
            "revoked": revoked_count,
            "reply": "Zakati: Telegram notifications disabled. You can re-link anytime from the app.",
        }

    if cleaned.lower().startswith("/start"):
        parts = cleaned.split(maxsplit=1)
        if len(parts) < 2:
            return {
                "action": "ignored",
                "reason": "missing_code",
                "reply": "Zakati: send /start <CODE> from your Zakati Notifications page.",
            }
        code = parts[1].strip().upper()
        res = await db.execute(
            select(TelegramLinkCode).where(
                TelegramLinkCode.code == code,
                TelegramLinkCode.used.is_(False),
            )
        )
        entry = res.scalar_one_or_none()
        if entry is None:
            return {
                "action": "rejected",
                "reason": "invalid_or_used",
                "reply": "Zakati: invalid or already used code.",
            }
        if entry.expires_at < now:
            return {
                "action": "rejected",
                "reason": "expired",
                "reply": "Zakati: this link code has expired. Generate a new one in the app.",
            }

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
        return {
            "action": "linked",
            "channel": "telegram",
            "reply": "Zakati: Telegram linked successfully. Revoke anytime with /stop.",
        }

    return {"action": "ignored", "reply": None}


def send_telegram_reply(chat_id: str, text: str) -> bool:
    """Best-effort reply to a Telegram chat (never logs the bot token)."""
    settings = get_settings()
    if not settings.telegram_bot_token or not text:
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        resp = httpx.post(url, json={"chat_id": chat_id, "text": text}, timeout=8.0)
        return resp.is_success
    except Exception:
        return False
