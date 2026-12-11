from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Dict

from app.core.database import get_db
from app.core.crypto import decrypt_secret
from app.core.security import require_tech_or_admin, get_active_user
from app.models.site import Site
from app.models.router import Router
from app.models.user import User, UserRole
from app.services.mikrotik_parser import parse_arp_table, parse_dhcp_leases, reconcile, to_csv
from app.services.mikrotik_api_service import fetch_mikrotik_live, fetch_mikrotik_health

router = APIRouter(prefix="/mikrotik", tags=["mikrotik"])


class DumpInput(BaseModel):
    arp_dump: str = ""
    dhcp_dump: str = ""


class ReconcileIPItem(BaseModel):
    mac: str
    ip: str


class ReconcileRequest(BaseModel):
    records: List[ReconcileIPItem]


@router.post("/parse")
def parse_mikrotik_dump(data: DumpInput, _: User = Depends(require_tech_or_admin)):
    """Paste raw RouterOS ARP and DHCP text exports to reconcile MAC → IP mappings."""
    arp = parse_arp_table(data.arp_dump)
    dhcp = parse_dhcp_leases(data.dhcp_dump)
    merged = reconcile(arp, dhcp)
    return {
        "arp_count": len(arp),
        "dhcp_count": len(dhcp),
        "merged_count": len(merged),
        "records": merged,
        "csv": to_csv(merged),
    }


def _get_scoped_site(db: Session, site_id: int, user: User) -> Site:
    q = db.query(Site).filter(Site.id == site_id)
    if user.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == user.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    return site


@router.post("/sync/{site_id}")
def sync_mikrotik_live(
    site_id: int,
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    """Connect directly to a site's MikroTik RouterOS API and pull ARP + DHCP leases."""
    site = _get_scoped_site(db, site_id, user)
    if not site.mikrotik_host or not site.mikrotik_user:
        raise HTTPException(
            status_code=400,
            detail="MikroTik host and username are not configured for this site. Edit the site in Sites to add them.",
        )

    try:
        arp, dhcp = fetch_mikrotik_live(
            site.mikrotik_host,
            site.mikrotik_port or 8728,
            site.mikrotik_user,
            decrypt_secret(site.mikrotik_password) or "",
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"MikroTik connection failed: {e}")

    merged = reconcile(arp, dhcp)
    return {
        "site_id": site.id,
        "site_name": site.name,
        "arp_count": len(arp),
        "dhcp_count": len(dhcp),
        "merged_count": len(merged),
        "records": merged,
        "csv": to_csv(merged),
    }


@router.post("/reconcile-ips/{site_id}")
def reconcile_ips_to_inventory(
    site_id: int,
    req: ReconcileRequest,
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    """Match MAC addresses from MikroTik against routers in a site and update their management_ip."""
    site = _get_scoped_site(db, site_id, user)

    mac_to_ip: Dict[str, str] = {r.mac.strip().upper(): r.ip.strip() for r in req.records if r.mac and r.ip}
    routers = db.query(Router).filter(Router.site_id == site_id).all()

    updated = 0
    matched_tags = []
    for r in routers:
        b2 = (r.bssid_2ghz or "").strip().upper()
        b5 = (r.bssid_5ghz or "").strip().upper()
        new_ip = mac_to_ip.get(b2) or mac_to_ip.get(b5)
        if new_ip and r.management_ip != new_ip:
            r.management_ip = new_ip
            updated += 1
            matched_tags.append(r.tag_id)

    db.commit()
    return {"site_id": site_id, "updated_count": updated, "updated_tags": matched_tags}


@router.get("/health/{site_id}")
def get_mikrotik_health(
    site_id: int,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    """Fetch live CPU, memory, uptime, and active hotspot users from a site's MikroTik."""
    site = _get_scoped_site(db, site_id, user)
    if not site.mikrotik_host or not site.mikrotik_user:
        raise HTTPException(status_code=400, detail="MikroTik API credentials not configured for this site.")
    try:
        return fetch_mikrotik_health(
            site.mikrotik_host,
            site.mikrotik_port or 8728,
            site.mikrotik_user,
            decrypt_secret(site.mikrotik_password) or "",
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"MikroTik health check failed: {e}")
