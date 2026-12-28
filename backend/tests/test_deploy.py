import runpy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import model_log
from app.db import Base, database_url, make_engine
from app.main import create_app
from app.migrate import at_head, upgrade
from app.services import usage

ROOT = Path(__file__).resolve().parents[2]


def test_hosted_postgres_urls_use_the_installed_driver():
    assert database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert database_url("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert database_url("postgresql+psycopg://u@h/db") == "postgresql+psycopg://u@h/db"
    assert database_url("sqlite:///./x.db") == "sqlite:///./x.db"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "0")
    app = create_app(f"sqlite:///{tmp_path / 'cron.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def test_the_cron_tick_is_hidden_without_the_secret(client, monkeypatch):
    assert client.post("/v1/cron/tick").status_code == 404
    monkeypatch.setenv("CRON_SECRET", "short")
    assert client.post("/v1/cron/tick", headers={"Authorization": "Bearer short"}).status_code == 404
    monkeypatch.setenv("CRON_SECRET", "a-long-enough-cron-secret")
    assert client.post("/v1/cron/tick", headers={"Authorization": "Bearer wrong-secret-of-same-size"}).status_code == 404
    assert client.post("/v1/cron/tick", headers={"Authorization": "Bearer a-long-enough-cron-secret"}).status_code == 200
    assert client.get("/v1/cron/tick", headers={"Authorization": "Bearer a-long-enough-cron-secret"}).status_code == 200
    assert client.post("/v1/tick").status_code == 404


def test_the_sarvam_count_is_shared_through_the_database(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{tmp_path / 'usage.db'}")
    Base.metadata.create_all(engine)
    count = usage.counter(engine)
    assert [count("2026-12-28"), count("2026-12-28"), count("2026-12-29")] == [1, 2, 1]
    other_instance = usage.counter(engine)
    assert other_instance("2026-12-28") == 3

    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setenv("PUBLIC_DEMO_SARVAM_PER_DAY", "2")
    monkeypatch.delenv("SARVAM_DAILY_CAP", raising=False)
    monkeypatch.setattr(model_log, "record", lambda *a, **k: None)
    model_log.reset_budget()
    model_log.share_count(usage.counter(make_engine(f"sqlite:///{tmp_path / 'cap.db'}")))
    Base.metadata.create_all(make_engine(f"sqlite:///{tmp_path / 'cap.db'}"))
    try:
        model_log._admit("sarvam-105b", "plan")
        model_log._admit("sarvam-105b", "plan")
        with pytest.raises(model_log.SarvamPaused):
            model_log._admit("sarvam-105b", "plan")
    finally:
        model_log.share_count(None)
        model_log.reset_budget()


def test_a_broken_shared_count_falls_back_to_this_instance(monkeypatch):
    monkeypatch.setenv("SARVAM_DAILY_CAP", "1")
    monkeypatch.setattr(model_log, "record", lambda *a, **k: None)
    model_log.reset_budget()

    def broken(day):
        raise ConnectionError("database asleep")

    model_log.share_count(broken)
    try:
        model_log._admit("sarvam-105b", "plan")
        with pytest.raises(model_log.SarvamPaused):
            model_log._admit("sarvam-105b", "plan")
    finally:
        model_log.share_count(None)
        model_log.reset_budget()


def test_the_sarvam_log_goes_to_stdout_on_a_read_only_host(monkeypatch, capsys):
    monkeypatch.setattr(model_log, "LOG_FILE", Path("-"))
    model_log.record("sarvam-105b", "plan", "ok")
    assert '"outcome": "ok"' in capsys.readouterr().out


def test_startup_can_check_the_schema_instead_of_migrating(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'head.db'}")
    upgrade(engine, "0018")
    assert not at_head(engine)
    upgrade(engine)
    assert at_head(engine)


def test_the_vercel_entry_refuses_to_start_without_postgres(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="Postgres"):
        runpy.run_path(str(ROOT / "index.py"))


def test_secrets_and_private_notes_never_ship_to_vercel():
    ignored = (ROOT / ".vercelignore").read_text(encoding="utf-8").split()
    assert ignored[0] == "/*"
    shipped = {line[2:] for line in ignored if line.startswith("!/")}
    assert shipped <= {"index.py", "backend", "web", "vercel.json", "requirements.txt", ".python-version", "backend/app", "backend/requirements.txt", "backend/requirements-postgres.txt"}
    assert "**/key.txt" in ignored and "**/.env" in ignored


def test_a_database_in_an_env_file_is_never_picked_up_by_accident(tmp_path, monkeypatch):
    from app import sarvam

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PGHOST", raising=False)
    monkeypatch.delenv("RAAG_TEST_FLAG", raising=False)
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgresql://x@neon/db\nPGHOST=neon\nRAAG_TEST_FLAG=on\n", encoding="utf-8")
    sarvam.load_env(env)
    import os

    assert "DATABASE_URL" not in os.environ and "PGHOST" not in os.environ
    assert os.environ.pop("RAAG_TEST_FLAG") == "on"


def test_the_vercel_requirements_match_the_backend_pins():
    def pins(path):
        return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith(("-r", "#"))}

    root = pins(ROOT / "requirements.txt")
    backend = {p for p in pins(ROOT / "backend" / "requirements.txt") if not p.startswith("uvicorn")}
    assert backend | pins(ROOT / "backend" / "requirements-postgres.txt") == root
    assert not any(line.startswith("-r") for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines())
