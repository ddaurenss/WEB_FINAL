"""Authentication and reusable access rules."""
from typing import Annotated
import threading, time
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session
from db import get_db
from models import User
from schemas import Token, RegisterIn
from models import Student
from security import DUMMY_HASH, create_access_token, password_hash, read_access_token

router = APIRouter(prefix="/auth", tags=["auth"])
_login_attempts: dict[str, list[float]] = {}
_login_lock = threading.Lock()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str | None, Depends(oauth2_scheme)]

def unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})

def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.casefold()))
    hashed = user.password_hash if user else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user and valid else None

@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, db: SessionDep):
    key = f"{request.client.host if request.client else 'unknown'}:{form.username.casefold()}"
    now = time.monotonic()
    with _login_lock:
        attempts = [stamp for stamp in _login_attempts.get(key, []) if now - stamp < 900]
        _login_attempts[key] = attempts
        if len(attempts) >= 5: raise HTTPException(429, "Too many login attempts")
    user = authenticate(db, form.username, form.password)
    if user is None:
        with _login_lock: _login_attempts.setdefault(key, []).append(now)
        raise unauthorized("Invalid e-mail or password")
    with _login_lock: _login_attempts.pop(key, None)
    return Token(access_token=create_access_token(user.id))

@router.post("/register", status_code=201)
def register(data: RegisterIn, db: SessionDep):
    email = data.email.casefold()
    if db.scalar(select(User.id).where(User.email == email)) or db.scalar(select(Student.id).where(Student.email == email)):
        from services import ServiceError
        raise ServiceError("EMAIL_TAKEN", "E-mail is already in use")
    student = Student(name=data.name, email=email)
    db.add(student)
    db.flush()
    user = User(email=email, password_hash=password_hash.hash(data.password), role="student", student_id=student.id)
    db.add(user)
    db.commit()
    return {"id": user.id, "email": user.email, "role": user.role, "studentId": student.id,
            "access_token": create_access_token(user.id), "token_type": "bearer"}

def get_optional_user(token: TokenDep, db: SessionDep) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized("Invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized("Invalid or expired token")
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
