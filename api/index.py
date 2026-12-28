import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("RUN_WORKER", "0")
os.environ.setdefault("SARVAM_LOG", "-")
os.environ.setdefault("MIGRATE_ON_START", "0")
os.environ.setdefault("TRUST_PROXY", "1")

if not os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql")):
    raise RuntimeError("set DATABASE_URL to a hosted Postgres database")

from app.main import create_app

app = create_app(run_worker=False)
