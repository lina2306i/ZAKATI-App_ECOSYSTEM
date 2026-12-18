import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest


def test_register_requires_consent() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(
            nom="Lina",
            email="lina@example.com",
            password="SecurePass1",
            consentement_rgpd=False,
        )


def test_register_password_strength() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(
            nom="Lina",
            email="lina@example.com",
            password="short",
            consentement_rgpd=True,
        )
    with pytest.raises(ValidationError):
        RegisterRequest(
            nom="Lina",
            email="lina@example.com",
            password="onlyletters",
            consentement_rgpd=True,
        )


def test_register_ok() -> None:
    payload = RegisterRequest(
        nom="Lina",
        email="lina@example.com",
        password="SecurePass1",
        consentement_rgpd=True,
        pays_residence="tn",
    )
    assert payload.pays_residence == "TN"
    assert payload.consentement_rgpd is True
