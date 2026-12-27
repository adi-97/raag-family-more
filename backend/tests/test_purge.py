from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from tests.conftest import wipe


def counts(url):
    with create_engine(url).connect() as con:
        tables = [r[0] for r in con.execute(text("select name from sqlite_master where type='table' and name != 'alembic_version'"))]
        return {t: con.execute(text(f'select count(*) from "{t}"')).scalar() for t in tables}


def test_deleting_a_family_after_a_busy_day_leaves_no_rows_behind(tmp_path):
    url = f"sqlite:///{tmp_path / 'purge.db'}"
    with TestClient(create_app(url, run_worker=False)) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T08:30:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        for at in ("09:05", "13:00", "18:40", "21:00"):
            c.post("/v1/clock", json={"at": f"2026-12-25T{at}:00+05:30"})
            c.post("/v1/tick")
        before = counts(url)
        assert sum(1 for n in before.values() if n) > 20
        assert wipe(c, fam).status_code == 204
        assert c.get(f"/v1/families/{fam}/dashboard").status_code == 404
    assert {t: n for t, n in counts(url).items() if n} == {}
