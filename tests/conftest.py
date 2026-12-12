"""
Shared test setup (pytest "fixtures").

Every test gets a brand-new app with its own temporary database filled
with the demo data, so tests never touch the real database and never
affect each other.
"""
import os
import tempfile

import pytest

from laike import create_app
from laike.db import get_db, init_db
from laike.seed import seed


@pytest.fixture
def app(tmp_path):
    db_fd, db_path = tempfile.mkstemp()
    app = create_app({"TESTING": True, "DATABASE": db_path,
                      "UPLOAD_FOLDER": str(tmp_path / "uploads")})

    with app.app_context():
        init_db()
        seed(get_db())

    yield app

    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    """A fake browser that can call the app's URLs."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Runs terminal commands such as 'flask init-db'."""
    return app.test_cli_runner()
