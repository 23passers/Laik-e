"""Tests for the member features of step 5 (FR-9, FR-10, FR-14, start of FR-11)."""
import pytest

from laike.db import get_db
from laike.seed import DEMO_PASSWORD

VEGETABLES, HONEY = 1, 4
MPAMPIS, MARIA, KOSTAS, FAKE_FARM = 2, 3, 4, 5


def login_as(client, email):
    client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})


@pytest.fixture
def member(client):
    """Logged in as Elena (favourites: Mpampis and Maria)."""
    login_as(client, "member@laik-e.test")
    return client


def product_id(app, name):
    with app.app_context():
        return get_db().execute("SELECT id FROM products WHERE name = ?",
                                (name,)).fetchone()["id"]


def names(items):
    return {i["name"] for i in items}


# ------------------------------------------------------------ access

@pytest.mark.parametrize("email", ["producer@laik-e.test", "transporter@laik-e.test",
                                   "admin@laik-e.test"])
def test_only_members_can_use_the_member_api(client, email):
    login_as(client, email)
    assert client.get("/api/member/search?q=a").status_code == 403
    assert client.post("/api/member/basket", json={"product_id": 1}).status_code == 403


@pytest.mark.parametrize("url", ["/member", "/search", "/map", "/producers/2"])
def test_member_pages(client, url):
    assert client.get(url).status_code == 302
    login_as(client, "producer@laik-e.test")
    assert client.get(url).status_code == 403
    client.post("/api/auth/logout", json={})
    login_as(client, "member@laik-e.test")
    assert client.get(url).status_code == 200


# ------------------------------------------------------------ home

def test_home_lists_active_producers_only(member):
    data = member.get("/api/member/home").get_json()
    assert names(data["producers"]) == {"Mpampis Tzokas", "Maria Lykou", "Kostas Dimou"}
    assert "Fake Farm Ltd" not in names(data["producers"])          # blocked


def test_home_shows_favourites_and_ratings(member):
    producers = {p["name"]: p for p in member.get("/api/member/home").get_json()["producers"]}
    assert producers["Mpampis Tzokas"]["is_favourite"] is True
    assert producers["Kostas Dimou"]["is_favourite"] is False
    assert producers["Maria Lykou"]["rating"] == 5.0
    assert producers["Maria Lykou"]["review_count"] == 1


def test_popular_this_week(member):
    popular = member.get("/api/member/home").get_json()["popular"]
    assert popular[0]["name"] == "Tomatoes"          # most ordered in the last 7 days
    assert len(popular) <= 4


# ------------------------------------------------------------ search (FR-9)

def test_search_products_by_name(member):
    data = member.get("/api/member/search?q=tomato").get_json()
    assert names(data["products"]) == {"Tomatoes"}


def test_search_products_by_category_name(member):
    data = member.get("/api/member/search?q=honey").get_json()
    assert names(data["products"]) == {"Thyme honey", "Pine honey", "Fig jam"}
    assert names(data["producers"]) == {"Maria Lykou"}


def test_search_by_category_chip(member):
    data = member.get(f"/api/member/search?category={VEGETABLES}").get_json()
    assert names(data["products"]) == {"Tomatoes", "Courgettes", "Cucumbers"}
    assert names(data["producers"]) == {"Mpampis Tzokas"}


def test_search_producers_by_name_and_village(member):
    assert names(member.get("/api/member/search?q=tzokas").get_json()["producers"]) == {"Mpampis Tzokas"}
    assert names(member.get("/api/member/search?q=megara").get_json()["producers"]) == {"Maria Lykou"}


def test_search_hides_blocked_producers_and_their_products(member):
    data = member.get("/api/member/search?q=miracle").get_json()
    assert data["products"] == []
    assert member.get("/api/member/search?q=fake").get_json()["producers"] == []


def test_search_hides_removed_products(member, app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE products SET is_active = 0 WHERE name = 'Cucumbers'")
        db.commit()
    assert member.get("/api/member/search?q=cucumber").get_json()["products"] == []


def test_search_is_safe_from_sql_injection(member):
    response = member.get("/api/member/search?q=' OR 1=1 --")
    assert response.status_code == 200
    assert response.get_json() == {"products": [], "producers": []}


# ------------------------------------------------------------ producer page

def test_producer_page(member):
    p = member.get(f"/api/member/producers/{MARIA}").get_json()
    assert p["farm_name"] == "Lykou Bees"
    assert names(p["products"]) == {"Thyme honey", "Pine honey", "Fig jam"}
    assert p["reviews"][0]["member"] == "Elena P." and p["reviews"][0]["rating"] == 5


@pytest.mark.parametrize("user_id", [FAKE_FARM, 6, 9999])   # blocked, a member, unknown
def test_producer_page_not_found(member, user_id):
    assert member.get(f"/api/member/producers/{user_id}").status_code == 404


# ------------------------------------------------------------ map (FR-10)

def test_map_has_every_active_producer_with_a_position(member):
    producers = member.get("/api/member/map").get_json()["producers"]
    assert names(producers) == {"Mpampis Tzokas", "Maria Lykou", "Kostas Dimou"}
    assert all(p["latitude"] and p["longitude"] for p in producers)


def test_producer_without_position_is_not_on_the_map(member, app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE producer_profiles SET latitude = NULL WHERE user_id = ?", (KOSTAS,))
        db.commit()
    assert "Kostas Dimou" not in names(member.get("/api/member/map").get_json()["producers"])


# ------------------------------------------------------------ favourites (FR-14)

def is_favourite(client, producer):
    return client.get(f"/api/member/producers/{producer}").get_json()["is_favourite"]


def test_add_and_remove_favourite(member):
    assert is_favourite(member, KOSTAS) is False
    assert member.post(f"/api/member/favourites/{KOSTAS}", json={}).status_code == 200
    assert is_favourite(member, KOSTAS) is True
    member.post(f"/api/member/favourites/{KOSTAS}", json={})           # twice: no error
    assert member.delete(f"/api/member/favourites/{KOSTAS}", json={}).status_code == 200
    assert is_favourite(member, KOSTAS) is False


def test_cannot_favourite_a_blocked_producer(member):
    assert member.post(f"/api/member/favourites/{FAKE_FARM}", json={}).status_code == 404


# ------------------------------------------------------------ add to basket (FR-11)

def test_add_to_basket_and_count(member, app):
    honey = product_id(app, "Thyme honey")
    assert member.get("/api/member/basket/count").get_json()["count"] == 0
    response = member.post("/api/member/basket", json={"product_id": honey, "quantity": 2})
    assert response.get_json()["count"] == 2
    response = member.post("/api/member/basket", json={"product_id": honey})       # +1
    assert response.get_json()["count"] == 3


def test_basket_from_several_producers(member, app):
    member.post("/api/member/basket", json={"product_id": product_id(app, "Tomatoes")})
    member.post("/api/member/basket", json={"product_id": product_id(app, "Oranges")})
    with app.app_context():
        rows = get_db().execute("SELECT COUNT(*) AS n FROM basket_items WHERE member_id = 6").fetchone()
    assert rows["n"] == 2


def test_cannot_add_more_than_the_stock(member, app):
    jam = product_id(app, "Fig jam")                                   # 12 in stock
    assert member.post("/api/member/basket", json={"product_id": jam, "quantity": 10}).status_code == 200
    response = member.post("/api/member/basket", json={"product_id": jam, "quantity": 5})
    assert response.status_code == 409
    assert "Only 2 more" in response.get_json()["error"]


def test_cannot_add_removed_or_blocked_products(member, app):
    miracle = product_id(app, "Miracle tomatoes")                     # blocked producer
    assert member.post("/api/member/basket", json={"product_id": miracle}).status_code == 404


@pytest.mark.parametrize("quantity", [0, -1, 101, "lots"])
def test_invalid_quantity(member, app, quantity):
    tomatoes = product_id(app, "Tomatoes")
    response = member.post("/api/member/basket", json={"product_id": tomatoes, "quantity": quantity})
    assert response.status_code == 400
