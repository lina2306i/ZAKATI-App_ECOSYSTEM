"""Sprint 4 API tests: POST /zakat/calculate and GET /zakat/history (US-022)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.zakat import router as zakat_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.asset import Actif
from app.models.calculation import CalculZakat
from app.models.enums import AssetType, UserRole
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


class Sprint4FakeSession:
    def __init__(self, users: dict[UUID, User], assets: list[Actif], calcs: list[CalculZakat]):
        self.users = users
        self.assets = assets
        self.calcs = calcs

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for val in params.values():
                if isinstance(val, UUID) and val in self.users:
                    return FakeResult(single=self.users[val])
            return FakeResult(single=None)

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.assets if a.utilisateur_id == uid])

        if "FROM revenus_depenses" in sql:
            return FakeResult(items=[])

        if "FROM calculs_zakat" in sql:
            uuid_vals = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuid_vals) >= 2 and "calculs_zakat.id =" in sql:
                cid, uid = uuid_vals[0], uuid_vals[1]
                match = next((c for c in self.calcs if c.id == cid and c.utilisateur_id == uid), None)
                return FakeResult(single=match)
            uid = uuid_vals[0] if uuid_vals else None
            return FakeResult(items=[c for c in self.calcs if c.utilisateur_id == uid])

        return FakeResult()

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, CalculZakat):
            if getattr(obj, "date_calcul", None) is None:
                obj.date_calcul = datetime.now(UTC)
            self.calcs.append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None


@pytest.mark.asyncio
async def test_calculate_and_history_endpoints():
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
    assets = [
        Actif(
            id=uuid4(),
            utilisateur_id=user.id,
            type_actif=AssetType.GOLD_STORED,
            precision_sous_type="24K",
            quantite_ou_poids=Decimal("100.000"),
            unite="g",
            soumis_uruf=False,
            date_creation=datetime.now(UTC),
        )
    ]
    calcs: list[CalculZakat] = []

    app = FastAPI()
    app.include_router(zakat_router)

    async def override_db():
        yield Sprint4FakeSession({user.id: user}, assets, calcs)

    app.dependency_overrides[get_db] = override_db
    token = create_access_token(user.id, "user")
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/zakat/calculate", headers=headers, json={})
        assert res.status_code == 201, res.text
        data = res.json()
        assert Decimal(data["montant_zakat_total"]) == Decimal("1010.863")
        assert data["details_calcul"]["authority"] in {
            "Diwan de l'Ifta — Tunisie",
            "Zakati API · Tunisia",
        }
        assert data["details_calcul"]["legal_disclaimer"]

        hist = await client.get("/zakat/history", headers=headers)
        assert hist.status_code == 200
        assert len(hist.json()) == 1

        calc_id = data["id"]
        pdf = await client.get(f"/zakat/history/{calc_id}/pdf", headers=headers)
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF-1.4")

        dash = await client.get("/zakat/dashboard/summary", headers=headers)
        assert dash.status_code == 200
        summary = dash.json()
        assert summary["nisab_alert"] == "reached"
        assert Decimal(summary["estimated_zakat_monthly"]) > Decimal("0.000")
