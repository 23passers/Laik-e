"""Tests for photo uploads and the producer's "My farm" details (step 8)."""
import base64
import io
import os

import pytest
from PIL import Image

from laike.db import get_db

from test_producer import FRIDAY, TUESDAY, login_as, product_id  # noqa: F401
from test_producer import producer, publishing_closed, publishing_open  # noqa: F401


def data_url(fmt="JPEG", size=(1600, 1200), exif=None):
    """A real picture, written as the browser sends it."""
    buffer = io.BytesIO()
    image = Image.new("RGB", size, (200, 60, 60))
    kwargs = {"exif": exif} if exif else {}
    image.save(buffer, fmt, **kwargs)
    mime = {"JPEG": "jpeg", "PNG": "png", "WEBP": "webp"}[fmt]
    return f"data:image/{mime};base64," + base64.b64encode(buffer.getvalue()).decode()


def stored_file(app, url):
    return os.path.join(app.config["UPLOAD_FOLDER"], url.rsplit("/", 1)[1])


# ------------------------------------------------------------ product photos

@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_upload_product_photo(app, producer, publishing_open, fmt):
    pid = product_id(app, "Tomatoes")
    response = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url(fmt)})
    assert response.status_code == 200
    url = response.get_json()["photo_url"]
    assert url.startswith("/uploads/") and url.endswith(".jpg")

    # The file can be loaded and has been made smaller
    served = producer.get(url)
    assert served.status_code == 200
    assert served.mimetype == "image/jpeg"
    with Image.open(io.BytesIO(served.data)) as image:
        assert max(image.size) <= 1000

    # Members see it next to the product
    login_as(producer, "member@laik-e.test")
    products = producer.get("/api/member/producers/2").get_json()["products"]
    assert any(p["photo_url"] == url for p in products)


def test_location_data_is_removed(app, producer, publishing_open):
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"          # camera maker
    exif[0x8825] = {2: (37.0, 58.0, 0.0)}  # GPS block
    pid = product_id(app, "Tomatoes")
    url = producer.put(f"/api/producer/products/{pid}/photo",
                       json={"image": data_url(exif=exif)}).get_json()["photo_url"]
    with Image.open(stored_file(app, url)) as image:
        assert len(image.getexif()) == 0


def test_transparent_png_gets_white_background(app, producer, publishing_open):
    buffer = io.BytesIO()
    Image.new("RGBA", (200, 200), (0, 0, 0, 0)).save(buffer, "PNG")
    image = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    pid = product_id(app, "Tomatoes")
    url = producer.put(f"/api/producer/products/{pid}/photo", json={"image": image}).get_json()["photo_url"]
    with Image.open(stored_file(app, url)) as saved:
        assert saved.getpixel((100, 100))[0] > 240        # white, not black


def test_replacing_a_photo_deletes_the_old_file(app, producer, publishing_open):
    pid = product_id(app, "Tomatoes")
    first = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()}).get_json()["photo_url"]
    second = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()}).get_json()["photo_url"]
    assert first != second
    assert not os.path.exists(stored_file(app, first))
    assert os.path.exists(stored_file(app, second))


def test_remove_product_photo(app, producer, publishing_open):
    pid = product_id(app, "Tomatoes")
    url = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()}).get_json()["photo_url"]
    assert producer.delete(f"/api/producer/products/{pid}/photo", json={}).status_code == 200
    assert not os.path.exists(stored_file(app, url))
    assert producer.get(f"/api/producer/products/{pid}").get_json()["photo_url"] is None


@pytest.mark.parametrize("image, message", [
    (None, "photo"),
    ("not a picture", "photo"),
    ("data:image/jpeg;base64," + base64.b64encode(b"hello, I am not a picture").decode(), "photo"),
    ("data:text/html;base64," + base64.b64encode(b"<script>alert(1)</script>").decode(), "photo"),
])
def test_bad_files_are_refused(app, producer, publishing_open, image, message):
    pid = product_id(app, "Tomatoes")
    response = producer.put(f"/api/producer/products/{pid}/photo", json={"image": image})
    assert response.status_code == 400
    assert message in response.get_json()["error"].lower()


def test_too_large_photo_is_refused(app, producer, publishing_open):
    pid = product_id(app, "Tomatoes")
    big = "data:image/jpeg;base64," + base64.b64encode(os.urandom(6 * 1024 * 1024)).decode()
    response = producer.put(f"/api/producer/products/{pid}/photo", json={"image": big})
    assert response.status_code in (400, 413)


def test_photo_needs_publishing_window(app, producer, publishing_closed):
    pid = product_id(app, "Tomatoes")
    response = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()})
    assert response.status_code == 403


def test_cannot_change_another_producers_photo(app, producer, publishing_open):
    with app.app_context():          # a product of another producer
        pid = get_db().execute("SELECT id FROM products WHERE producer_id != 2 LIMIT 1").fetchone()["id"]
    response = producer.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()})
    assert response.status_code == 404


def test_members_cannot_upload(app, client, publishing_open):
    login_as(client, "member@laik-e.test")
    pid = product_id(app, "Tomatoes")
    response = client.put(f"/api/producer/products/{pid}/photo", json={"image": data_url()})
    assert response.status_code == 403


def test_upload_must_be_json(app, producer, publishing_open):
    """A form post from another website is refused (CSRF rule)."""
    pid = product_id(app, "Tomatoes")
    response = producer.put(f"/api/producer/products/{pid}/photo",
                            data={"image": "x"}, content_type="multipart/form-data")
    assert response.status_code == 415


@pytest.mark.parametrize("name", ["../laike.sqlite", "abc.jpg", "x" * 32 + ".jpg", "..%2Flaike.sqlite"])
def test_only_app_made_names_are_served(client, name):
    assert client.get(f"/uploads/{name}").status_code == 404


# ------------------------------------------------------------ my farm

def test_get_farm(producer):
    farm = producer.get("/api/producer/farm").get_json()
    assert farm["farm_name"] == "Tzokas Farm"
    assert farm["latitude"] is not None


def test_update_farm_any_day(app, producer, publishing_closed):
    response = producer.put("/api/producer/farm", json={
        "farm_name": "Tzokas Family Farm", "location": "Nea Makri",
        "description": "Tomatoes since 1987.", "latitude": "38.0871", "longitude": 23.9773})
    assert response.status_code == 200
    farm = producer.get("/api/producer/farm").get_json()
    assert farm["farm_name"] == "Tzokas Family Farm"
    assert farm["location"] == "Nea Makri"
    assert farm["latitude"] == pytest.approx(38.0871)

    # The members' map uses the new position
    login_as(producer, "member@laik-e.test")
    pins = producer.get("/api/member/map").get_json()["producers"]
    mine = next(p for p in pins if p["id"] == 2)
    assert mine["farm_name"] == "Tzokas Family Farm"
    assert mine["longitude"] == pytest.approx(23.9773)


def test_farm_pin_can_be_cleared(producer):
    response = producer.put("/api/producer/farm", json={
        "farm_name": "Tzokas Farm", "latitude": "", "longitude": ""})
    assert response.status_code == 200
    assert producer.get("/api/producer/farm").get_json()["latitude"] is None


@pytest.mark.parametrize("body", [
    {"farm_name": ""},
    {"farm_name": "A"},
    {"farm_name": "Farm", "latitude": 95, "longitude": 20},
    {"farm_name": "Farm", "latitude": 38, "longitude": 200},
    {"farm_name": "Farm", "latitude": "north", "longitude": 20},
    {"farm_name": "Farm", "latitude": 38},
])
def test_bad_farm_details_are_refused(producer, body):
    assert producer.put("/api/producer/farm", json=body).status_code == 400


def test_farm_photo(app, producer):
    url = producer.put("/api/producer/farm/photo", json={"image": data_url()}).get_json()["photo_url"]
    assert producer.get(url).status_code == 200

    login_as(producer, "member@laik-e.test")
    page = producer.get("/api/member/producers/2").get_json()
    assert page["photo_url"] == url

    login_as(producer, "producer@laik-e.test")
    assert producer.delete("/api/producer/farm/photo", json={}).status_code == 200
    assert not os.path.exists(stored_file(app, url))


def test_new_producer_can_complete_farm(client):
    """A producer who has just registered can add the map pin and a photo."""
    response = client.post("/api/auth/register", json={
        "name": "Nikos Pappas", "email": "nikos@example.com", "password": "Abcd1234!",
        "role": "producer", "farm_name": "Nikos Bees", "location": "Marathon"})
    assert response.status_code in (200, 201)   # registering also logs in
    assert client.put("/api/producer/farm", json={
        "farm_name": "Nikos Bees", "latitude": 38.15, "longitude": 23.96}).status_code == 200
    assert client.put("/api/producer/farm/photo", json={"image": data_url()}).status_code == 200


def test_farm_is_for_producers_only(client):
    login_as(client, "member@laik-e.test")
    assert client.get("/api/producer/farm").status_code == 403


def test_seed_db_removes_old_photos(app, producer, runner):
    url = producer.put("/api/producer/farm/photo", json={"image": data_url()}).get_json()["photo_url"]
    assert os.path.exists(stored_file(app, url))
    result = runner.invoke(args=["seed-db"])
    assert "demo data" in result.output
    assert not os.path.exists(stored_file(app, url))
