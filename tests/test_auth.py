"""
Tests for authentication and authorisation
(FR-1, FR-2, FR-22, NFR-4, story U-1).
"""
import pytest

from laike.db import get_db
from laike.menus import MENUS
from laike.seed import DEMO_PASSWORD

ACCOUNTS = {
    "member": "member@laik-e.test",
    "producer": "producer@laik-e.test",
    "transporter": "transporter@laik-e.test",
    "admin": "admin@laik-e.test",
}


def login(client, email, password=DEMO_PASSWORD, next_url=None):
    return client.post("/api/auth/login",
                       json={"email": email, "password": password, "next": next_url})


# ------------------------------------------------------------------ login

@pytest.mark.parametrize("role,email", ACCOUNTS.items())
def test_each_role_logs_in_and_goes_to_its_home(client, role, email):
    response = login(client, email)
    assert response.status_code == 200
    assert response.get_json()["redirect"] == f"/{role}"


def test_email_is_not_case_sensitive(client):
    assert login(client, "MEMBER@Laik-E.test").status_code == 200


def test_wrong_password_gives_generic_message(client):
    response = login(client, ACCOUNTS["member"], "wrong-password")
    assert response.status_code == 401
    assert response.get_json()["error"] == "Wrong email or password. Try again."


def test_unknown_email_gives_the_same_message(client):
    """Nobody can find out which emails have an account."""
    response = login(client, "nobody@laik-e.test")
    assert response.status_code == 401
    assert response.get_json()["error"] == "Wrong email or password. Try again."


def test_blocked_user_cannot_log_in(client):
    """FR-22"""
    response = login(client, "fake@laik-e.test")
    assert response.status_code == 403
    assert "blocked" in response.get_json()["error"]


def test_sql_injection_in_login_fails(client):
    response = login(client, "' OR '1'='1' --", "' OR '1'='1' --")
    assert response.status_code == 401


def test_login_redirects_back_to_requested_page(client):
    response = login(client, ACCOUNTS["member"], next_url="/basket")
    assert response.get_json()["redirect"] == "/basket"


def test_login_ignores_redirects_to_other_sites(client):
    """Open-redirect protection."""
    response = login(client, ACCOUNTS["member"], next_url="//evil.example")
    assert response.get_json()["redirect"] == "/member"


def test_logout_ends_the_session(client):
    login(client, ACCOUNTS["member"])
    assert client.get("/api/me").status_code == 200
    client.post("/api/auth/logout", json={})
    assert client.get("/api/me").status_code == 401


def test_user_blocked_while_logged_in_is_logged_out(client, app):
    login(client, ACCOUNTS["member"])
    with app.app_context():
        db = get_db()
        db.execute("UPDATE users SET status = 'blocked' WHERE email = ?",
                   (ACCOUNTS["member"],))
        db.commit()
    assert client.get("/api/me").status_code == 401


# --------------------------------------------------------------- register

def register(client, **overrides):
    data = {"role": "member", "name": "Nikos Test",
            "email": "nikos@laik-e.test", "password": "secret123"}
    data.update(overrides)
    return client.post("/api/auth/register", json=data)


def test_register_member_logs_in(client):
    response = register(client)
    assert response.status_code == 201
    assert response.get_json()["redirect"] == "/member"
    assert client.get("/api/me").get_json()["role"] == "member"


def test_register_producer_creates_farm_profile(client, app):
    response = register(client, role="producer", farm_name="Olive Hill",
                        location="Sparta")
    assert response.status_code == 201
    with app.app_context():
        farm = get_db().execute(
            "SELECT farm_name FROM producer_profiles p JOIN users u ON u.id = p.user_id"
            " WHERE u.email = ?", ("nikos@laik-e.test",)).fetchone()
    assert farm["farm_name"] == "Olive Hill"


def test_producer_needs_a_farm_name(client):
    assert register(client, role="producer").status_code == 400


@pytest.mark.parametrize("role", ["admin", "transporter", "superuser"])
def test_cannot_register_as_staff(client, role):
    assert register(client, role=role).status_code == 400


def test_duplicate_email_is_refused(client):
    assert register(client, email="member@laik-e.test").status_code == 409


def test_short_password_is_refused(client):
    assert register(client, password="short").status_code == 400


def test_invalid_email_is_refused(client):
    assert register(client, email="not-an-email").status_code == 400


def test_registered_password_is_hashed(client, app):
    register(client)
    with app.app_context():
        row = get_db().execute("SELECT password_hash FROM users WHERE email = ?",
                               ("nikos@laik-e.test",)).fetchone()
    assert row["password_hash"] != "secret123"


# ---------------------------------------------------------- authorisation

def test_anonymous_user_is_sent_to_the_landing_page(client):
    response = client.get("/producer")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_restarting_the_app_logs_everyone_out(app):
    """A new random SECRET_KEY on every start makes old login cookies invalid."""
    from laike import create_app
    client = app.test_client()
    login(client, ACCOUNTS["member"])
    assert client.get("/member").status_code == 200

    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    cookie = client.get_cookie("session")
    new_client = restarted.test_client()
    new_client.set_cookie("session", cookie.value)
    response = new_client.get("/member")
    assert response.status_code == 302 and response.headers["Location"] == "/"


def test_anonymous_api_call_gets_401(client):
    assert client.get("/api/me").status_code == 401


# Every page in every role's menu (except Profile, which all roles share)
ROLE_PAGES = [(url, role) for role in ACCOUNTS for _label, url, _icon in MENUS[role]
              if url != "/profile"]


@pytest.mark.parametrize("url,allowed_role", ROLE_PAGES)
@pytest.mark.parametrize("role,email", ACCOUNTS.items())
def test_every_page_is_only_open_to_its_role(client, url, allowed_role, role, email):
    """FR-2: each role can only open its own pages."""
    login(client, email)
    expected = 200 if role == allowed_role else 403
    assert client.get(url).status_code == expected


@pytest.mark.parametrize("role,email", ACCOUNTS.items())
def test_profile_is_open_to_every_role(client, role, email):
    login(client, email)
    assert client.get("/profile").status_code == 200


@pytest.mark.parametrize("role,email", ACCOUNTS.items())
def test_menu_shows_only_own_role(client, role, email):
    """U-1: the menu only contains the pages of the user's role."""
    login(client, email)
    html = client.get("/profile").get_data(as_text=True)
    for url, owner in ROLE_PAGES:
        link = f'href="{url}"'
        if owner != role:
            assert link not in html


def test_logged_in_user_skips_landing_and_login(client):
    login(client, ACCOUNTS["producer"])
    assert client.get("/").headers["Location"] == "/producer"
    assert client.get("/login").headers["Location"] == "/producer"


def test_changes_must_be_sent_as_json(client):
    """CSRF protection: a normal HTML form post is refused."""
    response = client.post("/api/auth/login",
                           data={"email": ACCOUNTS["member"], "password": DEMO_PASSWORD})
    assert response.status_code == 415


# ---------------------------------------------------------------- profile

def test_profile_update(client):
    login(client, ACCOUNTS["member"])
    response = client.put("/api/me", json={"name": "Elena P.",
                                           "email": "member@laik-e.test",
                                           "phone": "6911 111 111"})
    assert response.status_code == 200
    me = client.get("/api/me").get_json()
    assert me["name"] == "Elena P." and me["phone"] == "6911 111 111"


def test_password_change_needs_current_password(client):
    login(client, ACCOUNTS["member"])
    response = client.put("/api/me", json={"name": "Elena", "email": "member@laik-e.test",
                                           "new_password": "newpass123",
                                           "current_password": "wrong"})
    assert response.status_code == 400


def test_password_change_works(client):
    login(client, ACCOUNTS["member"])
    client.put("/api/me", json={"name": "Elena", "email": "member@laik-e.test",
                                "new_password": "newpass123",
                                "current_password": DEMO_PASSWORD})
    client.post("/api/auth/logout", json={})
    assert login(client, ACCOUNTS["member"], "newpass123").status_code == 200


def test_cannot_take_another_users_email(client):
    login(client, ACCOUNTS["member"])
    response = client.put("/api/me", json={"name": "Elena",
                                           "email": "admin@laik-e.test"})
    assert response.status_code == 409
