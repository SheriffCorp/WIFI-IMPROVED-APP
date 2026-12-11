# Multi-Site Wi-Fi Network Manager

Site-agnostic Network Asset Inventory, Physical GIS Mapping, Live ICMP Monitoring & MikroTik Reconciliation System.

## Architecture

- **Backend (`backend/`)**: FastAPI + SQLAlchemy (SQLite by default for local dev, PostgreSQL ready via `.env`) + APScheduler ICMP poller + Telegram Bot alerts.
- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS + Leaflet.js (OpenStreetMap) + Zustand.

## Quick Start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Replace SECRET_KEY and BOOTSTRAP_ADMIN_PASSWORD before starting.
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

Database schema changes are managed by Alembic and run automatically at application startup.
For a new database, configure `BOOTSTRAP_ADMIN_PASSWORD` to create the initial Super-Admin.
Never commit `.env`; use a secret manager for deployed environments.

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### Production

```powershell
Copy-Item .env.example ..\.env
# Set the required PostgreSQL, application secret, and bootstrap credentials.
docker compose up --build
```

The container runs database migrations before starting the API and serves the built frontend from the same process.
The Compose stack runs the ICMP poller as a separate service so multiple web workers cannot duplicate polls.

For production, use managed PostgreSQL and external object storage for router photos. Render's filesystem and
free-tier database storage are not durable enough for long-lived application data.
