"""
Photo uploads (product photos and farm photos).

Every uploaded photo goes through these steps before it is saved:
1. Size check: at most 5 MB, so one upload cannot fill the server.
2. Pillow opens it. If it is not really a JPG, PNG or WebP picture
   (for example a renamed .exe), it is refused. The file name or
   type the browser claims is never trusted.
3. Turned the right way up (phones store rotation separately).
4. Made smaller: at most 1000 px wide or high, saved as JPG. A 4 MB phone
   photo becomes about 100–200 KB, which keeps the app light on poor
   rural connections (NFR-2).
5. Saved WITHOUT its metadata. Phone photos often contain the exact GPS
   position where they were taken, e.g. the producer's home; re-saving
   the picture leaves that information out (privacy).
6. Saved under a new random name (e.g. 3f9c…a1.jpg), never the user's file
   name, so nobody can overwrite another file or guess file names.

Photos live in instance/uploads/, which is not committed to GitHub.
"""
import base64
import binascii
import io
import os
import re
import secrets

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 1000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
SAFE_NAME = re.compile(r"^[a-f0-9]{32}\.jpg$")

# Refuse "decompression bombs": tiny files that unpack into gigantic images
Image.MAX_IMAGE_PIXELS = 40_000_000


class PhotoError(ValueError):
    """A problem with the uploaded photo, with a message for the user."""


def upload_folder():
    # Normally instance/uploads; the tests use a temporary folder instead.
    folder = current_app.config.get("UPLOAD_FOLDER") or os.path.join(current_app.instance_path, "uploads")
    os.makedirs(folder, exist_ok=True)
    return folder


def save_photo(data_url):
    """
    Takes the photo as a "data URL" (the picture written as text,
    "data:image/jpeg;base64,/9j/4AAQ..."), checks it, and returns the new
    file name. Sending it as JSON text keeps every change request in the
    same format, so the CSRF protection in auth.py covers uploads too.
    """
    if not isinstance(data_url, str) or "," not in data_url:
        raise PhotoError("Please choose a photo.")
    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise PhotoError("This file could not be read. Please choose a JPG, PNG or WebP photo.")
    if len(raw) > MAX_BYTES:
        raise PhotoError("The photo is too large. Please choose one under 5 MB.")

    try:
        image = Image.open(io.BytesIO(raw))
        if image.format not in ALLOWED_FORMATS:
            raise PhotoError("Please choose a JPG, PNG or WebP photo.")
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise PhotoError("This file is not a photo we can use. Please choose a JPG, PNG or WebP photo.")

    image = ImageOps.exif_transpose(image)            # the right way up
    if image.mode in ("RGBA", "LA", "P"):              # JPG has no transparency:
        image = image.convert("RGBA")                  # put see-through parts
        background = Image.new("RGB", image.size, "white")   # on white
        background.paste(image, mask=image.getchannel("A"))
        image = background
    image = image.convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))              # keeps the proportions

    name = f"{secrets.token_hex(16)}.jpg"
    image.save(os.path.join(upload_folder(), name), "JPEG", quality=82, optimize=True)
    return name                                         # no metadata is copied


def delete_photo(name):
    """Removes an old photo file (when replaced or removed)."""
    if name and SAFE_NAME.match(name):
        path = os.path.join(upload_folder(), name)
        if os.path.exists(path):
            os.remove(path)


def photo_url(name):
    return f"/uploads/{name}" if name else None


def delete_all_photos():
    """Used by seed-db: removes every uploaded photo (only app-made names)."""
    folder = upload_folder()
    for name in os.listdir(folder):
        if SAFE_NAME.match(name):
            os.remove(os.path.join(folder, name))
