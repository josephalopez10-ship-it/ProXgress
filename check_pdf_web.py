"""Checks for importing a drawing PDF from a phone (2026-12-21, written by Claude at Joseph's
request). A phone's browser doesn't tell the app where a file is, so in the web version Browse
sends the PDF's bytes (with_data) and the import reads them from memory. See gui.py's
browse_pdf and preview_import.
Run from the ProXgress folder:   python check_pdf_web.py

No window or browser: a FakePage and a FakePicker stand in for Flet's.
Made-up drawing only (fake_pdf.py), in a temporary folder that's deleted at the end.
"""

import asyncio
import shutil
import tempfile
from pathlib import Path

import flet as ft

import gui
from fake_pdf import make_test_pdf
from proxgress import storage
from proxgress.models import Door, Project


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


class FakePage:
    def __init__(self, web):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs = [], []
        self.updates, self.width, self.web = 0, None, web
        self.navigation_bar = self.appbar = self.on_resize = self.on_close = None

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
        pass


class PickedFile:
    def __init__(self, name, data, path):
        self.name, self.bytes, self.path = name, data, path


class FakePicker:
    """ft.FilePicker: pick_files gives back NEXT_PICK and remembers how it was asked."""
    asked = {}
    next_pick = []

    def __init__(self, *args, **kwargs):
        pass

    async def pick_files(self, **kwargs):
        FakePicker.asked = kwargs
        return FakePicker.next_pick


TEMP = Path(tempfile.mkdtemp())
DRAWINGS = Path(tempfile.mkdtemp())        # the "phone's" files: NOT in the app's folder
HEADER = ["SYSTEM", "BLDG", "HEAD END", "LISC LOC", "PANEL LOC", "DOOR #", "DEVICE TYPE",
          "DOOR TYPE", "DEVICE ID", "CABLE TYPE", "DETAIL SHEET", "DETAIL #", "NOTES", ""]
PAGE_1 = [HEADER,
          ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D101", "CARD READER", "X1", "017",
           "2C", "Z-9", "1", "", ""]]
PAGE_2 = [HEADER,
          ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-IDF2-01", "DOME", "0101", "J", "Z-9", "7",
           "9' - 6\"", "", ""]]
PDF = DRAWINGS / "drawing.pdf"
make_test_pdf(PDF, [PAGE_1, PAGE_2])
PDF_BYTES = PDF.read_bytes()


def app_for(web):
    for old in TEMP.glob("*"):
        old.unlink()
    project = Project("ALPHA")
    project.add_door(Door("1"))
    storage.save_project(project, TEMP)
    page = FakePage(web)
    app = gui.ProXgressApp(page, TEMP)
    app.open_project("ALPHA")
    app.import_dialog(None)
    return app, page


def browse(app, name="drawing.pdf", data=PDF_BYTES, path=None):
    FakePicker.next_pick = [PickedFile(name, data, path)]
    asyncio.run(app.browse_pdf(None))


def read(app, page_text=""):
    app.pages_field.value = page_text
    asyncio.run(app.read_pdf(None))


real_picker = gui.ft.FilePicker
gui.ft.FilePicker = FakePicker
try:
    print("--- the pop-up on a phone ---")

    def phone_box():
        app, page = app_for(web=True)
        return app.path_field.read_only, app.path_field.hint_text
    check("the file box can't be typed in; says to tap Browse", phone_box,
          (True, "Tap Browse to choose the PDF"))

    def desktop_box():
        app, page = app_for(web=False)
        return app.path_field.read_only, app.path_field.hint_text
    check("desktop window: the box still takes a typed path", desktop_box,
          (False, "Click Browse, or paste the file's path"))

    print("--- Browse ---")

    def phone_browse():
        app, page = app_for(web=True)
        browse(app)
        return (FakePicker.asked.get("with_data"), app.path_field.value,
                app.pdf_upload[0], len(app.pdf_upload[1]) == len(PDF_BYTES))
    check("phone: asks for the file's bytes, shows its name, keeps the bytes", phone_browse,
          (True, "drawing.pdf", "drawing.pdf", True))

    def desktop_browse():
        app, page = app_for(web=False)
        browse(app, data=None, path=str(PDF))
        return FakePicker.asked.get("with_data"), app.path_field.value, app.pdf_upload
    check("desktop: the file's path, as before, no bytes", desktop_browse, (False, str(PDF), None))

    def cancelled_browse():
        app, page = app_for(web=True)
        FakePicker.next_pick = []
        asyncio.run(app.browse_pdf(None))
        return app.path_field.value, app.pdf_upload
    check("phone: Browse cancelled -> nothing chosen", cancelled_browse, ("", None))

    print("--- reading it ---")

    def phone_preview():
        app, page = app_for(web=True)
        browse(app)
        read(app)
        box = page.dialogs[-1]
        return box.title.value, box.actions[-1].content, len(app.pending_rows)
    check("phone: Read PDF -> the preview, from the bytes", phone_preview,
          ("Import preview", "Import 6 items", 2))

    def phone_pages():
        app, page = app_for(web=True)
        browse(app)
        read(app, "2")
        return len(app.pending_rows), page.dialogs[-1].actions[-1].content
    check("phone: page range still works (page 2 = the camera)", phone_pages, (1, "Import 1 items"))

    def phone_import():
        app, page = app_for(web=True)
        browse(app)
        read(app)
        page.dialogs[-1].actions[-1].on_click(None)          # Import
        on_disk = storage.load_project("ALPHA", TEMP)
        left_open = [type(d).__name__ for d in page.dialogs]   # the pop-up closed; a message shows
        return (sorted(on_disk.doors), len(on_disk.cameras), app.pdf_upload, left_open,
                sorted(p.suffix for p in TEMP.iterdir()))
    check("phone: Import saves the project, forgets the PDF, and no PDF is saved on the Pi",
          phone_import, (["1", "D101"], 1, None, ["SnackBar"], [".bak", ".json"]))

    def phone_cancel():
        app, page = app_for(web=True)
        browse(app)
        read(app)
        page.dialogs[-1].actions[0].on_click(None)           # Cancel
        return app.pdf_upload, len(storage.load_project("ALPHA", TEMP).all_items())
    check("phone: Cancel forgets the PDF, nothing imported", phone_cancel, (None, 1))

    print("--- mistakes ---")

    def typed_path():
        app, page = app_for(web=True)
        app.path_field.value = str(PDF)                      # a file that IS on the Pi
        read(app)
        return app.import_message.value, app.pending_rows
    check("phone: a typed path is refused (it would read a file on the Pi)", typed_path,
          ("Tap Browse to choose the PDF.", None))

    def nothing_chosen():
        app, page = app_for(web=True)
        read(app)
        return app.import_message.value
    check("phone: nothing chosen -> 'Choose a PDF file first.'", nothing_chosen, "Choose a PDF file first.")

    def empty_bytes():
        app, page = app_for(web=True)
        browse(app, data=None)
        read(app)
        return app.import_message.value
    check("phone: the bytes didn't arrive -> says so", empty_bytes,
          "The PDF didn't arrive. Tap Browse and choose it again.")

    def not_a_pdf():
        app, page = app_for(web=True)
        browse(app, name="notes.pdf", data=b"this is not a PDF at all")
        read(app)
        return app.import_message.value, app.read_button.disabled
    check("phone: a file that isn't a PDF -> 'Couldn't read that file as a PDF', buttons back on",
          not_a_pdf, ("Couldn't read that file as a PDF (PdfminerException).", False))

    def bad_pages():
        app, page = app_for(web=True)
        browse(app)
        read(app, "5")
        return app.import_message.value
    check("phone: page past the end -> the usual message", bad_pages, "no page 5: the PDF has 2 pages")

    def reopen_forgets():
        app, page = app_for(web=True)
        browse(app)
        page.dialogs[-1].actions[0].on_click(None)           # Cancel before reading
        app.import_dialog(None)
        return app.pdf_upload, app.path_field.value
    check("opening Import again starts empty", reopen_forgets, (None, ""))
finally:
    gui.ft.FilePicker = real_picker
    shutil.rmtree(TEMP)
    shutil.rmtree(DRAWINGS)
