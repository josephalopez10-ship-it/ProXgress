"""Checks for gui.py (step 8).   Run from the ProXgress folder:   python check_gui.py

No window opens. A FakePage stands in for Flet's real page: it remembers what the app
added and how many times it called update(), so the checks can look inside.
Made-up projects only, in a temporary folder that is deleted at the end.
"""

import shutil
import tempfile
from pathlib import Path

import flet as ft

import gui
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
    """Just enough of a Flet page for the app to run against."""

    def __init__(self):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls = []
        self.dialogs = []
        self.updates = 0

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self, *controls):
        self.updates += 1

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        if self.dialogs:
            self.dialogs.pop()


TEMP = Path(tempfile.mkdtemp())


def make_app():
    """A fresh app on a fake page, with two made-up saved projects: ALPHA (1 of 2 doors done) and BETA."""
    for old in TEMP.glob("*.json"):
        old.unlink()
    alpha = Project("ALPHA")
    done = Door("1", "Hall")
    alpha.add_door(done)
    alpha.add_door(Door("2", "Roof"))
    done.set_stage("Complete")
    storage.save_project(alpha, TEMP)
    storage.save_project(Project("BETA"), TEMP)
    page = FakePage()
    return gui.ProXgressApp(page, folder=TEMP), page


def shown(app):
    """The controls currently in the content area."""
    return app.content.content.controls


try:
    print("--- the app starts ---")
    check("title", lambda: make_app()[1].title, "ProXgress")
    check("starts in light mode", lambda: make_app()[1].theme_mode, ft.ThemeMode.LIGHT)
    check("starts on Projects", lambda: make_app()[0].rail.selected_index, 0)

    print("\n--- 8a: toggle_theme ---")

    def toggled_once():
        app, page = make_app()
        before = page.updates
        app.toggle_theme(None)
        return page.theme_mode, app.theme_button.icon, app.theme_button.tooltip, page.updates > before
    check("light -> dark (icon shows the sun, page updated)", toggled_once,
          (ft.ThemeMode.DARK, ft.Icons.LIGHT_MODE, "Light mode", True))

    def toggled_twice():
        app, page = make_app()
        app.toggle_theme(None)
        app.toggle_theme(None)
        return page.theme_mode, app.theme_button.icon, app.theme_button.tooltip
    check("dark -> light again", toggled_twice, (ft.ThemeMode.LIGHT, ft.Icons.DARK_MODE, "Dark mode"))

    print("\n--- 8a: project_tile ---")
    check("returns a Card", lambda: type(make_app()[0].project_tile("ALPHA")).__name__, "Card")
    check("with a ListTile inside", lambda: type(make_app()[0].project_tile("ALPHA").content).__name__, "ListTile")
    check("titled with the name", lambda: make_app()[0].project_tile("ALPHA").content.title.value, "ALPHA")
    check("has a folder icon", lambda: make_app()[0].project_tile("ALPHA").content.leading.icon, ft.Icons.FOLDER)
    check("Projects page: header + one tile per project", lambda: len(shown(make_app()[0])), 3)

    print("\n--- 8a: open_project ---")

    def opened():
        app, page = make_app()
        app.open_project("ALPHA")
        return app.project.name, app.rail.selected_index, shown(app)[1].value
    check("loads it, highlights Dashboard, shows the summary", opened,
          ("ALPHA", 1, "ALPHA: 1 of 2 complete (50.0%)"))

    def clicked():
        app, page = make_app()
        tile = shown(app)[2]                    # BETA's tile (the header is [0])
        tile.content.on_click(None)             # what Flet does when you click it
        return app.project.name if app.project else None
    check("clicking a tile opens THAT project", clicked, "BETA")

    print("\n--- finished parts (new project, navigation) ---")

    def created():
        app, page = make_app()
        app.new_project_dialog(None)
        dialog = page.dialogs[-1]
        dialog.content.value = "GAMMA"
        dialog.actions[1].on_click(None)        # click Create
        return app.project.name if app.project else None, storage.list_projects(TEMP), len(page.dialogs)
    check("New project: creates, saves and opens it", created, ("GAMMA", ["ALPHA", "BETA", "GAMMA"], 0))

    def duplicate():
        app, page = make_app()
        app.new_project_dialog(None)
        dialog = page.dialogs[-1]
        dialog.content.value = "ALPHA"
        dialog.actions[1].on_click(None)
        return dialog.content.error, len(page.dialogs)
    check("New project: a taken name shows an error", duplicate, ("ALPHA already exists", 1))

    def items_without_project():
        app, page = make_app()
        app.go_to(2)
        return shown(app)[1].value
    check("Items with no project open -> asks you to open one", items_without_project, "Open a project first.")
finally:
    shutil.rmtree(TEMP)
