"""Sprint 7 tests: Admin governance, BI CSV export, anomalies, and Institution workspace (US-036..US-039)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.admin import router as admin_router
from app.api.institution import router as institution_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.admin_partner import AnomalyAlert, InstitutionProfile, InstitutionReceipt
from app.models.enums import UserRole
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


class Sprint7FakeSession:
    def __init__(self, state: dict):
        self.state = state

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for k, v in params.items():
                if "email" in k and isinstance(v, str):
                    return FakeResult(single=self.state["users_by_email"].get(v.lower()))
                if isinstance(v, UUID) and v in self.state["users_by_id"]:
                    return FakeResult(single=self.state["users_by_id"][v])
            return FakeResult(items=list(self.state["users_by_id"].values()))

        if "FROM institutions" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            match = next((i for i in self.state["institutions"] if i.user_id == uid), None)
            return FakeResult(single=match)

        if "FROM institution_receipts" in sql:
            iid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[r for r in self.state["receipts"] if r.institution_id == iid])

        if "FROM anomalies_zakat" in sql:
            aid = next((v for v in params.values() if isinstance(v, UUID)), None)
            if aid is not None and "anomalies_zakat.id =" in sql:
                match = next((a for a in self.state["anomalies"] if a.id == aid), None)
                return FakeResult(single=match)
            return FakeResult(items=self.state["anomalies"])

        if "FROM calculs_zakat" in sql:
            return FakeResult(items=self.state["calcs"])

        if "FROM repartitions_asnaf" in sql:
            return FakeResult(items=self.state["allocations"])

        if "FROM actifs" in sql:
            return FakeResult(items=[])

        return FakeResult()

    def add(self, obj):
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, User):
            obj.date_creation = now
            obj.date_mise_a_jour = now
            self.state["users_by_email"][obj.email.lower()] = obj
            self.state["users_by_id"][obj.id] = obj
        elif isinstance(obj, InstitutionProfile):
            obj.created_at = now
            self.state["institutions"].append(obj)
        elif isinstance(obj, InstitutionReceipt):
            obj.created_at = now
            self.state["receipts"].append(obj)
        elif isinstance(obj, AnomalyAlert):
            obj.created_at = now
            self.state["anomalies"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None


@pytest.mark.asyncio
async def test_admin_rbac_users_rules_bi_anomalies_and_institution():
    admin_user = User(
        id=uuid4(),
        nom="Admin",
        email="admin@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    normal_user = User(
        id=uuid4(),
        nom="Normal",
        email="user@example.com",
        password_hash=hash_password("UserPass1"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    anomaly = AnomalyAlert(
        id=uuid4(),
        utilisateur_id=None,
        categorie_anomalie="high_gold_weight",
        severite="warn",
        description="Poids élevé à vérifier",
        statut="pending",
        created_at=datetime.now(UTC),
    )
    state = {
        "users_by_email": {admin_user.email: admin_user, normal_user.email: normal_user},
        "users_by_id": {admin_user.id: admin_user, normal_user.id: normal_user},
        "institutions": [],
        "receipts": [],
        "anomalies": [anomaly],
        "calcs": [],
        "allocations": [],
    }

    app = FastAPI()
    app.include_router(admin_router)
    app.include_router(institution_router)

    async def override_db():
        yield Sprint7FakeSession(state)

    app.dependency_overrides[get_db] = override_db

    admin_headers = {"Authorization": f"Bearer {create_access_token(admin_user.id, 'admin')}"}
    user_headers = {"Authorization": f"Bearer {create_access_token(normal_user.id, 'user')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Non-admin is forbidden on /admin/*
        denied = await client.get("/admin/users", headers=user_headers)
        assert denied.status_code == 403

        # 2. Admin lists users (no financial fields)
        users_res = await client.get("/admin/users", headers=admin_headers)
        assert users_res.status_code == 200
        assert len(users_res.json()) == 2
        assert "montant" not in users_res.text

        # 3. Admin toggles user status
        toggled = await client.patch(
            f"/admin/users/{normal_user.id}/status",
            headers=admin_headers,
            json={"is_active": False},
        )
        assert toggled.status_code == 200
        assert toggled.json()["is_active"] is False

        # 4. Admin inspects rule profiles
        rules = await client.get("/admin/rules", headers=admin_headers)
        assert rules.status_code == 200
        assert any(r["country_code"] == "TN" for r in rules.json())

        # 5. Admin dashboard + CSV export
        dash = await client.get("/admin/dashboard", headers=admin_headers)
        assert dash.status_code == 200
        csv_res = await client.get("/admin/dashboard/export.csv", headers=admin_headers)
        assert csv_res.status_code == 200
        assert "active_users" in csv_res.text

        # 6. Admin reviews anomaly manually
        anom = await client.get("/admin/anomalies", headers=admin_headers)
        assert anom.status_code == 200
        assert len(anom.json()["anomalies"]) == 1
        rev = await client.patch(
            f"/admin/anomalies/{anomaly.id}",
            headers=admin_headers,
            json={"statut": "validated"},
        )
        assert rev.status_code == 200
        assert rev.json()["statut"] == "validated"

        # 7. Admin creates partner institution account + institution records receipt
        inst_res = await client.post(
            "/admin/institutions",
            headers=admin_headers,
            json={
                "nom_institution": "Association Zakat Tunis",
                "email": "partner@example.com",
                "password": "PartnerPass1",
                "pays_iso": "TN",
                "agrement_ref": "AGR-2026-01",
            },
        )
        assert inst_res.status_code == 201
        inst_uid = UUID(inst_res.json()["user_id"])
        inst_headers = {"Authorization": f"Bearer {create_access_token(inst_uid, 'institution')}"}

        rec = await client.post(
            "/institution/receipts",
            headers=inst_headers,
            json={"asnaf_id": 1, "montant": "1500.000", "devise": "TND", "reference": "REC-01"},
        )
        assert rec.status_code == 201

        summary = await client.get("/institution/summary", headers=inst_headers)
        assert summary.status_code == 200
        assert Decimal(summary.json()["total_received"]) == Decimal("1500.000")
