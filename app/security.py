import hashlib
import hmac
import os
import secrets
from base64 import urlsafe_b64encode
from datetime import datetime, timedelta, timezone

import jwt
from jwt import InvalidTokenError

from .config import settings


ALGORITHM = "HS256"
PBKDF2_ITERATIONS = 100_000


def hash_password(password: str) -> str:
    salt = urlsafe_b64encode(secrets.token_bytes(16)).decode("utf-8")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"{PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        iterations_str, salt, digest_hex = hashed_password.split("$", 2)
        iterations = int(iterations_str)
    except ValueError:
        return False

    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return hmac.compare_digest(digest.hex(), digest_hex)


def create_access_token(subject: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": subject, "exp": expires_at}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except InvalidTokenError:
        return None
    return payload.get("sub")
