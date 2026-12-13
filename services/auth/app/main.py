from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from prometheus_client import Counter
from sqlalchemy import select
from sqlalchemy.orm import Session

from hirehub.config import settings
from hirehub.db import db_ready, get_db, init_db
from hirehub.observability import setup_observability
from hirehub.redis_client import rate_limit
from hirehub.security import CurrentUser, create_token, current_user, hash_password, verify_password

from .models import User

settings.service_name = "auth"
USERS_REGISTERED = Counter("users_registered_total", "Users registered", ["role"])
LOGINS = Counter("logins_total", "Login attempts", ["result"])
_DUMMY_HASH = hash_password("dummy-password")  # equalises timing for unknown emails


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_migrate:
        init_db()
    yield


app = FastAPI(title="HireHub Auth Service", lifespan=lifespan)
setup_observability(app, {"database": db_ready})
router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=100)
    role: Literal["candidate", "recruiter"]


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _auth_response(user: User) -> AuthOut:
    token = create_token(user.id, user.email, user.role, user.full_name)
    return AuthOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=AuthOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password),
                full_name=body.full_name.strip(), role=body.role)
    db.add(user)
    db.commit()
    USERS_REGISTERED.labels(user.role).inc()
    return _auth_response(user)


@router.post("/login", response_model=AuthOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    if not rate_limit(f"login:{ip}", limit=10, window=60):
        LOGINS.labels("rate_limited").inc()
        raise HTTPException(429, "Too many login attempts, try again in a minute")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        LOGINS.labels("failure").inc()
        raise HTTPException(401, "Invalid email or password")
    LOGINS.labels("success").inc()
    return _auth_response(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not row:
        raise HTTPException(404, "User not found")
    return row


app.include_router(router)
