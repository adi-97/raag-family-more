import pytest



@pytest.fixture
def chat(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in rows if m["role"] == "elder")
    return lambda text, language="en-IN": client.post(f"/v1/link/{token}/chat", json={"text": text, "language": language}).json()


def test_she_steps_through_every_insight(chat):
    first = chat("Tell me about my bills")
    assert first["joy"] == {"activity": "bills", "open": True}
    total = first["steps"]["of"]
    assert total >= 2 and first["reply"].startswith(f"1/{total}.")
    second = chat("next")
    assert second["reply"].startswith(f"2/{total}.")
    assert chat("go back")["reply"].startswith(f"1/{total}.")
    assert chat("again")["reply"].startswith(f"1/{total}.")
    for _ in range(total - 1):
        last = chat("next")
    assert "last one" in last["reply"]
    done = chat("next")
    assert done["joy"] == {"activity": "bills", "open": False}


def test_follow_up_question_is_answered_and_stays_open(chat):
    chat("what are my bills")
    r = chat("how much is the total this month?")
    assert "₹" in r["reply"] and r["joy"]["open"]


def test_tamil_bills(chat):
    r = chat("கரண்ட் பில் பற்றி சொல்லுங்க", "ta-IN")
    assert r["joy"]["activity"] == "bills"
    assert any("\u0b80" <= ch <= "\u0bff" for ch in r["reply"])
    assert chat("அடுத்தது", "ta-IN")["reply"].startswith("2/")


def test_paying_a_bill_is_not_a_bills_tour(chat):
    r = chat("I paid the electricity bill 900 rupees")
    assert r.get("joy", {}).get("activity") != "bills"
