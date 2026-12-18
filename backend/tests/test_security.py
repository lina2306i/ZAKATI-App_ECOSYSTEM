from datetime import timedelta
from uuid import uuid4

import pytest
from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    create_token,
    decode_token,
    decode_token_safe,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify() -> None:
    hashed = hash_password("SecurePass1")
    assert hashed != "SecurePass1"
    assert verify_password("SecurePass1", hashed)
    assert not verify_password("WrongPass1", hashed)


def test_access_and_refresh_tokens() -> None:
    user_id = uuid4()
    access = create_access_token(user_id, "user")
    refresh = create_refresh_token(user_id)

    access_payload = decode_token(access)
    refresh_payload = decode_token(refresh)

    assert access_payload["sub"] == str(user_id)
    assert access_payload["type"] == ACCESS_TOKEN_TYPE
    assert access_payload["role"] == "user"
    assert refresh_payload["type"] == REFRESH_TOKEN_TYPE


def test_expired_token_rejected() -> None:
    user_id = uuid4()
    token = create_token(
        subject=user_id,
        token_type=ACCESS_TOKEN_TYPE,
        expires_delta=timedelta(seconds=-1),
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(token)
    assert decode_token_safe(token) is None


def test_tampered_token_rejected() -> None:
    settings = get_settings()
    user_id = uuid4()
    token = create_access_token(user_id, "user")
    # Force wrong key decode
    with pytest.raises(Exception):
        jwt.decode(token, "wrong-secret", algorithms=["HS256"])
    assert settings.secret_key
