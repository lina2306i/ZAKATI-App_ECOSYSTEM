"""Sprint 2 API tests (incomes, expenses, debts, assets) with an in-memory fake store."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.assets import router as assets_router
from app.api.finance import router as finance_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.asset import Actif
from app.models.enums import FluxType, UserRole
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


class Sprint2FakeSession:
    def __init__(self, users: dict[UUID, User], fluxes: list[RevenuDepense], assets: list[Actif]):
        self.users = users
        self.fluxes = fluxes
        self.assets = assets

    async def execute(self, statement):
        compiled = statement.compile()
        sql = str(compiled)
        params = dict(compiled.params or {})

        if "FROM users" in sql:
            for val in params.values():
                try:
                    uid = val if isinstance(val, UUID) else UUID(str(val))
                except (TypeError, ValueError):
                    continue
                if uid in self.users:
                    return FakeResult(single=self.users[uid])
            return FakeResult(single=None)

        if "FROM revenus_depenses" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            rows = list(self.fluxes)
            # Filter by utilisateur_id and/or id
            uuid_vals = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuid_vals) >= 2 and "revenus_depenses.id =" in sql:
                target_id, target_uid = uuid_vals[0], uuid_vals[1]
                flux_val = next((v for v in params.values() if isinstance(v, FluxType) or v in {"revenu", "depense", "dette"}), None)
                match = next(
                    (
                        r
                        for r in rows
                        if r.id == target_id
                        and r.utilisateur_id == target_uid
                        and (flux_val is None or r.type_flux.value == getattr(flux_val, "value", flux_val))
                    ),
                    None,
                )
                return FakeResult(single=match)

            if uid is not None:
                rows = [r for r in rows if r.utilisateur_id == uid]
            flux_val = next((v for v in params.values() if isinstance(v, FluxType) or v in {"revenu", "depense", "dette"}), None)
            if flux_val is not None:
                fv = getattr(flux_val, "value", flux_val)
                rows = [r for r in rows if r.type_flux.value == fv]
            for k, v in params.items():
                if "categorie" in k and isinstance(v, str):
                    rows = [r for r in rows if r.categorie == v]
                if "date_operation" in k and isinstance(v, date):
                    if ">=" in sql:
                        rows = [r for r in rows if r.date_operation >= v]
            rows.sort(key=lambda r: r.date_operation, reverse=True)
            return FakeResult(items=rows)

        if "FROM actifs" in sql:
            uuid_vals = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuid_vals) >= 2 and "actifs.id =" in sql:
                target_id, target_uid = uuid_vals[0], uuid_vals[1]
                match = next((a for a in self.assets if a.id == target_id and a.utilisateur_id == target_uid), None)
                return FakeResult(single=match)
            uid = uuid_vals[0] if uuid_vals else None
            rows = [a for a in self.assets if uid is None or a.utilisateur_id == uid]
            return FakeResult(items=rows)

        return FakeResult()

    def add(self, obj):
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "date_creation", None) is None:
            obj.date_creation = now
        if isinstance(obj, RevenuDepense):
            self.fluxes.append(obj)
        elif isinstance(obj, Actif):
            self.assets.append(obj)

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None

    async def delete(self, obj):
        if isinstance(obj, RevenuDepense):
            self.fluxes[:] = [f for f in self.fluxes if f.id != obj.id]
        elif isinstance(obj, Actif):
            self.assets[:] = [a for a in self.assets if a.id != obj.id]


@pytest.fixture
def sprint2_app():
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
    users = {user1.id: user1, user2.id: user2}
    fluxes: list[RevenuDepense] = []
    assets: list[Actif] = []

    app = FastAPI()
    app.include_router(finance_router)
    app.include_router(assets_router)

    async def override_db():
        yield Sprint2FakeSession(users, fluxes, assets)

    app.dependency_overrides[get_db] = override_db
    token1 = create_access_token(user1.id, "user")
    token2 = create_access_token(user2.id, "user")
    return app, token1, token2


@pytest.mark.asyncio
async def test_incomes_expenses_debts_crud_and_isolation(sprint2_app):
    app, token1, token2 = sprint2_app
    h1 = {"Authorization": f"Bearer {token1}"}
    h2 = {"Authorization": f"Bearer {token2}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Invalid negative income
        bad = await client.post(
            "/incomes",
            headers=h1,
            json={"categorie": "salaire", "montant": "-10", "date_operation": "2026-12-01"},
        )
        assert bad.status_code == 422

        # Create income
        inc = await client.post(
            "/incomes",
            headers=h1,
            json={"categorie": "salaire", "montant": "2500.000", "date_operation": "2026-12-01", "notes": "Décembre"},
        )
        assert inc.status_code == 201
        inc_id = inc.json()["id"]

        # User 2 cannot update or see User 1's income
        isolated = await client.put(f"/incomes/{inc_id}", headers=h2, json={"montant": "100.000"})
        assert isolated.status_code == 404

        # Create two expenses & filter
        await client.post(
            "/expenses",
            headers=h1,
            json={"categorie": "loyer", "montant": "800.000", "est_deductible": True, "date_operation": "2026-12-02"},
        )
        await client.post(
            "/expenses",
            headers=h1,
            json={"categorie": "alimentation", "montant": "350.000", "est_deductible": False, "date_operation": "2026-12-03"},
        )
        loyer_list = await client.get("/expenses?categorie=loyer", headers=h1)
        assert loyer_list.status_code == 200
        assert len(loyer_list.json()) == 1
        assert loyer_list.json()[0]["categorie"] == "loyer"

        # Create debt
        debt = await client.post(
            "/debts",
            headers=h1,
            json={"categorie": "court_terme", "montant": "500.000", "due_within_hawl": True, "date_operation": "2026-12-10", "notes": "Crédit"},
        )
        assert debt.status_code == 201
        assert debt.json()["est_deductible"] is True

        # Delete income
        deleted = await client.delete(f"/incomes/{inc_id}", headers=h1)
        assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_assets_cash_and_gold_pure_conversion(sprint2_app):
    app, token1, _token2 = sprint2_app
    h1 = {"Authorization": f"Bearer {token1}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Cash asset
        cash = await client.post(
            "/assets",
            headers=h1,
            json={"type_actif": "cash", "valeur_monetaire": "5000.000", "unite": "TND", "date_acquisition": "2026-01-01"},
        )
        assert cash.status_code == 201
        assert Decimal(cash.json()["valeur_monetaire"]) == Decimal("5000.000")

        # Gold 18K (100 g -> 75.000 g pure)
        gold18 = await client.post(
            "/assets",
            headers=h1,
            json={
                "type_actif": "gold_stored",
                "quantite_ou_poids": "100.000",
                "precision_sous_type": "18K",
                "unite": "g",
                "date_acquisition": "2025-11-01",
            },
        )
        assert gold18.status_code == 201
        assert Decimal(gold18.json()["poids_pur_grammes"]) == Decimal("75.000")

        # Gold invalid carat > 24
        bad_carat = await client.post(
            "/assets",
            headers=h1,
            json={
                "type_actif": "gold_stored",
                "quantite_ou_poids": "50.000",
                "precision_sous_type": "28K",
                "unite": "g",
            },
        )
        assert bad_carat.status_code == 422

        # Gold negative weight
        bad_weight = await client.post(
            "/assets",
            headers=h1,
            json={
                "type_actif": "gold_worn",
                "quantite_ou_poids": "-5",
                "precision_sous_type": "18K",
                "unite": "g",
                "soumis_uruf": True,
            },
        )
        assert bad_weight.status_code == 422
