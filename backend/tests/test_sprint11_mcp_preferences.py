"""Sprint 11 US-054 tests: Claude (MCP) channel preferences, pre-consent, per-grant reminder types, and revocation."""

import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.oauth import hash_mcp_token
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import create_app
from app.mcp import server as mcp_server_mod
from app.models import (
    Actif,
    JournalAudit,
    McpAccessToken,
    McpClientGrant,
    McpOAuthClient,
    User,
)
from app.models.enums import AssetType, AuditAction, UserRole

CLAUDE_REDIRECT = "https://claude.ai/api/mcp/auth_callback"
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "src"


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


class Sprint11PrefsFakeSession:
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

        if "FROM mcp_oauth_clients" in sql:
            if not where_sql:
                return FakeResult(items=list(self.state["clients"]))
            for val in params.values():
                for c in self.state["clients"]:
                    if c.client_id == val:
                        return FakeResult(single=c)
            return FakeResult(single=None)

        if "FROM mcp_access_tokens" in sql:
            for val in params.values():
                for tok in self.state["tokens"]:
                    if tok.token_hash == val:
                        return FakeResult(single=tok)
            if "grant_id" in where_sql:
                gid = next((v for v in params.values() if isinstance(v, (UUID, str))), None)
                matches = [t for t in self.state["tokens"] if str(t.grant_id) == str(gid)]
                return FakeResult(items=matches, single=matches[0] if matches else None)
            return FakeResult(items=[], single=None)

        if "FROM mcp_client_grants" in sql:
            if "mcp_client_grants.id" in where_sql:
                uuids = [v for v in params.values() if isinstance(v, (UUID, str))]
                gid = uuids[0] if uuids else None
                uid = uuids[1] if ("utilisateur_id" in where_sql and len(uuids) > 1) else None
                for g in self.state["grants"]:
                    if str(g.id) == str(gid) and (uid is None or str(g.utilisateur_id) == str(uid)):
                        return FakeResult(single=g)
                return FakeResult(single=None)
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            if uid is not None:
                matches = [g for g in self.state["grants"] if g.utilisateur_id == uid]
                if "revoked_at IS NULL" in where_sql:
                    matches = [g for g in matches if g.revoked_at is None]
                return FakeResult(items=matches)
            return FakeResult(items=list(self.state["grants"]))

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["assets"] if a.utilisateur_id == uid])

        return FakeResult(items=[], single=None)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        now = datetime.now(UTC)
        if isinstance(obj, McpOAuthClient):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["clients"].append(obj)
        elif isinstance(obj, McpClientGrant):
            obj.consented_at = getattr(obj, "consented_at", None) or now
            self.state["grants"].append(obj)
        elif isinstance(obj, McpAccessToken):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["tokens"].append(obj)
        elif isinstance(obj, JournalAudit):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["audits"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None


def _make_state():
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
    client = McpOAuthClient(
        id=uuid4(),
        client_id="zkt_mcp_demo",
        nom="Claude",
        redirect_uris=[CLAUDE_REDIRECT],
    )
    asset = Actif(
        id=uuid4(),
        utilisateur_id=u1_id,
        type_actif=AssetType.CASH,
        precision_sous_type="Epargne",
        quantite_ou_poids=Decimal("1.000"),
        valeur_monetaire=Decimal("45000.000"),
        soumis_uruf=False,
        date_acquisition=date.today() - timedelta(days=360),
    )
    return {
        "users": {u1_id: u1, u2_id: u2},
        "u1": u1,
        "u2": u2,
        "clients": [client],
        "grants": [],
        "tokens": [],
        "assets": [asset],
        "audits": [],
    }


@pytest.fixture
def mcp_env(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "true")
    monkeypatch.setenv("MCP_PUBLIC_BASE_URL", "https://zakati.trycloudflare.com")
    monkeypatch.setenv("MCP_OAUTH_ISSUER", "https://zakati.trycloudflare.com")
    monkeypatch.setenv("MCP_RATE_LIMIT_PER_MINUTE", "30")
    get_settings.cache_clear()
    mcp_server_mod.reset_mcp_rate_limiter()
    fresh_server = mcp_server_mod.create_mcp_server()
    monkeypatch.setattr(mcp_server_mod, "mcp_server", fresh_server)
    import app.main as main_mod

    monkeypatch.setattr(main_mod, "mcp_server", fresh_server)
    yield fresh_server
    get_settings.cache_clear()
    mcp_server_mod.reset_mcp_rate_limiter()


@pytest.mark.asyncio
async def test_notifications_mcp_disabled_returns_404(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "false")
    get_settings.cache_clear()
    app = create_app()
    u1_jwt = create_access_token(str(uuid4()), "user")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        headers = {"Authorization": f"Bearer {u1_jwt}"}
        assert (await client.get("/notifications/mcp", headers=headers)).status_code == 404
        assert (
            await client.post(
                "/notifications/mcp/consent",
                headers=headers,
                json={"consentement_explicite": True, "allowed_reminder_types": ["hawl_due"]},
            )
        ).status_code == 404
        assert (await client.post("/notifications/mcp/revoke", headers=headers)).status_code == 404
        assert (
            await client.put(
                f"/notifications/mcp/grants/{uuid4()}/reminder-types",
                headers=headers,
                json={"allowed_reminder_types": ["hawl_due"]},
            )
        ).status_code == 404
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_mcp_preferences_consent_defaults_filtering_isolation_and_revoke(mcp_env, monkeypatch):
    state = _make_state()
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11PrefsFakeSession(state))
    app = create_app()

    async def override_get_db():
        yield Sprint11PrefsFakeSession(state)

    app.dependency_overrides[get_db] = override_get_db
    u1_jwt = create_access_token(str(state["u1"].id), state["u1"].role.value)
    u2_jwt = create_access_token(str(state["u2"].id), state["u2"].role.value)
    u1_h = {"Authorization": f"Bearer {u1_jwt}"}
    u2_h = {"Authorization": f"Bearer {u2_jwt}"}

    async with mcp_env.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. Activation without explicit consent rejected
            bad_consent = await client.post(
                "/notifications/mcp/consent",
                headers=u1_h,
                json={"consentement_explicite": False, "allowed_reminder_types": ["hawl_due"]},
            )
            assert bad_consent.status_code in (400, 422)

            # 2. Pre-consent records date and default reminder types
            pre = await client.post(
                "/notifications/mcp/consent",
                headers=u1_h,
                json={
                    "consentement_explicite": True,
                    "allowed_reminder_types": ["hawl_due"],
                },
            )
            assert pre.status_code == 200
            assert pre.json()["default_reminder_types"] == ["hawl_due"]

            # GET /notifications/mcp before OAuth grant: channel_enabled is False, connector_url clean
            info_before = await client.get("/notifications/mcp", headers=u1_h)
            assert info_before.status_code == 200
            ib = info_before.json()
            assert ib["mcp_enabled_on_server"] is True
            assert ib["channel_enabled"] is False
            assert ib["connector_url"] == "https://zakati.trycloudflare.com/mcp"
            assert "?" not in ib["connector_url"]
            assert ib["default_reminder_types"] == ["hawl_due"]

            # 3. OAuth consent creates grant inheriting pre-chosen defaults ["hawl_due"]
            oc = await client.post(
                "/oauth/authorize/consent",
                headers=u1_h,
                json={
                    "client_id": "zkt_mcp_demo",
                    "redirect_uri": CLAUDE_REDIRECT,
                    "code_challenge": "challenge-0123456789abcdef0123456789",
                    "code_challenge_method": "S256",
                    "scope": "zakati:read offline_access",
                    "state": "s1",
                    "approved": True,
                },
            )
            assert oc.status_code == 200
            grant_id = oc.json()["grant_id"]
            assert state["grants"][0].allowed_reminder_types == ["hawl_due"]

            # Issue access + refresh tokens for the grant
            raw_at = "zkt_mcp_at_pref_test"
            raw_rt = "zkt_mcp_rt_pref_test"
            now = datetime.now(UTC)
            state["tokens"].extend(
                [
                    McpAccessToken(
                        id=uuid4(),
                        grant_id=UUID(grant_id),
                        token_hash=hash_mcp_token(raw_at),
                        token_type="access",
                        expires_at=now + timedelta(hours=1),
                    ),
                    McpAccessToken(
                        id=uuid4(),
                        grant_id=UUID(grant_id),
                        token_hash=hash_mcp_token(raw_rt),
                        token_type="refresh",
                        expires_at=now + timedelta(days=30),
                    ),
                ]
            )

            # GET /notifications/mcp now shows channel_enabled = True
            info_after = await client.get("/notifications/mcp", headers=u1_h)
            assert info_after.json()["channel_enabled"] is True
            assert len(info_after.json()["grants"]) == 1

            # 4. get_upcoming_reminders only returns ["hawl_due"]
            mcp_h = {
                "Authorization": f"Bearer {raw_at}",
                "Accept": "application/json, text/event-stream",
            }
            r1 = await client.post(
                "/mcp",
                headers=mcp_h,
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_upcoming_reminders", "arguments": {"lang": "fr"}}},
            )
            assert r1.status_code == 200
            p1 = json.loads(r1.json()["result"]["content"][0]["text"])
            assert [r["type"] for r in p1["reminders"]] == ["hawl_due"]

            # 5. Update allowed_reminder_types to [] (no new token needed!) -> 0 reminders, summary still ok
            upd_empty = await client.put(
                f"/notifications/mcp/grants/{grant_id}/reminder-types",
                headers=u1_h,
                json={"allowed_reminder_types": []},
            )
            assert upd_empty.status_code == 200
            assert upd_empty.json()["allowed_reminder_types"] == []

            r2 = await client.post(
                "/mcp",
                headers=mcp_h,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_upcoming_reminders", "arguments": {"lang": "fr"}}},
            )
            p2 = json.loads(r2.json()["result"]["content"][0]["text"])
            assert p2["reminders"] == []

            # 6. Isolation: User B cannot view or edit User A's grant
            u2_info = await client.get("/notifications/mcp", headers=u2_h)
            assert u2_info.json()["grants"] == []
            u2_put = await client.put(
                f"/notifications/mcp/grants/{grant_id}/reminder-types",
                headers=u2_h,
                json={"allowed_reminder_types": ["hawl_due"]},
            )
            assert u2_put.status_code == 404

            # 7. Revoke channel -> revokes grants & access + refresh tokens, next tool call => 401
            rev = await client.post("/notifications/mcp/revoke", headers=u1_h)
            assert rev.status_code == 200
            assert rev.json()["revoked_grants"] == 1
            assert all(t.revoked_at is not None for t in state["tokens"])
            assert raw_at not in rev.text and raw_rt not in rev.text

            r3 = await client.post(
                "/mcp",
                headers=mcp_h,
                json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_zakat_summary", "arguments": {}}},
            )
            assert r3.status_code == 401

            # Audit recorded without tokens
            assert any(
                a.action == AuditAction.MCP_TOOL_CALL and a.details.get("tool_name") == "mcp_channel_revoke"
                for a in state["audits"]
            )


def test_frontend_no_hardcoded_hex_and_i18n_parity():
    if not FRONTEND_DIR.exists():
        pytest.skip("frontend/src not mounted in backend-only container")
    for rel in ["pages/Notifications.jsx", "pages/OAuthConsent.jsx", "pages/Profile.jsx"]:
        content = (FRONTEND_DIR / rel).read_text(encoding="utf-8")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", content), f"Hardcoded hex found in {rel}"

    tr_text = (FRONTEND_DIR / "i18n" / "translations.js").read_text(encoding="utf-8")
    for key in [
        "claudeLabel",
        "claudeGuideTitle",
        "claudePending",
        "claudeUnavailable",
        "claudeConsentText",
        "claudeSaveTypesBtn",
        "claudeCopyBtn",
    ]:
        assert tr_text.count(f"{key}:") == 3, f"Missing i18n parity for {key}"
