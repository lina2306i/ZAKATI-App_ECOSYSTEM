"""Tests for Sprint 8-9-10 global fix: OCR JSONB sanitization, binary needs_review, CORS on 500, currency mismatch, and Telegram token strip."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import create_app
from app.models import (
    Actif,
    BankAccount,
    BankTransaction,
    JournalAudit,
    RevenuDepense,
    UploadedDocument,
    User,
)
from app.models.enums import UserRole
from app.services.ocr_service import extract_receipt_fields, sanitize_json_value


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


class FixSprintFakeSession:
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

        if "FROM uploaded_documents" in sql:
            uuids = [v for v in params.values() if isinstance(v, (UUID, str))]
            if "uploaded_documents.id" in where_sql and len(uuids) >= 2:
                did, uid = uuids[0], uuids[1]
                for d in self.state["docs"]:
                    if str(d.id) == str(did) and str(d.utilisateur_id) == str(uid):
                        return FakeResult(single=d)
                return FakeResult(single=None)
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[d for d in self.state["docs"] if d.utilisateur_id == uid])

        if "FROM revenus_depenses" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[r for r in self.state["fluxes"] if r.utilisateur_id == uid])

        if "FROM bank_accounts" in sql:
            uuids = [v for v in params.values() if isinstance(v, (UUID, str))]
            if "bank_accounts.id" in where_sql and len(uuids) >= 2:
                aid, uid = uuids[0], uuids[1]
                for a in self.state["accounts"]:
                    if str(a.id) == str(aid) and str(a.utilisateur_id) == str(uid):
                        return FakeResult(single=a)
                return FakeResult(single=None)
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[a for a in self.state["accounts"] if a.utilisateur_id == uid])

        if "FROM bank_transactions" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[t for t in self.state["txs"] if t.utilisateur_id == uid])

        return FakeResult(items=[], single=None)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        now = datetime.now(UTC)
        if isinstance(obj, UploadedDocument):
            obj.created_at = getattr(obj, "created_at", None) or now
            self.state["docs"].append(obj)
        elif isinstance(obj, RevenuDepense):
            self.state["fluxes"].append(obj)
        elif isinstance(obj, Actif):
            self.state["assets"].append(obj)
        elif isinstance(obj, BankTransaction):
            self.state["txs"].append(obj)
        elif isinstance(obj, JournalAudit):
            obj.cree_le = getattr(obj, "cree_le", None) or now
            self.state["audits"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None

    async def delete(self, obj):
        if obj in self.state["docs"]:
            self.state["docs"].remove(obj)


def _make_state():
    u1_id, u2_id = uuid4(), uuid4()
    u1 = User(
        id=u1_id,
        nom="User A",
        email="a@example.com",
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
        email="b@example.com",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.USER,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        is_active=True,
    )
    eur_acc = BankAccount(
        id=uuid4(),
        utilisateur_id=u1_id,
        connection_id=uuid4(),
        external_id="acc_eur_1",
        name="Compte EUR",
        account_type="checking",
        currency="EUR",
        balance=Decimal("100.000"),
        zakat_imported=False,
    )
    return {
        "users": {u1_id: u1, u2_id: u2},
        "u1": u1,
        "u2": u2,
        "docs": [],
        "fluxes": [],
        "assets": [],
        "accounts": [eur_acc],
        "eur_acc": eur_acc,
        "txs": [],
        "audits": [],
    }


def test_sanitizer_strips_nul_and_binary_goes_needs_review():
    dirty = sanitize_json_value({"commercant": "Carrefour\x00\x01\x02", "nested": ["ok\x00"]})
    assert "\x00" not in json.dumps(dirty)
    assert dirty["commercant"] == "Carrefour"
    assert dirty["nested"] == ["ok"]

    # Real binary JPEG header -> needs_review, no JFIF garbage in commercant
    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    res = extract_receipt_fields(jpeg_bytes, "photo.jpg")
    assert res["needs_review"] is True
    assert "JFIF" not in (res["commercant"] or "")
    assert "\x00" not in json.dumps(res)


def test_telegram_token_is_stripped():
    s = Settings(
        _env_file=None,  # type: ignore[call-arg]
        telegram_bot_token="  123456:ABC-DEF  \n",
    )
    assert s.telegram_bot_token == "123456:ABC-DEF"


@pytest.mark.asyncio
async def test_ocr_nul_bytes_binary_and_currency_mismatch_flow():
    state = _make_state()
    app = create_app()

    async def override_get_db():
        yield FixSprintFakeSession(state)

    app.dependency_overrides[get_db] = override_get_db
    u1_jwt = create_access_token(str(state["u1"].id), "user")
    u2_jwt = create_access_token(str(state["u2"].id), "user")
    h1 = {"Authorization": f"Bearer {u1_jwt}"}
    h2 = {"Authorization": f"Bearer {u2_jwt}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Receipt with NUL bytes and EUR currency (mismatch vs TND)
        receipt_bytes = b"Commercant: Carrefour\x00\nDate: 15/11/2026\nTotal TTC: 120.500 EUR\x00"
        up = await client.post(
            "/documents/upload",
            headers=h1,
            files={"file": ("ticket\x00.png", receipt_bytes, "image/png")},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        ex = await client.post(f"/documents/{doc_id}/extract", headers=h1)
        assert ex.status_code == 200
        body = ex.json()
        assert body["status"] == "extracted"
        assert body["currency_mismatch"] is True
        assert body["extracted_data"]["detected_currency"] == "EUR"
        assert body["extracted_data"]["date_operation"] == "2026-11-15"
        assert "\x00" not in json.dumps(body)

        # Isolation: user 2 cannot extract or validate user 1's doc
        assert (await client.post(f"/documents/{doc_id}/extract", headers=h2)).status_code == 404

        # Validate with explicit dated conversion
        val = await client.post(
            f"/documents/{doc_id}/validate",
            headers=h1,
            json={
                "type_flux": "depense",
                "categorie": "alimentation",
                "montant": "120.500",
                "date_operation": "2026-11-15",
                "notes": "Carrefour",
                "detected_currency": "EUR",
                "currency_action": "convert",
                "exchange_rate": "3.400000",
                "rate_date": "2026-11-15",
                "rate_source": "BCT",
            },
        )
        assert val.status_code == 201
        assert val.json()["montant"] == "409.700"
        assert any(a.details.get("source") == "ocr_import" for a in state["audits"])

        # 2. Unreadable binary image -> needs_review (never 500)
        up_bin = await client.post(
            "/documents/upload",
            headers=h1,
            files={"file": ("scan.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00", "image/png")},
        )
        assert up_bin.status_code == 201
        ex_bin = await client.post(f"/documents/{up_bin.json()['id']}/extract", headers=h1)
        assert ex_bin.status_code == 200
        assert ex_bin.json()["status"] == "needs_review"


@pytest.mark.asyncio
async def test_banking_currency_mismatch_and_cors_on_500():
    state = _make_state()
    app = create_app()

    async def override_get_db():
        yield FixSprintFakeSession(state)

    app.dependency_overrides[get_db] = override_get_db

    @app.get("/_test_crash")
    async def _crash():
        raise RuntimeError("boom")

    u1_jwt = create_access_token(str(state["u1"].id), "user")
    h1 = {"Authorization": f"Bearer {u1_jwt}"}

    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        # CORS headers on 500 error
        crash_resp = await client.get("/_test_crash", headers={"Origin": "http://localhost:5173"})
        assert crash_resp.status_code == 500
        assert crash_resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert crash_resp.json()["code"] == "internal_server_error"

        # CSV with EUR currency preserves EUR rather than silently overwriting with TND
        csv_data = "date,merchant,amount,currency,direction\n2026-11-10,AirFrance,250.00,EUR,debit\n"
        csv_resp = await client.post(
            "/banking/statements/import-csv",
            headers=h1,
            files={"file": ("stmt.csv", csv_data.encode("utf-8"), "text/csv")},
        )
        assert csv_resp.status_code == 201
        assert csv_resp.json()["detected_currencies"] == ["EUR"]
        assert csv_resp.json()["currency_mismatches"] == 1
        assert state["txs"][0].currency == "EUR"

        # Bridge EUR account with explicit conversion
        acc_id = state["eur_acc"].id
        br = await client.post(
            f"/banking/accounts/{acc_id}/import-to-zakat",
            headers=h1,
            json={
                "currency_action": "convert",
                "exchange_rate": "3.350000",
                "rate_date": "2026-11-10",
                "rate_source": "BCT",
            },
        )
        assert br.status_code == 201
        assert br.json()["valeur_monetaire"] == "335.000"
        assert br.json()["currency"] == "TND"
        assert any(a.details.get("source") == "banking_zakat_bridge" for a in state["audits"])
