@echo off
cd /d "%~dp0backend"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -e ".[dev]"
)
if not exist .env copy .env.example .env
set DEMO_MODE=1
start "" http://127.0.0.1:8765/
.venv\Scripts\python.exe -m uvicorn --factory app.main:create_app --port 8765
