from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_admin
from app.models.audit import AuditLog
from app.models.user import User, UserRole

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/")
def list_audit_logs(
    limit: int = 150,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(AuditLog.organization_id == admin.organization_id)
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "organization_id": r.organization_id,
            "actor_username": r.actor_username,
            "action": r.action,
            "target": r.target,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]
