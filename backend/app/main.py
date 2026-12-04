from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import text
import os, logging

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.security import hash_password
from app.models import (
    site as _site_model,
    router as _router_model,
    user as _user_model,
    settings as _settings_model,
    maintenance as _maintenance_model,
)
from app.models.user import User, UserRole
from app.api.routes import routers, mikrotik, sites, auth, settings as settings_routes
from app.services.monitor import poll_all_routers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def _ensure_sqlite_columns():
    """Add new columns to existing SQLite tables if upgrading an existing DB."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    with engine.connect() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(sites)"))}
        migrations = {
            "mikrotik_host": "ALTER TABLE sites ADD COLUMN mikrotik_host VARCHAR(100)",
            "mikrotik_port": "ALTER TABLE sites ADD COLUMN mikrotik_port INTEGER DEFAULT 8728",
            "mikrotik_user": "ALTER TABLE sites ADD COLUMN mikrotik_user VARCHAR(64)",
            "mikrotik_password": "ALTER TABLE sites ADD COLUMN mikrotik_password VARCHAR(128)",
        }
        for col, ddl in migrations.items():
            if col not in cols:
                conn.execute(text(ddl))

        r_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(routers)"))}
        r_migrations = {
            "purchase_cost": "ALTER TABLE routers ADD COLUMN purchase_cost FLOAT",
            "installed_at": "ALTER TABLE routers ADD COLUMN installed_at VARCHAR(20)",
        }
        for col, ddl in r_migrations.items():
            if col not in r_cols:
                conn.execute(text(ddl))

        s_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(app_settings)"))}
        s_migrations = {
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
        }
        for col, ddl in s_migrations.items():
            if col not in s_cols:
                conn.execute(text(ddl))
        conn.commit()


def _seed_default_admin():
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(
                username="admin",
                full_name="System Administrator",
                hashed_password=hash_password("admin123"),
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.info("Seeded default admin user (admin / admin123)")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns()
    _seed_default_admin()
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
        scheduler.start()
        logger.info(f"Poller started — interval: {settings.PING_INTERVAL_SECONDS}s")

    yield

    if start_poller and scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="Multi-Site Wi-Fi Network Management API",
    version="1.2.0",
    description="Site-agnostic asset inventory, live monitoring, auth, and GIS map for Wi-Fi networks.",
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


# Serve built React frontend (single-port production mode)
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
