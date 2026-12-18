from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Form
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta, timezone
import os, aiofiles, uuid, csv, io
from xml.sax.saxutils import escape

from app.core.database import get_db
from app.core.config import settings
from app.core.security import get_active_user, require_tech_or_admin, require_admin
from app.models.site import Site
from app.models.router import Router, RouterStatus, UptimeEvent
from app.models.maintenance import MaintenanceLog
from app.models.user import User, UserRole
from app.schemas.router import RouterCreate, RouterUpdate, RouterOut, StatsOut, UptimeEventOut
from app.services import router_service
from app.services.audit_service import record_audit
from app.services.monitor import ping_ip, compute_uptime_30d

router = APIRouter(prefix="/routers", tags=["routers"])


def _org_scope(user: User) -> Optional[int]:
    return None if user.role == UserRole.SUPER_ADMIN else user.organization_id


def _get_scoped_router(db: Session, router_id: int, user: User) -> Router:
    r = router_service.get_router(db, router_id)
    if not r:
        raise HTTPException(status_code=404, detail="Router not found")
    if user.role != UserRole.SUPER_ADMIN and r.site and r.site.organization_id != user.organization_id:
        raise HTTPException(status_code=404, detail="Router not found")
    return r


def _to_router_out(r) -> RouterOut:
    out = RouterOut.model_validate(r)
    out.site_name = r.site.name if r.site else None
    out.site_code = r.site.code if r.site else None
    out.upstream_router_name = r.upstream_router.router_name if r.upstream_router else None
    out.downstream_count = len(r.downstream_routers)
    if r.photo_url:
        out.photo_url = f"/api/v1/routers/{r.id}/photo"
    return out


@router.get("/", response_model=List[RouterOut])
def list_routers(
    skip: int = 0,
    limit: int = 500,
    site_id: Optional[int] = Query(None),
    building: Optional[str] = Query(None),
    power_source: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    routers = router_service.get_routers(
        db, skip, limit, site_id, building, power_source, status, search,
        organization_id=_org_scope(user),
    )
    return [_to_router_out(r) for r in routers]


@router.post("/", response_model=RouterOut, status_code=201)
def create_router(
    router_in: RouterCreate,
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Site).filter(Site.id == router_in.site_id)
    if user.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == user.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail=f"Site {router_in.site_id} not found")

    if user.role != UserRole.SUPER_ADMIN and user.organization:
        current_count = (
            db.query(Router)
            .join(Site, Router.site_id == Site.id)
            .filter(Site.organization_id == user.organization_id)
            .count()
        )
        if current_count >= user.organization.max_routers:
            raise HTTPException(
                status_code=402,
                detail=f"Plan limit reached ({user.organization.max_routers} routers). Upgrade your plan to add more.",
            )

    existing = router_service.get_router_by_site_and_tag(db, router_in.site_id, router_in.tag_id)
    if existing:
        raise HTTPException(status_code=400, detail=f"Tag ID {router_in.tag_id} already exists in this site")
    if router_in.upstream_router_id is not None:
        upstream = db.query(Router).filter(
            Router.id == router_in.upstream_router_id,
            Router.site_id == router_in.site_id,
        ).first()
        if not upstream:
            raise HTTPException(status_code=400, detail="Upstream router must belong to the same site")
    existing_name = db.query(Router).filter(
        Router.site_id == router_in.site_id,
        Router.router_name == router_in.router_name,
    ).first()
    if existing_name:
        raise HTTPException(status_code=400, detail=f"Router name {router_in.router_name} already exists in this site")
    r = router_service.create_router(db, router_in)
    record_audit(db, user, "CREATE_ROUTER", f"{r.tag_id} · {r.router_name}", organization_id=site.organization_id)
    db.commit()
    return _to_router_out(r)


@router.get("/stats", response_model=StatsOut)
def get_stats(
    site_id: Optional[int] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    return router_service.get_stats(db, site_id=site_id, organization_id=_org_scope(user))


@router.get("/geojson")
def get_geojson(
    site_id: Optional[int] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    return router_service.get_geojson(db, site_id=site_id, organization_id=_org_scope(user))


@router.get("/reports/summary")
def get_reports_summary(
    site_id: Optional[int] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    routers = router_service.get_routers(db, limit=5000, site_id=site_id, organization_id=_org_scope(user))
    total = len(routers)
    total_asset_value = round(sum(r.purchase_cost or 0 for r in routers), 2)
    valued_count = sum(1 for r in routers if r.purchase_cost is not None)
    uptimes = [r.uptime_pct_30d for r in routers if r.uptime_pct_30d is not None]
    avg_uptime_pct = round(sum(uptimes) / len(uptimes), 1) if uptimes else None

    since_24h = datetime.now(timezone.utc) - timedelta(hours=24)
    router_ids = [r.id for r in routers]
    offline_events_24h = 0
    if router_ids:
        offline_events_24h = (
            db.query(UptimeEvent)
            .filter(
                UptimeEvent.router_id.in_(router_ids),
                UptimeEvent.status == RouterStatus.OFFLINE,
                UptimeEvent.recorded_at >= since_24h,
            )
            .count()
        )

    unstable = sorted(
        [r for r in routers if r.uptime_pct_30d is not None],
        key=lambda x: x.uptime_pct_30d,
    )[:10]

    power_stats = {}
    for r in routers:
        ps = r.power_source or "Unknown"
        entry = power_stats.setdefault(ps, {"total": 0, "online": 0, "offline": 0})
        entry["total"] += 1
        if r.status == RouterStatus.ONLINE:
            entry["online"] += 1
        elif r.status == RouterStatus.OFFLINE:
            entry["offline"] += 1

    return {
        "total_routers": total,
        "total_asset_value": total_asset_value,
        "valued_count": valued_count,
        "avg_uptime_pct": avg_uptime_pct,
        "offline_events_24h": offline_events_24h,
        "unstable_routers": [
            {
                "id": r.id,
                "tag_id": r.tag_id,
                "router_name": r.router_name,
                "site_code": r.site.code if r.site else None,
                "uptime_pct_30d": r.uptime_pct_30d,
                "status": r.status.value if r.status else "UNKNOWN",
            }
            for r in unstable
        ],
        "power_reliability": power_stats,
    }


@router.get("/export/csv")
def export_csv(
    site_id: Optional[int] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    routers = router_service.get_routers(db, limit=5000, site_id=site_id, organization_id=_org_scope(user))
    buf = io.StringIO()
    fields = [
        "site_code", "tag_id", "router_name", "bssid_2ghz", "bssid_5ghz",
        "management_ip", "building", "floor_or_pole", "mount_location",
        "gps_lat", "gps_lon", "power_source", "power_chain_order",
        "hardware_model", "ssid", "purchase_cost", "installed_at", "status", "notes"
    ]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in routers:
        writer.writerow({
            "site_code": r.site.code if r.site else "",
            "tag_id": r.tag_id,
            "router_name": r.router_name,
            "bssid_2ghz": r.bssid_2ghz or "",
            "bssid_5ghz": r.bssid_5ghz or "",
            "management_ip": r.management_ip or "",
            "building": r.building or "",
            "floor_or_pole": r.floor_or_pole or "",
            "mount_location": r.mount_location or "",
            "gps_lat": r.gps_lat if r.gps_lat is not None else "",
            "gps_lon": r.gps_lon if r.gps_lon is not None else "",
            "power_source": r.power_source or "Unknown",
            "power_chain_order": r.power_chain_order if r.power_chain_order is not None else "",
            "hardware_model": r.hardware_model or "",
            "ssid": r.ssid or "",
            "purchase_cost": r.purchase_cost if r.purchase_cost is not None else "",
            "installed_at": r.installed_at or "",
            "status": r.status.value if r.status else "UNKNOWN",
            "notes": r.notes or "",
        })
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=routers_inventory.csv"},
    )


@router.get("/export/kml")
def export_kml(
    site_id: Optional[int] = Query(None),
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    routers = router_service.get_routers(db, limit=5000, site_id=site_id, organization_id=_org_scope(user))
    placemarks = []
    for r in routers:
        if r.gps_lat is None or r.gps_lon is None:
            continue
        desc = (
            f"Tag: {r.tag_id} | IP: {r.management_ip or '-'} | "
            f"BSSID: {r.bssid_2ghz or '-'} | Power: {r.power_source} | "
            f"Building: {r.building or '-'}"
        )
        placemarks.append(
            f"<Placemark>"
            f"<name>{escape(r.router_name)} ({escape(r.tag_id)})</name>"
            f"<description>{escape(desc)}</description>"
            f"<Point><coordinates>{r.gps_lon},{r.gps_lat},0</coordinates></Point>"
            f"</Placemark>"
        )
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2">\n'
        '<Document><name>Wi-Fi Network Inventory</name>\n'
        + "\n".join(placemarks)
        + "\n</Document></kml>"
    )
    return Response(
        content=kml,
        media_type="application/vnd.google-earth.kml+xml",
        headers={"Content-Disposition": "attachment; filename=network_inventory.kml"},
    )


@router.post("/import-csv")
async def import_csv(
    site_id: int = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Site).filter(Site.id == site_id)
    if user.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == user.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")

    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))

    created = 0
    updated = 0
    skipped = 0
    errors = []

    for idx, row in enumerate(reader, start=2):
        norm = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
        tag_id = norm.get("tag_id") or norm.get("tag")
        router_name = norm.get("router_name") or norm.get("name") or norm.get("hostname")
        bssid = (norm.get("bssid_2ghz") or norm.get("bssid") or norm.get("mac") or "").upper() or None
        ip = norm.get("management_ip") or norm.get("ip") or None

        existing = None
        if tag_id:
            existing = router_service.get_router_by_site_and_tag(db, site_id, tag_id)
        if not existing and bssid:
            existing = (
                db.query(Router)
                .join(Site, Router.site_id == Site.id)
                .filter(Site.organization_id == site.organization_id, Router.bssid_2ghz == bssid)
                .first()
            )

        try:
            with db.begin_nested():
                if existing:
                    if ip:
                        existing.management_ip = ip
                    if bssid and not existing.bssid_2ghz:
                        existing.bssid_2ghz = bssid
                    if norm.get("building"):
                        existing.building = norm["building"]
                    if norm.get("floor_or_pole"):
                        existing.floor_or_pole = norm["floor_or_pole"]
                    if norm.get("power_source"):
                        existing.power_source = norm["power_source"]
                    db.flush()
                    updated += 1
                else:
                    if user.role != UserRole.SUPER_ADMIN and user.organization:
                        current_count = (
                            db.query(Router)
                            .join(Site, Router.site_id == Site.id)
                            .filter(Site.organization_id == user.organization_id)
                            .count()
                        )
                        if current_count + created >= user.organization.max_routers:
                            skipped += 1
                            errors.append(f"Row {idx}: Plan router limit ({user.organization.max_routers}) reached")
                            continue
                    if not tag_id:
                        tag_id = f"{site.code}-{created + 1:03d}"
                    if not router_name:
                        router_name = f"{site.code}-AP-{tag_id}"
                    lat = float(norm["gps_lat"]) if norm.get("gps_lat") else None
                    lon = float(norm["gps_lon"]) if norm.get("gps_lon") else None
                    order = int(norm["power_chain_order"]) if norm.get("power_chain_order") else None
                    r = Router(
                        site_id=site_id,
                        tag_id=tag_id,
                        router_name=router_name,
                        bssid_2ghz=bssid,
                        management_ip=ip,
                        building=norm.get("building") or None,
                        floor_or_pole=norm.get("floor_or_pole") or None,
                        gps_lat=lat,
                        gps_lon=lon,
                        power_source=norm.get("power_source") or "Unknown",
                        power_chain_order=order,
                        hardware_model=norm.get("hardware_model") or None,
                        ssid=norm.get("ssid") or None,
                        notes=norm.get("notes") or None,
                    )
                    db.add(r)
                    db.flush()
                    created += 1
        except Exception as e:
            skipped += 1
            errors.append(f"Row {idx}: {e}")

    db.commit()
    return {"created": created, "updated": updated, "skipped": skipped, "errors": errors[:10]}


@router.get("/{router_id}", response_model=RouterOut)
def get_router(router_id: int, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    return _to_router_out(_get_scoped_router(db, router_id, user))


@router.patch("/{router_id}", response_model=RouterOut)
def update_router(
    router_id: int,
    router_in: RouterUpdate,
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    r = _get_scoped_router(db, router_id, user)
    data = router_in.model_dump(exclude_unset=True)

    target_site_id = data.get("site_id", r.site_id)
    target_site = db.query(Site).filter(Site.id == target_site_id)
    if user.role != UserRole.SUPER_ADMIN:
        target_site = target_site.filter(Site.organization_id == user.organization_id)
    target_site = target_site.first()
    if not target_site:
        raise HTTPException(status_code=404, detail="Site not found")

    if "tag_id" in data:
        duplicate_tag = db.query(Router).filter(
            Router.id != router_id,
            Router.site_id == target_site_id,
            Router.tag_id == data["tag_id"],
        ).first()
        if duplicate_tag:
            raise HTTPException(status_code=400, detail=f"Tag ID {data['tag_id']} already exists in this site")
    if "router_name" in data:
        duplicate_name = db.query(Router).filter(
            Router.id != router_id,
            Router.site_id == target_site_id,
            Router.router_name == data["router_name"],
        ).first()
        if duplicate_name:
            raise HTTPException(status_code=400, detail=f"Router name {data['router_name']} already exists in this site")

    if "upstream_router_id" in data:
        upstream_id = data["upstream_router_id"]
        if upstream_id is not None:
            if upstream_id == router_id:
                raise HTTPException(status_code=400, detail="A router cannot be its own upstream router")
            upstream = db.query(Router).filter(
                Router.id == upstream_id,
                Router.site_id == target_site_id,
            ).first()
            if not upstream:
                raise HTTPException(status_code=400, detail="Upstream router must belong to the same site")

            seen = set()
            current_id = upstream_id
            while current_id is not None:
                if current_id in seen:
                    raise HTTPException(status_code=400, detail="Upstream router topology would contain a cycle")
                seen.add(current_id)
                if current_id == router_id:
                    raise HTTPException(status_code=400, detail="Upstream router topology would contain a cycle")
                current = db.query(Router).filter(Router.id == current_id).first()
                current_id = current.upstream_router_id if current else None
    elif r.site_id != target_site_id and r.upstream_router_id is not None:
        upstream = db.query(Router).filter(
            Router.id == r.upstream_router_id,
            Router.site_id == target_site_id,
        ).first()
        if not upstream:
            raise HTTPException(status_code=400, detail="Moving the router requires a same-site upstream router")

    r = router_service.update_router(db, router_id, router_in)
    if not r:
        raise HTTPException(status_code=404, detail="Router not found")
    return _to_router_out(r)


@router.delete("/{router_id}", status_code=204)
def delete_router(
    router_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    r = _get_scoped_router(db, router_id, user)
    org_id = r.site.organization_id if r.site else user.organization_id
    record_audit(db, user, "DELETE_ROUTER", f"{r.tag_id} · {r.router_name}", organization_id=org_id)
    router_service.delete_router(db, router_id)


@router.post("/{router_id}/photo", response_model=RouterOut)
async def upload_photo(
    router_id: int,
    file: UploadFile = File(...),
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    _get_scoped_router(db, router_id, user)

    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, and WebP images are allowed")

    ext = os.path.splitext(file.filename)[1].lower() or ".jpg"
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="Unsupported image extension")

    filename = f"{uuid.uuid4().hex}{ext}"
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, filename)

    async with aiofiles.open(path, "wb") as out_file:
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image exceeds the 5 MB limit")
        await out_file.write(content)

    photo_url = f"/uploads/{filename}"
    updated = router_service.set_router_photo(db, router_id, photo_url)
    return _to_router_out(updated)


@router.get("/{router_id}/photo")
def get_router_photo(
    router_id: int,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    router = _get_scoped_router(db, router_id, user)
    if not router.photo_url:
        raise HTTPException(status_code=404, detail="Router photo not found")
    filename = os.path.basename(router.photo_url)
    path = os.path.abspath(os.path.join(settings.UPLOAD_DIR, filename))
    upload_root = os.path.abspath(settings.UPLOAD_DIR)
    if os.path.commonpath([upload_root, path]) != upload_root or not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Router photo not found")
    return FileResponse(path)


@router.get("/{router_id}/blast-radius", response_model=List[RouterOut])
def blast_radius(router_id: int, user: User = Depends(get_active_user), db: Session = Depends(get_db)):
    _get_scoped_router(db, router_id, user)
    return [_to_router_out(x) for x in router_service.get_blast_radius(db, router_id)]


@router.get("/{router_id}/uptime", response_model=List[UptimeEventOut])
def uptime_history(
    router_id: int,
    limit: int = 100,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    _get_scoped_router(db, router_id, user)
    return router_service.get_uptime_events(db, router_id, limit)


@router.post("/{router_id}/ping-now")
async def ping_router_now(
    router_id: int,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    r = _get_scoped_router(db, router_id, user)
    if not r.management_ip:
        raise HTTPException(status_code=400, detail="Router has no management IP configured")

    reachable, response_ms = await ping_ip(r.management_ip)
    now = datetime.now(timezone.utc)
    new_status = RouterStatus.ONLINE if reachable else RouterStatus.OFFLINE
    r.status = new_status
    r.last_ping_at = now
    if reachable:
        r.last_seen_online = now

    db.add(UptimeEvent(router_id=r.id, status=new_status, response_ms=response_ms if reachable else None))
    pct = compute_uptime_30d(db, r.id)
    if pct is not None:
        r.uptime_pct_30d = pct
    db.commit()
    return {"reachable": reachable, "response_ms": response_ms, "status": new_status.value}


class MaintenanceIn(BaseModel):
    action_type: str = "NOTE"
    description: str


@router.get("/{router_id}/maintenance")
def list_maintenance_logs(
    router_id: int,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    _get_scoped_router(db, router_id, user)
    logs = (
        db.query(MaintenanceLog)
        .filter(MaintenanceLog.router_id == router_id)
        .order_by(MaintenanceLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": l.id,
            "router_id": l.router_id,
            "author_username": l.author_username,
            "action_type": l.action_type,
            "description": l.description,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.post("/{router_id}/maintenance", status_code=201)
def add_maintenance_log(
    router_id: int,
    data: MaintenanceIn,
    user: User = Depends(require_tech_or_admin),
    db: Session = Depends(get_db),
):
    _get_scoped_router(db, router_id, user)
    log = MaintenanceLog(
        router_id=router_id,
        author_username=user.username,
        action_type=data.action_type.upper(),
        description=data.description,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return {
        "id": log.id,
        "router_id": log.router_id,
        "author_username": log.author_username,
        "action_type": log.action_type,
        "description": log.description,
        "created_at": log.created_at,
    }
