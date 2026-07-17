import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${_encode(salt)}${_encode(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt, expected = encoded.split("$", 5)
        if algorithm != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode(), salt=_decode(salt), n=int(n), r=int(r), p=int(p), dklen=32
        )
        return hmac.compare_digest(digest, _decode(expected))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: uuid.UUID, settings: Settings | None = None) -> str:
    active_settings = settings or get_settings()
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + active_settings.auth_token_expire_hours * 3600,
    }
    body = _encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = hmac.new(
        active_settings.auth_secret.encode(), body.encode(), hashlib.sha256
    ).digest()
    return f"{body}.{_encode(signature)}"


def decode_access_token(token: str, settings: Settings | None = None) -> uuid.UUID:
    active_settings = settings or get_settings()
    try:
        body, encoded_signature = token.split(".", 1)
        expected = hmac.new(
            active_settings.auth_secret.encode(), body.encode(), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(expected, _decode(encoded_signature)):
            raise ValueError
        payload = json.loads(_decode(body))
        if int(payload["exp"]) < int(time.time()):
            raise ValueError
        return uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise AppError("登录状态已失效，请重新登录", code="INVALID_TOKEN", status_code=401) from exc


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
