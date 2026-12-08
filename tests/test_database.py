"""Tests for the database structure and the demo data."""
import sqlite3

import pytest
from werkzeug.security import check_password_hash

from laike.db import get_db
from laike.seed import DEMO_PASSWORD


def test_every_role_has_a_demo_account(app):
    with app.app_context():
        roles = {row["role"] for row in get_db().execute("SELECT role FROM users")}
    assert roles == {"member", "producer", "transporter", "admin"}


def test_passwords_are_hashed_not_plain_text(app):
    """NFR-4: the password itself must never be stored."""
    with app.app_context():
        row = get_db().execute(
            "SELECT password_hash FROM users WHERE email = ?", ("member@laik-e.test",)
        ).fetchone()
    assert row["password_hash"] != DEMO_PASSWORD
    assert DEMO_PASSWORD not in row["password_hash"]
    assert check_password_hash(row["password_hash"], DEMO_PASSWORD)


def test_emails_are_unique_ignoring_case(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                ("Copy", "MEMBER@laik-e.test", "x", "member"),
            )


def test_invalid_role_is_rejected(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            get_db().execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                ("Hacker", "h@laik-e.test", "x", "superuser"),
            )


def test_invalid_order_status_is_rejected(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            get_db().execute("UPDATE sub_orders SET status = 'LOST' WHERE id = 1042")


def test_rating_must_be_between_1_and_5(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            get_db().execute(
                "INSERT INTO reviews (member_id, producer_id, rating) VALUES (?, ?, ?)",
                (7, 2, 6),
            )


def test_sub_orders_start_at_1042_like_the_design(app):
    with app.app_context():
        first = get_db().execute("SELECT MIN(id) AS id FROM sub_orders").fetchone()
    assert first["id"] == 1042


def test_demo_orders_cover_every_status(app):
    with app.app_context():
        statuses = {r["status"] for r in get_db().execute("SELECT status FROM sub_orders")}
    assert statuses == {"PENDING", "READY", "PICKED_UP", "DELIVERED"}


def test_sql_injection_text_is_treated_as_a_value(app):
    """With ? placeholders, an injection attempt just finds nothing."""
    with app.app_context():
        attack = "' OR '1'='1"
        rows = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (attack,)
        ).fetchall()
    assert rows == []


def test_seed_db_command(runner, monkeypatch):
    called = {}

    def fake_seed(db):
        called["yes"] = True

    monkeypatch.setattr("laike.seed.seed", fake_seed)
    result = runner.invoke(args=["seed-db"])
    assert "demo data" in result.output
    assert called


def test_hashing_works_without_scrypt(monkeypatch):
    """
    Regression test: the Python that comes with macOS has no hashlib.scrypt,
    which crashed 'flask seed-db'. Passwords must hash without it.
    """
    import hashlib
    from laike.auth import hash_password, password_matches

    monkeypatch.delattr(hashlib, "scrypt", raising=False)
    stored = hash_password("secret123")
    assert stored.startswith("pbkdf2:sha256")
    assert password_matches(stored, "secret123")
    assert not password_matches(stored, "wrong")
