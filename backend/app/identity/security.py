"""Autentificering (JWT) og rollebaseret adgangskontrol (RBAC).

Rettighedsmatrix (least privilege):
| Handling                         | ADMIN | PROJECT_MANAGER | CONTROLLER | VIEWER |
|----------------------------------|:-----:|:---------------:|:----------:|:------:|
| Læse projekter, vurderinger, alarmer | x |        x        |     x      |   x    |
| Oprette projekter                |   x   |                 |     x      |        |
| Registrere snapshots             |   x   |        x        |     x      |        |
| Køre risikovurdering manuelt     |   x   |        x        |     x      |        |
| Registrere handling / lukke alarm|   x   |        x        |            |        |
| Ændre risikogrænser, se audit log|   x   |                 |            |        |
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.identity.orm import UserRow

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    username: str
    full_name: str
    role: str


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def authenticate(username: str, password: str) -> CurrentUser | None:
    with session_scope() as s:
        u = s.scalar(select(UserRow).where(UserRow.username == username, UserRow.is_active.is_(True)))
        # Samme svar ved ukendt bruger og forkert kode (ingen brugernavn-enumeration)
        if u is None or not verify_password(password, u.password_hash):
            return None
        return CurrentUser(u.id, u.username, u.full_name, u.role)


def create_token(user: CurrentUser) -> str:
    st = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": str(user.id), "usr": user.username, "name": user.full_name, "role": user.role,
               "iat": now, "exp": now + timedelta(minutes=st.jwt_expire_minutes)}
    return jwt.encode(payload, st.jwt_secret, algorithm=ALGORITHM)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login påkrævet",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        p = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ugyldigt eller udløbet token",
                            headers={"WWW-Authenticate": "Bearer"}) from None
    return CurrentUser(uuid.UUID(p["sub"]), p["usr"], p["name"], p["role"])


def require_roles(*roles: str):
    def dep(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Din rolle har ikke adgang til denne handling")
        return user
    return dep


READ = require_roles("ADMIN", "PROJECT_MANAGER", "CONTROLLER", "VIEWER")
CREATE_PROJECT = require_roles("ADMIN", "CONTROLLER")
WRITE_FINANCIALS = require_roles("ADMIN", "PROJECT_MANAGER", "CONTROLLER")
MANAGE_ALERTS = require_roles("ADMIN", "PROJECT_MANAGER")
ADMIN = require_roles("ADMIN")
