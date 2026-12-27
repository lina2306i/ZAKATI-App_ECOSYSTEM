"""OAuth 2.0 + DCR + PKCE S256 endpoints for Claude MCP connector (US-052)."""

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import McpAccessToken, McpClientGrant, McpOAuthClient, User

router = APIRouter(tags=["mcp-oauth"])

ALLOWED_REDIRECT_URI = "https://claude.ai/api/mcp/auth_callback"
ALLOWED_SCOPES = {"zakati:read", "offline_access"}

# Short-lived (60s) single-use authorization codes keyed by SHA-256(code)
_AUTH_CODES: dict[str, dict] = {}


def hash_mcp_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _verify_pkce_s256(code_verifier: str, code_challenge: str) -> bool:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    computed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return secrets.compare_digest(computed, code_challenge)


def _resolve_issuer(request: Request) -> str:
    settings = get_settings()
    if settings.mcp_oauth_issuer:
        return settings.mcp_oauth_issuer.rstrip("/")
    if settings.mcp_public_base_url:
        return settings.mcp_public_base_url.rstrip("/")
    return str(request.base_url).rstrip("/")


def _oauth_error(error: str, description: str, status_code: int = 400) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": error, "error_description": description},
    )


class DcrRegisterRequest(BaseModel):
    client_name: str = Field(default="Claude", min_length=1, max_length=160)
    redirect_uris: list[str] = Field(min_length=1)


class ConsentDecisionRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=120)
    redirect_uri: str
    code_challenge: str = Field(min_length=10, max_length=256)
    code_challenge_method: Literal["S256"] = "S256"
    scope: str = "zakati:read offline_access"
    state: str = ""
    approved: bool
    allowed_reminder_types: list[
        Literal["nisab_approaching", "hawl_due", "monthly_savings", "allocation_not_validated"]
    ] | None = None


@router.get("/.well-known/oauth-authorization-server")
async def oauth_authorization_server_metadata(request: Request) -> dict:
    issuer = _resolve_issuer(request)
    return {
        "issuer": issuer,
        "authorization_endpoint": f"{issuer}/oauth/authorize",
        "token_endpoint": f"{issuer}/oauth/token",
        "registration_endpoint": f"{issuer}/oauth/register",
        "revocation_endpoint": f"{issuer}/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": ["zakati:read", "offline_access"],
        "token_endpoint_auth_methods_supported": ["none"],
    }


@router.get("/.well-known/oauth-protected-resource")
async def oauth_protected_resource_metadata(request: Request) -> dict:
    issuer = _resolve_issuer(request)
    return {
        "resource": f"{issuer}/mcp",
        "authorization_servers": [issuer],
        "scopes_supported": ["zakati:read", "offline_access"],
        "bearer_methods_supported": ["header"],
    }


@router.post("/oauth/register", status_code=status.HTTP_201_CREATED)
async def register_oauth_client(
    payload: DcrRegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """RFC 7591 Dynamic Client Registration — strict redirect_uri whitelist."""
    for uri in payload.redirect_uris:
        if uri != ALLOWED_REDIRECT_URI:
            return _oauth_error(
                "invalid_redirect_uri",
                "Seule l'URL de redirection officielle Claude est autorisée.",
                status_code=400,
            )

    client_id = f"zkt_mcp_{secrets.token_hex(12)}"
    client = McpOAuthClient(
        client_id=client_id,
        nom=payload.client_name.strip(),
        redirect_uris=[ALLOWED_REDIRECT_URI],
    )
    db.add(client)
    await db.commit()

    return JSONResponse(
        status_code=201,
        content={
            "client_id": client.client_id,
            "client_name": client.nom,
            "redirect_uris": client.redirect_uris,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        },
    )


@router.get("/oauth/authorize")
async def oauth_authorize(
    request: Request,
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    response_type: str = Query(...),
    code_challenge: str = Query(...),
    code_challenge_method: str = Query(...),
    scope: str = Query(default="zakati:read"),
    state: str = Query(default=""),
    db: AsyncSession = Depends(get_db),
):
    if redirect_uri != ALLOWED_REDIRECT_URI:
        raise HTTPException(status_code=400, detail="redirect_uri non autorisée.")
    if response_type != "code":
        raise HTTPException(status_code=400, detail="response_type doit être 'code'.")
    if code_challenge_method != "S256" or len(code_challenge) < 10:
        raise HTTPException(status_code=400, detail="PKCE S256 obligatoire.")

    res = await db.execute(select(McpOAuthClient).where(McpOAuthClient.client_id == client_id))
    client = res.scalar_one_or_none()
    if client is None or redirect_uri not in (client.redirect_uris or []):
        raise HTTPException(status_code=400, detail="client_id ou redirect_uri invalide.")

    settings = get_settings()
    frontend_base = (settings.cors_origin_list[0] if settings.cors_origin_list else "http://localhost:5173").rstrip("/")
    qs = urlencode(
        {
            "client_id": client_id,
            "client_name": client.nom,
            "redirect_uri": redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "scope": scope,
            "state": state,
        }
    )
    return RedirectResponse(url=f"{frontend_base}/oauth/consent?{qs}", status_code=302)


@router.post("/oauth/authorize/consent")
async def oauth_authorize_consent(
    payload: ConsentDecisionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if payload.redirect_uri != ALLOWED_REDIRECT_URI:
        raise HTTPException(status_code=400, detail="redirect_uri non autorisée.")

    res = await db.execute(select(McpOAuthClient).where(McpOAuthClient.client_id == payload.client_id))
    client = res.scalar_one_or_none()
    if client is None or payload.redirect_uri not in (client.redirect_uris or []):
        raise HTTPException(status_code=400, detail="client_id invalide.")

    if not payload.approved:
        qs = urlencode({"error": "access_denied", "state": payload.state})
        return {"redirect_to": f"{payload.redirect_uri}?{qs}"}

    requested = {s for s in payload.scope.split() if s}
    if "zakati:read" not in requested or not requested.issubset(ALLOWED_SCOPES):
        raise HTTPException(status_code=400, detail="Portée invalide (seule zakati:read est autorisée).")

    now = datetime.now(UTC)
    if payload.allowed_reminder_types is not None:
        allowed_types = list(dict.fromkeys(payload.allowed_reminder_types))
    elif getattr(user, "mcp_default_reminder_types", None) is not None:
        allowed_types = list(user.mcp_default_reminder_types)
    else:
        allowed_types = [
            "nisab_approaching",
            "hawl_due",
            "monthly_savings",
            "allocation_not_validated",
        ]

    grant = McpClientGrant(
        utilisateur_id=user.id,
        client_id=client.client_id,
        scope=" ".join(sorted(requested)),
        allowed_reminder_types=allowed_types,
        consented_at=now,
        revoked_at=None,
    )
    db.add(grant)
    await db.commit()
    await db.refresh(grant)

    raw_code = secrets.token_urlsafe(32)
    _AUTH_CODES[hash_mcp_token(raw_code)] = {
        "grant_id": grant.id,
        "user_id": user.id,
        "client_id": client.client_id,
        "redirect_uri": payload.redirect_uri,
        "code_challenge": payload.code_challenge,
        "scope": grant.scope,
        "expires_at": now + timedelta(seconds=60),
    }

    qs = urlencode({"code": raw_code, "state": payload.state})
    return {"redirect_to": f"{payload.redirect_uri}?{qs}", "grant_id": str(grant.id)}


@router.post("/oauth/token")
async def oauth_token(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        body = dict(form)
    else:
        body = await request.json()

    grant_type = str(body.get("grant_type", ""))
    settings = get_settings()
    now = datetime.now(UTC)
    access_ttl = timedelta(minutes=max(1, settings.mcp_token_ttl_minutes))
    refresh_ttl = timedelta(days=30)

    if grant_type == "authorization_code":
        code = str(body.get("code", ""))
        code_verifier = str(body.get("code_verifier", ""))
        client_id = str(body.get("client_id", ""))
        redirect_uri = str(body.get("redirect_uri", ""))

        entry = _AUTH_CODES.pop(hash_mcp_token(code), None)
        if entry is None or entry["expires_at"] < now:
            return _oauth_error("invalid_grant", "Code d'autorisation invalide ou expiré.")
        if entry["client_id"] != client_id or entry["redirect_uri"] != redirect_uri:
            return _oauth_error("invalid_grant", "client_id ou redirect_uri incompatible.")
        if not code_verifier or not _verify_pkce_s256(code_verifier, entry["code_challenge"]):
            return _oauth_error("invalid_grant", "Vérification PKCE S256 échouée.")

        raw_access = f"zkt_mcp_at_{secrets.token_urlsafe(32)}"
        raw_refresh = f"zkt_mcp_rt_{secrets.token_urlsafe(32)}"
        db.add(
            McpAccessToken(
                grant_id=entry["grant_id"],
                token_hash=hash_mcp_token(raw_access),
                token_type="access",
                expires_at=now + access_ttl,
            )
        )
        db.add(
            McpAccessToken(
                grant_id=entry["grant_id"],
                token_hash=hash_mcp_token(raw_refresh),
                token_type="refresh",
                expires_at=now + refresh_ttl,
            )
        )
        await db.commit()

        return JSONResponse(
            status_code=200,
            content={
                "access_token": raw_access,
                "token_type": "Bearer",
                "expires_in": int(access_ttl.total_seconds()),
                "refresh_token": raw_refresh,
                "scope": entry["scope"],
            },
        )

    if grant_type == "refresh_token":
        raw_rt = str(body.get("refresh_token", ""))
        if not raw_rt:
            return _oauth_error("invalid_request", "refresh_token manquant.")
        rt_hash = hash_mcp_token(raw_rt)
        res = await db.execute(
            select(McpAccessToken).where(
                McpAccessToken.token_hash == rt_hash,
                McpAccessToken.token_type == "refresh",
            )
        )
        rt_row = res.scalar_one_or_none()
        if rt_row is None or rt_row.revoked_at is not None or rt_row.expires_at < now:
            return _oauth_error("invalid_grant", "Refresh token invalide, expiré ou révoqué.")

        grant_res = await db.execute(
            select(McpClientGrant).where(McpClientGrant.id == rt_row.grant_id)
        )
        grant = grant_res.scalar_one_or_none()
        if grant is None or grant.revoked_at is not None:
            return _oauth_error("invalid_grant", "Autorisation révoquée.")

        # Rotate refresh token: revoke old refresh token immediately
        rt_row.revoked_at = now
        rt_row.last_used_at = now

        new_access = f"zkt_mcp_at_{secrets.token_urlsafe(32)}"
        new_refresh = f"zkt_mcp_rt_{secrets.token_urlsafe(32)}"
        db.add(
            McpAccessToken(
                grant_id=grant.id,
                token_hash=hash_mcp_token(new_access),
                token_type="access",
                expires_at=now + access_ttl,
            )
        )
        db.add(
            McpAccessToken(
                grant_id=grant.id,
                token_hash=hash_mcp_token(new_refresh),
                token_type="refresh",
                expires_at=now + refresh_ttl,
            )
        )
        await db.commit()

        return JSONResponse(
            status_code=200,
            content={
                "access_token": new_access,
                "token_type": "Bearer",
                "expires_in": int(access_ttl.total_seconds()),
                "refresh_token": new_refresh,
                "scope": grant.scope,
            },
        )

    return _oauth_error("unsupported_grant_type", "Type de grant non supporté.")


@router.post("/oauth/revoke")
async def oauth_revoke(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """RFC 7009 Token Revocation."""
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in content_type:
        body = dict(await request.form())
    else:
        body = await request.json()

    token = str(body.get("token", ""))
    if token:
        thash = hash_mcp_token(token)
        res = await db.execute(select(McpAccessToken).where(McpAccessToken.token_hash == thash))
        row = res.scalar_one_or_none()
        if row is not None and row.revoked_at is None:
            row.revoked_at = datetime.now(UTC)
            await db.commit()
    return JSONResponse(status_code=200, content={"revoked": True})


@router.get("/oauth/grants")
async def list_my_mcp_grants(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(
        select(McpClientGrant)
        .where(McpClientGrant.utilisateur_id == user.id)
        .order_by(McpClientGrant.consented_at.desc())
    )
    grants = list(res.scalars().all())
    clients_res = await db.execute(select(McpOAuthClient))
    clients_by_id = {c.client_id: c.nom for c in clients_res.scalars().all()}

    out = []
    for g in grants:
        tok_res = await db.execute(
            select(McpAccessToken).where(McpAccessToken.grant_id == g.id)
        )
        tokens = list(tok_res.scalars().all())
        last_used_dates = [t.last_used_at for t in tokens if t.last_used_at is not None]
        last_used = max(last_used_dates).isoformat() if last_used_dates else None
        out.append(
            {
                "id": str(g.id),
                "client_id": g.client_id,
                "client_name": clients_by_id.get(g.client_id, "Claude"),
                "scope": g.scope,
                "consented_at": g.consented_at.isoformat() if g.consented_at else None,
                "revoked_at": g.revoked_at.isoformat() if g.revoked_at else None,
                "last_used_at": last_used,
            }
        )
    return out


@router.delete("/oauth/grants/{grant_id}")
async def revoke_my_mcp_grant(
    grant_id: UUID,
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
    if grant is None:
        raise HTTPException(status_code=404, detail="Autorisation MCP introuvable.")

    now = datetime.now(UTC)
    grant.revoked_at = now
    tok_res = await db.execute(select(McpAccessToken).where(McpAccessToken.grant_id == grant.id))
    for tok in tok_res.scalars().all():
        if tok.revoked_at is None:
            tok.revoked_at = now

    await db.commit()
    return {"id": str(grant.id), "revoked": True, "revoked_at": now.isoformat()}
