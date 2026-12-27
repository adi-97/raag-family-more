def _elder_token(client):
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    return fam, next(m["link_token"] for m in members if m["role"] == "elder")


def test_an_emergency_gets_through_after_the_chat_limit(client):
    fam, token = _elder_token(client)
    for _ in range(20):
        client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "en-IN"})
    assert client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "en-IN"}).status_code == 429
    r = client.post(f"/v1/link/{token}/chat", json={"text": "help me, I fell and I can't get up", "language": "en-IN"})
    assert r.status_code == 200
    assert "112" in r.json()["reply"]


def test_a_bad_body_after_the_limit_is_still_limited(client):
    fam, token = _elder_token(client)
    for _ in range(20):
        client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "en-IN"})
    assert client.post(f"/v1/link/{token}/chat", content=b"not json", headers={"content-type": "application/json"}).status_code == 429
