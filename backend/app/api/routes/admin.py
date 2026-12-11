from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional

from app.core.database import get_db
from app.core.security import require_super_admin
from app.models.organization import Organization, SubscriptionPayment, PlanTier, OrgStatus, PLAN_LIMITS
from app.models.site import Site
from app.models.router import Router, RouterStatus
from app.models.user import User
from app.services.audit_service import record_audit

router = APIRouter(prefix="/admin", tags=["super-admin"])


class RenewIn(BaseModel):
    plan: PlanTier = PlanTier.PRO
    days_added: int = 30
    amount: float = 0.0
    currency: str = "KES"
    payment_method: str = "M-Pesa"
    reference: Optional[str] = None
    notes: Optional[str] = None


class TenantPatchIn(BaseModel):
    status: Optional[OrgStatus] = None
    plan: Optional[PlanTier] = None
    max_sites: Optional[int] = None
    max_routers: Optional[int] = None
    verify_owner_email: Optional[bool] = None


@router.get("/overview")
def admin_overview(_: User = Depends(require_super_admin), db: Session = Depends(get_db)):
    orgs = db.query(Organization).all()
    now = datetime.now(timezone.utc)
    soon = now + timedelta(days=7)

    active = sum(1 for o in orgs if o.status == OrgStatus.ACTIVE)
    trial = sum(1 for o in orgs if o.plan == PlanTier.TRIAL and o.status == OrgStatus.ACTIVE)
    expired = sum(1 for o in orgs if o.status in (OrgStatus.EXPIRED, OrgStatus.SUSPENDED))
    expiring_soon = sum(
        1 for o in orgs
        if o.status == OrgStatus.ACTIVE and o.expires_at
        and (o.expires_at if o.expires_at.tzinfo else o.expires_at.replace(tzinfo=timezone.utc)) <= soon
    )

    total_revenue = db.query(func.coalesce(func.sum(SubscriptionPayment.amount), 0.0)).scalar() or 0.0
    total_sites = db.query(Site).count()
    total_routers = db.query(Router).count()
    online_routers = db.query(Router).filter(Router.status == RouterStatus.ONLINE).count()

    return {
        "total_tenants": len(orgs),
        "active_tenants": active,
        "trial_tenants": trial,
        "expired_or_suspended": expired,
        "expiring_soon_7d": expiring_soon,
        "total_revenue": round(float(total_revenue), 2),
        "total_sites": total_sites,
        "total_routers": total_routers,
        "online_routers": online_routers,
    }


@router.get("/tenants")
def list_tenants(_: User = Depends(require_super_admin), db: Session = Depends(get_db)):
    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    result = []
    for o in orgs:
        site_ids = [s.id for s in o.sites]
        r_total = db.query(Router).filter(Router.site_id.in_(site_ids)).count() if site_ids else 0
        r_online = (
            db.query(Router).filter(Router.site_id.in_(site_ids), Router.status == RouterStatus.ONLINE).count()
            if site_ids else 0
        )
        r_offline = (
            db.query(Router).filter(Router.site_id.in_(site_ids), Router.status == RouterStatus.OFFLINE).count()
            if site_ids else 0
        )
        unverified_users = db.query(User).filter(User.organization_id == o.id, User.email_verified == False).count()
        result.append({
            "id": o.id,
            "name": o.name,
            "slug": o.slug,
            "owner_email": o.owner_email,
            "owner_phone": o.owner_phone,
            "plan": o.plan.value,
            "status": o.status.value,
            "max_sites": o.max_sites,
            "max_routers": o.max_routers,
            "expires_at": o.expires_at,
            "created_at": o.created_at,
            "site_count": len(site_ids),
            "router_count": r_total,
            "online_count": r_online,
            "offline_count": r_offline,
            "user_count": len(o.users),
            "has_unverified_owner": unverified_users > 0,
        })
    return result


@router.post("/tenants/{org_id}/renew")
def renew_tenant(
    org_id: int,
    data: RenewIn,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Tenant organization not found")

    now = datetime.now(timezone.utc)
    base = now
    if org.expires_at:
        exp = org.expires_at if org.expires_at.tzinfo else org.expires_at.replace(tzinfo=timezone.utc)
        if exp > now:
            base = exp

    limits = PLAN_LIMITS[data.plan]
    org.plan = data.plan
    org.status = OrgStatus.ACTIVE
    org.max_sites = limits["max_sites"]
    org.max_routers = limits["max_routers"]
    org.expires_at = base + timedelta(days=data.days_added)

    payment = SubscriptionPayment(
        organization_id=org.id,
        plan=data.plan,
        amount=data.amount,
        currency=data.currency,
        payment_method=data.payment_method,
        reference=data.reference,
        days_added=data.days_added,
        recorded_by=admin.username,
        notes=data.notes,
    )
    db.add(payment)
    record_audit(db, admin, "RENEW_SUBSCRIPTION", org.name, f"{data.plan.value} +{data.days_added}d ({data.amount} {data.currency})", organization_id=org.id)
    db.commit()
    return {"message": f"Renewed {org.name} for {data.days_added} days", "expires_at": org.expires_at}


@router.patch("/tenants/{org_id}")
def update_tenant(
    org_id: int,
    data: TenantPatchIn,
    _: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Tenant organization not found")

    if data.status is not None:
        org.status = data.status
    if data.plan is not None:
        org.plan = data.plan
        limits = PLAN_LIMITS[data.plan]
        org.max_sites = data.max_sites or limits["max_sites"]
        org.max_routers = data.max_routers or limits["max_routers"]
    else:
        if data.max_sites is not None:
            org.max_sites = data.max_sites
        if data.max_routers is not None:
            org.max_routers = data.max_routers

    if data.verify_owner_email:
        for u in org.users:
            u.email_verified = True
            u.verification_token = None

    record_audit(db, "super_admin", "UPDATE_TENANT", org.name, f"status={org.status.value}, plan={org.plan.value}", organization_id=org.id)
    db.commit()
    return {"message": "Tenant updated"}


@router.get("/payments")
def list_payments(_: User = Depends(require_super_admin), db: Session = Depends(get_db)):
    rows = db.query(SubscriptionPayment).order_by(SubscriptionPayment.created_at.desc()).limit(200).all()
    return [
        {
            "id": p.id,
            "organization_id": p.organization_id,
            "organization_name": p.organization.name if p.organization else "—",
            "plan": p.plan.value,
            "amount": p.amount,
            "currency": p.currency,
            "payment_method": p.payment_method,
            "reference": p.reference,
            "days_added": p.days_added,
            "recorded_by": p.recorded_by,
            "notes": p.notes,
            "created_at": p.created_at,
        }
        for p in rows
    ]
