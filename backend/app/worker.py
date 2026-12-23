"""Background worker: APScheduler reminders + optional Telegram long-polling."""

from __future__ import annotations

import asyncio
import logging
import threading
import time

import httpx
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.models import User
from app.services.notifications.engine import enqueue_and_dispatch_for_user
from app.services.notifications.telegram_bot import process_telegram_command, send_telegram_reply

logger = logging.getLogger("zakati.worker")

_REDIS_OFFSET_KEY = "zakati:telegram:update_offset"
_stop_polling = threading.Event()


async def run_reminder_cycle() -> int:
    settings = get_settings()
    if not settings.notifications_enabled:
        logger.info("Notifications désactivées (NOTIFICATIONS_ENABLED=false).")
        return 0

    total = 0
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).where(User.is_active.is_(True)))
        for user in res.scalars().all():
            sent = await enqueue_and_dispatch_for_user(db, user)
            total += len(sent)
    return total


def _load_offset() -> int:
    """Load Telegram getUpdates offset from Redis when available."""
    settings = get_settings()
    try:
        import redis

        client = redis.from_url(settings.redis_url, decode_responses=True)
        raw = client.get(_REDIS_OFFSET_KEY)
        client.close()
        return int(raw) if raw else 0
    except Exception:
        return 0


def _save_offset(offset: int) -> None:
    settings = get_settings()
    try:
        import redis

        client = redis.from_url(settings.redis_url, decode_responses=True)
        client.set(_REDIS_OFFSET_KEY, str(offset))
        client.close()
    except Exception:
        pass


async def _handle_telegram_update(update: dict) -> None:
    message = update.get("message") or update.get("edited_message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not text or chat_id is None:
        return

    async with AsyncSessionLocal() as db:
        result = await process_telegram_command(db, chat_id=str(chat_id), text=text)
    reply = result.get("reply")
    if reply:
        send_telegram_reply(str(chat_id), reply)
    logger.info("Telegram update processed: action=%s", result.get("action"))


async def telegram_polling_loop() -> None:
    """Long-poll Telegram getUpdates when TELEGRAM_MODE=polling."""
    settings = get_settings()
    token = (settings.telegram_bot_token or "").strip()
    if not token:
        logger.info("Telegram polling idle: TELEGRAM_BOT_TOKEN empty.")
        return

    url = f"https://api.telegram.org/bot{token}/getUpdates"
    offset = _load_offset()
    logger.info("Telegram polling started (mode=polling, offset=%s).", offset)

    while not _stop_polling.is_set():
        try:
            with httpx.Client(timeout=35.0) as client:
                resp = client.get(url, params={"offset": offset, "timeout": 25})
            if not resp.is_success:
                logger.warning("Telegram getUpdates HTTP %s", resp.status_code)
                await asyncio.sleep(5)
                continue

            data = resp.json()
            for update in data.get("result") or []:
                update_id = int(update.get("update_id", 0))
                offset = max(offset, update_id + 1)
                _save_offset(offset)
                try:
                    await _handle_telegram_update(update)
                except Exception:
                    logger.exception("Telegram update handling failed.")
        except Exception:
            logger.exception("Telegram polling network error; retrying.")
            await asyncio.sleep(5)

    logger.info("Telegram polling stopped.")


def _run_telegram_polling_thread() -> None:
    asyncio.run(telegram_polling_loop())


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO)

    mode = (settings.telegram_mode or "polling").strip().lower()
    if mode == "polling" and (settings.telegram_bot_token or "").strip():
        thread = threading.Thread(
            target=_run_telegram_polling_thread,
            name="zakati-telegram-polling",
            daemon=True,
        )
        thread.start()
        logger.info("Telegram polling thread launched.")

    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
    except ImportError:
        logger.warning("APScheduler non installé ; exécution unique.")
        asyncio.run(run_reminder_cycle())
        # Keep process alive briefly if polling thread is active
        if mode == "polling" and (settings.telegram_bot_token or "").strip():
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                _stop_polling.set()
        return

    scheduler = BlockingScheduler()
    scheduler.add_job(
        lambda: asyncio.run(run_reminder_cycle()),
        "interval",
        minutes=max(1, settings.reminder_check_interval_minutes),
        id="zakati_reminder_cycle",
        replace_existing=True,
    )
    logger.info(
        "Zakati worker démarré (intervalle=%s min, enabled=%s, telegram_mode=%s).",
        settings.reminder_check_interval_minutes,
        settings.notifications_enabled,
        mode,
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        _stop_polling.set()


if __name__ == "__main__":
    main()
