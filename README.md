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
# Optional: copy .env.example to .env and configure PostgreSQL & Telegram
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.
