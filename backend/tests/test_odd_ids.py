import re

import pytest

from tests.test_users import _signup

ODD = ["+1", "1.0", "%201", "%2B1", "01.", "1e0", "１"]


def _routes(app):
    for path, methods in app.openapi()["paths"].items():
        if re.match(r"^/v1/(families|sim/calls)/\{", path):
            for method in methods:
                yield method.upper(), path


@pytest.fixture
def owned(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    _signup(client, "Priya", "priya@example.com", claim_family_id=fam)
    return fam


def test_every_family_route_refuses_an_odd_id(client, owned):
    routes = list(_routes(client.app))
    assert len(routes) > 100
    leaks = []
    for method, path in routes:
        for odd in ODD:
            first = re.sub(r"\{[a-z_]+\}", odd, path, count=1)
            url = re.sub(r"\{[a-z_]+\}", "1", first)
            status = client.request(method, url, json={}).status_code
            if status not in (401, 404):
                leaks.append((method, url, status))
    assert leaks == []


@pytest.mark.parametrize("odd", ODD)
def test_the_call_list_refuses_an_odd_family(client, owned, odd):
    assert client.get(f"/v1/sim/calls?family_id={odd}").status_code in (401, 404)


def test_a_plain_id_still_needs_sign_in(client, owned):
    assert client.get(f"/v1/families/{owned}/dashboard").status_code == 401
