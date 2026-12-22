"""Password hashing and signed access tokens."""
from datetime import UTC, datetime, timedelta

import jwt
from config import settings
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not-a-real-password")
ALGORITHM = "HS256"
ISSUER = "course-catalog-api"

def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iss": ISSUER, "iat": now,
              "type": "access",
              "exp": now + timedelta(minutes=settings.access_token_minutes)}
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)

def read_access_token(token: str) -> int:
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["sub", "iss", "iat", "exp", "type"]},
    )
    try:
        if claims["type"] != "access" or "sid" in claims:
            # Legacy tokens depended on a server-side refresh-session record.
            raise jwt.InvalidTokenError("token is not a current access token")
        return int(claims["sub"])
    except (KeyError, ValueError, TypeError):
        raise jwt.InvalidTokenError("user id is not valid") from None
