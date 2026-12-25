import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


def test_games_static_assets_are_served(client):
    page = client.get("/static/games.html")
    assert page.status_code == 200
    assert "js/games.js" in page.text
    assert 'data-game="tictactoe"' in page.text
    assert 'data-game="sudoku"' in page.text
    assert 'data-game="crossword"' in page.text
    assert 'data-game="garden"' in page.text

    css = client.get("/static/css/games.css")
    assert css.status_code == 200
    assert ".ttt-board" in css.text
    assert ".sudoku-board" in css.text
    assert ".cw-grid" in css.text

    garden_css = client.get("/static/css/garden.css")
    assert garden_css.status_code == 200
    assert ".garden-canvas" in garden_css.text
    assert ".garden-dpad" in garden_css.text

    garden_js = client.get("/static/js/garden.js")
    assert garden_js.status_code == 200
    assert "LAYOUT" in garden_js.text
    assert "steerGarden" in garden_js.text

    js = client.get("/static/js/games.js")
    assert js.status_code == 200
    assert "SUDOKU_4" in js.text
    assert "SUDOKU_9" in js.text
    assert "PUZZLES_CW" in js.text


def test_games_page_route_uses_absolute_assets(client):
    page = client.get("/games")
    assert page.status_code == 200
    assert 'src="/static/js/games.js"' in page.text
    assert 'href="/static/css/games.css"' in page.text
