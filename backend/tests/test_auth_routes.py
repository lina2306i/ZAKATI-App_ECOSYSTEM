"""API auth tests with an in-memory fake user store (no Postgres required)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.auth import router as auth_router
from app.api.profile import router as profile_router
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User


class FakeResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class AuthFakeSession:
    def __init__(self, store: dict[str, User], id_index: dict[UUID, User]):
        self.store = store
        self.id_index = id_index

    async def execute(self, statement):
        compiled = statement.compile()
        params = dict(compiled.params or {})
        for key, value in params.items():
            if "email" in key and isinstance(value, str):
                return FakeResult(self.store.get(value.lower()))
            if key == "id" or key.endswith("_id") or key == "id_1":
                try:
                    uid = value if isinstance(value, UUID) else UUID(str(value))
                except (TypeError, ValueError):
                    continue
                return FakeResult(self.id_index.get(uid))
        # Fallback: scan stringified SQL for known emails/ids
        sql = str(compiled)
        for email, user in self.store.items():
            if email in sql:
                return FakeResult(user)
        for uid, user in self.id_index.items():
            if str(uid) in sql:
                return FakeResult(user)
        return FakeResult(None)

    def add(self, obj):
        if isinstance(obj, User):
            if obj.id is None:
                obj.id = uuid4()
            self.store[obj.email.lower()] = obj
            self.id_index[obj.id] = obj

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None

    async def delete(self, obj):
        if isinstance(obj, User):
            self.store.pop(obj.email.lower(), None)
            self.id_index.pop(obj.id, None)


def _make_user(
    *,
    email: str = "user@example.com",
    password: str = "SecurePass1",
    role: UserRole = UserRole.USER,
) -> User:
    return User(
        id=uuid4(),
        nom="Test User",
        email=email.lower(),
        password_hash=hash_password(password),
        role=role,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )


@pytest.fixture
def app_and_store():
    store: dict[str, User] = {}
    id_index: dict[UUID, User] = {}
    app = FastAPI()
    app.include_router(auth_router)
    app.include_router(profile_router)

    async def override_db():
        yield AuthFakeSession(store, id_index)

    app.dependency_overrides[get_db] = override_db
    return app, store, id_index


@pytest.mark.asyncio
async def test_register_login_refresh_flow(app_and_store):
    app, _store, _id_index = app_and_store
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        reg = await client.post(
            "/auth/register",
            json={
                "nom": "Lina",
                "email": "lina@example.com",
                "password": "SecurePass1",
                "consentement_rgpd": True,
                "pays_residence": "TN",
            },
        )
        assert reg.status_code == 201, reg.text
        body = reg.json()
        assert "access_token" in body
        assert "refresh_token" in body
        assert body["email"] == "lina@example.com"
        assert "password" not in body
        assert "password_hash" not in body

        dup = await client.post(
            "/auth/register",
            json={
                "nom": "Lina",
                "email": "lina@example.com",
                "password": "SecurePass1",
                "consentement_rgpd": True,
            },
        )
        assert dup.status_code == 409

        bad = await client.post(
            "/auth/login",
            json={"email": "lina@example.com", "password": "WrongPass1"},
        )
        assert bad.status_code == 401

        ok = await client.post(
            "/auth/login",
            json={"email": "lina@example.com", "password": "SecurePass1"},
        )
        assert ok.status_code == 200
        tokens = ok.json()

        refreshed = await client.post(
            "/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refreshed.status_code == 200
        assert refreshed.json()["access_token"]

        expired = await client.post(
            "/auth/refresh",
            json={"refresh_token": "not.a.jwt"},
        )
        assert expired.status_code == 401


@pytest.mark.asyncio
async def test_rbac_admin_ping(app_and_store):
    app, store, id_index = app_and_store
    user = _make_user(email="user@example.com", role=UserRole.USER)
    admin = _make_user(email="admin@example.com", role=UserRole.ADMIN)
    store[user.email] = user
    store[admin.email] = admin
    id_index[user.id] = user
    id_index[admin.id] = admin

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        user_token = create_access_token(user.id, user.role.value)
        admin_token = create_access_token(admin.id, admin.role.value)

        denied = await client.get(
            "/admin/ping",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert denied.status_code == 403

        allowed = await client.get(
            "/admin/ping",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert allowed.status_code == 200


@pytest.mark.asyncio
async def test_user_isolation_on_profile(app_and_store):
    app, store, id_index = app_and_store
    user_a = _make_user(email="alice@example.com")
    user_b = _make_user(email="bob@example.com")
    store[user_a.email] = user_a
    store[user_b.email] = user_b
    id_index[user_a.id] = user_a
    id_index[user_b.id] = user_b

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        token_a = create_access_token(user_a.id, user_a.role.value)
        me = await client.get("/me/profile", headers={"Authorization": f"Bearer {token_a}"})
        assert me.status_code == 200
        assert me.json()["email"] == "alice@example.com"
        assert me.json()["email"] != "bob@example.com"


def test_password_never_stored_plaintext():
    hashed = hash_password("SecurePass1")
    assert hashed.startswith("$2")
    assert verify_password("SecurePass1", hashed)
