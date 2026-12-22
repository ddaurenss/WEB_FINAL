"""Authentication and reusable access rules."""
import logging
import threading
import time
from typing import Annotated

import jwt
import services
from config import settings
from db import get_db
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from models import User
from schemas import RegisterIn, RegistrationOut, Token
from security import DUMMY_HASH, create_access_token, password_hash, read_access_token
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("course_catalog.auth")
_login_attempts: dict[str, list[float]] = {}
_login_lock = threading.Lock()
_login_last_prune = 0.0
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str | None, Depends(oauth2_scheme)]


def issue_session(db: Session, user: User) -> dict:
    """Issue a short-lived access token without storing a server session."""
    return {
        "access_token": create_access_token(user.id),
        "expires_in": settings.access_token_minutes * 60,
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
        # Reserve the attempt before hashing so concurrent requests share the limit.
        attempts.append(now)
    user = authenticate(db, form.username, form.password)
    if user is None:
        logger.warning("login_failed email=%s ip=%s", email,
                       request.client.host if request.client else "unknown")
        raise unauthorized("Invalid e-mail or password")
    with _login_lock:
        remaining = [stamp for stamp in _login_attempts.get(key, []) if stamp > now]
        if remaining:
            _login_attempts[key] = remaining
        else:
            _login_attempts.pop(key, None)
    logger.info("login_succeeded user_id=%s", user.id)
    return issue_session(db, user)

@router.post("/register", status_code=201, response_model=RegistrationOut,
             summary="Register a student and issue a JWT")
def register(data: RegisterIn, db: SessionDep):
    student, user = services.register_student(db, data.name, data.email, password_hash.hash(data.password))
    return {"id": user.id, "email": user.email, "role": user.role, "studentId": student.id,
            **issue_session(db, user)}


def get_optional_user(token: TokenDep, db: SessionDep, request: Request) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized("Invalid or expired token") from None
    user = db.scalar(select(User).where(User.id == user_id))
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
