"""
ICMP ping poller + Root-Cause Correlation + Multi-channel alert service + 30-day DB pruning.
"""
import asyncio
import logging
import subprocess
import platform
import time
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.router import Router, RouterStatus, UptimeEvent
from app.services.router_service import get_blast_radius
from app.services.notifications import dispatch_alert, send_telegram  # noqa: F401

logger = logging.getLogger(__name__)
_background_tasks: set[asyncio.Task] = set()


def _schedule_alert(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)

    def _on_done(t: asyncio.Task) -> None:
        _background_tasks.discard(t)
        if not t.cancelled():
            exc = t.exception()
            if exc:
                logger.error("Alert dispatch failed: %s", exc)

    task.add_done_callback(_on_done)


def _ping_ip_sync(ip: str) -> tuple[bool, float]:
    """Run ICMP ping synchronously in a worker thread."""
    param = "-n" if platform.system().lower() == "windows" else "-c"
    start = time.monotonic()
    try:
        result = subprocess.run(
            ["ping", param, "1", "-w", "1000", ip],
            capture_output=True, timeout=3
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        return result.returncode == 0, round(elapsed_ms, 1)
    except Exception:
        return False, 0.0


async def ping_ip(ip: str) -> tuple[bool, float]:
    """Return (reachable, response_ms) without blocking the event loop."""
    return await asyncio.to_thread(_ping_ip_sync, ip)


def compute_uptime_30d(db: Session, router_id: int) -> float | None:
    since = datetime.now(timezone.utc) - timedelta(days=30)
    events = (
        db.query(UptimeEvent)
        .filter(UptimeEvent.router_id == router_id, UptimeEvent.recorded_at >= since)
        .all()
    )
    if not events:
        return None
    online_count = sum(1 for e in events if e.status == RouterStatus.ONLINE)
    return round((online_count / len(events)) * 100, 1)


async def process_status_alerts(
    db: Session,
    newly_offline: dict[int, Router],
    newly_online: dict[int, Router],
    now: datetime,
):
    """Send root-cause-correlated outage & recovery alerts across all configured channels."""
    if not newly_offline and not newly_online:
        return

    all_offline_ids = {
        r.id for r in db.query(Router).filter(Router.status == RouterStatus.OFFLINE).all()
    }

    for rid, router in newly_offline.items():
        if router.upstream_router_id and router.upstream_router_id in all_offline_ids:
            continue

        site_label = router.site.name if router.site else "Unknown Site"
        downstream = get_blast_radius(db, rid)
        affected_offline = [d for d in downstream if d.id in all_offline_ids]

        subject = f"🔴 [{site_label}] {router.router_name} ({router.tag_id}) WENT OFFLINE"
        plain = (
            f"Location: {router.building or 'Unknown'} · {router.floor_or_pole or ''}\n"
            f"IP: {router.management_ip}\n"
        )
        html = (
            f"🔴 <b>[{site_label}] {router.router_name}</b> ({router.tag_id}) WENT OFFLINE\n"
            f"📍 {router.building or 'Unknown'} · {router.floor_or_pole or ''}\n"
            f"🌐 IP: <code>{router.management_ip}</code>\n"
        )
        if affected_offline:
            names = ", ".join(d.router_name for d in affected_offline[:5])
            more = f" +{len(affected_offline) - 5} more" if len(affected_offline) > 5 else ""
            plain += f"Root-cause impact: {len(affected_offline)} downstream router(s) also offline ({names}{more})\n"
            html += f"⚠️ <b>Root-cause impact:</b> {len(affected_offline)} downstream router(s) also offline ({names}{more})\n"
        ts = now.strftime("%Y-%m-%d %H:%M:%S UTC")
        plain += f"Time: {ts}"
        html += f"⏱ {ts}"
        org_id = router.site.organization_id if router.site else None
        _schedule_alert(dispatch_alert(subject, plain, html, organization_id=org_id))

    for rid, router in newly_online.items():
        site_label = router.site.name if router.site else "Unknown Site"
        org_id = router.site.organization_id if router.site else None
        subject = f"🟢 [{site_label}] {router.router_name} ({router.tag_id}) BACK ONLINE"
        ts = now.strftime("%Y-%m-%d %H:%M:%S UTC")
        plain = f"Location: {router.building or 'Unknown'} · {router.floor_or_pole or ''}\nIP: {router.management_ip}\nTime: {ts}"
        html = (
            f"🟢 <b>[{site_label}] {router.router_name}</b> ({router.tag_id}) BACK ONLINE\n"
            f"📍 {router.building or 'Unknown'} · {router.floor_or_pole or ''}\n"
            f"🌐 IP: <code>{router.management_ip}</code>\n"
            f"⏱ {ts}"
        )
        _schedule_alert(dispatch_alert(subject, plain, html, organization_id=org_id))


async def poll_all_routers():
    """Pings every router with a management_ip, logs latency/uptime, and sends grouped alerts."""
    db: Session = SessionLocal()
    try:
        routers = db.query(Router).filter(Router.management_ip != None, Router.management_ip != "").all()
        if not routers:
            return
        logger.info(f"Polling {len(routers)} routers...")

        now = datetime.now(timezone.utc)
        newly_offline: dict[int, Router] = {}
        newly_online: dict[int, Router] = {}

        for router in routers:
            reachable, response_ms = await ping_ip(router.management_ip)
            new_status = RouterStatus.ONLINE if reachable else RouterStatus.OFFLINE
            old_status = router.status

            router.status = new_status
            router.last_ping_at = now
            if reachable:
                router.last_seen_online = now

            db.add(UptimeEvent(
                router_id=router.id,
                status=new_status,
                response_ms=response_ms if reachable else None,
            ))

            pct = compute_uptime_30d(db, router.id)
            if pct is not None:
                router.uptime_pct_30d = pct

            if old_status != new_status:
                if new_status == RouterStatus.OFFLINE:
                    newly_offline[router.id] = router
                elif new_status == RouterStatus.ONLINE and old_status == RouterStatus.OFFLINE:
                    newly_online[router.id] = router

        db.commit()
        await process_status_alerts(db, newly_offline, newly_online, now)
        logger.info("Poll complete.")
    except Exception as e:
        logger.error(f"Poller error: {e}")
        db.rollback()
    finally:
        db.close()


def prune_old_uptime_events():
    """Delete UptimeEvent rows older than 30 days to keep database size bounded."""
    db: Session = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)
        deleted = db.query(UptimeEvent).filter(UptimeEvent.recorded_at < cutoff).delete()
        db.commit()
        if deleted:
            logger.info(f"Pruned {deleted} uptime events older than 30 days.")
    except Exception as e:
        logger.warning(f"Prune failed: {e}")
        db.rollback()
    finally:
        db.close()
