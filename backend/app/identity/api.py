"""Login, brugerinfo, brugere og audit log."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.identity.audit import audit
from app.identity.orm import AuditLogRow, UserRow
from app.identity.security import ADMIN, CurrentUser, authenticate, create_token, current_user
from app.ratelimit import limiter

router = APIRouter(prefix="/api", tags=["Identity"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


@router.post("/auth/login")
@limiter.limit(get_settings().login_rate_limit)  # beskytter mod brute force
def login(request: Request, body: LoginIn):
    user = authenticate(body.username, body.password)
    with session_scope() as s:
        audit(s, body.username, "LoginSucceeded" if user else "LoginFailed", "User", user.id if user else None)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Forkert brugernavn eller adgangskode")
    return {"access_token": create_token(user), "token_type": "bearer",
            "user": {"username": user.username, "full_name": user.full_name, "role": user.role}}


@router.get("/auth/me")
def me(user: CurrentUser = Depends(current_user)):
    return {"username": user.username, "full_name": user.full_name, "role": user.role}


@router.get("/users")
def users(_: CurrentUser = Depends(ADMIN)):
    with session_scope() as s:
        return [{"username": u.username, "full_name": u.full_name, "role": u.role, "is_active": u.is_active}
                for u in s.scalars(select(UserRow).order_by(UserRow.username))]


@router.get("/audit-log")
def audit_log(limit: int = 100, _: CurrentUser = Depends(ADMIN)):
    limit = max(1, min(limit, 500))
    with session_scope() as s:
        rows = s.scalars(select(AuditLogRow).order_by(AuditLogRow.occurred_at.desc()).limit(limit))
        return [{"occurred_at": r.occurred_at, "username": r.username, "action": r.action,
                 "entity_type": r.entity_type, "entity_id": r.entity_id, "details": r.details} for r in rows]
