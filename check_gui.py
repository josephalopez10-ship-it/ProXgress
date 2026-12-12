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

    print("\n--- 8b: kind_card ---")
    from proxgress import theme
    from proxgress.models import Camera

    def card_parts(*args):
        column = make_app()[0].kind_card(*args).content.content
        return column.controls
    check("returns a Card", lambda: type(make_app()[0].kind_card("Door", 1, 2, 50.0)).__name__, "Card")
    check("Card > Container > Column", lambda: (type(make_app()[0].kind_card("Door", 1, 2, 50.0).content).__name__,
                                                  type(make_app()[0].kind_card("Door", 1, 2, 50.0).content.content).__name__),
          ("Container", "Column"))
    check("first two texts", lambda: [c.value for c in card_parts("Door", 38, 60, 63.3)[:2]],
          ["Door", "38 of 60 done"])
    check("bar: value 0-1, amber when part done",
          lambda: (card_parts("Door", 1, 2, 50.0)[2].value, card_parts("Door", 1, 2, 50.0)[2].color),
          (0.5, theme.IN_PROGRESS))
    check("bar: green at 100%", lambda: card_parts("Camera", 3, 3, 100.0)[2].color, theme.DONE)
    check("bar: grey at 0%", lambda: card_parts("Device", 0, 4, 0.0)[2].color, theme.NOT_STARTED)

    print("\n--- 8b: stage_row ---")

    def row_parts(*args):
        return make_app()[0].stage_row(*args).controls
    check("returns a Row of 3", lambda: (type(make_app()[0].stage_row("Rough-in", 4, 10, theme.IN_PROGRESS)).__name__,
                                         len(row_parts("Rough-in", 4, 10, theme.IN_PROGRESS))), ("Row", 3))
    check("name and count as text", lambda: (row_parts("Rough-in", 4, 10, theme.IN_PROGRESS)[0].value,
                                             row_parts("Rough-in", 4, 10, theme.IN_PROGRESS)[2].value),
          ("Rough-in", "4"))
    check("bar sized against the biggest stage",
          lambda: (row_parts("Rough-in", 4, 10, theme.DONE)[1].value, row_parts("Rough-in", 4, 10, theme.DONE)[1].color,
                   row_parts("Rough-in", 4, 10, theme.DONE)[1].expand), (0.4, theme.DONE, True))
    check("no items at all -> empty bar, no crash", lambda: row_parts("Complete", 0, 0, theme.DONE)[1].value, 0)

    print("\n--- 8b: the dashboard ---")

    def dashboard_for(project):
        app, page = make_app()
        storage.save_project(project, TEMP)
        app.open_project(project.name)
        return shown(app)

    def mixed():
        project = Project("MIXED")
        for number in ("1", "2", "3"):
            project.add_door(Door(number, location="Hall"))
        project.doors["1"].set_stage("Complete")
        project.add_camera(Camera("CAM-1", location="Roof"))
        return project
    check("one card per type that has items",
          lambda: [card.content.content.controls[0].value for card in dashboard_for(mixed())[3].controls],
          ["Door", "Camera"])
    check("then one stage chart per type",
          lambda: [c.content.content.controls[0].value for c in dashboard_for(mixed())[4:]],
          ["Doors by stage", "Cameras by stage"])
    check("Doors chart: Complete bar is 1 of the biggest (2 not started)",
          lambda: dashboard_for(mixed())[4].content.content.controls[-1].controls[1].value, 0.5)
    check("an empty project shows a hint, not a crash",
          lambda: dashboard_for(Project("EMPTY"))[3].value.startswith("No items yet"), True)

    print("\n--- 8c: matching_items ---")
    from proxgress.models import Device

    def site():
        """SITE: door 1 (Hall, complete), door 2 (Roof, CAD ID CAD-ROOF) with reader RDR-2, camera CAM-1 (Car park)."""
        project = Project("SITE")
        project.add_door(Door("1", location="Hall"))
        project.add_door(Door("2", location="Roof", cad_id="CAD-ROOF"))
        project.doors["1"].set_stage("Complete")
        project.doors["2"].add_device(Device("RDR-2", "CARD READER"))
        project.add_camera(Camera("CAM-1", location="Car park"))
        return project

    def site_app():
        app, page = make_app()
        storage.save_project(site(), TEMP)
        app.open_project("SITE")
        return app, page

    def found(filter_key="All", text=""):
        app, page = site_app()
        app.filter, app.search_text = filter_key, text
        return [item.item_id for item in app.matching_items()]
    check("All, no search -> every item, in order", found, ["1", "2", "RDR-2", "CAM-1"])
    check("Doors only", lambda: found("Door"), ["1", "2"])
    check("Devices only", lambda: found("Device"), ["RDR-2"])
    check("Not complete leaves out door 1", lambda: found("Not complete"), ["2", "RDR-2", "CAM-1"])
    check("search by location, any case", lambda: found(text="PARK"), ["CAM-1"])
    check("search finds a door by its CAD ID", lambda: found(text="cad-roof"), ["2"])
    check("filter AND search together", lambda: (found("Door", "roof"), found("Camera", "roof")), (["2"], []))

    print("\n--- 8c: item_tile ---")

    def tile_for(item_id):
        app, page = site_app()
        item = next(i for i in app.project.all_items() if i.item_id == item_id)
        return app.item_tile(item)
    check("returns a ListTile", lambda: type(tile_for("2")).__name__, "ListTile")
    check("title is the item's name (door shows its CAD ID)", lambda: tile_for("2").title.value, "2 - CAD-ROOF")
    check("subtitle: kind · location", lambda: (tile_for("2").subtitle.value, tile_for("CAM-1").subtitle.value),
          ("Door · Roof", "Camera · Car park"))
    check("stage on the right", lambda: (tile_for("1").trailing.value, tile_for("CAM-1").trailing.value),
          ("Complete", "Not started"))
    check("icon for its kind, coloured by stage",
          lambda: (tile_for("1").leading.icon, tile_for("1").leading.color, tile_for("CAM-1").leading.icon,
                   tile_for("CAM-1").leading.color),
          (gui.KIND_ICONS["Door"], theme.DONE, gui.KIND_ICONS["Camera"], theme.NOT_STARTED))

    print("\n--- 8c: on_search and the Items page ---")

    class FakeEvent:
        def __init__(self, control):
            self.control = control

    def typed(text):
        app, page = site_app()
        app.go_to(2)
        before = page.updates
        app.search_field.value = text                # what typing does to the box
        app.on_search(FakeEvent(app.search_field))   # then Flet calls the handler
        return app.search_text, len(app.item_list.controls), app.count_text.value, page.updates > before
    check("typing 'park' -> 1 row, count updated, page updated", lambda: typed("park"), ("park", 1, "1 items", True))
    check("clearing the box shows everything again", lambda: typed("")[:3], ("", 4, "4 items"))

    def chip_clicked():
        app, page = site_app()
        app.go_to(2)
        app.chips.controls[3].on_select(None)        # the Cameras chip
        return app.filter, [chip.selected for chip in app.chips.controls], len(app.item_list.controls)
    check("clicking the Cameras chip filters the list", chip_clicked,
          ("Camera", [False, False, False, True, False], 1))

    def big_job():
        app, page = make_app()
        project = Project("BIG")
        for n in range(250):
            project.add_camera(Camera(f"CAM-{n}"))
        storage.save_project(project, TEMP)
        app.open_project("BIG")
        app.go_to(2)
        return len(app.item_list.controls), app.count_text.value
    check("a big job draws only the first 200 rows", big_job,
          (200, "Showing the first 200 of 250. Search to narrow it down."))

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
