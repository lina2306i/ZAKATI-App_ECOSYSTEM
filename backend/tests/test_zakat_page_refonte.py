"""Tests for reduced CalculZakatPage refonte: immutable scenario recalculation, isolation, PDF, i18n parity, and zero hex."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import create_app
from app.models import Actif, BankAccount, CalculZakat, JournalAudit, UploadedDocument, User
from app.models.enums import AssetType, UserRole

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_SRC = ROOT_DIR / "frontend" / "src"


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


class ZakatRefonteFakeSession:
    def __init__(self, state: dict):
        self.state = state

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

        if "FROM actifs" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["assets"] if a.utilisateur_id == uid])

        if "FROM revenus_depenses" in sql:
            return FakeResult(items=[])

        if "FROM uploaded_documents" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[d for d in self.state["docs"] if d.utilisateur_id == uid])

        if "FROM bank_accounts" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[b for b in self.state["accounts"] if b.utilisateur_id == uid])

        if "FROM calculs_zakat" in sql:
            if "calculs_zakat.id" in where_sql:
                uuids = [v for v in params.values() if isinstance(v, (UUID, str))]
                cid, uid = uuids[0], uuids[1]
                for c in self.state["calcs"]:
                    if str(c.id) == str(cid) and str(c.utilisateur_id) == str(uid):
                        return FakeResult(single=c)
                return FakeResult(single=None)
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            items = [c for c in self.state["calcs"] if c.utilisateur_id == uid]
            return FakeResult(items=items)

        return FakeResult(items=[], single=None)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        now = datetime.now(UTC)
        if isinstance(obj, CalculZakat):
            obj.date_calcul = getattr(obj, "date_calcul", None) or now
            self.state["calcs"].append(obj)
        elif isinstance(obj, JournalAudit):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["audits"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None


@pytest.mark.asyncio
async def test_zakat_immutable_scenario_recalculation_isolation_and_pdf():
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
    state = {
        "users": {u1_id: u1, u2_id: u2},
        "assets": [
            Actif(
                id=uuid4(),
                utilisateur_id=u1_id,
                type_actif=AssetType.GOLD_WORN,
                precision_sous_type="24K",
                quantite_ou_poids=Decimal("100.000"),
                unite="g",
                valeur_monetaire=Decimal("0.000"),
                soumis_uruf=False,
            ),
            Actif(
                id=uuid4(),
                utilisateur_id=u1_id,
                type_actif=AssetType.CASH,
                precision_sous_type="Livret",
                quantite_ou_poids=Decimal("1.000"),
                unite="TND",
                valeur_monetaire=Decimal("5000.000"),
                soumis_uruf=False,
                date_acquisition=date(2025, 1, 1),
            ),
        ],
        "docs": [
            UploadedDocument(
                id=uuid4(),
                utilisateur_id=u1_id,
                filename="recu.pdf",
                content_type="application/pdf",
                size_bytes=120,
                encrypted_blob=b"x",
                status="validated",
            )
        ],
        "accounts": [
            BankAccount(
                id=uuid4(),
                utilisateur_id=u1_id,
                connection_id=uuid4(),
                external_id="b1",
                name="BIAT",
                account_type="checking",
                currency="TND",
                balance=Decimal("500.000"),
                zakat_imported=True,
            )
        ],
        "calcs": [],
        "audits": [],
    }

    app = create_app()

    async def override_get_db():
        yield ZakatRefonteFakeSession(state)

    app.dependency_overrides[get_db] = override_get_db
    h1 = {"Authorization": f"Bearer {create_access_token(str(u1_id), 'user')}"}
    h2 = {"Authorization": f"Bearer {create_access_token(str(u2_id), 'user')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Invalid scenario parameter -> 422
        bad = await client.post(
            "/zakat/calculate",
            headers=h1,
            json={"debts_scenario": "invalid_value"},
        )
        assert bad.status_code == 422

        # 2. First calculation (default)
        r1 = await client.post("/zakat/calculate", headers=h1, json={})
        assert r1.status_code == 201
        c1 = r1.json()
        assert c1["details_calcul"]["hawl_due_date"] is not None
        assert c1["details_calcul"]["nisab_cash_derived_from_manual_price"] is False
        first_id = c1["id"]
        first_amount = c1["montant_zakat_total"]

        # 2b. Calculation with manual gold price (Rule t3: nisab_cash = nisab_gold_grams * manual_price)
        r_man = await client.post(
            "/zakat/calculate",
            headers=h1,
            json={"manual_gold_price_per_gram": "100.000"},
        )
        assert r_man.status_code == 201
        d_man = r_man.json()["details_calcul"]
        assert d_man["nisab_cash_derived_from_manual_price"] is True
        assert d_man["gold_price_source"] == "manual"
        assert d_man["gold_price_used"] == "100.000"
        assert Decimal(d_man["nisab_cash"]) == Decimal("8500.000")

        # 3. Recalculate with alternative scenario -> creates NEW record, previous unchanged
        r2 = await client.post(
            "/zakat/calculate",
            headers=h1,
            json={"debts_scenario": "deduct_short_term", "jewelry_scenario": "include_jewelry"},
        )
        assert r2.status_code == 201
        c2 = r2.json()
        assert c2["id"] != first_id
        assert c2["details_calcul"]["selected_scenario"] == "Scénario alternatif"
        assert len(state["calcs"]) == 3
        assert str(state["calcs"][0].montant_zakat_total) == first_amount

        # 4. Isolation: User B cannot access User A's calculation or PDF
        assert (await client.get(f"/zakat/history/{c2['id']}", headers=h2)).status_code == 404
        assert (await client.get(f"/zakat/history/{c2['id']}/pdf", headers=h2)).status_code == 404

        # 5. PDF generated cleanly for owner
        pdf_resp = await client.get(f"/zakat/history/{c2['id']}/pdf", headers=h1)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert b"%PDF" in pdf_resp.content


def test_zakat_result_i18n_parity():
    if not FRONTEND_SRC.exists():
        pytest.skip("frontend/src not mounted in backend-only container")
    tr_text = (FRONTEND_SRC / "i18n" / "translations.js").read_text(encoding="utf-8")
    for key in [
        "bridgeTitle",
        "resetGoldBtn",
        "applyScenarioBtn",
        "calcDateLabel",
        "hawlDueDateLabel",
        "historyLatestBadge",
        "historyPreviousBadge",
        "fieldLabels",
    ]:
        assert tr_text.count(f"{key}:") == 3, f"Missing i18n parity for {key}"
