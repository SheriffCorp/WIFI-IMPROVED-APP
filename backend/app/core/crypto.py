import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings

_PREFIX = "enc::"


def _fernet() -> Fernet:
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    if value.startswith(_PREFIX):
        return value
    token = _fernet().encrypt(value.encode("utf-8")).decode("utf-8")
    return f"{_PREFIX}{token}"


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    if not value.startswith(_PREFIX):
        return value  # backwards-compatible with existing plaintext rows
    try:
        raw = value[len(_PREFIX):].encode("utf-8")
        return _fernet().decrypt(raw).decode("utf-8")
    except (InvalidToken, Exception):
        return None
