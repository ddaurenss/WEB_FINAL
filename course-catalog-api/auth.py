"""Authentication and reusable access rules."""
import logging
import threading
import time
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
import services
from db import get_db
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from config import settings
from models import RefreshSession, User
from pydantic import BaseModel, Field
from schemas import RegisterIn, RegistrationOut, Token
from security import DUMMY_HASH, create_access_token, password_hash, read_access_token
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("course_catalog.auth")
_login_attempts: dict[str, list[float]] = {}
_login_lock = threading.Lock()
_login_last_prune = 0.0
REFRESH_TTL = timedelta(days=30)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str | None, Depends(oauth2_scheme)]


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=32, max_length=256)


def issue_session(db: Session, user: User) -> dict:
    session_id = secrets.token_hex(16)
    refresh_token = secrets.token_urlsafe(48)
    now = datetime.now(UTC)
    session = RefreshSession(
        id=session_id,
        user_id=user.id,
        refresh_hash=hashlib.sha256(refresh_token.encode()).hexdigest(),
        expires_at=now + REFRESH_TTL,
    )
    db.add(session)
    db.commit()
    return {
        "access_token": create_access_token(user.id, session_id),
        "refresh_token": refresh_token,
        "expires_in": settings.access_token_minutes * 60,
        "refresh_expires_in": int(REFRESH_TTL.total_seconds()),
        "token_type": "bearer",
    }

def unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})

def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.casefold()))
    hashed = user.password_hash if user else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user and valid else None

@router.post("/login", response_model=Token, summary="Log in and issue a short-lived JWT")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, db: SessionDep):
    global _login_last_prune
    email = "".join(char for char in form.username.casefold() if char.isprintable())[:254]
    key = email
    now = time.monotonic()
    with _login_lock:
        if now - _login_last_prune >= 60:
            for old_key, old_attempts in list(_login_attempts.items()):
                fresh = [stamp for stamp in old_attempts if now - stamp < 900]
                if fresh:
                    _login_attempts[old_key] = fresh
                else:
                    _login_attempts.pop(old_key, None)
            _login_last_prune = now
        attempts = [stamp for stamp in _login_attempts.get(key, []) if now - stamp < 900]
        _login_attempts[key] = attempts
        if len(attempts) >= 5:
            logger.warning("login_rate_limited email=%s ip=%s", email,
                           request.client.host if request.client else "unknown")
            raise HTTPException(429, "Too many login attempts", headers={"Retry-After": "900"})
    user = authenticate(db, form.username, form.password)
    if user is None:
        with _login_lock: _login_attempts.setdefault(key, []).append(now)
        logger.warning("login_failed email=%s ip=%s", email,
                       request.client.host if request.client else "unknown")
        raise unauthorized("Invalid e-mail or password")
    with _login_lock: _login_attempts.pop(key, None)
    logger.info("login_succeeded user_id=%s", user.id)
    return issue_session(db, user)

@router.post("/register", status_code=201, response_model=RegistrationOut,
             summary="Register a student and issue a JWT")
def register(data: RegisterIn, db: SessionDep):
    student, user = services.register_student(db, data.name, data.email, password_hash.hash(data.password))
    return {"id": user.id, "email": user.email, "role": user.role, "studentId": student.id,
            **issue_session(db, user)}


@router.post("/refresh", response_model=Token, summary="Renew an access token for an active session")
def refresh(data: RefreshRequest, db: SessionDep):
    token_hash = hashlib.sha256(data.refresh_token.encode()).hexdigest()
    session = db.scalar(select(RefreshSession).where(RefreshSession.refresh_hash == token_hash))
    now = datetime.now(UTC)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise unauthorized("Session expired")
    user = db.get(User, session.user_id)
    if user is None:
        raise unauthorized("Session expired")
    return {
        "access_token": create_access_token(user.id, session.id),
        "refresh_token": data.refresh_token,
        "expires_in": settings.access_token_minutes * 60,
        "refresh_expires_in": max(0, int((session.expires_at - now).total_seconds())),
        "token_type": "bearer",
    }


@router.post("/logout", status_code=204, summary="Revoke the current refresh session")
def logout(data: RefreshRequest, db: SessionDep):
    token_hash = hashlib.sha256(data.refresh_token.encode()).hexdigest()
    session = db.scalar(select(RefreshSession).where(RefreshSession.refresh_hash == token_hash))
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        db.commit()
    return Response(status_code=204)

def get_optional_user(token: TokenDep, db: SessionDep, request: Request) -> User | None:
    if token is None:
        return None
    try:
        user_id, session_id = read_access_token(token)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized("Invalid or expired token") from None
    user = db.scalar(
        select(User).join(RefreshSession, RefreshSession.user_id == User.id).where(
            User.id == user_id,
            RefreshSession.id == session_id,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > datetime.now(UTC),
        )
    )
    if user is None:
        raise unauthorized("Invalid or expired token")
    request.state.user_id = user.id
    return user

def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise unauthorized()
    return user

CurrentUser = Annotated[User, Depends(get_current_user)]

def require_admin(user: User) -> bool:
    if user.role != "admin":
        raise HTTPException(403, "Admin role required")
    return True

def can_access_student(user: User, student_id: int) -> bool:
    return user.role == "admin" or user.student_id == student_id
