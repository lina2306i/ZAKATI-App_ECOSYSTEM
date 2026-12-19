"""Sprint 5 API tests: Asnaf (US-028, US-029) & RAG Assistant (US-030, US-031)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.asnaf import router as asnaf_router
from app.api.assistant import router as assistant_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.asnaf import RepartitionAsnaf
from app.models.calculation import CalculZakat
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


class Sprint5FakeSession:
    def __init__(self, users: dict[UUID, User], calcs: list[CalculZakat]):
        self.users = users
        self.calcs = calcs
        self.allocations: list[RepartitionAsnaf] = []

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.users:
                    return FakeResult(single=self.users[val])
            return FakeResult(single=None)

        if "FROM categories_asnaf" in sql:
            return FakeResult(items=[])

        if "FROM calculs_zakat" in sql:
            uuid_vals = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuid_vals) >= 2:
                cid, uid = uuid_vals[0], uuid_vals[1]
                match = next((c for c in self.calcs if c.id == cid and c.utilisateur_id == uid), None)
                return FakeResult(single=match)
            return FakeResult(single=None)

        if sql.startswith("DELETE FROM repartitions_asnaf"):
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            self.allocations[:] = [a for a in self.allocations if a.calcul_id != cid]
            return FakeResult()

        if "FROM repartitions_asnaf" in sql:
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.allocations if a.calcul_id == cid])

        return FakeResult()

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, RepartitionAsnaf):
            self.allocations.append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None


@pytest.fixture
def sprint5_app():
    user = User(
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
    calc = CalculZakat(
        id=uuid4(),
        utilisateur_id=user.id,
        code_pays="TN",
        annee_hegire=1448,
        region_etat="Tunis",
        assiette_brute=Decimal("40434.500"),
        deductions_totales=Decimal("0.000"),
        assiette_nette=Decimal("40434.500"),
        taux_applique=Decimal("2.50"),
        montant_zakat_total=Decimal("1010.863"),
        details_calcul={},
        date_calcul=datetime.now(UTC),
    )

    app = FastAPI()
    app.include_router(asnaf_router)
    app.include_router(assistant_router)

    async def override_db():
        yield Sprint5FakeSession({user.id: user}, [calc])

    app.dependency_overrides[get_db] = override_db
    token = create_access_token(user.id, "user")
    return app, token, calc.id


@pytest.mark.asyncio
async def test_asnaf_categories_recommend_and_save(sprint5_app):
    app, token, calc_id = sprint5_app
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cats = await client.get("/asnaf")
        assert cats.status_code == 200
        assert len(cats.json()) == 8

        rec = await client.post(
            "/asnaf/recommend",
            headers=headers,
            json={"montant_zakat": "1000.000", "mode": "social_urgency"},
        )
        assert rec.status_code == 200
        body = rec.json()
        assert body["requires_user_validation"] is True
        assert sum(Decimal(a["pourcentage_attribue"]) for a in body["allocations"]) == Decimal("100.00")

        # Reject invalid sum != 100
        bad = await client.post(
            "/asnaf/allocations",
            headers=headers,
            json={
                "calcul_id": str(calc_id),
                "allocations": [
                    {"asnaf_id": 1, "pourcentage_attribue": "50.00", "montant_alloue": "500.000"}
                ],
            },
        )
        assert bad.status_code == 422

        # Save valid allocation
        saved = await client.post(
            "/asnaf/allocations",
            headers=headers,
            json={"calcul_id": str(calc_id), "allocations": body["allocations"]},
        )
        assert saved.status_code == 201
        assert saved.json()["status"] == "validated_by_user"


@pytest.mark.asyncio
async def test_rag_assistant_sources_and_function_calling(sprint5_app):
    app, token, _calc_id = sprint5_app
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        srcs = await client.get("/assistant/sources", headers=headers)
        assert srcs.status_code == 200
        assert len(srcs.json()["documents"]) >= 4

        # Calculation function-calling question
        calc_q = await client.post(
            "/assistant/ask",
            headers=headers,
            json={"question": "J'ai 100 g d'or conservé, combien dois-je payer ?"},
        )
        assert calc_q.status_code == 200
        data = calc_q.json()
        assert data["confidence"] == "sourced"
        assert data["calculation"] is not None
        assert data["calculation"]["tool_called"] == "zakat_engine.calculate"
        assert Decimal(data["calculation"]["montant_zakat_total"]) == Decimal("1010.863")
        assert len(data["sources"]) >= 1

        # Out-of-scope question
        oos = await client.post(
            "/assistant/ask",
            headers=headers,
            json={"question": "Quelle est la météo à Paris demain ?"},
        )
        assert oos.status_code == 200
        assert oos.json()["confidence"] == "out_of_scope"
