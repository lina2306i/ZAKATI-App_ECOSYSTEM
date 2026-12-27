"""Sprint 11 US-053 tests: read-only MCP tools (get_upcoming_reminders, get_zakat_summary, calculate_zakat)."""

import json
import logging
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.oauth import hash_mcp_token
from app.core.config import get_settings
from app.core.security import hash_password
from app.main import create_app
from app.mcp import server as mcp_server_mod
from app.models import (
    Actif,
    CalculZakat,
    JournalAudit,
    McpAccessToken,
    McpClientGrant,
    User,
)
from app.models.enums import AssetType, AuditAction, FluxType, UserRole

LEGAL_DISCLAIMER_FRAGMENT = "ne remplace pas l'avis d'une institution de zakat ou d'un mufti"


class FakeScalarList:
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


class FakeResult:
    def __init__(self, items=None, single=None):
        self._items = items if items is not None else []
        self._single = single

    def scalar_one_or_none(self):
        return self._single

    def scalars(self):
        return FakeScalarList(self._items)


class Sprint11ToolsFakeSession:
    def __init__(self, state: dict):
        self.state = state

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})
        where_sql = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.state["users"]:
                    return FakeResult(single=self.state["users"][val])
            return FakeResult(single=None)

        if "FROM mcp_access_tokens" in sql:
            for val in params.values():
                for tok in self.state["tokens"]:
                    if tok.token_hash == val:
                        return FakeResult(single=tok)
            return FakeResult(single=None)

        if "FROM mcp_client_grants" in sql:
            gid = next((v for v in params.values() if isinstance(v, (UUID, str))), None)
            for g in self.state["grants"]:
                if str(g.id) == str(gid):
                    return FakeResult(single=g)
            return FakeResult(single=None)

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            items = [a for a in self.state["assets"] if a.utilisateur_id == uid]
            return FakeResult(items=items)

        if "FROM revenus_depenses" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            items = [f for f in self.state["fluxes"] if f.utilisateur_id == uid]
            if "type_flux" in where_sql:
                items = [f for f in items if f.type_flux == FluxType.DETTE]
            return FakeResult(items=items)

        if "FROM calculs_zakat" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            items = [c for c in self.state["calcs"] if c.utilisateur_id == uid]
            items.sort(key=lambda c: c.date_calcul, reverse=True)
            return FakeResult(items=items, single=items[0] if items else None)

        if "FROM repartitions_asnaf" in sql:
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            items = [r for r in self.state["repartitions"] if r.calcul_id == cid]
            return FakeResult(items=items)

        return FakeResult(items=[], single=None)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        now = datetime.now(UTC)
        if isinstance(obj, JournalAudit):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["audits"].append(obj)
        elif isinstance(obj, CalculZakat):
            self.state["calcs"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None


def _build_state():
    u1_id, u2_id = uuid4(), uuid4()
    u1 = User(
        id=u1_id,
        nom="Lina",
        email="lina@example.com",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        is_active=True,
    )
    u2 = User(
        id=u2_id,
        nom="Other",
        email="other@example.com",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        is_active=True,
    )
    now = datetime.now(UTC)
    g1 = McpClientGrant(
        id=uuid4(),
        utilisateur_id=u1_id,
        client_id="zkt_mcp_client1",
        scope="zakati:read offline_access",
        consented_at=now,
        revoked_at=None,
    )
    g2 = McpClientGrant(
        id=uuid4(),
        utilisateur_id=u2_id,
        client_id="zkt_mcp_client1",
        scope="zakati:read offline_access",
        consented_at=now,
        revoked_at=None,
    )
    tok1_raw = "zkt_mcp_at_user1_valid"
    tok2_raw = "zkt_mcp_at_user2_valid"
    t1 = McpAccessToken(
        id=uuid4(),
        grant_id=g1.id,
        token_hash=hash_mcp_token(tok1_raw),
        token_type="access",
        expires_at=now + timedelta(hours=1),
    )
    t2 = McpAccessToken(
        id=uuid4(),
        grant_id=g2.id,
        token_hash=hash_mcp_token(tok2_raw),
        token_type="access",
        expires_at=now + timedelta(hours=1),
    )
    return {
        "users": {u1_id: u1, u2_id: u2},
        "u1": u1,
        "u2": u2,
        "grants": [g1, g2],
        "g1": g1,
        "g2": g2,
        "tokens": [t1, t2],
        "t1": t1,
        "t2": t2,
        "tok1_raw": tok1_raw,
        "tok2_raw": tok2_raw,
        "assets": [],
        "fluxes": [],
        "calcs": [],
        "repartitions": [],
        "audits": [],
    }


@pytest.fixture
def mcp_env(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "true")
    monkeypatch.setenv("MCP_OAUTH_ISSUER", "https://zakati.example.com")
    monkeypatch.setenv("MCP_RATE_LIMIT_PER_MINUTE", "20")
    get_settings.cache_clear()
    mcp_server_mod.reset_mcp_rate_limiter()
    fresh_server = mcp_server_mod.create_mcp_server()
    monkeypatch.setattr(mcp_server_mod, "mcp_server", fresh_server)
    import app.main as main_mod

    monkeypatch.setattr(main_mod, "mcp_server", fresh_server)
    yield fresh_server
    get_settings.cache_clear()
    mcp_server_mod.reset_mcp_rate_limiter()


async def _call_tool(client: AsyncClient, token: str, name: str, arguments: dict | None = None):
    return await client.post(
        "/mcp",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        },
    )


def _extract_tool_payload(resp) -> dict:
    body = resp.json()
    result = body["result"]
    if "structuredContent" in result and result["structuredContent"] is not None:
        return result["structuredContent"]
    text = result["content"][0]["text"]
    return json.loads(text)


@pytest.mark.asyncio
async def test_mcp_surface_exactly_three_readonly_tools():
    tools = await mcp_server_mod.mcp_server.list_tools()
    names = [t.name for t in tools]
    assert names == ["get_upcoming_reminders", "get_zakat_summary", "calculate_zakat"]
    assert "ping" not in names
    for tool in tools:
        assert tool.annotations is not None
        assert tool.annotations.readOnlyHint is True


@pytest.mark.asyncio
async def test_calculate_zakat_reference_cases_validation_and_no_db_write(mcp_env, monkeypatch):
    state = _build_state()
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11ToolsFakeSession(state))
    app = create_app()

    async with mcp_env.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 100g gold_stored in TN -> 1010.863 TND
            r100 = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "TN", "currency": "TND", "gold_stored_grams": 100},
            )
            assert r100.status_code == 200
            p100 = _extract_tool_payload(r100)
            assert p100["is_eligible"] is True
            assert p100["zakat_amount"] == "1010.863"
            assert LEGAL_DISCLAIMER_FRAGMENT in p100["legal_disclaimer"]

            # 84g -> 0
            r84 = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "TN", "currency": "TND", "gold_stored_grams": 84},
            )
            p84 = _extract_tool_payload(r84)
            assert p84["is_eligible"] is False
            assert p84["zakat_amount"] == "0.000"

            # 85g -> due (> 0)
            r85 = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "TN", "currency": "TND", "gold_stored_grams": 85},
            )
            p85 = _extract_tool_payload(r85)
            assert p85["is_eligible"] is True
            assert Decimal(p85["zakat_amount"]) > Decimal("0.000")

            # Debts + worn gold -> to_validate with two scenarios
            r_tv = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {
                    "country_code": "TN",
                    "currency": "TND",
                    "gold_stored_grams": 100,
                    "gold_worn_grams": 50,
                    "debts_amount": 5000,
                },
            )
            p_tv = _extract_tool_payload(r_tv)
            assert "jewelry_worn_rule" in p_tv["to_validate_fields"]
            assert "debts_deductible_rule" in p_tv["to_validate_fields"]
            assert len(p_tv["scenarios"]) >= 2

            # hawl_completed=False -> zakat on cash = 0 with explanation
            r_hawl = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {
                    "country_code": "TN",
                    "currency": "TND",
                    "cash_amount": 50000,
                    "hawl_completed": False,
                    "lang": "fr",
                },
            )
            p_hawl = _extract_tool_payload(r_hawl)
            assert p_hawl["zakat_amount"] == "0.000"
            assert "hawl" in p_hawl["hawl_explanation"].lower()

            # Invalid inputs: negative, huge, unknown country -> structured error
            r_neg = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "TN", "currency": "TND", "gold_stored_grams": -5},
            )
            assert "error" in _extract_tool_payload(r_neg) or r_neg.json()["result"].get("isError")

            r_big = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "TN", "currency": "TND", "cash_amount": 1e15},
            )
            assert "error" in _extract_tool_payload(r_big) or r_big.json()["result"].get("isError")

            r_unk = await _call_tool(
                client,
                state["tok1_raw"],
                "calculate_zakat",
                {"country_code": "XX", "currency": "USD", "cash_amount": 1000},
            )
            p_unk = _extract_tool_payload(r_unk)
            assert "error" in p_unk
            assert "TN" in p_unk["supported_countries"]

            # No CalculZakat persisted in DB
            assert len(state["calcs"]) == 0


@pytest.mark.asyncio
async def test_get_zakat_summary_isolation_and_empty_case(mcp_env, monkeypatch):
    state = _build_state()
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11ToolsFakeSession(state))
    app = create_app()

    async with mcp_env.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # No calculation yet for user 1
            empty_resp = await _call_tool(client, state["tok1_raw"], "get_zakat_summary", {"lang": "fr"})
            assert empty_resp.status_code == 200
            empty_payload = _extract_tool_payload(empty_resp)
            assert empty_payload["has_calculation"] is False
            assert LEGAL_DISCLAIMER_FRAGMENT in empty_payload["legal_disclaimer"]

            # Add calculation for user 2 ONLY -> user 1 still sees nothing
            state["calcs"].append(
                CalculZakat(
                    id=uuid4(),
                    utilisateur_id=state["u2"].id,
                    code_pays="TN",
                    annee_hegire=1448,
                    region_etat="Tunis",
                    assiette_brute=Decimal("50000.000"),
                    deductions_totales=Decimal("0.000"),
                    assiette_nette=Decimal("50000.000"),
                    taux_applique=Decimal("2.50"),
                    montant_zakat_total=Decimal("1250.000"),
                    details_calcul={"authority": "Diwan", "currency": "TND", "nisab_cash": "34369.356"},
                    date_calcul=datetime.now(UTC),
                )
            )
            iso_resp = await _call_tool(client, state["tok1_raw"], "get_zakat_summary", {"lang": "fr"})
            assert _extract_tool_payload(iso_resp)["has_calculation"] is False

            # User 2 sees their own calculation, without line-by-line assets
            u2_resp = await _call_tool(client, state["tok2_raw"], "get_zakat_summary", {"lang": "fr"})
            u2_payload = _extract_tool_payload(u2_resp)
            assert u2_payload["has_calculation"] is True
            assert u2_payload["zakat_amount"] == "1250.000"
            assert "assets" not in u2_payload
            assert "creditors" not in u2_payload
            assert LEGAL_DISCLAIMER_FRAGMENT in u2_payload["legal_disclaimer"]


@pytest.mark.asyncio
async def test_get_upcoming_reminders_privacy_filter_and_multilang(mcp_env, monkeypatch):
    state = _build_state()
    # Asset held >= 360 days approaching/exceeding nisab -> triggers hawl_due + monthly_savings
    state["assets"].append(
        Actif(
            id=uuid4(),
            utilisateur_id=state["u1"].id,
            type_actif=AssetType.CASH,
            precision_sous_type="Compte secret 9876",
            quantite_ou_poids=Decimal("1.000"),
            valeur_monetaire=Decimal("45678.901"),
            soumis_uruf=False,
            date_acquisition=date.today() - timedelta(days=360),
        )
    )
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11ToolsFakeSession(state))
    app = create_app()

    async with mcp_env.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_fr = await _call_tool(client, state["tok1_raw"], "get_upcoming_reminders", {"lang": "fr"})
            r_en = await _call_tool(client, state["tok1_raw"], "get_upcoming_reminders", {"lang": "en"})
            r_ar = await _call_tool(client, state["tok1_raw"], "get_upcoming_reminders", {"lang": "ar"})

            p_fr = _extract_tool_payload(r_fr)
            p_en = _extract_tool_payload(r_en)
            p_ar = _extract_tool_payload(r_ar)

            assert len(p_fr["reminders"]) >= 2
            assert p_fr["reminders"][0]["label"] != p_en["reminders"][0]["label"]
            assert p_fr["reminders"][0]["label"] != p_ar["reminders"][0]["label"]

            # Strictly NO monetary amounts, currency codes, or user free-text labels
            serialized = json.dumps(p_fr)
            assert "45678" not in serialized
            assert "TND" not in serialized
            assert "Compte secret" not in serialized
            assert not re.search(r"\d+\.\d{3}", serialized)

            # Respects allowed_reminder_types on grant
            state["g1"].allowed_reminder_types = ["hawl_due"]
            r_filt = await _call_tool(client, state["tok1_raw"], "get_upcoming_reminders", {"lang": "fr"})
            p_filt = _extract_tool_payload(r_filt)
            assert [r["type"] for r in p_filt["reminders"]] == ["hawl_due"]


@pytest.mark.asyncio
async def test_audit_error_rate_limit_and_revoked_token(mcp_env, monkeypatch, caplog):
    state = _build_state()
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11ToolsFakeSession(state))
    app = create_app()
    caplog.set_level(logging.INFO)

    async with mcp_env.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. Ok call -> 1 audit row
            ok = await _call_tool(client, state["tok1_raw"], "get_zakat_summary")
            assert ok.status_code == 200
            assert len(state["audits"]) == 1
            assert state["audits"][0].action == AuditAction.MCP_TOOL_CALL
            assert state["audits"][0].details == {
                "tool_name": "get_zakat_summary",
                "status": "ok",
                "grant_id": str(state["g1"].id),
            }

            # 2. Internal exception -> generic MCP error (no traceback) + audit status=error
            async def boom(*args, **kwargs):
                raise RuntimeError("sensitive internal db trace 45678")

            monkeypatch.setattr(mcp_server_mod, "evaluate_user_reminders", boom)
            err = await _call_tool(client, state["tok1_raw"], "get_upcoming_reminders")
            assert err.status_code == 200
            err_body = err.json()
            assert err_body["result"].get("isError") is True or "error" in _extract_tool_payload(err)
            assert "sensitive internal db trace" not in err.text
            assert state["audits"][-1].details["status"] == "error"
            assert state["audits"][-1].details["tool_name"] == "get_upcoming_reminders"

            # 3. Revoked token -> 401
            state["t1"].revoked_at = datetime.now(UTC)
            rev = await _call_tool(client, state["tok1_raw"], "calculate_zakat", {"country_code": "TN", "currency": "TND"})
            assert rev.status_code == 401

            # 4. No token or user email in logs
            assert state["tok1_raw"] not in caplog.text
            assert "lina@example.com" not in caplog.text
