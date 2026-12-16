"""
Browser (end-to-end) tests: a real Chromium browser clicks through laik-e
like a user would, so the HTML, CSS and JavaScript are tested together with
the Flask backend.

These tests are optional and are NOT run by a plain `pytest` (that only runs
tests/). To run them:

    pip install playwright
    playwright install chromium
    pytest e2e

A real laik-e server is started in the background on a free port with its
own temporary database, so your own database is never touched.
"""
import logging
import threading

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")

from werkzeug.serving import make_server  # noqa: E402

from laike import create_app  # noqa: E402
from laike.db import get_db, init_db  # noqa: E402
from laike.seed import seed  # noqa: E402

PASSWORD = "Demo1234!"


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("e2e")
    return create_app({
        "TESTING": True,
        "DATABASE": str(folder / "e2e.sqlite"),
        "UPLOAD_FOLDER": str(folder / "uploads"),
        "DEMO_MODE": True,              # weekly rules off, so tests run any day
        "SECRET_KEY": "e2e-tests",
    })


@pytest.fixture(scope="session")
def server(app):
    """Starts laik-e in a background thread and returns its address."""
    with app.app_context():
        init_db()
        seed(get_db())
    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # no log line per request
    http = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()


@pytest.fixture(autouse=True)
def fresh_data(app, server):
    """Every test starts from the same demo data."""
    with app.app_context():
        init_db()
        seed(get_db())


@pytest.fixture(scope="session")
def browser():
    with playwright_api.sync_playwright() as p:
        chromium = p.chromium.launch()
        yield chromium
        chromium.close()


class Phone:
    """One user's browser tab, sized like a smartphone (375 × 812)."""

    def __init__(self, browser, base):
        self.base = base
        self.context = browser.new_context(viewport={"width": 375, "height": 812})
        self.page = self.context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("dialog", lambda dialog: self.errors.append("alert: " + dialog.message))

    def go(self, path):
        self.page.goto(self.base + path)
        self.page.wait_for_load_state("networkidle")
        return self.page

    def login(self, email, home):
        page = self.go("/login")
        page.fill("#email", email)
        page.fill("#password", PASSWORD)
        page.click("button[type=submit]")
        page.wait_for_url(f"**{home}")
        page.wait_for_load_state("networkidle")
        return page


@pytest.fixture
def phone(browser, server):
    """Opens a new phone-sized browser; fails the test on any JavaScript error."""
    opened = []

    def open_phone():
        p = Phone(browser, server)
        opened.append(p)
        return p

    yield open_phone
    for p in opened:
        p.context.close()
        assert p.errors == [], f"JavaScript errors or alerts: {p.errors}"
