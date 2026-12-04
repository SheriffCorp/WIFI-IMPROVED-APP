@echo off
title Wi-Fi Network Manager
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv backend\.venv
    backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
)

if not exist "frontend\dist\index.html" (
    echo Building frontend...
    cd frontend
    call npm install
    call npm run build
    cd ..
)

echo Starting Wi-Fi Network Manager at http://localhost:8000
start "" http://localhost:8000
cd backend
.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000
