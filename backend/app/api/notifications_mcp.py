"""User preferences and consent management for the consultative Claude (MCP) channel (US-054)."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import McpAccessToken, McpClientGrant, McpOAuthClient, User
from app.models.enums import AuditAction
from app.models.mcp import DEFAULT_MCP_REMINDER_TYPES
from app.services.audit import write_audit
from app.services.notifications.templates import REMINDER_TYPES

router = APIRouter(prefix="/notifications/mcp", tags=["notifications-mcp"])

ReminderTypeLiteral = Literal[
    "nisab_approaching",
    "hawl_due",
    "monthly_savings",
    "allocation_not_validated",
]


class McpPreConsentRequest(BaseModel):
    consentement_explicite: bool
    allowed_reminder_types: list[ReminderTypeLiteral] = Field(
        default_factory=lambda: list(DEFAULT_MCP_REMINDER_TYPES)
    )


class GrantReminderTypesRequest(BaseModel):
    allowed_reminder_types: list[ReminderTypeLiteral] = Field(default_factory=list)


@router.get("")
async def get_mcp_channel_status(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    settings = get_settings()
    base_url = (settings.mcp_public_base_url or "").strip().rstrip("/")
    connector_url = f"{base_url}/mcp" if (settings.mcp_enabled and base_url) else ""

    grants_res = await db.execute(
        select(McpClientGrant)
        .where(
            McpClientGrant.utilisateur_id == user.id,
            McpClientGrant.revoked_at.is_(None),
        )
        .order_by(McpClientGrant.consented_at.desc())
    )
    active_grants = list(grants_res.scalars().all())

    clients_res = await db.execute(select(McpOAuthClient))
    clients_by_id = {c.client_id: c.nom for c in clients_res.scalars().all()}

    grants_out = []
    for g in active_grants:
        tok_res = await db.execute(select(McpAccessToken).where(McpAccessToken.grant_id == g.id))
        tokens = list(tok_res.scalars().all())
        last_used_dates = [t.last_used_at for t in tokens if t.last_used_at is not None]
        last_used = max(last_used_dates).isoformat() if last_used_dates else None
        grants_out.append(
            {
                "id": str(g.id),
                "client_name": clients_by_id.get(g.client_id, "Claude"),
                "consented_at": g.consented_at.isoformat() if g.consented_at else None,
                "last_used_at": last_used,
                "allowed_reminder_types": list(
                    g.allowed_reminder_types
                    if g.allowed_reminder_types is not None
                    else DEFAULT_MCP_REMINDER_TYPES
                ),
            }
        )

    default_types = (
        list(user.mcp_default_reminder_types)
        if user.mcp_default_reminder_types is not None
        else list(REMINDER_TYPES)
    )

    return {
        "mcp_enabled_on_server": bool(settings.mcp_enabled),
        "channel_enabled": len(active_grants) > 0,
        "pre_consented_at": user.mcp_preconsent_at.isoformat() if user.mcp_preconsent_at else None,
        "default_reminder_types": default_types,
        "grants": grants_out,
        "available_reminder_types": list(REMINDER_TYPES),
        "connector_url": connector_url,
        "tunnel_hint": "trycloudflare.com" in base_url,
    }


@router.post("/consent")
async def save_mcp_preconsent(
    payload: McpPreConsentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not payload.consentement_explicite:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Le consentement explicite est obligatoire pour activer le canal Claude (MCP).",
        )

    now = datetime.now(UTC)
    deduped = list(dict.fromkeys(payload.allowed_reminder_types))
    user.mcp_preconsent_at = now
    user.mcp_default_reminder_types = deduped
    await write_audit(
        db,
        action=AuditAction.MCP_TOOL_CALL,
        utilisateur_id=user.id,
        details={"tool_name": "mcp_preconsent", "status": "ok"},
    )
    await db.commit()
    return {
        "pre_consented_at": now.isoformat(),
        "default_reminder_types": deduped,
    }


@router.put("/grants/{grant_id}/reminder-types")
async def update_grant_reminder_types(
    grant_id: UUID,
    payload: GrantReminderTypesRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    res = await db.execute(
        select(McpClientGrant).where(
            McpClientGrant.id == grant_id,
            McpClientGrant.utilisateur_id == user.id,
        )
    )
    grant = res.scalar_one_or_none()
    if grant is None or grant.revoked_at is not None:
        raise HTTPException(status_code=404, detail="Autorisation MCP introuvable.")

    deduped = list(dict.fromkeys(payload.allowed_reminder_types))
    grant.allowed_reminder_types = deduped
    await write_audit(
        db,
        action=AuditAction.MCP_TOOL_CALL,
        utilisateur_id=user.id,
        details={
            "tool_name": "mcp_update_reminder_types",
            "status": "ok",
            "grant_id": str(grant.id),
        },
    )
    await db.commit()
    return {
        "grant_id": str(grant.id),
        "allowed_reminder_types": deduped,
    }


@router.post("/revoke")
async def revoke_all_mcp_grants(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    now = datetime.now(UTC)
    res = await db.execute(
        select(McpClientGrant).where(
            McpClientGrant.utilisateur_id == user.id,
            McpClientGrant.revoked_at.is_(None),
        )
    )
    grants = list(res.scalars().all())
    revoked_count = 0
    for grant in grants:
        grant.revoked_at = now
        revoked_count += 1
        tok_res = await db.execute(select(McpAccessToken).where(McpAccessToken.grant_id == grant.id))
        for tok in tok_res.scalars().all():
            if tok.revoked_at is None:
                tok.revoked_at = now

    user.mcp_preconsent_at = None
    await write_audit(
        db,
        action=AuditAction.MCP_TOOL_CALL,
        utilisateur_id=user.id,
        details={
            "tool_name": "mcp_channel_revoke",
            "status": "ok",
            "revoked_grants": revoked_count,
        },
    )
    await db.commit()
    return {"revoked": True, "revoked_grants": revoked_count, "revoked_at": now.isoformat()}
