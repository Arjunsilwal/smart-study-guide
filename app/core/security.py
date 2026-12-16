from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import get_settings

_password_hash = PasswordHash((BcryptHasher(),))


def _hasher():
    return _password_hash


def hash_password(password: str) -> str:
    return _hasher().hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return _hasher().verify(password, hashed_password)
    except Exception:
        return False


def create_access_token(user_id: int) -> str:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    token = jwt.encode(
        {"sub": str(user_id), "exp": expires},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    if isinstance(token, bytes):
        return token.decode("utf-8")
    return token
