from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os, logging
from pathlib import Path
from alembic import command
from alembic.config import Config

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.scheduler import scheduler
from app.core.security import hash_password, verify_password
from app.models import (
    organization as _org_model,
    site as _site_model,
    router as _router_model,
    user as _user_model,
    auth_attempt as _auth_attempt_model,
    settings as _settings_model,
    maintenance as _maintenance_model,
    audit as _audit_model,
)
from app.models.organization import Organization, PlanTier, OrgStatus
from app.models.site import Site
from app.models.settings import AppSettings
from app.models.user import User, UserRole
from app.api.routes import routers, mikrotik, sites, auth, settings as settings_routes, admin, audit, agent
from app.services.monitor import poll_all_routers, prune_old_uptime_events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _run_database_migrations():
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")


def _seed_defaults():
    db = SessionLocal()
    try:
        # Ensure at least one default organization exists for legacy/owner sites
        default_org = db.query(Organization).first()
        if not default_org:
            default_org = Organization(
                name="Primary Network",
                slug="primary-network",
                plan=PlanTier.ENTERPRISE,
                status=OrgStatus.ACTIVE,
                max_sites=999,
                max_routers=10000,
            )
            db.add(default_org)
            db.commit()
            db.refresh(default_org)

        # Backfill any orphaned sites onto default_org
        db.query(Site).filter(Site.organization_id == None).update({"organization_id": default_org.id})
        db.commit()

        # Create the first platform administrator only from explicit bootstrap configuration.
        if db.query(User).count() == 0:
            if not settings.BOOTSTRAP_ADMIN_PASSWORD:
                raise RuntimeError(
                    "No users exist. Set BOOTSTRAP_ADMIN_PASSWORD (and optionally "
                    "BOOTSTRAP_ADMIN_USERNAME/BOOTSTRAP_ADMIN_EMAIL) before starting the application."
                )
            db.add(User(
                organization_id=default_org.id,
                username=settings.BOOTSTRAP_ADMIN_USERNAME,
                email=settings.BOOTSTRAP_ADMIN_EMAIL or None,
                full_name="Platform Super-Admin",
                hashed_password=hash_password(settings.BOOTSTRAP_ADMIN_PASSWORD),
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                email_verified=True,
            ))
            db.commit()
            logger.info("Seeded configured platform super-admin")
        else:
            has_super = db.query(User).filter(User.role == UserRole.SUPER_ADMIN).first()
            if not has_super:
                raise RuntimeError(
                    "No Super-Admin user exists. Configure BOOTSTRAP_ADMIN_PASSWORD "
                    "and run the bootstrap process before starting the application."
                )

        if db.query(AppSettings).count() == 0:
            db.add(AppSettings(brand_name="Wi-Fi Network Manager", ping_interval_seconds=settings.PING_INTERVAL_SECONDS))
            db.commit()

        for legacy_admin in db.query(User).filter(User.username == "admin").all():
            if verify_password("admin123", legacy_admin.hashed_password):
                legacy_admin.must_change_password = True
                db.commit()
                logger.warning("Legacy admin123 password detected; password change is required")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _run_database_migrations()
    _seed_defaults()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    start_poller = os.environ.get("DISABLE_POLLER") != "1"
    if start_poller:
        scheduler.add_job(
            poll_all_routers,
            "interval",
            seconds=settings.PING_INTERVAL_SECONDS,
            id="ping_poller",
            replace_existing=True,
        )
        scheduler.add_job(
            prune_old_uptime_events,
            "interval",
            hours=24,
            id="prune_uptime",
            replace_existing=True,
        )
        scheduler.start()
        logger.info(f"Poller started — interval: {settings.PING_INTERVAL_SECONDS}s")

    yield

    if start_poller and scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="Multi-Site Wi-Fi Network Management SaaS API",
    version="2.0.0",
    description="Multi-tenant Wi-Fi asset inventory, monitoring, subscriptions, and GIS map.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")
app.include_router(agent.router, prefix="/api/v1")
app.include_router(settings_routes.router, prefix="/api/v1")
app.include_router(sites.router, prefix="/api/v1")
app.include_router(routers.router, prefix="/api/v1")
app.include_router(mikrotik.router, prefix="/api/v1")


@app.get("/")
def root():
    if FRONTEND_DIST:
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))
    return {"message": "Multi-Site Wi-Fi Network Management API", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}


_dist_candidates = [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")),
    "/app/frontend/dist",
]
FRONTEND_DIST = next((p for p in _dist_candidates if os.path.isdir(p)), None)

if FRONTEND_DIST:
    assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "uploads/")):
            raise HTTPException(status_code=404, detail="Not found")
        dist_root = os.path.abspath(FRONTEND_DIST)
        candidate = os.path.abspath(os.path.join(dist_root, full_path))
        if os.path.commonpath([dist_root, candidate]) != dist_root:
            raise HTTPException(status_code=404, detail="Not found")
        if full_path and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(dist_root, "index.html"))
