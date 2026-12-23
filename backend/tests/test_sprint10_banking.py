"""Sprint 10 tests: Banking mock/sandbox provider, idempotent sync, CSV import, isolation, revocation, Zakat bridge (US-049..US-051)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.banking import router as banking_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.asset import Actif
from app.models.banking import BankAccount, BankConnection, BankTransaction
from app.models.enums import UserRole
from app.models.finance import RevenuDepense
from app.models.user import User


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


class Sprint10FakeSession:
    def __init__(self, state: dict):
        self.state = state

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.state["users"]:
                    return FakeResult(single=self.state["users"][val])
            return FakeResult(single=None)

        if "FROM bank_connections" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuids) >= 2 and "bank_connections.id =" in sql:
                cid, uid = uuids[0], uuids[1]
                m = next((c for c in self.state["connections"] if c.id == cid and c.utilisateur_id == uid), None)
                return FakeResult(single=m)
            uid = uuids[0] if uuids else None
            return FakeResult(items=[c for c in self.state["connections"] if c.utilisateur_id == uid])

        if "FROM bank_accounts" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if "bank_accounts.id =" in sql and len(uuids) >= 2:
                aid, uid = uuids[0], uuids[1]
                m = next((a for a in self.state["accounts"] if a.id == aid and a.utilisateur_id == uid), None)
                return FakeResult(single=m)
            if "connection_id =" in sql and uuids:
                cid = uuids[0]
                return FakeResult(items=[a for a in self.state["accounts"] if a.connection_id == cid])
            uid = uuids[0] if uuids else None
            return FakeResult(items=[a for a in self.state["accounts"] if a.utilisateur_id == uid])

        if "FROM bank_transactions" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if "bank_transactions.id =" in sql and len(uuids) >= 2:
                tid, uid = uuids[0], uuids[1]
                m = next((t for t in self.state["txs"] if t.id == tid and t.utilisateur_id == uid), None)
                return FakeResult(single=m)
            uid = uuids[0] if uuids else None
            return FakeResult(items=[t for t in self.state["txs"] if t.utilisateur_id == uid])

        return FakeResult()

    def add(self, obj):
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, BankConnection):
            obj.created_at = now
            self.state["connections"].append(obj)
        elif isinstance(obj, BankAccount):
            obj.created_at = now
            obj.updated_at = now
            self.state["accounts"].append(obj)
        elif isinstance(obj, BankTransaction):
            obj.created_at = now
            self.state["txs"].append(obj)
        elif isinstance(obj, Actif):
            obj.date_creation = now
            self.state["assets"].append(obj)
        elif isinstance(obj, RevenuDepense):
            obj.date_creation = now
            self.state["fluxes"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None


@pytest.mark.asyncio
async def test_banking_mock_sync_idempotency_isolation_revocation_and_csv():
    user1 = User(
        id=uuid4(),
        nom="Lina",
        email="lina@example.com",
        password_hash=hash_password("Pass1234"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    user2 = User(
        id=uuid4(),
        nom="Other",
        email="other@example.com",
        password_hash=hash_password("Pass1234"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    state = {
        "users": {user1.id: user1, user2.id: user2},
        "connections": [],
        "accounts": [],
        "txs": [],
        "assets": [],
        "fluxes": [],
    }

    app = FastAPI()
    app.include_router(banking_router)

    async def override_db():
        yield Sprint10FakeSession(state)

    app.dependency_overrides[get_db] = override_db
    h1 = {"Authorization": f"Bearer {create_access_token(user1.id, 'user')}"}
    h2 = {"Authorization": f"Bearer {create_access_token(user2.id, 'user')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Requires explicit consent
        no_consent = await client.post(
            "/banking/connections/link",
            headers=h1,
            json={"institution_name": "BIAT", "mode": "mock", "consentement_explicite": False},
        )
        assert no_consent.status_code == 400

        # 2. Link mock bank connection -> tokens encrypted, never leaked in JSON
        linked = await client.post(
            "/banking/connections/link",
            headers=h1,
            json={"institution_name": "BIAT", "mode": "mock", "consentement_explicite": True},
        )
        assert linked.status_code == 201
        assert "encrypted_access_token" not in linked.text
        assert "mock_acc_" not in linked.text
        conn_id = linked.json()["id"]

        # 3. User 2 cannot sync or revoke User 1's connection
        isolated = await client.post(f"/banking/connections/{conn_id}/sync", headers=h2)
        assert isolated.status_code == 404

        # 4. Sync twice -> idempotent (no duplicate accounts or transactions)
        s1 = await client.post(f"/banking/connections/{conn_id}/sync", headers=h1)
        assert s1.status_code == 200
        assert s1.json()["accounts_synced"] == 3
        assert s1.json()["transactions_created"] == 4

        s2 = await client.post(f"/banking/connections/{conn_id}/sync", headers=h1)
        assert s2.status_code == 200
        assert s2.json()["transactions_created"] == 0

        # 5. Bridge checking account into Zakat Actif
        accs = await client.get("/banking/accounts", headers=h1)
        assert len(accs.json()) == 3
        checking_id = next(a["id"] for a in accs.json() if a["account_type"] == "checking")
        bridged = await client.post(f"/banking/accounts/{checking_id}/import-to-zakat", headers=h1)
        assert bridged.status_code == 201
        assert len(state["assets"]) == 1

        # 6. Exclude a transaction
        txs = await client.get("/banking/transactions", headers=h1)
        tx_id = txs.json()[0]["id"]
        excl = await client.patch(f"/banking/transactions/{tx_id}", headers=h1, json={"excluded": True})
        assert excl.status_code == 200
        assert excl.json()["excluded"] is True

        # 7. CSV import with duplicate detection
        csv_body = b"date,merchant,amount,direction\n2026-12-20,Carrefour,99.500,debit\n2026-12-21,Salaire,3000.000,credit\n"
        c1 = await client.post(
            "/banking/statements/import-csv",
            headers=h1,
            files={"file": ("rel.csv", csv_body, "text/csv")},
        )
        assert c1.status_code == 201
        assert c1.json()["imported"] == 2
        c2 = await client.post(
            "/banking/statements/import-csv",
            headers=h1,
            files={"file": ("rel.csv", csv_body, "text/csv")},
        )
        assert c2.status_code == 201
        assert c2.json()["imported"] == 0
        assert c2.json()["duplicates_skipped"] == 2

        # 8. Revoke connection -> tokens wiped, further sync blocked
        rev = await client.delete(f"/banking/connections/{conn_id}", headers=h1)
        assert rev.status_code == 200
        assert rev.json()["status"] == "revoked"
        blocked = await client.post(f"/banking/connections/{conn_id}/sync", headers=h1)
        assert blocked.status_code == 400
