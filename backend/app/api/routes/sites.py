from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.models.site import Site
from app.models.router import Router, RouterStatus
from app.models.user import User
from app.schemas.site import SiteCreate, SiteUpdate, SiteOut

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
    return out


@router.get("/", response_model=List[SiteOut])
def list_sites(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sites = db.query(Site).order_by(Site.name.asc()).all()
    return [_to_site_out(db, s) for s in sites]


@router.post("/", response_model=SiteOut, status_code=201)
def create_site(site_in: SiteCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.query(Site).filter((Site.name == site_in.name) | (Site.code == site_in.code)).first():
        raise HTTPException(status_code=400, detail="Site with this name or code already exists")
    site = Site(**site_in.model_dump())
    db.add(site)
    db.commit()
    db.refresh(site)
    return _to_site_out(db, site)


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    return _to_site_out(db, site)


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(site_id: int, site_in: SiteUpdate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    data = site_in.model_dump(exclude_unset=True)
    # Don't overwrite password with empty string unless explicitly changing
    if data.get("mikrotik_password") == "":
        data.pop("mikrotik_password")
    for field, value in data.items():
        setattr(site, field, value)
    db.commit()
    db.refresh(site)
    return _to_site_out(db, site)


@router.delete("/{site_id}", status_code=204)
def delete_site(site_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    db.delete(site)
    db.commit()
