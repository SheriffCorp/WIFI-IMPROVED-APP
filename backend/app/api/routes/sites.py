import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.crypto import encrypt_secret
from app.core.security import get_active_user, require_admin
from app.models.organization import Organization
from app.models.site import Site
from app.models.router import Router, RouterStatus
from app.models.user import User, UserRole
from app.schemas.site import SiteCreate, SiteUpdate, SiteOut
from app.services.audit_service import record_audit

router = APIRouter(prefix="/sites", tags=["sites"])


def _to_site_out(db: Session, site: Site) -> SiteOut:
    total = db.query(Router).filter(Router.site_id == site.id).count()
    online = db.query(Router).filter(
        Router.site_id == site.id,
        Router.status == RouterStatus.ONLINE,
    ).count()
    out = SiteOut.model_validate(site)
    out.router_count = total
    out.online_count = online
    out.has_mikrotik_creds = bool(site.mikrotik_host and site.mikrotik_user)
    out.has_agent_token = bool(site.agent_token)
    return out


@router.get("/", response_model=List[SiteOut])
def list_sites(user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    q = db.query(Site)
    if user.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == user.organization_id)
    sites = q.order_by(Site.name.asc()).all()
    return [_to_site_out(db, s) for s in sites]


@router.post("/", response_model=SiteOut, status_code=201)
def create_site(site_in: SiteCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    org_id = admin.organization_id
    if org_id is None:
        default_org = db.query(Organization).order_by(Organization.id.asc()).first()
        org_id = default_org.id if default_org else None

    if admin.role != UserRole.SUPER_ADMIN and admin.organization:
        current_count = db.query(Site).filter(Site.organization_id == org_id).count()
        if current_count >= admin.organization.max_sites:
            raise HTTPException(
                status_code=402,
                detail=f"Plan limit reached ({admin.organization.max_sites} sites). Upgrade your plan to add more sites.",
            )

    dup = db.query(Site).filter(
        Site.organization_id == org_id,
        (Site.name == site_in.name) | (Site.code == site_in.code),
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail="Site with this name or code already exists")

    payload = site_in.model_dump()
    if payload.get("mikrotik_password"):
        payload["mikrotik_password"] = encrypt_secret(payload["mikrotik_password"])

    site = Site(**payload, organization_id=org_id)
    db.add(site)
    db.flush()
    record_audit(db, admin, "CREATE_SITE", f"{site.code} · {site.name}", organization_id=org_id)
    db.commit()
    db.refresh(site)
    return _to_site_out(db, site)


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: int, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    q = db.query(Site).filter(Site.id == site_id)
    if user.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == user.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    return _to_site_out(db, site)


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(site_id: int, site_in: SiteUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Site).filter(Site.id == site_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == admin.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    data = site_in.model_dump(exclude_unset=True)
    if data.get("mikrotik_password") == "":
        data.pop("mikrotik_password")
    elif data.get("mikrotik_password"):
        data["mikrotik_password"] = encrypt_secret(data["mikrotik_password"])
    for field, value in data.items():
        setattr(site, field, value)
    record_audit(db, admin, "UPDATE_SITE", f"{site.code} · {site.name}", organization_id=site.organization_id)
    db.commit()
    db.refresh(site)
    return _to_site_out(db, site)


@router.post("/{site_id}/agent-token")
def generate_agent_token(site_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Site).filter(Site.id == site_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == admin.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    site.agent_token = secrets.token_urlsafe(32)
    record_audit(db, admin, "GENERATE_AGENT_TOKEN", site.name, organization_id=site.organization_id)
    db.commit()
    return {"site_id": site.id, "agent_token": site.agent_token}


@router.delete("/{site_id}", status_code=204)
def delete_site(site_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = db.query(Site).filter(Site.id == site_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == admin.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    record_audit(db, admin, "DELETE_SITE", f"{site.code} · {site.name}", organization_id=site.organization_id)
    db.delete(site)
    db.commit()
