import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit_log(
    db: Session,
    user_id: int,
    entity_type: str,
    entity_id: int,
    action: str,
    old_value: Any = None,
    new_value: Any = None,
    reason: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        old_value=json.dumps(old_value, default=str) if old_value is not None else None,
        new_value=json.dumps(new_value, default=str) if new_value is not None else None,
        reason=reason,
    )
    db.add(entry)
    return entry
