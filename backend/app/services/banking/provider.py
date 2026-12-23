"""Abstract BankingProvider interface and deterministic MockBankingProvider (US-050, US-051)."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ProviderAccount:
    external_id: str
    name: str
    account_type: str  # checking | savings | loan
    currency: str
    balance: Decimal


@dataclass(frozen=True)
class ProviderTransaction:
    external_id: str
    account_external_id: str
    tx_date: date
    merchant: str
    amount: Decimal
    currency: str
    direction: str  # credit | debit
    status: str  # pending | posted


@dataclass(frozen=True)
class ProviderLinkTokens:
    access_token: str
    refresh_token: str
    status: str = "active"


class BankingProvider(Protocol):
    name: str
    mode: str

    def link(self, institution_name: str, simulate_status: str = "active") -> ProviderLinkTokens: ...

    def fetch_accounts(self, access_token: str) -> list[ProviderAccount]: ...

    def fetch_transactions(self, access_token: str) -> list[ProviderTransaction]: ...


class MockBankingProvider:
    """Deterministic sandbox/mock provider for local dev, CI, and PFA demo."""

    name = "mock"
    mode = "mock"

    def link(self, institution_name: str, simulate_status: str = "active") -> ProviderLinkTokens:
        slug = institution_name.lower().replace(" ", "_")[:20]
        return ProviderLinkTokens(
            access_token=f"mock_acc_{slug}_secret_token",
            refresh_token=f"mock_ref_{slug}_secret_token",
            status=simulate_status,
        )

    def fetch_accounts(self, access_token: str) -> list[ProviderAccount]:
        return [
            ProviderAccount(
                external_id="mock_acc_checking_01",
                name="Compte Courant Principal",
                account_type="checking",
                currency="TND",
                balance=Decimal("12450.000"),
            ),
            ProviderAccount(
                external_id="mock_acc_savings_02",
                name="Compte Épargne Zakat",
                account_type="savings",
                currency="TND",
                balance=Decimal("28500.000"),
            ),
            ProviderAccount(
                external_id="mock_acc_loan_03",
                name="Crédit Court Terme",
                account_type="loan",
                currency="TND",
                balance=Decimal("3200.000"),
            ),
        ]

    def fetch_transactions(self, access_token: str) -> list[ProviderTransaction]:
        today = date.today()
        return [
            ProviderTransaction(
                external_id="mock_tx_001",
                account_external_id="mock_acc_checking_01",
                tx_date=today - timedelta(days=5),
                merchant="Virement Salaire Mensuel",
                amount=Decimal("3200.000"),
                currency="TND",
                direction="credit",
                status="posted",
            ),
            ProviderTransaction(
                external_id="mock_tx_002",
                account_external_id="mock_acc_checking_01",
                tx_date=today - timedelta(days=4),
                merchant="Carrefour Market Tunis",
                amount=Decimal("145.500"),
                currency="TND",
                direction="debit",
                status="posted",
            ),
            ProviderTransaction(
                external_id="mock_tx_003",
                account_external_id="mock_acc_checking_01",
                tx_date=today - timedelta(days=2),
                merchant="Loyer Appartement",
                amount=Decimal("850.000"),
                currency="TND",
                direction="debit",
                status="posted",
            ),
            ProviderTransaction(
                external_id="mock_tx_004",
                account_external_id="mock_acc_checking_01",
                tx_date=today - timedelta(days=1),
                merchant="Pharmacie Centrale",
                amount=Decimal("48.200"),
                currency="TND",
                direction="debit",
                status="pending",
            ),
        ]
