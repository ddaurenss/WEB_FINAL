"""Password hashing and signed access tokens."""
from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from config import settings

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not-a-real-password")
ALGORITHM = "HS256"
ISSUER = "course-catalog-api"

def create_access_token(user_id: int, session_id: str) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iss": ISSUER, "iat": now,
              "sid": session_id, "type": "access",
              "exp": now + timedelta(minutes=settings.access_token_minutes)}
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)

def read_access_token(token: str) -> tuple[int, str]:
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["sub", "iss", "iat", "exp", "sid", "type"]},
    )
    try:
        if claims["type"] != "access" or not isinstance(claims["sid"], str):
            raise jwt.InvalidTokenError("token is not an access token")
        return int(claims["sub"]), claims["sid"]
    except (KeyError, ValueError, TypeError):
        raise jwt.InvalidTokenError("user or session id is not valid") from None
