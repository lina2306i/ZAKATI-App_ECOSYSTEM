"""Symmetric encryption at rest for uploaded receipts and statements (US-042)."""

import base64
import hashlib

from cryptography.fernet import Fernet

from app.core.config import get_settings


def _get_fernet() -> Fernet:
    secret = get_settings().secret_key.encode("utf-8")
    digest = hashlib.sha256(secret).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_document_bytes(raw: bytes) -> bytes:
    return _get_fernet().encrypt(raw)


def decrypt_document_bytes(token: bytes) -> bytes:
    return _get_fernet().decrypt(token)
