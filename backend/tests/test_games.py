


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
