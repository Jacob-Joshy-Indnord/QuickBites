"""
File description: Helper for writing the RoomBook audit trail. Each operator
action that creates, changes or deletes a record is recorded in the
append-only `audit_log` table. An entry records the acting user's id, a
dotted action name (for example "room.create"), the entity type and id, the
stored values and a UTC timestamp, so the history can be reviewed later. The
single function, `record_audit()`, adds the entry to the caller's session but
does not commit. It is committed in the same transaction as the change it
describes, so a rolled-back change leaves no audit entry and a committed
change always has one. Callers must never pass secrets such as API keys in
`details`. Audit rows are never updated or deleted by the application.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record_audit(
    session: Session,
    *,
    actor: User,
    action: str,
    entity_type: str,
    entity_id: Any,
    details: dict[str, Any],
) -> AuditLog:
    """Add an audit entry to the session; it commits with the caller's change."""
    entry = AuditLog(
        actor_user_id=actor.id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details,
    )
    session.add(entry)
    return entry
