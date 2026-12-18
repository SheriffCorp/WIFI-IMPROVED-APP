from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.router import Router, RouterStatus, UptimeEvent
from app.models.site import Site
from app.schemas.router import RouterCreate, RouterUpdate, StatsOut
from typing import List, Optional


def get_router(db: Session, router_id: int) -> Optional[Router]:
    return db.query(Router).filter(Router.id == router_id).first()


def get_router_by_site_and_tag(db: Session, site_id: int, tag_id: str) -> Optional[Router]:
    return db.query(Router).filter(Router.site_id == site_id, Router.tag_id == tag_id).first()


def get_routers(
    db: Session,
    skip: int = 0,
    limit: int = 500,
    site_id: Optional[int] = None,
    building: Optional[str] = None,
    power_source: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    organization_id: Optional[int] = None,
) -> List[Router]:
    q = db.query(Router)
    if organization_id is not None:
        q = q.join(Site, Router.site_id == Site.id).filter(Site.organization_id == organization_id)
    if site_id is not None:
        q = q.filter(Router.site_id == site_id)
    if building:
        q = q.filter(Router.building.ilike(f"%{building}%"))
    if power_source:
        q = q.filter(Router.power_source.ilike(power_source))
    if status:
        q = q.filter(Router.status == status)
    if search:
        q = q.filter(
            Router.router_name.ilike(f"%{search}%") |
            Router.tag_id.ilike(f"%{search}%") |
            Router.management_ip.ilike(f"%{search}%") |
            Router.bssid_2ghz.ilike(f"%{search}%")
        )
    return q.offset(skip).limit(limit).all()


def _clean_router_data(data: dict) -> dict:
    for key in ("bssid_2ghz", "bssid_5ghz", "management_ip", "building", "floor_or_pole", "hardware_model", "ssid", "installed_at"):
        if key in data and isinstance(data[key], str):
            val = data[key].strip()
            data[key] = val.upper() if key in ("bssid_2ghz", "bssid_5ghz") and val else (val or None)
    return data


def create_router(db: Session, router_in: RouterCreate) -> Router:
    db_router = Router(**_clean_router_data(router_in.model_dump()))
    db.add(db_router)
    db.commit()
    db.refresh(db_router)
    return db_router


def update_router(db: Session, router_id: int, router_in: RouterUpdate) -> Optional[Router]:
    db_router = get_router(db, router_id)
    if not db_router:
        return None
    for field, value in _clean_router_data(router_in.model_dump(exclude_unset=True)).items():
        setattr(db_router, field, value)
    db.commit()
    db.refresh(db_router)
    return db_router


def delete_router(db: Session, router_id: int) -> bool:
    db_router = get_router(db, router_id)
    if not db_router:
        return False
    db.query(Router).filter(Router.upstream_router_id == router_id).update(
        {"upstream_router_id": None}, synchronize_session=False
    )
    db.delete(db_router)
    db.commit()
    return True


def set_router_photo(db: Session, router_id: int, photo_url: str) -> Optional[Router]:
    db_router = get_router(db, router_id)
    if not db_router:
        return None
    db_router.photo_url = photo_url
    db.commit()
    db.refresh(db_router)
    return db_router


def get_stats(db: Session, site_id: Optional[int] = None, organization_id: Optional[int] = None) -> StatsOut:
    q = db.query(Router)
    if organization_id is not None:
        q = q.join(Site, Router.site_id == Site.id).filter(Site.organization_id == organization_id)
    if site_id is not None:
        q = q.filter(Router.site_id == site_id)

    total = q.count()
    online = q.filter(Router.status == RouterStatus.ONLINE).count()
    offline = q.filter(Router.status == RouterStatus.OFFLINE).count()
    unknown = q.filter(Router.status == RouterStatus.UNKNOWN).count()

    power_rows = (
        q.with_entities(Router.power_source, func.count(Router.id))
        .group_by(Router.power_source)
        .all()
    )
    power_breakdown = {src or "Unknown": cnt for src, cnt in power_rows}

    coverage_pct = round((online / total * 100) if total > 0 else 0, 1)
    return StatsOut(
        total=total,
        online=online,
        offline=offline,
        unknown=unknown,
        coverage_pct=coverage_pct,
        power_breakdown=power_breakdown,
    )


def get_blast_radius(db: Session, router_id: int) -> List[Router]:
    """Return all routers that go dark if router_id goes offline (BFS downstream)."""
    visited = set()
    queue = [router_id]
    affected = []
    while queue:
        current = queue.pop(0)
        children = db.query(Router).filter(Router.upstream_router_id == current).all()
        for child in children:
            if child.id not in visited:
                visited.add(child.id)
                affected.append(child)
                queue.append(child.id)
    return affected


def get_geojson(db: Session, site_id: Optional[int] = None, organization_id: Optional[int] = None) -> dict:
    q = db.query(Router).filter(Router.gps_lat != None, Router.gps_lon != None)
    if organization_id is not None:
        q = q.join(Site, Router.site_id == Site.id).filter(Site.organization_id == organization_id)
    if site_id is not None:
        q = q.filter(Router.site_id == site_id)
    routers = q.all()

    features = []
    for r in routers:
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r.gps_lon, r.gps_lat]},
            "properties": {
                "id": r.id,
                "site_id": r.site_id,
                "site_name": r.site.name if r.site else None,
                "tag_id": r.tag_id,
                "router_name": r.router_name,
                "building": r.building,
                "floor_or_pole": r.floor_or_pole,
                "power_source": r.power_source,
                "status": r.status,
                "management_ip": r.management_ip,
                "bssid_2ghz": r.bssid_2ghz,
                "photo_url": r.photo_url,
                "upstream_router_id": r.upstream_router_id,
                "upstream_router_name": r.upstream_router.router_name if r.upstream_router else None,
            }
        })

    return {"type": "FeatureCollection", "features": features}


def get_uptime_events(db: Session, router_id: int, limit: int = 100) -> List[UptimeEvent]:
    return (
        db.query(UptimeEvent)
        .filter(UptimeEvent.router_id == router_id)
        .order_by(UptimeEvent.recorded_at.desc())
        .limit(limit)
        .all()
    )
