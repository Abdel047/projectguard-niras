"""Audit logging: skrives i samme transaktion som ændringen, så loggen aldrig mangler."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.identity.orm import AuditLogRow


def audit(s: Session, username: str, action: str, entity_type: str, entity_id, details: dict | None = None) -> None:
    s.add(AuditLogRow(username=username, action=action, entity_type=entity_type,
                      entity_id=str(entity_id) if entity_id else None, details=details or {}))
