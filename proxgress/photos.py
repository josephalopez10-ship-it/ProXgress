"""
Photos on items (2026-12-19, Claude, at Joseph's request).

A crew member takes a photo on their phone (or picks one), and it's attached to a door,
device or camera. The app shrinks it and keeps it with the job data:

    data/photos/PHX53/20261219-221530-a1b2c3.jpg          the photo (max 1600 px across)
    data/photos/PHX53/20261219-221530-a1b2c3.thumb.jpg    a small copy for the panel

The item only remembers the file name, who added it, when, and an optional caption:
    item.photos -> [{"file": "20261219-221530-a1b2c3.jpg", "by": "joseph",
                     "at": "2026-12-19 22:15", "caption": "reader mounted"}]

    save_photo(data, "PHX53")         -> "20261219-221530-a1b2c3.jpg"  (raises ValueError if
                                         the bytes aren't a picture)
    photo_path("PHX53", name)         -> the full-size file's Path
    thumb_path("PHX53", name)         -> the small copy's Path
    delete_photo("PHX53", name)       removes both files
    item_photos(item)                 every photo of an item; a door includes its devices'

WHAT SAVING DOES TO A PHOTO
  - Turns it the right way up (phones store "rotate me" as a tag, not in the pixels).
  - Shrinks it to at most 1600 pixels across: sharp enough to read a label, about
    200-400 KB instead of 3-8 MB.
  - Saves it as a NEW JPEG with none of the original's hidden data (EXIF), so the GPS
    location of the client's site, the phone model, etc. are not kept.

CONFIDENTIAL: photos are job data (pictures of client security systems). They live in
data/, which git ignores. Never commit, upload or share them.
"""

import secrets
from datetime import datetime
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from proxgress.storage import DATA_DIR

BIGGEST = 1600            # longest side of a saved photo, in pixels
THUMB = 240               # longest side of the small copy shown in the panel
QUALITY = 82              # JPEG quality: smaller files, no visible difference
MAX_BYTES = 40 * 1024 * 1024   # refuse anything bigger than this before even opening it


def photo_folder(project_name, folder=None):
    """data/photos/<project>/  (made when the first photo is saved).
    folder=None means the real data folder, looked up NOW (not when this file was loaded),
    so the checks can point DATA_DIR at a test folder."""
    return (folder or DATA_DIR) / "photos" / project_name


def photo_path(project_name, file_name, folder=None):
    return photo_folder(project_name, folder) / file_name


def thumb_path(project_name, file_name, folder=None):
    """The small copy sits next to the photo: a.jpg -> a.thumb.jpg"""
    return photo_folder(project_name, folder) / file_name.replace(".jpg", ".thumb.jpg")


def new_file_name(when=None):
    """A name that sorts by time and can't clash: "20261219-221530-a1b2c3.jpg"."""
    when = when or datetime.now()
    return f"{when:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.jpg"


def save_photo(data, project_name, folder=None):
    """Shrink the picture in `data` (bytes), save it and its small copy, and return the
    new file name. Raises ValueError with a short reason if it isn't a usable picture."""
    if len(data) > MAX_BYTES:
        raise ValueError("the picture is too big (over 40 MB)")
    try:
        with Image.open(BytesIO(data)) as original:
            picture = ImageOps.exif_transpose(original)    # the right way up
            picture = picture.convert("RGB")               # JPEG has no transparency
    except Exception as e:                                 # not a picture, damaged, too huge
        raise ValueError("that file isn't a picture the app can read") from e
    target = photo_folder(project_name, folder)
    target.mkdir(parents=True, exist_ok=True)
    name = new_file_name()
    picture.thumbnail((BIGGEST, BIGGEST))                  # shrinks, keeps the shape
    # No exif= argument: the new file carries none of the original's hidden data.
    picture.save(target / name, "JPEG", quality=QUALITY, optimize=True)
    picture.thumbnail((THUMB, THUMB))
    picture.save(thumb_path(project_name, name, folder), "JPEG", quality=75)
    return name


def read_bytes(path):
    """The file's bytes, or None if it's missing (e.g. deleted on another phone)."""
    try:
        return Path(path).read_bytes()
    except OSError:
        return None


def delete_photo(project_name, file_name, folder=None):
    """Remove a photo and its small copy. A file that's already gone is fine."""
    for path in (photo_path(project_name, file_name, folder), thumb_path(project_name, file_name, folder)):
        path.unlink(missing_ok=True)


def item_photos(item):
    """Every photo entry of an item. A door's devices are deleted with the door, so a
    door's list includes its devices' photos (used when deleting files)."""
    entries = list(item.photos)
    for device in getattr(item, "devices", []):
        entries += device.photos
    return entries
