"""Point 2 — never silently store/sum foreign amounts as TND."""

from decimal import Decimal
from types import SimpleNamespace

from app.services.banking.sync_service import bridge_account_to_zakat
from app.zakat_engine import calculate
from app.zakat_engine.rules_loader import load_rule_profile
from pathlib import Path


RULES = Path(__file__).resolve().parents[1] / "rules" / "tunisia.json"


class _FakeDB:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None


def test_banking_keep_original_stores_currency_and_marks_unconverted():
    """EUR balance must keep currency=EUR and not be treated as TND totals."""
    import asyncio

    db = _FakeDB()
    user = SimpleNamespace(id="u1", devise_preferee="TND")
    account = SimpleNamespace(
        id="a1",
        name="Compte EUR",
        currency="EUR",
        balance=Decimal("100.000"),
        account_type="bank",
        zakat_imported=False,
    )

    import app.services.banking.sync_service as sync

    async def _noop_audit(*args, **kwargs):
        return None

    orig_audit = sync.write_audit
    sync.write_audit = _noop_audit  # type: ignore

    async def _run():
        return await bridge_account_to_zakat(
            db, user, account, currency_action="keep_original"
        )

    try:
        result = asyncio.run(_run())
    finally:
        sync.write_audit = orig_audit
    assert result["currency"] == "EUR"
    assert result.get("included_in_totals") is False
    asset = db.added[0]
    assert getattr(asset, "unite", None) == "EUR"
    assert getattr(asset, "currency_converted", False) is False


def test_engine_excludes_unconverted_foreign_currency_from_totals():
    tn = load_rule_profile(RULES)
    # Gold only → baseline zakat
    base = calculate(
        {"pays_residence": "TN"},
        [{"type_actif": "gold_stored", "quantite_ou_poids": "100", "precision_sous_type": "24K"}],
        tn,
        manual_gold_price_per_gram="400",
    )
    # Adding EUR cash must NOT inflate TND assiette until converted
    with_eur = calculate(
        {"pays_residence": "TN"},
        [
            {"type_actif": "gold_stored", "quantite_ou_poids": "100", "precision_sous_type": "24K"},
            {
                "type_actif": "bank",
                "valeur_monetaire": "5000",
                "unite": "EUR",
                "currency_converted": False,
            },
        ],
        tn,
        manual_gold_price_per_gram="400",
    )
    assert with_eur.assiette_nette == base.assiette_nette
    assert with_eur.montant_zakat_total == base.montant_zakat_total
