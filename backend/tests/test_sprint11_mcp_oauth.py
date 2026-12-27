"""Sprint 11 US-052 tests: OAuth 2.0 + DCR + PKCE S256 + read-only MCP server (/mcp)."""

import base64
import hashlib
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.oauth import _AUTH_CODES, hash_mcp_token
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import create_app
from app.mcp import server as mcp_server_mod
from app.models import JournalAudit, McpAccessToken, McpClientGrant, McpOAuthClient, User
from app.models.enums import AuditAction, UserRole

CLAUDE_REDIRECT = "https://claude.ai/api/mcp/auth_callback"


def _s256_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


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


class Sprint11FakeSession:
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

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.state["users"]:
                    return FakeResult(single=self.state["users"][val])
            return FakeResult(single=None)

        if "FROM mcp_oauth_clients" in sql:
            for val in params.values():
                for c in self.state["clients"]:
                    if c.client_id == val:
                        return FakeResult(single=c)
            return FakeResult(single=None)

        if "FROM mcp_access_tokens" in sql:
            # Lookup by token_hash or grant_id
            for val in params.values():
                for tok in self.state["tokens"]:
                    if tok.token_hash == val:
                        return FakeResult(single=tok)
            if "grant_id" in sql:
                gid = next((v for v in params.values() if isinstance(v, UUID)), None)
                matches = [t for t in self.state["tokens"] if t.grant_id == gid]
                return FakeResult(items=matches, single=matches[0] if matches else None)
            return FakeResult(items=[], single=None)

        if "FROM mcp_client_grants" in sql:
            where_sql = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
            if "utilisateur_id" in where_sql and "client_id" in where_sql:
                uid = next((v for v in params.values() if isinstance(v, UUID)), None)
                cid = next((v for v in params.values() if isinstance(v, str)), None)
                for g in self.state["grants"]:
                    if g.utilisateur_id == uid and g.client_id == cid and g.revoked_at is None:
                        return FakeResult(single=g)
                return FakeResult(single=None)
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
                return FakeResult(items=matches)
            return FakeResult(items=list(self.state["grants"]))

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
        nom="User A",
        email="usera@example.com",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        is_active=True,
    )
    u2 = User(
        id=u2_id,
        nom="User B",
        email="userb@example.com",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        is_active=True,
    )
    return {
        "users": {u1_id: u1, u2_id: u2},
        "u1": u1,
        "u2": u2,
        "clients": [],
        "grants": [],
        "tokens": [],
        "audits": [],
    }


@pytest.fixture
def mcp_enabled_env(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "true")
    monkeypatch.setenv("MCP_OAUTH_ISSUER", "https://zakati.example.com")
    monkeypatch.setenv("MCP_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    _AUTH_CODES.clear()
    mcp_server_mod.reset_mcp_rate_limiter()
    yield
    get_settings.cache_clear()
    _AUTH_CODES.clear()
    mcp_server_mod.reset_mcp_rate_limiter()


@pytest.mark.asyncio
async def test_mcp_disabled_returns_404(monkeypatch):
    monkeypatch.setenv("MCP_ENABLED", "false")
    get_settings.cache_clear()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/.well-known/oauth-authorization-server")).status_code == 404
        assert (await client.get("/.well-known/oauth-protected-resource")).status_code == 404
        assert (await client.post("/oauth/register", json={"redirect_uris": [CLAUDE_REDIRECT]})).status_code == 404
        assert (await client.post("/mcp", json={})).status_code == 404
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_exposed_tools_are_readonly_only():
    tools = await mcp_server_mod.mcp_server.list_tools()
    assert [t.name for t in tools] == [
        "get_upcoming_reminders",
        "get_zakat_summary",
        "calculate_zakat",
    ]
    assert all(t.annotations and t.annotations.readOnlyHint is True for t in tools)


@pytest.mark.asyncio
async def test_oauth_dcr_pkce_refresh_rotation_isolation_and_audit(mcp_enabled_env, monkeypatch, caplog):
    state = _make_state()
    app = create_app()

    async def override_get_db():
        yield Sprint11FakeSession(state)

    app.dependency_overrides[get_db] = override_get_db

    # Patch McpAuthAuditMiddleware's session factory via app middleware stack or create_app
    # Easiest: wrap session_factory on the mounted middleware instance if present, or monkeypatch AsyncSessionLocal
    monkeypatch.setattr(mcp_server_mod, "AsyncSessionLocal", lambda: Sprint11FakeSession(state))
    # Rebuild app so McpAuthAuditMiddleware picks up patched AsyncSessionLocal
    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    u1_jwt = create_access_token(str(state["u1"].id), state["u1"].role.value)
    u2_jwt = create_access_token(str(state["u2"].id), state["u2"].role.value)

    caplog.set_level(logging.INFO)
    async with mcp_server_mod.mcp_server.session_manager.run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1. Discovery metadata
            as_meta = await client.get("/.well-known/oauth-authorization-server")
            assert as_meta.status_code == 200
            assert as_meta.json()["code_challenge_methods_supported"] == ["S256"]

            pr_meta = await client.get("/.well-known/oauth-protected-resource")
            assert pr_meta.status_code == 200
            assert pr_meta.json()["resource"] == "https://zakati.example.com/mcp"

            # 2. DCR rejects non-Claude redirect_uri
            bad_dcr = await client.post(
                "/oauth/register",
                json={"client_name": "Evil", "redirect_uris": ["https://evil.example/cb"]},
            )
            assert bad_dcr.status_code == 400

            dcr = await client.post(
                "/oauth/register",
                json={"client_name": "Claude", "redirect_uris": [CLAUDE_REDIRECT]},
            )
            assert dcr.status_code == 201
            client_id = dcr.json()["client_id"]

            # 3. /oauth/authorize rejects plain PKCE and bad redirect_uri
            verifier = "verifier-0123456789abcdef0123456789abcdef"
            challenge = _s256_challenge(verifier)

            bad_plain = await client.get(
                "/oauth/authorize",
                params={
                    "client_id": client_id,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "response_type": "code",
                    "code_challenge": challenge,
                    "code_challenge_method": "plain",
                    "scope": "zakati:read offline_access",
                    "state": "st1",
                },
                follow_redirects=False,
            )
            assert bad_plain.status_code == 400

            bad_redir = await client.get(
                "/oauth/authorize",
                params={
                    "client_id": client_id,
                    "redirect_uri": "https://evil.example/cb",
                    "response_type": "code",
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "scope": "zakati:read",
                    "state": "st1",
                },
                follow_redirects=False,
            )
            assert bad_redir.status_code == 400

            # 4. Consent by User A
            consent = await client.post(
                "/oauth/authorize/consent",
                headers={"Authorization": f"Bearer {u1_jwt}"},
                json={
                    "client_id": client_id,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "scope": "zakati:read offline_access",
                    "state": "st1",
                    "approved": True,
                },
            )
            assert consent.status_code == 200
            redirect_to = consent.json()["redirect_to"]
            assert redirect_to.startswith(CLAUDE_REDIRECT)
            auth_code = redirect_to.split("code=")[1].split("&")[0]
            grant_id = consent.json()["grant_id"]

            # 5. Wrong PKCE verifier rejected (and single-use code or mismatch)
            bad_pkce = await client.post(
                "/oauth/token",
                data={
                    "grant_type": "authorization_code",
                    "code": auth_code,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "client_id": client_id,
                    "code_verifier": "wrong-verifier-0000000000000000000000000000",
                },
            )
            assert bad_pkce.status_code == 400

            # 6. Re-consent and exchange with valid verifier
            consent2 = await client.post(
                "/oauth/authorize/consent",
                headers={"Authorization": f"Bearer {u1_jwt}"},
                json={
                    "client_id": client_id,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "scope": "zakati:read offline_access",
                    "state": "st2",
                    "approved": True,
                },
            )
            auth_code2 = consent2.json()["redirect_to"].split("code=")[1].split("&")[0]
            grant_id = consent2.json()["grant_id"]
            tok_resp = await client.post(
                "/oauth/token",
                data={
                    "grant_type": "authorization_code",
                    "code": auth_code2,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "client_id": client_id,
                    "code_verifier": verifier,
                },
            )
            assert tok_resp.status_code == 200
            tokens = tok_resp.json()
            access_token = tokens["access_token"]
            refresh_token = tokens["refresh_token"]

            # Reusing auth_code2 fails
            reuse = await client.post(
                "/oauth/token",
                data={
                    "grant_type": "authorization_code",
                    "code": auth_code2,
                    "redirect_uri": CLAUDE_REDIRECT,
                    "client_id": client_id,
                    "code_verifier": verifier,
                },
            )
            assert reuse.status_code == 400

            # No plaintext token stored in DB
            stored_hashes = {t.token_hash for t in state["tokens"]}
            assert access_token not in stored_hashes
            assert refresh_token not in stored_hashes
            assert hash_mcp_token(access_token) in stored_hashes
            assert hash_mcp_token(refresh_token) in stored_hashes

            # 7. Refresh rotation: old refresh token rejected after rotation
            rot_resp = await client.post(
                "/oauth/token",
                data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            )
            assert rot_resp.status_code == 200, rot_resp.text
            new_access = rot_resp.json()["access_token"]
            new_refresh = rot_resp.json()["refresh_token"]
            assert new_refresh != refresh_token

            old_ref_reuse = await client.post(
                "/oauth/token",
                data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            )
            assert old_ref_reuse.status_code == 400

            # 8. Unauthenticated /mcp -> 401 + WWW-Authenticate
            unauth = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            assert unauth.status_code == 401
            assert "oauth-protected-resource" in unauth.headers.get("www-authenticate", "")

            # 9. Valid Bearer token calls MCP get_zakat_summary + creates exactly 1 MCP_TOOL_CALL audit row
            mcp_headers = {
                "Authorization": f"Bearer {new_access}",
                "Accept": "application/json, text/event-stream",
            }
            call_resp = await client.post(
                "/mcp",
                headers=mcp_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "get_zakat_summary", "arguments": {"lang": "fr"}},
                },
            )
            assert call_resp.status_code == 200
            assert "has_calculation" in call_resp.text
            mcp_audits = [a for a in state["audits"] if a.action == AuditAction.MCP_TOOL_CALL]
            assert len(mcp_audits) == 1
            assert mcp_audits[0].details == {
                "tool_name": "get_zakat_summary",
                "status": "ok",
                "grant_id": grant_id,
            }

            # 10. Rate limit (limit=3 in fixture: 2 more allowed, 4th -> 429 + audit rate_limited)
            for _ in range(2):
                r = await client.post(
                    "/mcp",
                    headers=mcp_headers,
                    json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                )
                assert r.status_code == 200
            rl = await client.post(
                "/mcp",
                headers=mcp_headers,
                json={"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            )
            assert rl.status_code == 429
            assert any(
                a.action == AuditAction.MCP_TOOL_CALL and a.details.get("status") == "rate_limited"
                for a in state["audits"]
            )

            # 11. Expired token rejected
            for tok in state["tokens"]:
                if tok.token_hash == hash_mcp_token(new_access):
                    tok.expires_at = datetime.now(UTC) - timedelta(minutes=5)
            exp_resp = await client.post(
                "/mcp",
                headers=mcp_headers,
                json={"jsonrpc": "2.0", "id": 4, "method": "tools/list"},
            )
            assert exp_resp.status_code == 401

            # 12. Isolation: User B cannot list or revoke User A's grant
            u2_grants = await client.get("/oauth/grants", headers={"Authorization": f"Bearer {u2_jwt}"})
            assert u2_grants.status_code == 200
            assert u2_grants.json() == []

            u2_revoke = await client.delete(
                f"/oauth/grants/{grant_id}",
                headers={"Authorization": f"Bearer {u2_jwt}"},
            )
            assert u2_revoke.status_code == 404

            # User A revokes grant -> token rejected
            u1_revoke = await client.delete(
                f"/oauth/grants/{grant_id}",
                headers={"Authorization": f"Bearer {u1_jwt}"},
            )
            assert u1_revoke.status_code == 200

            # Restore expiry to prove revocation alone blocks it
            for tok in state["tokens"]:
                if tok.token_hash == hash_mcp_token(new_access):
                    tok.expires_at = datetime.now(UTC) + timedelta(minutes=30)
            rev_resp = await client.post(
                "/mcp",
                headers=mcp_headers,
                json={"jsonrpc": "2.0", "id": 5, "method": "tools/list"},
            )
            assert rev_resp.status_code == 401

            # No plaintext token leaked in logs
            assert new_access not in caplog.text
            assert new_refresh not in caplog.text
