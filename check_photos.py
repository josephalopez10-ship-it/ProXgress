"""Checks for photos on items (2026-12-19, Claude, at Joseph's request).

Run from the ProXgress folder:   python check_photos.py

Everything happens in a temporary folder with made-up pictures (drawn by Pillow): the real
data/ folder is never touched. The photo picker is faked, so no window opens.
"""

import asyncio
import builtins
import io
import os
import shutil
import tempfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image

import gui
import main
from proxgress import backup, photos, reports, storage
from proxgress.models import Camera, Device, Door, Project


def check(name, get_result, expected):
    try:
        got = get_result()
    except Exception as e:
        print(f"[FAIL] {name}\n        crashed with {type(e).__name__}: {e}")
        return
    status = "PASS" if got == expected else "FAIL"
    print(f"[{status}] {name}")
    if status == "FAIL":
        print(f"        expected: {expected!r}\n        got:      {got!r}")


TEMP = Path(tempfile.mkdtemp())
photos.DATA_DIR = TEMP                 # the default folder, for main.py's delete (see photos.py)


def picture_bytes(width=3000, height=2000, rotate_tag=None, gps=False):
    """A made-up JPEG: grey with a red block in the TOP-LEFT corner of its pixels."""
    picture = Image.new("RGB", (width, height), (120, 120, 120))
    picture.paste((220, 20, 20), (0, 0, width // 5, height // 5))
    exif = Image.Exif()
    if rotate_tag:
        exif[0x0112] = rotate_tag
    if gps:
        exif[0x8825] = {1: "N", 2: (33.0, 26.0, 0.0), 3: "W", 4: (112.0, 4.0, 0.0)}
    out = BytesIO()
    picture.save(out, "JPEG", quality=95, exif=exif)
    return out.getvalue()


# ---------------------------------------------------------------- saving a photo
name = photos.save_photo(picture_bytes(rotate_tag=6, gps=True), "SITE", TEMP)
saved = Image.open(photos.photo_path("SITE", name, TEMP))
check("save_photo: name sorts by time and ends .jpg",
      lambda: (len(name), name[8], name[15], name.endswith(".jpg")), (26, "-", "-", True))
check("shrunk to 1600 px on the longest side, and turned the right way up (tag 6 = 90 deg)",
      lambda: saved.size, (1067, 1600))
check("the red corner moved to the top-RIGHT (it was rotated, not just tagged)",
      lambda: saved.getpixel((1060, 5))[0] > 180 and saved.getpixel((5, 5))[0] < 180, True)
check("no hidden data kept: no EXIF, no GPS", lambda: len(saved.getexif()), 0)
check("a small copy for the panel",
      lambda: max(Image.open(photos.thumb_path("SITE", name, TEMP)).size), photos.THUMB)
check("thumb_path sits next to the photo",
      lambda: photos.thumb_path("SITE", "a.jpg", TEMP).name, "a.thumb.jpg")


def refused(data):
    try:
        photos.save_photo(data, "SITE", TEMP)
    except ValueError as e:
        return str(e)
    return "accepted"


check("not a picture -> ValueError", lambda: refused(b"hello"), "that file isn't a picture the app can read")
check("too big -> ValueError (checked before opening)",
      lambda: refused(b"x" * (photos.MAX_BYTES + 1)), "the picture is too big (over 40 MB)")
check("a PNG with transparency is saved as JPEG",
      lambda: (lambda out: (Image.new("RGBA", (50, 40)).save(out, "PNG"),
                            photos.save_photo(out.getvalue(), "SITE", TEMP).endswith(".jpg"))[1])(BytesIO()), True)
photos.delete_photo("SITE", name, TEMP)
check("delete_photo removes the photo and its small copy",
      lambda: (photos.photo_path("SITE", name, TEMP).exists(), photos.thumb_path("SITE", name, TEMP).exists()),
      (False, False))
check("deleting a photo that's already gone is fine", lambda: photos.delete_photo("SITE", name, TEMP), None)
check("read_bytes of a missing file -> None", lambda: photos.read_bytes(TEMP / "nope.jpg"), None)

# ---------------------------------------------------------------- photos on items
door = Door("1")
door.add_photo("a.jpg", by="sam", at="2026-12-19 10:00")
door.add_photo("b.jpg", by="joseph", caption="frame", at="2026-12-19 11:00")
check("add_photo: newest first", lambda: [p["file"] for p in door.photos], ["b.jpg", "a.jpg"])
check("an entry: file, who, when, caption",
      lambda: door.photos[1], {"file": "a.jpg", "by": "sam", "caption": "", "at": "2026-12-19 10:00"})
check("set_caption (trimmed)", lambda: (door.set_caption("a.jpg", "  reader  "), door.photos[1]["caption"]),
      (True, "reader"))
check("remove_photo", lambda: (door.remove_photo("a.jpg"), door.remove_photo("a.jpg"), len(door.photos)),
      (True, False, 1))
check("details() says how many", lambda: "Photos: 1" in door.details(), True)
check("no photos: nothing extra saved (old files look the same)", lambda: "photos" in Door("2").to_dict(), False)
check("saved and loaded back", lambda: Door.from_dict(door.to_dict()).photos, door.photos)
check("a copy is saved, not the same list", lambda: door.to_dict()["photos"] is door.photos, False)
device = Device("RDR-1", "CARD READER")
door.add_device(device)
device.add_photo("c.jpg")
check("item_photos: a door's list includes its devices' photos",
      lambda: [p["file"] for p in photos.item_photos(door)], ["b.jpg", "c.jpg"])
check("a file without 'photos' loads with none",
      lambda: Camera.from_dict({k: v for k, v in Camera("C-1").to_dict().items()}).photos, [])

# ---------------------------------------------------------------- the Excel report
project = Project("SITE")
project.add_door(door)
camera = Camera("C-1")
project.add_camera(camera)
path = TEMP / "report.xlsx"
reports.export_xlsx(project.all_items(), path, "SITE")
book = load_workbook(path)
doors_tab = [list(row) for row in book["Doors"].iter_rows(values_only=True)]
check("Doors tab: a Photos column before Notes, with the count",
      lambda: (doors_tab[0][-2:], doors_tab[1][-2]), (["Photos", "Notes"], 1))
check("Cameras tab: blank when there are none", lambda: list(book["Cameras"].iter_rows(values_only=True))[1][-2], None)
all_tab = [list(row) for row in book["All items"].iter_rows(values_only=True)]
check("All items tab has Photos too", lambda: all_tab[0][-2], "Photos")
check("photo_count", lambda: (reports.photo_count(door), reports.photo_count(camera)), (1, ""))

# ---------------------------------------------------------------- backups
for old in TEMP.glob("*"):
    shutil.rmtree(old) if old.is_dir() else old.unlink()
storage.save_project(project, TEMP)
kept = photos.save_photo(picture_bytes(), "SITE", TEMP)
target, count = backup.make_backup(TEMP, TEMP / "backups", datetime(2026, 12, 19, 7, 0))
in_backup = target / "photos" / "SITE" / kept
check("a backup holds the photos too", lambda: (count, in_backup.exists()), (1, True))
check("as a hard link: the same file, no extra space",
      lambda: os.stat(in_backup).st_ino == os.stat(photos.photo_path("SITE", kept, TEMP)).st_ino, True)
photos.delete_photo("SITE", kept, TEMP)
check("deleting the photo in the app leaves the backup's copy",
      lambda: Image.open(in_backup).size, (1600, 1067))
check("no photos folder: backup works as before",
      lambda: backup.copy_photos(TEMP / "missing", TEMP / "x"), None)

# ---------------------------------------------------------------- terminal app: delete
for old in TEMP.glob("*"):
    shutil.rmtree(old) if old.is_dir() else old.unlink()
project = Project("SITE")
project.add_door(Door("7"))
project.add_door_device("7", Device("RDR-7", "CARD READER"))
files = [photos.save_photo(picture_bytes(), "SITE") for _ in range(2)]   # default folder = TEMP
project.doors["7"].add_photo(files[0])
project.doors["7"].devices[0].add_photo(files[1])
answers = iter(["7", "yes"])
real_input, builtins.input = builtins.input, lambda prompt="": next(answers)
try:
    with io.StringIO() as quiet:
        main.console.file = quiet
        deleted = main.delete_item(project)
finally:
    builtins.input = real_input
check("terminal app: deleting a door deletes its and its devices' photo files",
      lambda: (deleted, [photos.photo_path("SITE", f).exists() for f in files]), (True, [False, False]))


# ---------------------------------------------------------------- the app (gui.py)
class FakePage:
    """Enough of a Flet page for the app (like check_web's)."""
    def __init__(self, web=True):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs = [], []
        self.updates, self.width, self.web = 0, None, web
        self.navigation_bar = self.appbar = self.on_resize = None
        self.tasks = []

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self, *controls):
        self.updates += 1

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        if self.dialogs:
            self.dialogs.pop()

    def run_task(self, handler, *args, **kwargs):
        self.tasks.append((getattr(handler, "__name__", ""), kwargs))


class FakeFile:
    def __init__(self, name, data=None, path=None):
        self.name, self.bytes, self.path = name, data, path


class FakePicker:
    """Stands in for ft.FilePicker: pick_files returns whatever NEXT_PICK holds."""
    NEXT_PICK, ASKED = [], {}

    def __init__(self, *args, **kwargs):
        pass

    async def pick_files(self, **kwargs):
        FakePicker.ASKED = kwargs
        return FakePicker.NEXT_PICK


def texts(control):
    """Every Text value inside a control, top to bottom."""
    found = []
    value = getattr(control, "value", None)
    if isinstance(value, str) and type(control).__name__ == "Text":
        found.append(value)
    for attr in ("controls", "content", "actions"):
        child = getattr(control, attr, None)
        for c in (child if isinstance(child, list) else [child] if child is not None else []):
            found += texts(c)
    return found


for old in TEMP.glob("*"):
    shutil.rmtree(old) if old.is_dir() else old.unlink()
project = Project("SITE")
project.add_door(Door("1"))
project.add_door_device("1", Device("RDR-1", "CARD READER"))
storage.save_project(project, TEMP)
gui.SHARED_PROJECTS.clear()
real_picker, gui.ft.FilePicker = gui.ft.FilePicker, FakePicker
try:
    page = FakePage(web=True)
    app = gui.ProXgressApp(page, TEMP, user="sam", shared=False)     # sam: a crew account
    app.open_project("SITE")
    app.go_to(2)                                                     # the Items page
    door = app.project.doors["1"]
    app.select_item(door)
    check("panel: a Photos part with an Add photo button and a hint",
          lambda: ("Photos (0)" in texts(app.detail), "No photos yet." in texts(app.detail),
                   app.photo_button.text if hasattr(app.photo_button, "text") else app.photo_button.content),
          (True, True, "Add photo"))

    FakePicker.NEXT_PICK = [FakeFile("IMG_1.jpg", picture_bytes()), FakeFile("notes.txt", b"hello")]
    asyncio.run(app.add_photos(None))
    check("phone: the browser is asked for pictures, several, sent as data, camera-safe",
          lambda: (FakePicker.ASKED["file_type"], FakePicker.ASKED["allow_multiple"],
                   FakePicker.ASKED["with_data"], FakePicker.ASKED["cancel_upload_on_window_blur"]),
          (gui.ft.FilePickerFileType.IMAGE, True, True, False))
    check("crew can add: 1 added (by sam), the bad file reported",
          lambda: (len(door.photos), door.photos[0]["by"], page.dialogs[-1].content.value),
          (1, "sam", "Added 1 photo to 1. Not added: notes.txt: that file isn't a picture the app can read"))
    check("saved to the project file",
          lambda: len(storage.load_project("SITE", TEMP).doors["1"].photos), 1)
    entry = door.photos[0]
    check("the photo file and its small copy are in data/photos/SITE",
          lambda: (photos.photo_path("SITE", entry["file"], TEMP).exists(),
                   photos.thumb_path("SITE", entry["file"], TEMP).exists()), (True, True))
    check("panel redrawn with the picture, and scrolled back to Photos",
          lambda: ("Photos (1)" in texts(app.detail), page.tasks[-1], app.photo_ring.visible),
          (True, ("scroll_to", {"scroll_key": "photos", "duration": 0}), False))
    check("the details line 'Photos: 1' isn't repeated in the panel",
          lambda: "Photos: 1" in texts(app.detail), False)

    app.show_photo(entry)
    dialog = page.dialogs[-1]
    check("opening a photo: who and when, caption box, Delete / Close / Save caption",
          lambda: (dialog.content.controls[1].value.startswith("Added by sam, "),
                   [getattr(a, "content", None) or getattr(a, "text", None) for a in dialog.actions]),
          (True, ["Delete", "Close", "Save caption"]))
    app.photo_caption_field.value = " Reader mounted "
    dialog.actions[2].on_click(None)
    check("Save caption: saved (trimmed), dialog closed",
          lambda: (storage.load_project("SITE", TEMP).doors["1"].photos[0]["caption"], dialog in page.dialogs),
          ("Reader mounted", False))

    app.show_photo(door.photos[0])
    page.dialogs[-1].actions[0].on_click(None)
    confirm = page.dialogs[-1]
    check("Delete asks first", lambda: confirm.title.value, "Delete this photo?")
    confirm.actions[0].on_click(None)
    check("Cancel keeps it", lambda: len(door.photos), 1)
    app.show_photo(door.photos[0])
    page.dialogs[-1].actions[0].on_click(None)
    page.dialogs[-1].actions[1].on_click(None)
    check("crew can delete: gone from the item, the file and the project file",
          lambda: (len(door.photos), photos.photo_path("SITE", entry["file"], TEMP).exists(),
                   len(storage.load_project("SITE", TEMP).doors["1"].photos), page.dialogs[-1].content.value),
          (0, False, 0, "Photo deleted from 1."))

    # Desktop window: the picker gives paths, not data.
    picture_file = TEMP / "from_disk.jpg"
    picture_file.write_bytes(picture_bytes())
    page.web = False
    FakePicker.NEXT_PICK = [FakeFile("from_disk.jpg", path=str(picture_file))]
    asyncio.run(app.add_photos(None))
    check("desktop window: the picture is read from the file's path",
          lambda: (FakePicker.ASKED["with_data"], len(door.photos)), (False, 1))
    FakePicker.NEXT_PICK = []
    asyncio.run(app.add_photos(None))
    check("cancelling the picker changes nothing", lambda: len(door.photos), 1)

    # Deleting the door deletes its photos, its devices' too.
    door.devices[0].add_photo(photos.save_photo(picture_bytes(), "SITE", TEMP))
    gone = [p["file"] for p in photos.item_photos(door)]
    app.select_item(door)
    app.confirm_delete_item(None)
    check("deleting a door deletes its and its devices' photo files",
          lambda: [photos.photo_path("SITE", f, TEMP).exists() for f in gone], [False, False])
finally:
    gui.ft.FilePicker = real_picker

check("raise_message_limit: the web server allows 128 MB messages",
      lambda: (gui.raise_message_limit(), __import__("uvicorn").Config(app=None).ws_max_size)[1], 128 * 1024 * 1024)

shutil.rmtree(TEMP)
