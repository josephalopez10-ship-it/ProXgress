"""Checks for adding a device from a door's panel (2026-12-21, written by Claude at Joseph's
request): the door panel's "Add device" button opens the Add item pop-up set to Device, with
that door already filled in, and saving goes back to the door. See gui.py's add_dialog(door).
Run from the ProXgress folder:   python check_door_add.py

No window: a FakePage stands in for Flet's page.
Made-up doors and devices only, in a temporary folder that's deleted at the end.
"""

import shutil
import tempfile
from pathlib import Path

import flet as ft

import gui
from proxgress import storage
from proxgress.models import Device, Door, Project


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
    """Enough of a Flet page for the app (like check_gui's)."""
    def __init__(self):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs = [], []
        self.updates, self.width, self.web = 0, None, False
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


TEMP = Path(tempfile.mkdtemp())


def door_open():
    """Project SITE: door 1 (with device 1-DC), door 2 (no devices). Door 1's panel open."""
    for old in TEMP.glob("*"):
        old.unlink()
    project = Project("SITE")
    door = Door("1", "Lobby")
    door.add_device(Device("1-DC", "DOOR CONTACT"))
    project.add_door(door)
    project.add_door(Door("2"))
    storage.save_project(project, TEMP)
    page = FakePage()
    app = gui.ProXgressApp(page, TEMP)
    app.open_project("SITE")
    app.go_to(2)
    app.select_item(app.project.doors["1"])
    return app, page


def add_device_button(app):
    """The panel's "Add device" button, or None."""
    for control in app.detail.content.controls:
        if isinstance(control, ft.TextButton) and control.content == "Add device":
            return control
    return None


def open_add(app, page):
    add_device_button(app).on_click(None)
    return page.dialogs[-1]


def type_and_add(app, page, **typed):
    for key, text in typed.items():
        app.add_fields[key].value = text
    page.dialogs[-1].actions[1].on_click(None)


def snack(page):
    return page.dialogs[-1].content.value if page.dialogs and isinstance(page.dialogs[-1], ft.SnackBar) else None


try:
    print("--- the button ---")

    def button_on_doors():
        app, page = door_open()
        door1 = add_device_button(app) is not None
        app.select_item(app.project.doors["2"])            # a door with no devices yet
        door2 = add_device_button(app) is not None
        app.select_item(app.project.doors["1"].devices[0])  # a device: no such button
        device = add_device_button(app) is not None
        return door1, door2, device
    check("doors (with or without devices) get Add device; a device's panel doesn't",
          button_on_doors, (True, True, False))

    print("--- the pop-up ---")

    def popup():
        app, page = door_open()
        dialog = open_add(app, page)
        visible = [key for key, field in app.add_fields.items() if field.visible]
        return (dialog.title.value, app.add_kind, app.add_chips.visible, visible,
                app.add_fields["door"].value, app.add_fields["id"].label)
    check("title names the door, set to Device, no chips, no door or location box",
          popup, ("Add a device to door 1", "Device", False, ["id", "type", "label"], "1", "Device ID"))

    print("--- saving ---")

    def saved():
        app, page = door_open()
        open_add(app, page)
        type_and_add(app, page, id="1-MOT", type="MOTION")
        on_disk = storage.load_project("SITE", TEMP)
        return ([d.item_id for d in on_disk.doors["1"].devices], app.selected.item_id,
                app.detail.visible, snack(page), app.add_to_door)
    check("saved on door 1, back on door 1's panel, says so, done with the door",
          saved, (["1-DC", "1-MOT"], "1", True, "Added 1-MOT to door 1.", None))

    def panel_lists_it():
        app, page = door_open()
        open_add(app, page)
        type_and_add(app, page, id="1-MOT", type="MOTION")
        texts = [c.value for c in app.detail.content.controls if isinstance(c, ft.Text)]
        return "Devices (2)" in texts
    check("the door's panel now says Devices (2)", panel_lists_it, True)

    def reader_extras():
        app, page = door_open()
        open_add(app, page)
        type_and_add(app, page, id="1-CR", type="CARD READER", label="CFS-1")
        ids = [d.item_id for d in app.project.doors["1"].devices]
        return ids[:2], len(ids) > 2, snack(page).startswith("Added 1-CR to door 1. Also added: ")
    check("a card reader also brings the door's missing standard devices, and says which",
          reader_extras, (["1-DC", "1-CR"], True, True))

    def taken_id():
        app, page = door_open()
        open_add(app, page)
        type_and_add(app, page, id="1-DC", type="DOOR CONTACT")
        return app.add_message.value, len(page.dialogs), len(app.project.doors["1"].devices)
    check("an ID that's taken: message, the pop-up stays open, nothing added",
          taken_id, ("device 1-DC already exists", 1, 1))

    def blank_id():
        app, page = door_open()
        open_add(app, page)
        type_and_add(app, page, type="MOTION")
        return app.add_message.value, len(page.dialogs)
    check("blank ID: message, the pop-up stays open", blank_id, ("Device ID can't be empty", 1))

    def door_gone():
        app, page = door_open()
        open_add(app, page)
        del app.project.doors["1"]               # e.g. deleted on another phone meanwhile
        type_and_add(app, page, id="1-MOT", type="MOTION")
        return app.add_message.value, len(page.dialogs)
    check("the door was deleted meanwhile: 'no door 1', nothing added", door_gone, ("no door 1", 1))

    print("--- the ordinary Add item afterwards ---")

    def ordinary_after():
        app, page = door_open()
        open_add(app, page)
        page.dialogs[-1].actions[0].on_click(None)          # Cancel
        app.add_dialog(None)                                  # the Items page's Add item
        dialog = page.dialogs[-1]
        door_kind = (dialog.title.value, app.add_kind, app.add_chips.visible, app.add_to_door)
        app.add_chips.controls[1].on_select(None)             # Device chip
        return door_kind, app.add_fields["door"].visible, app.add_fields["door"].value
    check("Add item after a cancelled Add device: normal again (Door first, chips, door box empty)",
          ordinary_after, (("Add an item", "Door", True, None), True, ""))

    def ordinary_device():
        app, page = door_open()
        app.add_dialog(None)
        app.add_chips.controls[1].on_select(None)
        type_and_add(app, page, id="2-MOT", type="MOTION", door="2")
        return app.selected.item_id, [d.item_id for d in app.project.doors["2"].devices]
    check("the ordinary Add item still opens the NEW device afterwards", ordinary_device,
          ("2-MOT", ["2-MOT"]))
finally:
    shutil.rmtree(TEMP)
