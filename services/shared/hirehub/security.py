import time

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .config import settings


class CurrentUser(BaseModel):
    id: int
    email: str
    role: str
    name: str


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=settings.bcrypt_rounds)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user_id: int, email: str, role: str, name: str) -> str:
    now = int(time.time())
    claims = {
        "sub": str(user_id), "email": email, "role": role, "name": name,
        "iat": now, "exp": now + settings.jwt_ttl_minutes * 60,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_alg)


_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
    if not creds:
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    try:
        p = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_alg])
        return CurrentUser(id=int(p["sub"]), email=p["email"], role=p["role"], name=p.get("name", ""))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})


def require_role(role: str):
    def dep(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if user.role != role:
            raise HTTPException(403, f"{role} role required")
        return user
    return dep
