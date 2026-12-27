import pytest

from app.services import music


class FakeFinder:
    def __init__(self):
        self.asked = []

    def find(self, query, limit):
        self.asked.append(query)
        slug = "".join(ch for ch in query.lower() if ch.isalnum())[:9].ljust(9, "x")
        return [music.Track(f"{query} {i}", f"{slug}{i:02d}") for i in range(min(limit, 3))]


@pytest.fixture
def finder():
    fake = FakeFinder()
    music.set_finder(fake)
    yield fake
    music.set_finder(music.NullFinder())


@pytest.fixture
def chat(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    rows = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in rows if m["role"] == "elder")
    return lambda text, language="en-IN": client.post(f"/v1/link/{token}/chat", json={"text": text, "language": language}).json()


def test_artist_plays_a_queue_at_once(chat, finder):
    r = chat("Play some Ilaiyaraaja songs")
    tracks = r["music"]["tracks"]
    assert len(tracks) == 3 and all(len(t["video_id"]) == 11 for t in tracks)
    assert any("Ilaiyaraaja" in q for q in finder.asked)
    assert "link" not in r


def test_favourites_play_in_her_saved_order(chat, finder):
    r = chat("Play my favourite songs")
    titles = [t["title"] for t in r["music"]["tracks"]]
    assert titles[0].startswith("Kurai Ondrum Illai") and "Vishnu Sahasranamam · M.S. Subbulakshmi" in titles
    assert not any("Ponniyin" in t for t in titles)
    assert "favourite" in r["reply"]


def test_resolved_favourites_are_remembered(chat, finder):
    chat("Play my favourite songs")
    asked = len(finder.asked)
    chat("Play my favourite songs")
    assert len(finder.asked) == asked


def test_devotional_mixes_bhajans_and_search(chat, finder):
    r = chat("Play devotional music")
    titles = [t["title"] for t in r["music"]["tracks"]]
    assert titles[0] == "Vishnu Sahasranamam · M.S. Subbulakshmi"
    assert len(titles) > 1
    assert "devotional" in r["reply"]


def test_tamil_devotional(chat, finder):
    r = chat("பக்தி பாட்டு போடு", "ta-IN")
    assert r["music"]["tracks"]
    assert "பக்தி" in r["reply"]


def test_without_a_finder_it_falls_back_to_a_link(chat):
    music.set_finder(music.NullFinder())
    r = chat("Play some Ilaiyaraaja songs")
    assert "music" not in r
    assert "youtube.com/results" in r["link"]["url"]


@pytest.mark.parametrize("text,kind", [
    ("play my favourite songs", music.FAVOURITES),
    ("எனக்கு பிடித்த பாட்டு", music.FAVOURITES),
    ("मेरे पसंदीदा गाने चलाओ", music.FAVOURITES),
    ("play devotional music", music.DEVOTIONAL),
    ("भजन सुनाओ", music.DEVOTIONAL),
    ("play Ilaiyaraaja songs", None),
])
def test_kind_of(text, kind):
    assert music.kind_of(text) == kind
