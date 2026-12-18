from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import JournalAudit
from app.models.enums import AuditAction


async def write_audit(
    db: AsyncSession,
    *,
    action: AuditAction,
    utilisateur_id: UUID | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> JournalAudit:
    entry = JournalAudit(
        utilisateur_id=utilisateur_id,
        action=action,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    await db.flush()
    return entry
