import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class StudentPortalCodeCipherError(Exception):
    pass


@lru_cache
def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.student_portal_code_encryption_key.strip()
    if not key:
        # Dev/test fallback derived from JWT secret; production should set a dedicated key.
        digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest).decode("utf-8")
    try:
        return Fernet(key.encode("utf-8") if isinstance(key, str) else key)
    except Exception as exc:
        raise StudentPortalCodeCipherError("Invalid student portal code encryption key.") from exc


def encrypt_access_id(access_id: str) -> str:
    return _fernet().encrypt(access_id.encode("utf-8")).decode("utf-8")


def decrypt_access_id(value: str) -> str | None:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return None
