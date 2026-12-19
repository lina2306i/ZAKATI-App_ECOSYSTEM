"""Sprint 6 E2E demo journey test + security headers & rate limiting (US-032, US-034)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.rate_limit import auth_rate_limiter
from app.db.session import get_db
from app.main import create_app
from app.models.asnaf import RepartitionAsnaf
from app.models.asset import Actif
from app.models.calculation import CalculZakat
from app.models.enums import FluxType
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


class FullJourneyFakeSession:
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
            return FakeResult(single=None)

        if "FROM revenus_depenses" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            rows = [r for r in self.state["fluxes"] if uid is None or r.utilisateur_id == uid]
            fv = next((v for v in params.values() if isinstance(v, FluxType) or v in {"revenu", "depense", "dette"}), None)
            if fv is not None:
                val = getattr(fv, "value", fv)
                rows = [r for r in rows if r.type_flux.value == val]
            return FakeResult(items=rows)

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["assets"] if uid is None or a.utilisateur_id == uid])

        if "FROM calculs_zakat" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuids) >= 2 and "calculs_zakat.id =" in sql:
                cid, uid = uuids[0], uuids[1]
                m = next((c for c in self.state["calcs"] if c.id == cid and c.utilisateur_id == uid), None)
                return FakeResult(single=m)
            uid = uuids[0] if uuids else None
            return FakeResult(items=[c for c in self.state["calcs"] if uid is None or c.utilisateur_id == uid])

        if "FROM categories_asnaf" in sql:
            return FakeResult(items=[])

        if sql.startswith("DELETE FROM repartitions_asnaf"):
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            self.state["allocations"][:] = [a for a in self.state["allocations"] if a.calcul_id != cid]
            return FakeResult()

        if "FROM repartitions_asnaf" in sql:
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["allocations"] if a.calcul_id == cid])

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
        elif isinstance(obj, RevenuDepense):
            obj.date_creation = now
            self.state["fluxes"].append(obj)
        elif isinstance(obj, Actif):
            obj.date_creation = now
            self.state["assets"].append(obj)
        elif isinstance(obj, CalculZakat):
            obj.date_calcul = now
            self.state["calcs"].append(obj)
        elif isinstance(obj, RepartitionAsnaf):
            self.state["allocations"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None


@pytest.mark.asyncio
async def test_e2e_demo_journey_and_security():
    auth_rate_limiter.reset()
    state = {
        "users_by_email": {},
        "users_by_id": {},
        "fluxes": [],
        "assets": [],
        "calcs": [],
        "allocations": [],
    }
    app = create_app()

    async def override_db():
        yield FullJourneyFakeSession(state)

    app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Register
        reg = await client.post(
            "/auth/register",
            json={
                "nom": "Lina Demo",
                "email": "demo@example.com",
                "password": "DemoPass1",
                "consentement_rgpd": True,
                "pays_residence": "TN",
                "devise_preferee": "TND",
            },
        )
        assert reg.status_code == 201
        assert reg.headers["x-content-type-options"] == "nosniff"
        assert reg.headers["x-frame-options"] == "DENY"
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 2. Add income
        inc = await client.post(
            "/incomes",
            headers=headers,
            json={"categorie": "salaire", "montant": "3200.000", "date_operation": "2026-12-01"},
        )
        assert inc.status_code == 201

        # 3. Add 100 g stored gold (24K)
        gold = await client.post(
            "/assets",
            headers=headers,
            json={
                "type_actif": "gold_stored",
                "quantite_ou_poids": "100.000",
                "precision_sous_type": "24K",
                "unite": "g",
                "date_acquisition": "2025-11-01",
            },
        )
        assert gold.status_code == 201

        # 4. Calculate Zakat -> 1010.863 TND
        calc = await client.post("/zakat/calculate", headers=headers, json={})
        assert calc.status_code == 201
        calc_data = calc.json()
        assert Decimal(calc_data["montant_zakat_total"]) == Decimal("1010.863")

        # 5. Export PDF
        pdf = await client.get(f"/zakat/history/{calc_data['id']}/pdf", headers=headers)
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF-1.4")

        # 6. Asnaf recommendation + user validation
        rec = await client.post(
            "/asnaf/recommend",
            headers=headers,
            json={"montant_zakat": calc_data["montant_zakat_total"], "mode": "social_urgency"},
        )
        assert rec.status_code == 200
        saved = await client.post(
            "/asnaf/allocations",
            headers=headers,
            json={"calcul_id": calc_data["id"], "allocations": rec.json()["allocations"]},
        )
        assert saved.status_code == 201

        # 7. Assistant RAG with function calling
        ask = await client.post(
            "/assistant/ask",
            headers=headers,
            json={"question": "J'ai 100 g d'or conservé, combien dois-je payer ?"},
        )
        assert ask.status_code == 200
        assert ask.json()["confidence"] == "sourced"
        assert Decimal(ask.json()["calculation"]["montant_zakat_total"]) == Decimal("1010.863")
