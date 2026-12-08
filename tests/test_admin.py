"""Tests for the administrator features (FR-21, FR-22, FR-23)."""
import pytest

from laike.db import get_db
from laike.seed import DEMO_PASSWORD


def login_as(client, email):
    client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})


@pytest.fixture
def admin(client):
    login_as(client, "admin@laik-e.test")
    return client


def user_id(app, email):
    with app.app_context():
        return get_db().execute("SELECT id FROM users WHERE email = ?",
                                (email,)).fetchone()["id"]


# ------------------------------------------------------------ access

@pytest.mark.parametrize("email", ["member@laik-e.test", "producer@laik-e.test",
                                   "transporter@laik-e.test"])
def test_only_admins_can_use_the_admin_api(client, email):
    login_as(client, email)
    assert client.get("/api/admin/users").status_code == 403
    assert client.post("/api/admin/users/1/block", json={}).status_code == 403


def test_visitors_cannot_use_the_admin_api(client):
    assert client.get("/api/admin/stats").status_code == 401


@pytest.mark.parametrize("url", ["/admin", "/admin/users", "/admin/users/1"])
def test_admin_pages(client, url):
    assert client.get(url).status_code == 302             # visitor -> login
    login_as(client, "member@laik-e.test")
    assert client.get(url).status_code == 403             # wrong role
    client.post("/api/auth/logout", json={})
    login_as(client, "admin@laik-e.test")
    assert client.get(url).status_code == 200             # admin


# ------------------------------------------------------------ overview

def test_stats(admin):
    stats = admin.get("/api/admin/stats").get_json()
    assert stats["members"] == 2
    assert stats["producers"] == 4
    assert stats["transporters"] == 1
    assert stats["blocked"] == 1
    assert len(stats["newest"]) == 5


# ------------------------------------------------------------ FR-21 list

def names(response):
    return {u["name"] for u in response.get_json()["users"]}


def test_list_shows_name_role_and_status(admin):
    users = admin.get("/api/admin/users").get_json()["users"]
    assert len(users) == 8
    assert {"name", "role", "status"} <= set(users[0])


def test_filter_by_role(admin):
    assert names(admin.get("/api/admin/users?role=member")) == {
        "Elena Papazekou", "Giorgos Kanellos"}


def test_filter_by_status(admin):
    assert names(admin.get("/api/admin/users?status=blocked")) == {"Fake Farm Ltd"}


def test_search_by_name(admin):
    assert names(admin.get("/api/admin/users?q=tzok")) == {"Mpampis Tzokas"}


def test_search_by_email(admin):
    assert names(admin.get("/api/admin/users?q=transporter@")) == {"Stamatis Giozoglou"}


def test_filters_combine(admin):
    assert names(admin.get("/api/admin/users?role=producer&status=active&q=a")) == {
        "Mpampis Tzokas", "Maria Lykou", "Kostas Dimou"}


def test_unknown_filter_values_are_ignored(admin):
    assert len(admin.get("/api/admin/users?role=king&status=x").get_json()["users"]) == 8


def test_search_is_safe_from_sql_injection(admin):
    response = admin.get("/api/admin/users?q=' OR 1=1 --")
    assert response.status_code == 200
    assert response.get_json()["users"] == []


# ------------------------------------------------------------ details

def test_user_details(admin, app):
    data = admin.get(f"/api/admin/users/{user_id(app, 'producer@laik-e.test')}").get_json()
    assert data["name"] == "Mpampis Tzokas"
    assert data["activity"] == "Tzokas Farm · 5 products"
    assert "password_hash" not in data          # never send the hash to the browser


def test_unknown_user_gives_404(admin):
    assert admin.get("/api/admin/users/9999").status_code == 404


# ------------------------------------------------------------ FR-22 / FR-23

def test_block_then_user_cannot_log_in(admin, app):
    uid = user_id(app, "member@laik-e.test")
    response = admin.post(f"/api/admin/users/{uid}/block", json={})
    assert response.get_json()["status"] == "blocked"

    other = app.test_client()
    result = other.post("/api/auth/login",
                        json={"email": "member@laik-e.test", "password": DEMO_PASSWORD})
    assert result.status_code == 403


def test_blocking_logs_out_a_user_who_is_already_logged_in(admin, app):
    member = app.test_client()
    login_as(member, "member@laik-e.test")
    assert member.get("/api/me").status_code == 200

    admin.post(f"/api/admin/users/{user_id(app, 'member@laik-e.test')}/block", json={})
    assert member.get("/api/me").status_code == 401


def test_unblock_lets_the_user_log_in_again(admin, app):
    uid = user_id(app, "fake@laik-e.test")
    assert admin.post(f"/api/admin/users/{uid}/unblock", json={}).get_json()["status"] == "active"
    other = app.test_client()
    result = other.post("/api/auth/login",
                        json={"email": "fake@laik-e.test", "password": DEMO_PASSWORD})
    assert result.status_code == 200


def test_admin_cannot_block_themselves(admin, app):
    uid = user_id(app, "admin@laik-e.test")
    assert admin.post(f"/api/admin/users/{uid}/block", json={}).status_code == 400


def test_block_needs_json(admin, app):
    """CSRF protection also covers the admin API."""
    uid = user_id(app, "member@laik-e.test")
    assert admin.post(f"/api/admin/users/{uid}/block").status_code == 415
