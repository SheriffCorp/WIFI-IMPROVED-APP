from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from sqlalchemy import text, inspect
import os, logging

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.scheduler import scheduler
from app.core.security import hash_password
from app.models import (
    organization as _org_model,
    site as _site_model,
    router as _router_model,
    user as _user_model,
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


def _ensure_schema_migrations():
    """Add new columns safely on existing SQLite or PostgreSQL databases."""
    insp = inspect(engine)
    is_pg = not settings.DATABASE_URL.startswith("sqlite")

    with engine.connect() as conn:
        # Ensure PostgreSQL UserRole enum includes SUPER_ADMIN
        if is_pg:
            try:
                conn.execute(text("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'SUPER_ADMIN'"))
                conn.commit()
            except Exception:
                conn.rollback()

        if insp.has_table("users"):
            u_cols = {c["name"] for c in insp.get_columns("users")}
            u_ddls = {
                "organization_id": "ALTER TABLE users ADD COLUMN organization_id INTEGER",
                "email": "ALTER TABLE users ADD COLUMN email VARCHAR(160)",
                "phone": "ALTER TABLE users ADD COLUMN phone VARCHAR(40)",
                "email_verified": "ALTER TABLE users ADD COLUMN email_verified BOOLEAN DEFAULT TRUE NOT NULL",
                "verification_token": "ALTER TABLE users ADD COLUMN verification_token VARCHAR(128)",
                "reset_token": "ALTER TABLE users ADD COLUMN reset_token VARCHAR(128)",
                "token_expires_at": "ALTER TABLE users ADD COLUMN token_expires_at TIMESTAMP",
            }
            for col, ddl in u_ddls.items():
                if col not in u_cols:
                    conn.execute(text(ddl))

        if insp.has_table("sites"):
            s_cols = {c["name"] for c in insp.get_columns("sites")}
            for col, ddl in {
                "organization_id": "ALTER TABLE sites ADD COLUMN organization_id INTEGER",
                "mikrotik_host": "ALTER TABLE sites ADD COLUMN mikrotik_host VARCHAR(100)",
                "mikrotik_port": "ALTER TABLE sites ADD COLUMN mikrotik_port INTEGER DEFAULT 8728",
                "mikrotik_user": "ALTER TABLE sites ADD COLUMN mikrotik_user VARCHAR(64)",
                "mikrotik_password": "ALTER TABLE sites ADD COLUMN mikrotik_password VARCHAR(128)",
                "agent_token": "ALTER TABLE sites ADD COLUMN agent_token VARCHAR(128)",
            }.items():
                if col not in s_cols:
                    conn.execute(text(ddl))

        if insp.has_table("routers"):
            r_cols = {c["name"] for c in insp.get_columns("routers")}
            for col, ddl in {
                "purchase_cost": "ALTER TABLE routers ADD COLUMN purchase_cost FLOAT",
                "installed_at": "ALTER TABLE routers ADD COLUMN installed_at VARCHAR(20)",
            }.items():
                if col not in r_cols:
                    conn.execute(text(ddl))

        if insp.has_table("app_settings"):
            st_cols = {c["name"] for c in insp.get_columns("app_settings")}
            for col, ddl in {
                "organization_id": "ALTER TABLE app_settings ADD COLUMN organization_id INTEGER",
                "smtp_host": "ALTER TABLE app_settings ADD COLUMN smtp_host VARCHAR(120)",
                "smtp_port": "ALTER TABLE app_settings ADD COLUMN smtp_port INTEGER DEFAULT 587",
                "smtp_user": "ALTER TABLE app_settings ADD COLUMN smtp_user VARCHAR(120)",
                "smtp_password": "ALTER TABLE app_settings ADD COLUMN smtp_password VARCHAR(200)",
                "alert_emails": "ALTER TABLE app_settings ADD COLUMN alert_emails VARCHAR(500)",
                "sms_provider": "ALTER TABLE app_settings ADD COLUMN sms_provider VARCHAR(32)",
                "sms_username": "ALTER TABLE app_settings ADD COLUMN sms_username VARCHAR(120)",
                "sms_api_key": "ALTER TABLE app_settings ADD COLUMN sms_api_key VARCHAR(200)",
                "sms_sender_id": "ALTER TABLE app_settings ADD COLUMN sms_sender_id VARCHAR(40)",
                "alert_phones": "ALTER TABLE app_settings ADD COLUMN alert_phones VARCHAR(500)",
                "whatsapp_provider": "ALTER TABLE app_settings ADD COLUMN whatsapp_provider VARCHAR(32)",
                "whatsapp_phone_id": "ALTER TABLE app_settings ADD COLUMN whatsapp_phone_id VARCHAR(120)",
                "whatsapp_token": "ALTER TABLE app_settings ADD COLUMN whatsapp_token VARCHAR(300)",
                "whatsapp_to": "ALTER TABLE app_settings ADD COLUMN whatsapp_to VARCHAR(500)",
                "webhook_url": "ALTER TABLE app_settings ADD COLUMN webhook_url VARCHAR(500)",
            }.items():
                if col not in st_cols:
                    conn.execute(text(ddl))
            if is_pg:
                try:
                    conn.execute(text("CREATE SEQUENCE IF NOT EXISTS app_settings_id_seq"))
                    conn.execute(text("ALTER TABLE app_settings ALTER COLUMN id SET DEFAULT nextval('app_settings_id_seq')"))
                    conn.execute(text("SELECT setval('app_settings_id_seq', COALESCE((SELECT MAX(id) FROM app_settings), 0) + 1, false)"))
                except Exception:
                    conn.rollback()
        conn.commit()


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

        # Promote initial admin to SUPER_ADMIN or seed one if none exist
        if db.query(User).count() == 0:
            db.add(User(
                organization_id=default_org.id,
                username="admin",
                full_name="Platform Super-Admin",
                hashed_password=hash_password("admin123"),
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                email_verified=True,
            ))
            db.commit()
            logger.info("Seeded default super-admin user (admin / admin123)")
        else:
            has_super = db.query(User).filter(User.role == UserRole.SUPER_ADMIN).first()
            if not has_super:
                first_admin = db.query(User).filter(User.username == "admin").first() or db.query(User).first()
                if first_admin:
                    first_admin.role = UserRole.SUPER_ADMIN
                    first_admin.email_verified = True
                    db.commit()

        if db.query(AppSettings).count() == 0:
            db.add(AppSettings(brand_name="Wi-Fi Network Manager", ping_interval_seconds=settings.PING_INTERVAL_SECONDS))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_schema_migrations()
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
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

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
        candidate = os.path.join(FRONTEND_DIST, full_path)
        if full_path and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))
