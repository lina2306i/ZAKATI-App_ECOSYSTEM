"""Read-only FastMCP server (Streamable HTTP) with 3 audited tools (US-052 / US-053)."""

import math
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from starlette.responses import JSONResponse

from app.api.oauth import hash_mcp_token
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.db.session import AsyncSessionLocal
from app.models import Actif, CalculZakat, McpAccessToken, McpClientGrant, RevenuDepense, User
from app.models.enums import AuditAction, FluxType
from app.services.audit import write_audit
from app.services.notifications.engine import evaluate_user_reminders
from app.services.notifications.templates import REMINDER_TYPES, TEMPLATES
from app.zakat_engine import LEGAL_DISCLAIMER_FR, calculate
from app.zakat_engine.rules_loader import CountryRuleProfile, load_rule_profile

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


@dataclass(frozen=True)
class McpRequestContext:
    user_id: UUID
    grant_id: UUID
    allowed_reminder_types: list[str] | None = None


_mcp_ctx: ContextVar[McpRequestContext | None] = ContextVar("_mcp_ctx", default=None)

_LEVEL_LABELS: dict[str, dict[str, str]] = {
    "approaching": {"fr": "proche", "en": "approaching", "ar": "قريب"},
    "reached": {"fr": "atteint", "en": "reached", "ar": "بالغ"},
}

_NO_REMINDERS_MSG = {
    "fr": "Aucun rappel de zakat à venir pour le moment.",
    "en": "No upcoming zakat reminders at the moment.",
    "ar": "لا توجد تذكيرات زكاة قادمة في الوقت الحالي.",
}

_REMINDERS_OK_MSG = {
    "fr": "Rappels à venir récupérés sans montants sensibles.",
    "en": "Upcoming reminders retrieved without sensitive amounts.",
    "ar": "تم استرجاع التذكيرات القادمة دون أي مبالغ مالية.",
}

_NO_CALC_MSG = {
    "fr": "Aucun calcul de zakat enregistré pour votre compte.",
    "en": "No saved zakat calculation found for your account.",
    "ar": "لا يوجد أي حساب زكاة مسجّل لحسابك حالياً.",
}

_CALC_OK_MSG = {
    "fr": "Synthèse de votre dernier calcul de zakat enregistré.",
    "en": "Summary of your latest saved zakat calculation.",
    "ar": "ملخص آخر حساب زكاة مسجّل لديك.",
}

_HAWL_EXPLANATION = {
    "fr": "Le hawl (année lunaire) n'est pas encore complété : la zakat sur les liquidités est de 0.",
    "en": "The lunar year (hawl) is not yet completed: zakat on cash assets is 0.",
    "ar": "لم يكتمل الحول القمري بعد: زكاة السيولة النقدية تساوي 0.",
}

_LEGAL_DISCLAIMERS = {
    "fr": LEGAL_DISCLAIMER_FR,
    "en": f"Decision-support estimation only. It does not replace the opinion of a zakat institution or a mufti. ({LEGAL_DISCLAIMER_FR})",
    "ar": f"تقدير مساعد على اتخاذ القرار. لا يغني عن رأي مؤسسة زكاة أو مفتٍ معتمد. ({LEGAL_DISCLAIMER_FR})",
}


def _resolve_lang(lang: str | None, user: User | None = None) -> str:
    candidate = (lang or "").strip().lower()
    if candidate in {"fr", "en", "ar"}:
        return candidate
    if user is not None:
        u_lang = (getattr(user, "langue", None) or "").strip().lower()
        if u_lang in {"fr", "en", "ar"}:
            return u_lang
    return "fr"


def _list_supported_countries() -> dict[str, Path]:
    mapping: dict[str, Path] = {}
    if (RULES_DIR / "tunisia.json").exists():
        mapping["TN"] = RULES_DIR / "tunisia.json"
    if RULES_DIR.exists():
        for p in RULES_DIR.glob("*.json"):
            if p.name.endswith(".summary.json") or p.name == "tunisia.json":
                continue
            mapping[p.stem.upper()] = p
    return mapping


def _load_country_rules(country_code: str) -> CountryRuleProfile | None:
    supported = _list_supported_countries()
    path = supported.get(country_code.strip().upper())
    if path is None:
        return None
    return load_rule_profile(path)


class CalculateZakatInput(BaseModel):
    country_code: str = Field(min_length=2, max_length=4)
    currency: str = Field(min_length=3, max_length=6)
    gold_stored_grams: float = Field(default=0.0, ge=0.0, le=1_000_000.0)
    gold_worn_grams: float = Field(default=0.0, ge=0.0, le=1_000_000.0)
    silver_grams: float = Field(default=0.0, ge=0.0, le=10_000_000.0)
    cash_amount: float = Field(default=0.0, ge=0.0, le=1_000_000_000.0)
    debts_amount: float = Field(default=0.0, ge=0.0, le=1_000_000_000.0)
    hawl_completed: bool = True
    manual_gold_price: float | None = Field(default=None, gt=0.0, le=1_000_000.0)
    lang: str | None = None

    @field_validator(
        "gold_stored_grams",
        "gold_worn_grams",
        "silver_grams",
        "cash_amount",
        "debts_amount",
        "manual_gold_price",
    )
    @classmethod
    def _reject_non_finite(cls, v: float | None) -> float | None:
        if v is not None and not math.isfinite(v):
            raise ValueError("Numeric value must be finite.")
        return v


async def _audit_tool_call(db: Any, ctx: McpRequestContext, tool_name: str, status: str) -> None:
    await write_audit(
        db,
        action=AuditAction.MCP_TOOL_CALL,
        utilisateur_id=ctx.user_id,
        details={
            "tool_name": tool_name,
            "status": status,
            "grant_id": str(ctx.grant_id),
        },
    )
    await db.commit()


def create_mcp_server() -> FastMCP:
    """Create the read-only Zakati FastMCP instance exposing the 3 US-053 tools."""
    mcp = FastMCP(
        name="Zakati",
        instructions="Read-only Zakati MCP server (US-053).",
        stateless_http=True,
        json_response=True,
        streamable_http_path="/",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @mcp.tool(
        name="get_upcoming_reminders",
        description="Get upcoming Zakat reminders for the authenticated user without financial amounts.",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    async def get_upcoming_reminders(lang: str | None = None) -> dict[str, Any]:
        ctx = _mcp_ctx.get()
        if ctx is None:
            raise ToolError("Authentication context missing.")

        async with AsyncSessionLocal() as db:
            try:
                user_res = await db.execute(select(User).where(User.id == ctx.user_id))
                user = user_res.scalar_one_or_none()
                if user is None:
                    await _audit_tool_call(db, ctx, "get_upcoming_reminders", "error")
                    raise ToolError("User not found.")

                resolved_lang = _resolve_lang(lang, user)
                today = date.today()
                triggered = await evaluate_user_reminders(db, user, today=today)
                allowed = set(
                    ctx.allowed_reminder_types
                    if ctx.allowed_reminder_types is not None
                    else REMINDER_TYPES
                )
                filtered = [rt for rt in triggered if rt in allowed]

                # Compute qualitative nisab level (never amounts) when needed
                nisab_level = "approaching"
                if any(rt in {"nisab_approaching", "monthly_savings"} for rt in filtered):
                    assets_res = await db.execute(select(Actif).where(Actif.utilisateur_id == user.id))
                    assets = [
                        {
                            "type_actif": a.type_actif.value,
                            "precision_sous_type": a.precision_sous_type,
                            "quantite_ou_poids": a.quantite_ou_poids,
                            "valeur_monetaire": a.valeur_monetaire,
                            "soumis_uruf": a.soumis_uruf,
                            "date_acquisition": a.date_acquisition,
                        }
                        for a in assets_res.scalars().all()
                    ]
                    debts_res = await db.execute(
                        select(RevenuDepense).where(
                            RevenuDepense.utilisateur_id == user.id,
                            RevenuDepense.type_flux == FluxType.DETTE,
                        )
                    )
                    debts = [
                        {"montant": d.montant, "due_within_hawl": d.est_deductible}
                        for d in debts_res.scalars().all()
                    ]
                    rules = _load_country_rules(user.pays_residence or "TN") or _load_country_rules("TN")
                    if rules is not None:
                        calc = calculate(
                            {"pays_residence": user.pays_residence},
                            assets,
                            rules,
                            debts=debts,
                            calculation_date=today,
                        )
                        if calc.is_eligible:
                            nisab_level = "reached"

                due_period = today.strftime("%Y-%m")
                reminders: list[dict[str, str]] = []
                for rtype in filtered:
                    tpl = TEMPLATES.get(rtype, {}).get(resolved_lang) or TEMPLATES.get(rtype, {}).get("fr", {})
                    item: dict[str, str] = {
                        "type": rtype,
                        "due_date": due_period,
                        "status": "active",
                        "label": tpl.get("subject", rtype),
                    }
                    if rtype in {"nisab_approaching", "monthly_savings"}:
                        item["level"] = _LEVEL_LABELS[nisab_level][resolved_lang]
                    reminders.append(item)

                await _audit_tool_call(db, ctx, "get_upcoming_reminders", "ok")
                return {
                    "lang": resolved_lang,
                    "reminders": reminders,
                    "message": _REMINDERS_OK_MSG[resolved_lang] if reminders else _NO_REMINDERS_MSG[resolved_lang],
                }
            except ToolError:
                raise
            except Exception as exc:
                await _audit_tool_call(db, ctx, "get_upcoming_reminders", "error")
                raise ToolError("Internal error while retrieving reminders.") from exc

    @mcp.tool(
        name="get_zakat_summary",
        description="Get the authenticated user's latest saved Zakat calculation summary (read-only).",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    async def get_zakat_summary(lang: str | None = None) -> dict[str, Any]:
        ctx = _mcp_ctx.get()
        if ctx is None:
            raise ToolError("Authentication context missing.")

        async with AsyncSessionLocal() as db:
            try:
                user_res = await db.execute(select(User).where(User.id == ctx.user_id))
                user = user_res.scalar_one_or_none()
                resolved_lang = _resolve_lang(lang, user)

                calc_res = await db.execute(
                    select(CalculZakat)
                    .where(CalculZakat.utilisateur_id == ctx.user_id)
                    .order_by(CalculZakat.date_calcul.desc())
                )
                calcs = list(calc_res.scalars().all())
                if not calcs:
                    await _audit_tool_call(db, ctx, "get_zakat_summary", "ok")
                    return {
                        "has_calculation": False,
                        "lang": resolved_lang,
                        "message": _NO_CALC_MSG[resolved_lang],
                        "legal_disclaimer": _LEGAL_DISCLAIMERS[resolved_lang],
                    }

                latest = calcs[0]
                details = latest.details_calcul or {}
                await _audit_tool_call(db, ctx, "get_zakat_summary", "ok")
                return {
                    "has_calculation": True,
                    "lang": resolved_lang,
                    "calculation_date": latest.date_calcul.isoformat(),
                    "country_code": latest.code_pays,
                    "authority": details.get("authority", ""),
                    "currency": details.get("currency", (user.devise_preferee if user else "TND") or "TND"),
                    "nisab_applied": details.get("nisab_cash", ""),
                    "assiette_nette": str(latest.assiette_nette),
                    "zakat_amount": str(latest.montant_zakat_total),
                    "rate_percent": str(latest.taux_applique),
                    "rule_applied": f"{latest.code_pays} / {latest.annee_hegire} H",
                    "source_url": details.get("source_url", ""),
                    "to_validate_fields": details.get("to_validate_fields", []),
                    "scenarios": details.get("scenarios", []),
                    "legal_disclaimer": _LEGAL_DISCLAIMERS[resolved_lang],
                    "message": _CALC_OK_MSG[resolved_lang],
                }
            except ToolError:
                raise
            except Exception as exc:
                await _audit_tool_call(db, ctx, "get_zakat_summary", "error")
                raise ToolError("Internal error while retrieving zakat summary.") from exc

    @mcp.tool(
        name="calculate_zakat",
        description="Estimate Zakat from conversation-provided values using zakat_engine without reading or writing DB records.",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    async def calculate_zakat(
        country_code: str,
        currency: str,
        gold_stored_grams: float = 0.0,
        gold_worn_grams: float = 0.0,
        silver_grams: float = 0.0,
        cash_amount: float = 0.0,
        debts_amount: float = 0.0,
        hawl_completed: bool = True,
        manual_gold_price: float | None = None,
        lang: str | None = None,
    ) -> dict[str, Any]:
        ctx = _mcp_ctx.get()
        if ctx is None:
            raise ToolError("Authentication context missing.")

        resolved_lang = _resolve_lang(lang)
        async with AsyncSessionLocal() as db:
            try:
                try:
                    parsed = CalculateZakatInput(
                        country_code=country_code,
                        currency=currency,
                        gold_stored_grams=gold_stored_grams,
                        gold_worn_grams=gold_worn_grams,
                        silver_grams=silver_grams,
                        cash_amount=cash_amount,
                        debts_amount=debts_amount,
                        hawl_completed=hawl_completed,
                        manual_gold_price=manual_gold_price,
                        lang=lang,
                    )
                except ValidationError:
                    await _audit_tool_call(db, ctx, "calculate_zakat", "error")
                    return {
                        "error": "validation_error",
                        "detail": "Invalid or out-of-bounds numeric input.",
                        "legal_disclaimer": _LEGAL_DISCLAIMERS[resolved_lang],
                    }

                supported = _list_supported_countries()
                rules = _load_country_rules(parsed.country_code)
                if rules is None:
                    await _audit_tool_call(db, ctx, "calculate_zakat", "error")
                    return {
                        "error": "unsupported_country",
                        "detail": f"Unsupported country_code: {parsed.country_code.upper()}.",
                        "supported_countries": sorted(supported.keys()),
                        "legal_disclaimer": _LEGAL_DISCLAIMERS[resolved_lang],
                    }

                today = date.today()
                assets: list[dict[str, Any]] = []
                if parsed.gold_stored_grams > 0:
                    assets.append(
                        {
                            "type_actif": "gold_stored",
                            "quantite_ou_poids": str(parsed.gold_stored_grams),
                            "precision_sous_type": "24K",
                        }
                    )
                if parsed.gold_worn_grams > 0:
                    assets.append(
                        {
                            "type_actif": "gold_worn",
                            "quantite_ou_poids": str(parsed.gold_worn_grams),
                            "precision_sous_type": "24K",
                        }
                    )
                if parsed.cash_amount > 0:
                    acq_date = today if not parsed.hawl_completed else today - timedelta(days=rules.hawl_days)
                    assets.append(
                        {
                            "type_actif": "cash",
                            "valeur_monetaire": str(parsed.cash_amount),
                            "date_acquisition": acq_date,
                        }
                    )

                debts = (
                    [{"montant": str(parsed.debts_amount), "due_within_hawl": True}]
                    if parsed.debts_amount > 0
                    else []
                )

                result = calculate(
                    {"pays_residence": parsed.country_code.upper()},
                    assets,
                    rules,
                    debts=debts,
                    manual_gold_price_per_gram=(
                        Decimal(str(parsed.manual_gold_price))
                        if parsed.manual_gold_price is not None
                        else None
                    ),
                    calculation_date=today,
                )

                await _audit_tool_call(db, ctx, "calculate_zakat", "ok")
                return {
                    "lang": resolved_lang,
                    "country_code": result.country_code,
                    "authority": result.authority,
                    "currency": result.currency,
                    "is_eligible": result.is_eligible,
                    "nisab_gold_grams": str(result.nisab_gold_grams),
                    "nisab_cash": str(result.nisab_cash),
                    "assiette_brute": str(result.assiette_brute),
                    "deductions": str(result.deductions),
                    "assiette_nette": str(result.assiette_nette),
                    "rate_percent": str(result.taux_pourcentage),
                    "zakat_amount": str(result.montant_zakat_total),
                    "gold_price_per_gram": str(result.gold_price_per_gram),
                    "gold_price_source": result.gold_price_source,
                    "to_validate_fields": result.to_validate_fields,
                    "scenarios": [
                        {
                            "name": s.name,
                            "description": s.description,
                            "assiette_nette": str(s.assiette_nette),
                            "zakat_amount": str(s.zakat_amount),
                        }
                        for s in result.scenarios
                    ],
                    "steps": result.steps,
                    "source_url": result.source_url,
                    "hawl_explanation": _HAWL_EXPLANATION[resolved_lang] if not parsed.hawl_completed else "",
                    "legal_disclaimer": _LEGAL_DISCLAIMERS[resolved_lang],
                }
            except ToolError:
                raise
            except Exception as exc:
                await _audit_tool_call(db, ctx, "calculate_zakat", "error")
                raise ToolError("Internal error while calculating zakat.") from exc

    return mcp


mcp_server = create_mcp_server()


def get_mcp_rate_limiter() -> RateLimiter:
    settings = get_settings()
    return RateLimiter(max_requests=max(1, settings.mcp_rate_limit_per_minute), window_seconds=60)


_mcp_rate_limiter = get_mcp_rate_limiter()


def reset_mcp_rate_limiter() -> None:
    _mcp_rate_limiter.reset()


class McpAuthAuditMiddleware:
    """ASGI middleware enforcing Bearer OAuth token, per-grant rate limit, and request context."""

    def __init__(self, app: Any, session_factory: Any = None) -> None:
        self.app = app
        self.session_factory = session_factory or AsyncSessionLocal

    def _unauthorized(self, request_headers: dict[bytes, bytes]) -> JSONResponse:
        settings = get_settings()
        host = request_headers.get(b"host", b"localhost:8000").decode("latin-1")
        issuer = (settings.mcp_oauth_issuer or settings.mcp_public_base_url or f"http://{host}").rstrip("/")
        return JSONResponse(
            status_code=401,
            content={"error": "unauthorized", "error_description": "Jeton Bearer requis ou invalide."},
            headers={
                "WWW-Authenticate": f'Bearer resource_metadata="{issuer}/.well-known/oauth-protected-resource"'
            },
        )

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        auth_val = headers.get(b"authorization", b"").decode("latin-1")
        if not auth_val.lower().startswith("bearer "):
            resp = self._unauthorized(headers)
            await resp(scope, receive, send)
            return

        raw_token = auth_val[7:].strip()
        if not raw_token:
            resp = self._unauthorized(headers)
            await resp(scope, receive, send)
            return

        now = datetime.now(UTC)
        token_hash = hash_mcp_token(raw_token)

        async with self.session_factory() as db:
            tok_res = await db.execute(
                select(McpAccessToken).where(
                    McpAccessToken.token_hash == token_hash,
                    McpAccessToken.token_type == "access",
                )
            )
            tok = tok_res.scalar_one_or_none()
            if tok is None or tok.revoked_at is not None or tok.expires_at < now:
                resp = self._unauthorized(headers)
                await resp(scope, receive, send)
                return

            grant_res = await db.execute(
                select(McpClientGrant).where(McpClientGrant.id == tok.grant_id)
            )
            grant = grant_res.scalar_one_or_none()
            if grant is None or grant.revoked_at is not None:
                resp = self._unauthorized(headers)
                await resp(scope, receive, send)
                return

            # Per-grant rate limit check
            settings = get_settings()
            _mcp_rate_limiter.max_requests = max(1, settings.mcp_rate_limit_per_minute)
            try:
                _mcp_rate_limiter.check(f"mcp:{grant.id}")
            except HTTPException:
                await write_audit(
                    db,
                    action=AuditAction.MCP_TOOL_CALL,
                    utilisateur_id=grant.utilisateur_id,
                    details={
                        "tool_name": "mcp_request",
                        "status": "rate_limited",
                        "grant_id": str(grant.id),
                    },
                )
                await db.commit()
                resp = JSONResponse(
                    status_code=429,
                    content={"error": "rate_limited", "detail": "Trop de requêtes MCP."},
                )
                await resp(scope, receive, send)
                return

            tok.last_used_at = now
            await db.commit()
            ctx = McpRequestContext(
                user_id=grant.utilisateur_id,
                grant_id=grant.id,
                allowed_reminder_types=getattr(grant, "allowed_reminder_types", None),
            )

        if scope.get("path") in ("", "/mcp"):
            scope = {**scope, "path": "/"}

        token_var = _mcp_ctx.set(ctx)
        try:
            await self.app(scope, receive, send)
        finally:
            _mcp_ctx.reset(token_var)
