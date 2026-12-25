import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def purpose(view, key):
    return next(p for p in view["purposes"] if p["key"] == key)


def labels(view, key):
    return [a["label"] for a in purpose(view, key)["apps"]]


def test_dashboard_shows_defaults_without_writing(client, fam):
    view = client.get(f"/v1/families/{fam}/dashboard").json()["apps"]
    assert labels(view, "doctor") == ["Practo", "Apollo 24|7"]
    assert purpose(view, "doctor")["apps"][0]["id"] is None
    assert any(c["key"] == "bigbasket" for c in view["catalog"])


def test_add_catalog_and_custom_apps(client, fam):
    base = f"/v1/families/{fam}/apps"
    view = client.post(base, json={"purpose": "doctor", "app_key": "tata1mg"}).json()
    assert labels(view, "doctor") == ["Practo", "Apollo 24|7", "Tata 1mg"]
    view = client.post(base, json={"purpose": "electricity", "label": "TANGEDCO", "url": "https://www.tnebnet.org/"}).json()
    assert labels(view, "electricity")[-1] == "TANGEDCO"
    assert client.get(f"/v1/families/{fam}/dashboard").json()["apps"] == view


def test_priority_move_and_remove(client, fam):
    base = f"/v1/families/{fam}/apps"
    view = client.get(base).json()
    apollo = purpose(view, "doctor")["apps"][1]["id"]
    view = client.post(f"{base}/{apollo}/move", json={"position": 0}).json()
    assert labels(view, "doctor") == ["Apollo 24|7", "Practo"]
    view = client.delete(f"{base}/{apollo}").json()
    assert labels(view, "doctor") == ["Practo"]


@pytest.mark.parametrize("body", [
    {"purpose": "space", "app_key": "paytm"},
    {"purpose": "doctor", "app_key": "nope"},
    {"purpose": "doctor"},
    {"purpose": "doctor", "app_key": "practo"},
    {"purpose": "doctor", "label": "Evil", "url": "javascript:alert(1)"},
])
def test_bad_adds(client, fam, body):
    assert client.post(f"/v1/families/{fam}/apps", json=body).status_code == 422


def test_other_family_link_is_not_found(client, fam):
    view = client.get(f"/v1/families/{fam}/apps").json()
    link = purpose(view, "doctor")["apps"][0]["id"]
    other = client.post("/v1/families", json={"name": "Ravi", "language": "hi-IN"}).json()["id"]
    assert client.delete(f"/v1/families/{other}/apps/{link}").status_code == 404
