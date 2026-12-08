"""Tests for the pages and the API that exist so far."""


def test_landing_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "The weekly farmers' market, online" in html
    # Accessibility basics
    assert '<html lang="en">' in html
    assert "Skip to main content" in html
    assert 'name="viewport"' in html


def test_week_api_returns_json(client):
    response = client.get("/api/week")
    assert response.status_code == 200
    data = response.get_json()
    assert data["phase"] in {"publish", "order", "pack", "collect", "closed"}
    assert isinstance(data["ordering_open"], bool)
    assert isinstance(data["publishing_open"], bool)


def test_unknown_page_gives_404(client):
    assert client.get("/this-page-does-not-exist").status_code == 404
