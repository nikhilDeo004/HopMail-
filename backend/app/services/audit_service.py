import traceback

from sqlalchemy.orm import Session

from app.models.system import AuditLog, ErrorLog


def audit(
    db: Session,
    actor_id: int | None,
    action: str,
    client_id: int | None = None,
    entity_type: str | None = None,
    entity_id=None,
    old=None,
    new=None,
    ip: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            client_id=client_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            old_value=old,
            new_value=new,
            ip_address=ip,
        )
    )
    db.commit()


def log_error(
    db: Session,
    source: str,
    message: str,
    client_id: int | None = None,
    exc: Exception | None = None,
    level: str = "error",
) -> None:
    """Never put mail text in message. Subject and IDs only."""
    trace = "".join(traceback.format_exception(exc)) if exc else None
    db.add(
        ErrorLog(
            client_id=client_id,
            source=source,
            level=level,
            message=message[:500],
            trace=trace,
        )
    )
    db.commit()