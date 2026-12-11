from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.core.security import require_admin
from app.models.site import Site
from app.models.router import Router, RouterStatus, UptimeEvent
from app.models.user import User, UserRole
from app.services.monitor import compute_uptime_30d, process_status_alerts

router = APIRouter(prefix="/agent", tags=["site-agent"])


def _get_site_by_token(db: Session, token: Optional[str]) -> Site:
    if not token:
        raise HTTPException(status_code=401, detail="Missing X-Agent-Token header")
    site = db.query(Site).filter(Site.agent_token == token).first()
    if not site:
        raise HTTPException(status_code=401, detail="Invalid agent token")
    return site


class PingReportItem(BaseModel):
    router_id: int
    reachable: bool
    response_ms: Optional[float] = None


class HeartbeatIn(BaseModel):
    results: List[PingReportItem]


@router.get("/targets")
def get_agent_targets(
    x_agent_token: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Remote Site Agent fetches the list of routers + IPs to ping locally."""
    site = _get_site_by_token(db, x_agent_token)
    routers = (
        db.query(Router)
        .filter(Router.site_id == site.id, Router.management_ip != None, Router.management_ip != "")
        .all()
    )
    return {
        "site_id": site.id,
        "site_name": site.name,
        "targets": [{"router_id": r.id, "tag_id": r.tag_id, "ip": r.management_ip} for r in routers],
    }


@router.post("/heartbeat")
async def post_agent_heartbeat(
    data: HeartbeatIn,
    x_agent_token: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Remote Site Agent submits local ping results for this site."""
    site = _get_site_by_token(db, x_agent_token)
    now = datetime.now(timezone.utc)
    newly_offline = {}
    newly_online = {}

    router_map = {r.id: r for r in db.query(Router).filter(Router.site_id == site.id).all()}
    updated = 0

    for item in data.results:
        r = router_map.get(item.router_id)
        if not r:
            continue
        new_status = RouterStatus.ONLINE if item.reachable else RouterStatus.OFFLINE
        old_status = r.status
        r.status = new_status
        r.last_ping_at = now
        if item.reachable:
            r.last_seen_online = now

        db.add(UptimeEvent(
            router_id=r.id,
            status=new_status,
            response_ms=item.response_ms if item.reachable else None,
        ))
        pct = compute_uptime_30d(db, r.id)
        if pct is not None:
            r.uptime_pct_30d = pct

        if old_status != new_status:
            if new_status == RouterStatus.OFFLINE:
                newly_offline[r.id] = r
            elif new_status == RouterStatus.ONLINE and old_status == RouterStatus.OFFLINE:
                newly_online[r.id] = r
        updated += 1

    db.commit()
    await process_status_alerts(db, newly_offline, newly_online, now)
    return {"site_id": site.id, "updated": updated}


@router.get("/script/{site_id}")
def download_agent_script(
    site_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Site).filter(Site.id == site_id)
    if admin.role != UserRole.SUPER_ADMIN:
        q = q.filter(Site.organization_id == admin.organization_id)
    site = q.first()
    if not site:
        raise HTTPException(status_code=404, detail="Site not found")
    if not site.agent_token:
        raise HTTPException(status_code=400, detail="Generate an agent token for this site first")

    base_url = str(request.base_url).rstrip("/")
    script = f'''"""
Standalone Site Poller Agent for {site.name} ({site.code})
Runs on any Raspberry Pi, Linux box, or Windows PC inside the site LAN.
Zero third-party Python dependencies required.
"""
import json, platform, subprocess, time, urllib.request

SERVER_URL = "{base_url}"
AGENT_TOKEN = "{site.agent_token}"
INTERVAL_SECONDS = 60

def ping_ip(ip):
    param = "-n" if platform.system().lower() == "windows" else "-c"
    t0 = time.monotonic()
    try:
        res = subprocess.run(["ping", param, "1", "-w", "1000", ip], capture_output=True, timeout=3)
        return res.returncode == 0, round((time.monotonic() - t0) * 1000, 1)
    except Exception:
        return False, 0.0

def api(path, method="GET", body=None):
    req = urllib.request.Request(
        SERVER_URL + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={{"X-Agent-Token": AGENT_TOKEN, "Content-Type": "application/json"}},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

print(f"Site Agent started for {site.name} -> {{SERVER_URL}}")
while True:
    try:
        targets = api("/api/v1/agent/targets").get("targets", [])
        results = []
        for t in targets:
            ok, ms = ping_ip(t["ip"])
            results.append({{"router_id": t["router_id"], "reachable": ok, "response_ms": ms if ok else None}})
        if results:
            resp = api("/api/v1/agent/heartbeat", method="POST", body={{"results": results}})
            print(f"Reported {{resp.get('updated')}} router(s)")
    except Exception as e:
        print("Agent error:", e)
    time.sleep(INTERVAL_SECONDS)
'''
    return Response(
        content=script,
        media_type="text/x-python",
        headers={"Content-Disposition": f"attachment; filename=site_agent_{site.code.lower()}.py"},
    )
