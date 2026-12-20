"""Sprint 8 tests: Partner sharing (US-040), Partner API keys (US-041), Encrypted upload (US-042), OCR 20-doc benchmark (US-043), Validate & import (US-044)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.documents import router as documents_router
from app.api.partner import router as partner_router
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.admin_partner import InstitutionProfile
from app.models.asnaf import RepartitionAsnaf
from app.models.calculation import CalculZakat
from app.models.enums import UserRole
from app.models.finance import RevenuDepense
from app.models.sprint8 import PartnerApiKey, UploadedDocument, ZakatShare
from app.models.user import User
from app.services.ocr_service import extract_receipt_fields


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


class Sprint8FakeSession:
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

        if "FROM institutions" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            if uid is not None:
                m = next(
                    (i for i in self.state["institutions"] if i.id == uid or i.user_id == uid),
                    None,
                )
                return FakeResult(single=m)
            return FakeResult(items=self.state["institutions"])

        if "FROM calculs_zakat" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuids) >= 2:
                cid, uid = uuids[0], uuids[1]
                m = next((c for c in self.state["calcs"] if c.id == cid and c.utilisateur_id == uid), None)
                return FakeResult(single=m)
            return FakeResult(single=None)

        if "FROM repartitions_asnaf" in sql:
            cid = next((v for v in params.values() if isinstance(v, UUID)), None)
            return FakeResult(items=[r for r in self.state["reps"] if r.calcul_id == cid])

        if "FROM zakat_shares" in sql:
            uid = next((v for v in params.values() if isinstance(v, UUID)), None)
            if "zakat_shares.id =" in sql:
                uuids = [v for v in params.values() if isinstance(v, UUID)]
                sid, target_uid = uuids[0], uuids[1]
                m = next((s for s in self.state["shares"] if s.id == sid and s.utilisateur_id == target_uid), None)
                return FakeResult(single=m)
            if "zakat_shares.institution_id =" in sql:
                return FakeResult(
                    items=[s for s in self.state["shares"] if s.institution_id == uid and s.statut == "shared"]
                )
            return FakeResult(items=[s for s in self.state["shares"] if s.utilisateur_id == uid])

        if "FROM partner_api_keys" in sql:
            if "key_hash =" in sql:
                kh = next((v for v in params.values() if isinstance(v, str) and len(v) == 64), None)
                m = next((k for k in self.state["api_keys"] if k.key_hash == kh and k.is_active), None)
                return FakeResult(single=m)
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuids) >= 2:
                kid, iid = uuids[0], uuids[1]
                m = next((k for k in self.state["api_keys"] if k.id == kid and k.institution_id == iid), None)
                return FakeResult(single=m)
            iid = uuids[0] if uuids else None
            return FakeResult(items=[k for k in self.state["api_keys"] if k.institution_id == iid])

        if "FROM uploaded_documents" in sql:
            uuids = [v for v in params.values() if isinstance(v, UUID)]
            if len(uuids) >= 2:
                did, uid = uuids[0], uuids[1]
                m = next((d for d in self.state["docs"] if d.id == did and d.utilisateur_id == uid), None)
                return FakeResult(single=m)
            uid = uuids[0] if uuids else None
            return FakeResult(items=[d for d in self.state["docs"] if d.utilisateur_id == uid])

        return FakeResult()

    def add(self, obj):
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if isinstance(obj, ZakatShare):
            obj.created_at = now
            self.state["shares"].append(obj)
        elif isinstance(obj, PartnerApiKey):
            obj.created_at = now
            self.state["api_keys"].append(obj)
        elif isinstance(obj, UploadedDocument):
            obj.created_at = now
            self.state["docs"].append(obj)
        elif isinstance(obj, RevenuDepense):
            obj.date_creation = now
            self.state["fluxes"].append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None

    async def delete(self, obj):
        if isinstance(obj, UploadedDocument):
            self.state["docs"][:] = [d for d in self.state["docs"] if d.id != obj.id]


def test_ocr_20_documents_benchmark():
    """US-043: Measure OCR extraction success rate across 20 French & Arabic receipts."""
    samples = [
        ("carrefour_1.txt", "Carrefour Market\nDate: 2026-12-01\nTotal: 145.500 TND", "145.500", "alimentation"),
        ("pharmacie_2.txt", "Commercant: Pharmacie Centrale\n2026-12-02\nMontant: 42.300 DT", "42.300", "sante"),
        ("loyer_3.txt", "Quittance Loyer\n05/12/2026\nTotal: 850.000 TND", "850.000", "loyer"),
        ("bolt_4.txt", "Bolt Transport\n2026-12-06\nNet a payer: 18.750 TND", "18.750", "transport"),
        ("librairie_5.txt", "Librairie Education\n2026-12-07\nTotal: 65.000 TND", "65.000", "education"),
        ("monoprix_6.txt", "Monoprix Tunis\n2026-12-08\nTTC: 210.400 TND", "210.400", "alimentation"),
        ("ar_food_7.txt", "المتجر: مغازة عزيزة\n2026-12-09\nالمبلغ: 92.250 د.ت", "92.250", "alimentation"),
        ("ar_med_8.txt", "صيدلية الشفاء\n2026-12-10\nالإجمالي: 38.000 د.ت", "38.000", "sante"),
        ("ar_rent_9.txt", "إيصال كراء\n2026-12-11\nالمجموع: 700.000 دينار", "700.000", "loyer"),
        ("ar_trans_10.txt", "نقل سريع\n2026-12-12\nالمبلغ: 15.500 د.ت", "15.500", "transport"),
        ("taxi_11.txt", "Taxi Course\n13/12/2026\nTotal: 12.800 TND", "12.800", "transport"),
        ("clinique_12.txt", "Clinique El Amen\n14/12/2026\nMontant: 320.000 TND", "320.000", "sante"),
        ("univ_13.txt", "Université Privée\n2026-12-15\nTotal: 1200.000 TND", "1200.000", "education"),
        ("aziza_14.txt", "Aziza Supermarché\n2026-12-16\nTTC: 54.120 TND", "54.120", "alimentation"),
        ("bail_15.txt", "Contrat Bail Appartement\n2026-12-17\nTotal: 950.000 TND", "950.000", "loyer"),
        ("sncft_16.txt", "SNCFT Billet\n2026-12-18\nMontant: 24.500 TND", "24.500", "transport"),
        ("ecole_17.txt", "École Primaire\n2026-12-19\nTotal: 180.000 TND", "180.000", "education"),
        ("mg_18.txt", "MG Magasin\n2026-12-20\nTotal: 78.900 TND", "78.900", "alimentation"),
        ("medecin_19.txt", "Cabinet Médecin\n2026-12-20\nMontant: 70.000 TND", "70.000", "sante"),
        ("ar_edu_20.txt", "مدرسة النجاح\n2026-12-20\nالمبلغ: 150.000 د.ت", "150.000", "education"),
    ]
    passed = 0
    for fname, body, expected_amt, expected_cat in samples:
        res = extract_receipt_fields(body.encode("utf-8"), fname)
        if res["montant"] == expected_amt and res["suggested_category"] == expected_cat:
            passed += 1
    assert passed >= 19  # >= 95% success rate on 20-document benchmark


@pytest.mark.asyncio
async def test_partner_sharing_api_keys_and_ocr_workflow():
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
    inst_user = User(
        id=uuid4(),
        nom="Assoc Zakat",
        email="inst@example.com",
        password_hash=hash_password("InstPass1"),
        role=UserRole.INSTITUTION,
        pays_residence="TN",
        devise_preferee="TND",
        consentement_rgpd=True,
        date_consentement=datetime.now(UTC),
        is_active=True,
        date_creation=datetime.now(UTC),
        date_mise_a_jour=datetime.now(UTC),
    )
    inst = InstitutionProfile(
        id=uuid4(),
        user_id=inst_user.id,
        nom_institution="Association Zakat Tunis",
        pays_iso="TN",
        agrement_ref="AGR-01",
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
    rep = RepartitionAsnaf(
        id=uuid4(),
        calcul_id=calc.id,
        asnaf_id=1,
        pourcentage_attribue=Decimal("100.00"),
        montant_alloue=Decimal("1010.863"),
    )
    state = {
        "users": {user.id: user, inst_user.id: inst_user},
        "institutions": [inst],
        "calcs": [calc],
        "reps": [rep],
        "shares": [],
        "api_keys": [],
        "docs": [],
        "fluxes": [],
    }

    app = FastAPI()
    app.include_router(partner_router)
    app.include_router(documents_router)

    async def override_db():
        yield Sprint8FakeSession(state)

    app.dependency_overrides[get_db] = override_db
    user_headers = {"Authorization": f"Bearer {create_access_token(user.id, 'user')}"}
    inst_headers = {"Authorization": f"Bearer {create_access_token(inst_user.id, 'institution')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Partner sharing requires explicit consent
        no_consent = await client.post(
            "/partner/shares",
            headers=user_headers,
            json={"institution_id": str(inst.id), "calcul_id": str(calc.id), "consentement_explicite": False},
        )
        assert no_consent.status_code == 400

        shared = await client.post(
            "/partner/shares",
            headers=user_headers,
            json={"institution_id": str(inst.id), "calcul_id": str(calc.id), "consentement_explicite": True},
        )
        assert shared.status_code == 201
        share_id = shared.json()["id"]

        # 2. Institution generates API key and fetches aggregated read-only export
        key_res = await client.post("/partner/api-keys", headers=inst_headers, json={"label": "ERP"})
        assert key_res.status_code == 201
        raw_key = key_res.json()["api_key"]
        key_id = key_res.json()["id"]

        agg = await client.get("/partner/v1/aggregated", headers={"X-Partner-API-Key": raw_key})
        assert agg.status_code == 200
        assert Decimal(agg.json()["total_shared_zakat"]) == Decimal("1010.863")

        # Revoke API key -> 401
        del_res = await client.delete(f"/partner/api-keys/{key_id}", headers=inst_headers)
        assert del_res.status_code == 200, del_res.text
        denied_agg = await client.get("/partner/v1/aggregated", headers={"X-Partner-API-Key": raw_key})
        assert denied_agg.status_code == 401

        # Revoke user share
        rev = await client.post(f"/partner/shares/{share_id}/revoke", headers=user_headers)
        assert rev.status_code == 200
        assert rev.json()["statut"] == "revoked"

        # 3. Upload encrypted receipt -> OCR extract -> explicit validation before import
        bad_fmt = await client.post(
            "/documents/upload",
            headers=user_headers,
            files={"file": ("script.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_fmt.status_code == 400

        up = await client.post(
            "/documents/upload",
            headers=user_headers,
            files={"file": ("carrefour.pdf", b"Carrefour\n2026-12-20\nTotal: 125.500 TND", "application/pdf")},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]
        assert b"Carrefour" not in state["docs"][0].encrypted_blob  # encrypted at rest

        ext = await client.post(f"/documents/{doc_id}/extract", headers=user_headers)
        assert ext.status_code == 200
        assert ext.json()["extracted_data"]["montant"] == "125.500"
        assert len(state["fluxes"]) == 0  # nothing saved before validation

        val = await client.post(
            f"/documents/{doc_id}/validate",
            headers=user_headers,
            json={
                "type_flux": "depense",
                "categorie": "alimentation",
                "montant": "125.500",
                "date_operation": "2026-12-20",
                "notes": "Carrefour",
            },
        )
        assert val.status_code == 201
        assert len(state["fluxes"]) == 1

        # Delete document
        deleted = await client.delete(f"/documents/{doc_id}", headers=user_headers)
        assert deleted.status_code == 204
