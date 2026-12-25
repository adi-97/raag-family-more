import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import news

FEED = b"""<rss><channel>
<item><title>Rain in Chennai - The Hindu</title><link>https://news.example/1</link><source url="https://thehindu.com">The Hindu</source></item>
<item><title>No link here</title><link>javascript:alert(1)</link></item>
<item><title>Temple festival begins - Dinamani</title><link>https://news.example/2</link><source>Dinamani</source></item>
</channel></rss>"""


def test_headlines_drop_the_source_suffix_and_unsafe_links():
    rows = news._parse(FEED)
    assert [(h.title, h.source) for h in rows] == [("Rain in Chennai", "The Hindu"), ("Temple festival begins", "Dinamani")]


def test_feed_is_cached_and_survives_an_outage(monkeypatch):
    calls = []
    monkeypatch.setenv("NEWS_FEED", "1")
    monkeypatch.setattr(news, "_cache", {})
    monkeypatch.setattr(news, "_download", lambda language: calls.append(language) or news._parse(FEED))
    assert len(news.headlines("ta-IN")) == 2 and len(news.headlines("ta-IN")) == 2
    assert calls == ["ta-IN"]


@pytest.fixture
def link(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        yield c, next(m["link_token"] for m in members if m["role"] == "elder")


def test_her_news_page_links_a_paper_in_her_language(link, monkeypatch):
    c, token = link
    monkeypatch.setattr(news, "headlines", lambda language: news._parse(FEED))
    body = c.get(f"/v1/link/{token}/news").json()
    assert body["language"] == "ta-IN" and body["site"]["url"] == "https://www.hindutamil.in/"
    assert len(body["headlines"]) == 2
    assert c.get(f"/v1/link/{token}/news?language=en-IN").json()["site"]["name"] == "The Hindu"
