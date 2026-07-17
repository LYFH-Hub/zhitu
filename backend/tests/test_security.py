import uuid

import pytest

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_is_salted_and_verifiable() -> None:
    first = hash_password("a-strong-password")
    second = hash_password("a-strong-password")
    assert first != second
    assert verify_password("a-strong-password", first)
    assert not verify_password("wrong-password", first)


def test_signed_token_detects_tampering() -> None:
    settings = Settings(_env_file=None, auth_secret_key="unit-test-secret")
    user_id = uuid.uuid4()
    token = create_access_token(user_id, settings)
    assert decode_access_token(token, settings) == user_id
    with pytest.raises(AppError):
        decode_access_token(f"{token}changed", settings)
