import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from app.core.config import settings

_PREFIX = "enc::"


class SecretDecryptionError(RuntimeError):
    pass


def _key(value: str) -> bytes:
    try:
        Fernet(value.encode("utf-8"))
        return value.encode("utf-8")
    except (TypeError, ValueError):
        digest = hashlib.sha256(value.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


def _current_fernet() -> Fernet:
    return Fernet(_key(settings.ENCRYPTION_KEY))


def _decrypt_fernet() -> MultiFernet:
    keys = [_key(settings.ENCRYPTION_KEY)]
    if settings.LEGACY_ENCRYPTION_KEY:
        keys.append(_key(settings.LEGACY_ENCRYPTION_KEY))
    else:
        keys.append(_key(settings.SECRET_KEY))
    return MultiFernet([Fernet(key) for key in keys])


def encrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    if value.startswith(_PREFIX):
        return value
    token = _current_fernet().encrypt(value.encode("utf-8")).decode("utf-8")
    return f"{_PREFIX}{token}"


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    if not value.startswith(_PREFIX):
        return value  # backwards-compatible with existing plaintext rows
    try:
        raw = value[len(_PREFIX):].encode("utf-8")
        return _decrypt_fernet().decrypt(raw).decode("utf-8")
    except InvalidToken as exc:
        raise SecretDecryptionError("Stored secret cannot be decrypted with the configured keys") from exc
