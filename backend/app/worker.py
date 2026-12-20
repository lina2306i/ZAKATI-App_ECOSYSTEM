"""Background worker entrypoint using APScheduler for Sprint 9 reminders."""

import asyncio
import logging

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.models import User
from app.services.notifications.engine import enqueue_and_dispatch_for_user

logger = logging.getLogger("zakati.worker")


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


def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO)
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
    except ImportError:
        logger.warning("APScheduler non installé ; exécution unique.")
        asyncio.run(run_reminder_cycle())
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
        "Zakati worker démarré (intervalle=%s min, enabled=%s).",
        settings.reminder_check_interval_minutes,
        settings.notifications_enabled,
    )
    scheduler.start()


if __name__ == "__main__":
    main()
