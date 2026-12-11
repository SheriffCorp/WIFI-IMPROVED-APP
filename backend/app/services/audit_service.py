from sqlalchemy.orm import Session
from app.models.audit import AuditLog
from app.models.user import User


def record_audit(
    db: Session,
    actor: User | str,
    action: str,
    target: str | None = None,
    details: str | None = None,
    organization_id: int | None = None,
):
    username = actor.username if isinstance(actor, User) else str(actor)
    org_id = organization_id if organization_id is not None else (actor.organization_id if isinstance(actor, User) else None)
    db.add(AuditLog(
        organization_id=org_id,
        actor_username=username,
        action=action,
        target=target,
        details=details,
    ))
