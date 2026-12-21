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
from proxgress import models as _models
REAL_TODAY = _models.today   # step 9 checks fake today() and put this back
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
        self.width = None                  # step 8j: like Flet before the window has a size
        self.navigation_bar = self.appbar = self.on_resize = None
        self.web = False                   # (2026-12-21) the desktop window, like a real page's .web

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
        """(2026-12-19) Flet runs an async job in the background. Here: just count it."""
        self.tasks = getattr(self, "tasks", 0) + 1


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
    # (2026-12-19) The app starts DARK now, at Joseph's request (was light).
    check("starts in dark mode, the button offers light", lambda: (make_app()[1].theme_mode,
          make_app()[0].theme_button.icon), (ft.ThemeMode.DARK, ft.Icons.LIGHT_MODE))
    check("starts on Projects", lambda: make_app()[0].rail.selected_index, 0)

    print("\n--- 8a: toggle_theme ---")

    def toggled_once():
        app, page = make_app()
        before = page.updates
        app.toggle_theme(None)
        return page.theme_mode, app.theme_button.icon, app.theme_button.tooltip, page.updates > before
    check("dark -> light (icon shows the moon, page updated)", toggled_once,
          (ft.ThemeMode.LIGHT, ft.Icons.DARK_MODE, "Dark mode", True))

    def toggled_twice():
        app, page = make_app()
        app.toggle_theme(None)
        app.toggle_theme(None)
        return page.theme_mode, app.theme_button.icon, app.theme_button.tooltip
    check("light -> dark again", toggled_twice, (ft.ThemeMode.DARK, ft.Icons.LIGHT_MODE, "Light mode"))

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
    # (Step 9) [3] is now the "Completed this week" line, (2026-12-19) [4] the space line,
    # so the cards are [5], the charts [6:].
    check("one card per type that has items",
          lambda: [card.content.content.controls[0].value for card in dashboard_for(mixed())[5].controls],
          ["Door", "Camera"])
    check("then one stage chart per type",
          lambda: [c.content.content.controls[0].value for c in dashboard_for(mixed())[6:-2]],   # [-2:]: below
          ["Doors by stage", "Cameras by stage"])
    check("(2026-12-19) then Needs attention, then Completed per week",
          lambda: [c.content.content.controls[0].value for c in dashboard_for(mixed())[-2:]],
          ["Needs attention", "Completed per week"])
    check("Doors chart: Complete bar is 1 of the biggest (2 not started)",
          lambda: dashboard_for(mixed())[6].content.content.controls[-1].controls[1].value, 0.5)
    check("an empty project shows a hint, not a crash",
          lambda: dashboard_for(Project("EMPTY"))[5].value.startswith("No items yet"), True)

    print("\n--- 8c: matching_items ---")
    from proxgress.models import Device

    def site():
        """SITE: door 1 (Hall, complete), door 2 (Roof) with reader RDR-2 labelled CFS-ROOF (so the
        door is "2 - CFS-ROOF"), camera CAM-1 (Car park). (Door 2 had a CAD ID until CAD IDs were
        removed on 2026-12-19; the reader label gives it the same kind of name.)"""
        project = Project("SITE")
        project.add_door(Door("1", location="Hall"))
        project.add_door(Door("2", location="Roof"))
        project.doors["1"].set_stage("Complete")
        project.doors["2"].add_device(Device("RDR-2", "CARD READER", "CFS-ROOF"))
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
    check("All, no search -> every item except door devices, in order", found, ["1", "2", "CAM-1"])
    check("Doors only", lambda: found("Door"), ["1", "2"])
    check("Loose devices only (RDR-2 is on door 2, so: none)", lambda: found("Device"), [])
    check("Not complete leaves out door 1", lambda: found("Not complete"), ["2", "CAM-1"])
    check("search by location, any case", lambda: found(text="PARK"), ["CAM-1"])
    check("search finds a door by its reader label", lambda: found(text="cfs-roof"), ["2"])
    check("filter AND search together", lambda: (found("Door", "roof"), found("Camera", "roof")), (["2"], []))

    print("\n--- 8c: item_tile ---")

    def tile_for(item_id):
        app, page = site_app()
        item = next(i for i in app.project.all_items() if i.item_id == item_id)
        return app.item_tile(item)
    check("returns a ListTile", lambda: type(tile_for("2")).__name__, "ListTile")
    check("title is the item's name (door shows its reader label)", lambda: tile_for("2").title.value, "2 - CFS-ROOF")
    check("subtitle: kind · location", lambda: (tile_for("2").subtitle.value, tile_for("CAM-1").subtitle.value),
          ("Door · Roof · 1 device", "Camera · Car park"))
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
    check("clearing the box shows everything again", lambda: typed("")[:3], ("", 3, "3 items"))

    def chip_clicked():
        app, page = site_app()
        app.go_to(2)
        app.chips.controls[3].on_select(None)        # the Cameras chip
        return app.filter, [chip.selected for chip in app.chips.controls], len(app.item_list.controls)
    check("clicking the Cameras chip filters the list", chip_clicked,
          ("Camera", [False, False, False, True, False, False], 1))

    def big_job():
        app, page = make_app()
        project = Project("BIG")
        for n in range(250):
            project.add_camera(Camera(f"CAM-{n}"))
        storage.save_project(project, TEMP)
        app.open_project("BIG")
        app.go_to(2)
        return len(app.item_list.controls), app.count_text.value
    check("a big job draws only the first page of 100 rows", big_job,
          (100, "1-100 of 250 items"))

    print("\n--- pages on the Items list (2026-12-19) ---")

    def big_app():
        app, page = make_app()
        project = Project("BIG")
        for n in range(250):
            project.add_camera(Camera(f"CAM-{n}"))
        storage.save_project(project, TEMP)
        app.open_project("BIG")
        app.go_to(2)
        return app, page

    def pager_state(app):
        return (app.pager.visible, app.page_text.value, app.prev_button.disabled,
                app.next_button_page.disabled, app.count_text.value,
                app.item_list.controls[0].title.value if app.item_list.controls else None)

    def first_page():
        app, page = big_app()
        return pager_state(app)
    check("page 1: pager shown, Previous off, Next on", first_page,
          (True, "Page 1 of 3", True, False, "1-100 of 250 items", "CAM-0"))

    def next_page():
        app, page = big_app()
        app.next_button_page.on_click(None)
        return pager_state(app), len(app.item_list.controls), page.tasks
    check("Next shows rows 101-200 and scrolls to the top", next_page,
          ((True, "Page 2 of 3", False, False, "101-200 of 250 items", "CAM-100"), 100, 1))

    def last_page():
        app, page = big_app()
        app.next_button_page.on_click(None)
        app.next_button_page.on_click(None)
        app.next_button_page.on_click(None)          # one too many: stays on the last page
        return pager_state(app), len(app.item_list.controls)
    check("the last page has the 50 left over, and Next is off", last_page,
          ((True, "Page 3 of 3", False, True, "201-250 of 250 items", "CAM-200"), 50))

    def previous_page():
        app, page = big_app()
        app.next_button_page.on_click(None)
        app.prev_button.on_click(None)
        app.prev_button.on_click(None)               # one too many: stays on page 1
        return app.page_text.value
    check("Previous goes back and stops at page 1", previous_page, "Page 1 of 3")

    def search_resets_page():
        app, page = big_app()
        app.next_button_page.on_click(None)
        app.search_field.value = "CAM-24"
        app.on_search(FakeEvent(app.search_field))
        return pager_state(app)
    check("a search goes back to page 1 (and hides the pager if it fits)", search_resets_page,
          (False, "Page 1 of 1", True, True, "11 items", "CAM-24"))

    def filter_resets_page():
        app, page = big_app()
        app.next_button_page.on_click(None)
        app.set_filter("Camera")
        return app.page_number, app.page_text.value
    check("a filter chip goes back to page 1", filter_resets_page, (0, "Page 1 of 3"))

    def small_job_no_pager():
        app, page = site_app()
        app.go_to(2)
        return app.pager.visible, app.count_text.value
    check("a small job has no pager", small_job_no_pager, (False, "3 items"))

    def select_all_on_page():
        app, page = big_app()
        app.toggle_selecting(None)
        app.next_button_page.on_click(None)
        app.choose_all_shown(None)
        first = [item.name for item in app.chosen][:1], len(app.chosen)
        app.prev_button.on_click(None)
        app.choose_all_shown(None)                   # adds page 1 to the ticks already there
        return first, len(app.chosen)
    check("Select all shown ticks this page, and adds to earlier ticks", select_all_on_page,
          ((["CAM-100"], 100), 200))

    print("\n--- 8d: clicking a row (item_tile) ---")

    def items_page():
        """The SITE project open on the Items page."""
        app, page = site_app()
        app.go_to(2)
        return app, page

    def row_for(app, item_id):
        return next(t for t in app.item_list.controls if t.title.value.split(" - ")[0] == item_id)

    def device_tiles(app):
        """The device rows in an open door's panel (2026-12-13): ListTiles, first line = type."""
        return [c for c in app.detail.content.controls if type(c).__name__ == "ListTile"]

    def open_item(app, item_id):
        """Click item_id open, as a user would. A device on a door has no row of its own
        (2026-12-13): click its door's row, then the device in the door's panel."""
        item = next(i for i in app.project.all_items() if i.item_id == item_id)
        door = getattr(item, "door", None)
        if door is None:
            row_for(app, item_id).on_click(None)
            return
        row_for(app, door.item_id).on_click(None)
        tile = next(t for t in device_tiles(app) if t.subtitle.value.split(" · ")[0] == item_id)
        tile.on_click(None)

    def clicked_row():
        app, page = items_page()
        row_for(app, "2").on_click(None)                 # what Flet does when you click the row
        return app.selected.item_id if app.selected else None, app.detail.visible
    check("clicking a row opens its panel", clicked_row, ("2", True))

    def highlighted():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        return [tile.selected for tile in app.item_list.controls]
    check("only the clicked row is highlighted", highlighted, [False, True, False])

    print("\n--- 8d: stage_step ---")

    def step(item_id, stage_number, index):
        app, page = items_page()
        item = next(i for i in app.project.all_items() if i.item_id == item_id)
        item.stage = stage_number
        app.selected = item
        row = app.stage_step(index, item.STAGES[index])
        return type(row).__name__, row.controls[0].icon, row.controls[0].color, row.controls[1].value, \
            row.controls[1].weight == ft.FontWeight.BOLD
    # (2026-12-13) The stages are Not started (0), In progress (1), Constrained (2), Complete (3).
    # door 2 at stage 1 ("In progress")
    check("a stage before the current one: done", lambda: step("2", 1, 0),
          ("Row", ft.Icons.CHECK_CIRCLE, theme.DONE, "Not started", False))
    check("the current stage: bold, amber", lambda: step("2", 1, 1),
          ("Row", ft.Icons.ADJUST, theme.IN_PROGRESS, "In progress", True))
    check("a stage after it: still to do", lambda: step("2", 1, 3),
          ("Row", ft.Icons.RADIO_BUTTON_UNCHECKED, theme.NOT_STARTED, "Complete", False))
    check("a complete door's last stage is green", lambda: step("1", 3, 3)[1:3], (ft.Icons.ADJUST, theme.DONE))
    check("Constrained now: a purple block sign", lambda: step("2", 2, 2),
          ("Row", ft.Icons.BLOCK, theme.CONSTRAINED, "Constrained", True))
    check("a complete door doesn't tick Constrained (it's a side-track)", lambda: step("1", 3, 2)[1],
          ft.Icons.RADIO_BUTTON_UNCHECKED)
    def steps_in_panel():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        step_icons = (ft.Icons.CHECK_CIRCLE, ft.Icons.ADJUST, ft.Icons.RADIO_BUTTON_UNCHECKED, ft.Icons.BLOCK)
        # Since step 8i each stage line is wrapped in a clickable Container: look inside it.
        # (2026-12-13: only the Containers, since the Constrained button sits in a Row with a BLOCK icon too)
        lines = [c.content for c in app.detail.content.controls if type(c).__name__ == "Container"]
        return sum(1 for c in lines
                   if type(c).__name__ == "Row" and getattr(c.controls[0], "icon", None) in step_icons)
    check("the panel shows one step per door stage", steps_in_panel, 4)

    print("\n--- 8d: next_stage and back_stage ---")

    def after(*clicks, item_id="2", start=0):
        """Open item_id's panel at stage start, press the buttons, then report what changed."""
        app, page = items_page()
        item = next(i for i in app.project.all_items() if i.item_id == item_id)
        item.stage = start
        row_for(app, item_id).on_click(None)
        for name in clicks:
            getattr(app, name)(None)
        saved = storage.load_project("SITE", TEMP)
        saved_item = next(i for i in saved.all_items() if i.item_id == item_id)
        return item.stage, saved_item.stage, row_for(app, item_id).trailing.value, app.next_button.content
    check("Next: saved to the file, row updated, button shows the next one (skips Constrained)",
          lambda: after("next_stage"), (1, 1, "In progress", "Next stage: Complete"))
    check("Next twice", lambda: after("next_stage", "next_stage")[:3], (3, 3, "Complete"))
    check("Next from Constrained -> In progress", lambda: after("next_stage", start=2)[:3], (1, 1, "In progress"))

    def finished():
        app, page = items_page()
        door = app.project.doors["2"]
        door.stage = 1
        row_for(app, "2").on_click(None)
        app.next_stage(None)
        return door.is_complete(), app.next_button.disabled, row_for(app, "2").leading.color
    check("Next to Complete: button greys out, row turns green", finished, (True, True, theme.DONE))
    check("Back from Complete -> In progress, saved", lambda: after("back_stage", start=3)[:3], (1, 1, "In progress"))
    check("Back at the first stage does nothing (no crash, stays 0)", lambda: after("back_stage")[:2], (0, 0))
    check("Next then Back -> where it started", lambda: after("next_stage", "back_stage", start=1)[:2], (1, 1))

    print("\n--- camera names (added by Claude, 2026-12-13) ---")

    def camera_named():
        app, page = items_page()
        app.project.cameras["CAM-1"].camera_type = "KBO"
        app.search_text = "kbo-cam"
        app.refresh_items()
        tile = app.item_list.controls[0]
        tile.on_click(None)
        return tile.title.value, app.detail.content.controls[1].value
    check("a camera's row and panel show KBO-<ID>; searching that finds it", camera_named,
          ("KBO-CAM-1", "KBO-CAM-1"))

    print("\n--- Constrained (added by Claude, 2026-12-13) ---")

    def pick_reason(page, reason="No power", detail=""):
        """(2026-12-19) The "Why is it constrained?" pop-up is open: pick reason, type detail,
        click Save (the pop-up's last button)."""
        dialog = page.dialogs[-1]
        dialog.content.controls[0].value = reason            # the RadioGroup
        dialog.content.controls[1].value = detail            # the More detail box
        dialog.actions[-1].on_click(None)

    def constrained_clicked():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        app.constrained_button.on_click(None)
        asked = type(page.dialogs[-1]).__name__, page.dialogs[-1].title.value
        pick_reason(page, "Waiting on another trade", "drywall")
        on_disk = storage.load_project("SITE", TEMP).doors["2"]
        row = row_for(app, "2")
        bar = page.dialogs[-1]
        return (asked, on_disk.stage_name(), on_disk.constraint, row.trailing.value, row.leading.color,
                app.constrained_button.content, app.next_button.content, bar.content.value, bar.action)
    # (2026-12-19) It asks why first; the button then reads "Change reason".
    check("Constrained button: asks why, saved with the reason, row purple, Next = In progress, Undo",
          constrained_clicked,
          (("AlertDialog", "Why is 2 - CFS-ROOF constrained?"), "Constrained",
           "Waiting on another trade: drywall", "Constrained", theme.CONSTRAINED, "Change reason",
           "Next stage: In progress", "2 - CFS-ROOF: Constrained (Waiting on another trade: drywall)", "Undo"))

    def cancelled_reason():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        app.constrained_button.on_click(None)
        page.dialogs[-1].actions[0].on_click(None)           # Cancel
        return page.dialogs, storage.load_project("SITE", TEMP).doors["2"].stage_name()
    check("Cancel in the reason pop-up changes nothing", cancelled_reason, ([], "Not started"))

    def change_reason():
        app, page = items_page()
        app.project.doors["2"].constrain("No access")
        row_for(app, "2").on_click(None)
        app.constrained_button.on_click(None)
        start = page.dialogs[-1].content.controls[0].value
        pick_reason(page, "No power")
        page.dialogs[-1].on_action(None)                     # Undo: the old reason comes back
        return start, storage.load_project("SITE", TEMP).doors["2"].constraint
    check("Change reason starts on the current one; Undo brings the old reason back", change_reason,
          ("No access", "No access"))

    def reason_on_row():
        app, page = items_page()
        app.project.doors["2"].devices[0].constrain("No power")
        app.refresh_items()
        return row_for(app, "2").subtitle.value, [line for line in app.project.doors["2"].details()
                                                    if line.startswith("Constrained")]
    check("the row and the details say why (a door shows its device's reason)", reason_on_row,
          ("Door · Roof · 1 device · ⊘ RDR-2: No power", ["Constrained by: RDR-2: No power"]))

    def constrained_undone():
        app, page = items_page()
        app.project.doors["2"].set_stage("In progress")
        row_for(app, "2").on_click(None)
        app.constrained_button.on_click(None)
        pick_reason(page)
        page.dialogs[-1].on_action(None)
        return storage.load_project("SITE", TEMP).doors["2"].stage_name()
    check("Undo puts it back to the stage before", constrained_undone, "In progress")
    check("a complete item's Constrained button is greyed out",
          lambda: (lambda a: (row_for(a, "1").on_click(None), a.constrained_button.disabled)[1])(items_page()[0]), True)

    def constrained_chip():
        app, page = items_page()
        app.project.cameras["CAM-1"].set_stage("Constrained")
        app.project.doors["2"].devices[0].set_stage("Constrained")     # RDR-2, on door 2
        app.set_filter("Constrained")
        return [tile.title.value.split(" - ")[0] for tile in app.item_list.controls]
    check("Constrained chip: constrained items, and doors with a constrained device", constrained_chip,
          ["2", "CAM-1"])

    print("\n--- 8d: the rest of the panel (written for you) ---")

    def noted():
        app, page = items_page()
        row_for(app, "CAM-1").on_click(None)
        app.note_field.value = "  needs a taller pole  "
        app.add_note(None)
        saved = storage.load_project("SITE", TEMP)
        return app.selected.notes, saved.cameras["CAM-1"].notes
    check("adding a note saves it", noted, (["needs a taller pole"], ["needs a taller pole"]))

    def closed():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        app.close_detail(None)
        return app.selected, app.detail.visible, [tile.selected for tile in app.item_list.controls]
    check("closing the panel hides it and un-highlights the row", closed, (None, False, [False] * 3))

    print("\n--- 8e: added_total ---")
    check("adds the three ..._added numbers",
          lambda: gui.added_total({"doors_added": 3, "devices_added": 7, "cameras_added": 2,
                                   "duplicates": ["AC-017"], "not_on_a_door": ["X"], "ignored": 4}), 12)
    check("nothing added -> 0",
          lambda: gui.added_total({"doors_added": 0, "devices_added": 0, "cameras_added": 0,
                                   "duplicates": ["AC-017", "0101"], "not_on_a_door": [], "ignored": 9}), 0)

    # A made-up 2-page drawing: page 1 has door D101 with a reader, an iris reader and a
    # door contact, plus a loose power-fail point; page 2 has one camera.
    import asyncio
    from fake_pdf import make_test_pdf
    from proxgress import importer
    HEADER = ["SYSTEM", "BLDG", "HEAD END", "LISC LOC", "PANEL LOC", "DOOR #", "DEVICE TYPE",
              "DOOR TYPE", "DEVICE ID", "CABLE TYPE", "DETAIL SHEET", "DETAIL #", "NOTES", ""]
    PAGE_1 = [HEADER,
              ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D101", "CARD READER", "X1", "017",
               "2C", "Z-9", "1", "", ""],
              ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D101", "IRIS READER", "X2", "018",
               "2D", "Z-9", "2", "", ""],
              ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "D101", "DOOR CONTACT", "X",
               "004", "C", "Z-9", "4", ""],
              ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "N/A", "POWER FAIL", "X",
               "050", "C", "Z-9", "6", ""]]
    PAGE_2 = [HEADER,
              ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-IDF2-01", "DOME", "0101", "J", "Z-9", "7",
               "9' - 6\"", "", ""]]
    PDF = TEMP / "drawing.pdf"
    make_test_pdf(PDF, [PAGE_1, PAGE_2])

    def alpha_app():
        app, page = make_app()
        app.open_project("ALPHA")              # doors 1 and 2, nothing from the drawing yet
        return app, page

    def counts(report):
        return (report["doors_added"], report["devices_added"], report["cameras_added"])

    print("\n--- 8e: preview_import ---")

    def previewed():
        app, page = alpha_app()
        rows, report = app.preview_import(str(PDF), "")
        return len(rows), counts(report)
    check("reads every page: 5 rows -> 1 door, 4 devices (+ the door's lock), 1 camera", previewed,
          (5, (1, 5, 1)))

    def one_page():
        app, page = alpha_app()
        rows, report = app.preview_import(str(PDF), "2")
        return len(rows), counts(report)
    check("only page 2 -> just the camera", one_page, (1, (0, 0, 1)))

    def untouched():
        app, page = alpha_app()
        app.preview_import(str(PDF), "")
        on_disk = storage.load_project("ALPHA", TEMP)
        return len(app.project.all_items()), len(on_disk.all_items())
    check("the real project isn't changed (in memory or on disk)", untouched, (2, 2))

    def quoted():
        app, page = alpha_app()
        rows, report = app.preview_import(f"  '{PDF}' ", "1-2")
        return counts(report)
    check("a path in quotes, with spaces round it, still works", quoted, (1, 5, 1))

    def raises(path, page_text):
        def run():
            app, page = alpha_app()
            try:
                app.preview_import(path, page_text)
            except (ValueError, FileNotFoundError) as err:
                return type(err).__name__, str(err)
            return "no error raised"
        return run
    check("blank path -> ValueError", raises("  ", ""), ("ValueError", "Choose a PDF file first."))
    check("missing file -> FileNotFoundError",
          lambda: raises(str(TEMP / "nope.pdf"), "")()[0], "FileNotFoundError")
    check("bad page range -> ValueError", raises(str(PDF), "abc"), ("ValueError", "bad page range: abc"))
    check("page past the end -> ValueError",
          raises(str(PDF), "5"), ("ValueError", "no page 5: the PDF has 2 pages"))

    print("\n--- 8e: the import pop-up (read_pdf, written for you, uses your preview_import) ---")

    def read(app, path, page_text=""):
        """Open the pop-up, fill it in and click Read PDF, as a user would."""
        app.import_dialog(None)
        app.path_field.value = path
        app.pages_field.value = page_text
        asyncio.run(app.read_pdf(None))

    def preview_shown():
        app, page = alpha_app()
        read(app, str(PDF))
        box = page.dialogs[-1]
        return box.title.value, box.actions[-1].content, len(app.pending_rows)
    check("Read PDF -> preview, Import 6 items, rows kept", preview_shown, ("Import preview", "Import 7 items", 5))

    def error_shown():
        app, page = alpha_app()
        read(app, "")
        return app.import_message.value, app.import_ring.visible, app.read_button.disabled
    check("blank path -> red message in the pop-up, buttons back on", error_shown,
          ("Choose a PDF file first.", False, False))

    def cancelled():
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[0].on_click(None)          # click Cancel
        return len(page.dialogs), app.pending_rows, len(storage.load_project("ALPHA", TEMP).all_items())
    check("Cancel -> pop-up closes, nothing imported", cancelled, (0, None, 2))

    print("\n--- 8e: apply_import ---")

    def applied():
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[-1].on_click(None)         # click Import 7 items
        on_disk = storage.load_project("ALPHA", TEMP)
        return (len(app.project.all_items()), len(on_disk.all_items()), sorted(on_disk.doors),
                app.pending_rows)
    check("Import: added to the project AND saved; rows forgotten", applied, (9, 9, ["1", "2", "D101"], None))

    def after_import():
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[-1].on_click(None)
        return [type(d).__name__ for d in page.dialogs], page.dialogs[-1].content.value, shown(app)[1].value
    check("pop-up closed, 'Imported 7 items.' message, dashboard redrawn", after_import,
          (["SnackBar"], "Imported 7 items.", "ALPHA: 1 of 9 complete (11.1%)"))

    def reimport_changed(tick):
        """(2026-12-19) Import, change a device by hand, read the same PDF again: the preview
        lists the difference and offers to update it from the drawing."""
        def run():
            app, page = alpha_app()
            read(app, str(PDF))
            page.dialogs[-1].actions[-1].on_click(None)
            app.project.find_device("AC-017").device_type = "WRONG"
            read(app, str(PDF))
            box = app.update_changed_box
            shown_box = box.visible, box.label, page.dialogs[-1].actions[-1].content
            box.value = tick
            page.dialogs[-1].actions[-1].on_click(None)       # Apply changes
            return shown_box, storage.load_project("ALPHA", TEMP).find_device("AC-017").device_type
        return run
    check("re-import: a changed detail is offered, ticked -> updated from the drawing", reimport_changed(True),
          ((True, "Also update the 1 changed detail from the drawing", "Apply changes"), "CARD READER"))
    check("re-import: unticked -> left as it was", reimport_changed(False),
          ((True, "Also update the 1 changed detail from the drawing", "Apply changes"), "WRONG"))

    def reimport_deleted():
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[-1].on_click(None)
        app.delete_item_from_project(app.project.find_device("LNL-1100-1/050"))   # the loose power fail
        app.save()
        read(app, str(PDF))
        return page.dialogs[-1].actions[-1].content, any("Deleted before" in c.value
                                                          for c in page.dialogs[-1].content.controls[1].controls)
    check("re-import: a deleted item isn't brought back (and the preview says so)", reimport_deleted,
          ("Close", True))

    def twice():
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[-1].on_click(None)
        page.dialogs.clear()                    # the SnackBar goes away by itself
        read(app, str(PDF))
        box = page.dialogs[-1]
        return box.content.controls[0].value, [b.content for b in box.actions]
    check("the same PDF again -> Nothing new to import, just a Close button", twice,
          ("Nothing new to import.", ["Close"]))

    def labels_only():
        """(2026-12-13) A project imported before labels existed: a re-import only fills in labels."""
        app, page = alpha_app()
        read(app, str(PDF))
        page.dialogs[-1].actions[-1].on_click(None)
        page.dialogs.clear()
        for device in app.project.doors["D101"].devices:
            device.label = ""
        storage.save_project(app.project, TEMP)
        read(app, str(PDF))
        box = page.dialogs[-1]
        buttons = [b.content for b in box.actions]
        box.actions[-1].on_click(None)
        return buttons, storage.load_project("ALPHA", TEMP).doors["D101"].name
    check("a re-import that only fills in labels can still be applied", labels_only,
          (["Cancel", "Fill in 2 labels"], "D101 - X1-017"))

    print("\n--- 8f: export_file_name ---")
    # (2026-12-19) .xlsx now: the report is an Excel file with coloured stage cells.
    check("blank -> the project's name", lambda: gui.export_file_name("", "ALPHA"), "ALPHA.xlsx")
    check("only spaces counts as blank", lambda: gui.export_file_name("   ", "ALPHA"), "ALPHA.xlsx")
    check("trims spaces, adds .xlsx", lambda: gui.export_file_name(" week1 ", "ALPHA"), "week1.xlsx")
    check("doesn't double .xlsx", lambda: gui.export_file_name("week2.xlsx", "ALPHA"), "week2.xlsx")
    check("an old .csv habit becomes .xlsx", lambda: gui.export_file_name("week3.csv", "ALPHA"), "week3.xlsx")

    print("\n--- 8f: save_export ---")
    from openpyxl import load_workbook
    from proxgress import reports
    reports.EXPORT_DIR = TEMP / "exports"      # never the real data/exports

    def csv_rows(path):
        """(2026-12-19) The export is an Excel file now: the rows of its Doors tab, as lists."""
        return [list(row) for row in load_workbook(path)["Doors"].iter_rows(values_only=True)]

    def export_buttons(app):
        """The dashboard's Import PDF and Export CSV buttons."""
        return shown(app)[0].controls[1].controls

    check("dashboard: Import PDF and Export CSV buttons",
          lambda: [b.content for b in export_buttons(alpha_app()[0])], ["Import PDF", "Export report", "Weekly report"])

    def weekly_from_dashboard():
        app, page = alpha_app()
        start = reports.week_start(_models.today())
        export_buttons(app)[2].on_click(None)          # Weekly report
        first = app.export_field.value, page.dialogs[-1].title.value
        app.export_button.on_click(None)
        path = reports.EXPORT_DIR / f"ALPHA week {start.isoformat()}.xlsx"
        message = page.dialogs[-1].content.value      # the count depends on the real date: not checked
        return first, path.exists(), load_workbook(path).sheetnames, message.startswith("Weekly report ("), \
            message.endswith(f"completed this week) saved to {path}")
    check("(2026-12-19) Weekly report: named after the week, writes the weekly file", weekly_from_dashboard,
          ((f"ALPHA week {reports.week_start(_models.today()).isoformat()}", "Weekly report"), True, ["This week"],
           True, True))

    def empty_project_export():
        app, page = make_app()
        app.open_project("BETA")               # BETA has no items
        return export_buttons(app)[1].disabled
    check("Export CSV is greyed out when there's nothing to export", empty_project_export, True)

    def exported(name):
        """Open the Export pop-up on ALPHA, type name, click Export."""
        app, page = alpha_app()
        export_buttons(app)[1].on_click(None)
        app.export_field.value = name
        app.export_button.on_click(None)
        return app, page

    def first_export():
        shutil.rmtree(reports.EXPORT_DIR, ignore_errors=True)    # the folder doesn't exist yet
        app, page = exported("week1")
        path = reports.EXPORT_DIR / "week1.xlsx"
        return (path.exists(), [row[0] for row in csv_rows(path)],
                [type(d).__name__ for d in page.dialogs], page.dialogs[-1].content.value)
    check("Export: makes the folder, writes the file, closes the pop-up, says where", first_export,
          (True, ["Door", "1", "2"], ["SnackBar"],
           f"Exported 2 items to {reports.EXPORT_DIR / 'week1.xlsx'}"))

    def blank_name():
        exported("  ")
        return (reports.EXPORT_DIR / "ALPHA.xlsx").exists()
    check("a blank name uses the project's name", blank_name, True)

    def taken(*names):
        """Put files with these names in the exports folder already, as if exported before."""
        reports.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        for name in names:
            (reports.EXPORT_DIR / name).write_text("keep me\n")

    def first_click_on_taken():
        taken("old.xlsx")
        app, page = exported("old")
        return ((reports.EXPORT_DIR / "old.xlsx").read_text(), len(page.dialogs),
                app.export_button.content, app.export_message.value)
    check("name taken, 1st click: nothing written, pop-up stays, button says Replace",
          first_click_on_taken, ("keep me\n", 1, "Replace", "old.xlsx already exists. Click Replace to write over it."))

    def second_click_on_taken():
        taken("old.xlsx")
        app, page = exported("old")
        app.export_button.on_click(None)       # click Replace
        return len(csv_rows(reports.EXPORT_DIR / "old.xlsx")), [type(d).__name__ for d in page.dialogs]
    check("name taken, 2nd click (Replace): written over, pop-up closed", second_click_on_taken,
          (3, ["SnackBar"]))

    def changed_mind():
        taken("old.xlsx")
        app, page = exported("old")
        app.export_field.value = "new"
        app.export_name_changed(None)          # what typing in the box does
        return app.replace_ok, app.export_button.content, app.export_message.value
    check("typing a new name after the warning puts Export back", changed_mind, (False, "Export", ""))

    def replace_then_other_taken():
        taken("old.xlsx", "other.xlsx")
        app, page = exported("old")
        app.export_field.value = "other"
        app.export_name_changed(None)
        app.export_button.on_click(None)       # a different taken name: must warn again
        return (reports.EXPORT_DIR / "other.xlsx").read_text(), app.export_button.content
    check("a different taken name warns again (no replace without a warning)", replace_then_other_taken,
          ("keep me\n", "Replace"))

    def nothing_changed():
        app, page = exported("week3")
        return storage.load_project("ALPHA", TEMP).to_dict() == app.project.to_dict()
    check("exporting doesn't change the project", nothing_changed, True)

    print("\n--- 8g: add_item_to_project ---")
    # ALPHA has door 1 (Hall) and door 2 (Roof). vals() is add_values()'s dict, blank by default.
    BOXES = ("id", "type", "label", "location", "door", "switch", "mount_height")

    def vals(**typed):
        return {key: typed.get(key, "") for key in BOXES}

    def added(kind, **typed):
        app, page = alpha_app()
        item = app.add_item_to_project(kind, vals(**typed))
        return app, item

    def add_error(kind, before=(), **typed):
        """The message of the ValueError raised, after adding each (kind, typed) in before."""
        def run():
            app, page = alpha_app()
            for earlier_kind, earlier in before:
                app.add_item_to_project(earlier_kind, vals(**earlier))
            ids_before = sorted(item.item_id for item in app.project.all_items())
            try:
                app.add_item_to_project(kind, vals(**typed))
            except ValueError as err:
                ids_after = sorted(item.item_id for item in app.project.all_items())
                return str(err) if ids_after == ids_before else f"{err} (but something was added)"
            return "no error raised"
        return run

    def new_door():
        app, door = added("Door", id="D9", location="Lab")
        return type(door).__name__, app.project.doors.get("D9") is door, door.location
    check("Door: made, added and returned", new_door, ("Door", True, "Lab"))
    check("Door: blank number", add_error("Door"), "Door number can't be empty")
    check("Door: taken number", add_error("Door", id="1"), "door 1 already exists")

    def new_camera():
        app, cam = added("Camera", id="C1", type="DOME", location="Car park", switch="SW-1", mount_height="12'")
        return (type(cam).__name__, app.project.cameras.get("C1") is cam,
                cam.camera_type, cam.location, cam.switch, cam.mount_height)
    check("Camera: made, added and returned", new_camera, ("Camera", True, "DOME", "Car park", "SW-1", "12'"))
    check("Camera: blank ID", add_error("Camera"), "Camera ID can't be empty")
    check("Camera: taken ID", add_error("Camera", before=[("Camera", {"id": "C1"})], id="C1"),
          "camera C1 already exists")

    def door_device():
        app, dev = added("Device", id="R1", type="CARD READER", door="1")
        return (type(dev).__name__, dev in app.project.doors["1"].devices, dev.door_number,
                dev.location, "R1" in app.project.devices)
    check("Device on a door: on that door, takes its location", door_device,
          ("Device", True, "1", "Hall", False))

    def loose_device():
        app, dev = added("Device", id="DB1", type="DURESS BUTTON", location="Front desk")
        return app.project.devices.get("DB1") is dev, dev.location, dev.door_number
    check("Device with no door: a loose device with its own location", loose_device,
          (True, "Front desk", ""))
    check("Device: blank ID", add_error("Device", door="1"), "Device ID can't be empty")
    check("Device: no such door (and nothing added)", add_error("Device", id="R1", door="99"), "no door 99")
    check("Device: ID taken by a door's device",
          add_error("Device", before=[("Device", {"id": "R1", "door": "1"})], id="R1", location="Gate"),
          "device R1 already exists")
    check("Device: ID taken by a loose device",
          add_error("Device", before=[("Device", {"id": "DB1"})], id="DB1", door="2"),
          "device DB1 already exists")

    print("\n--- 8g: the Add item pop-up (save_new_item) ---")

    def items_app():
        app, page = alpha_app()
        app.go_to(2)                           # the Items page
        return app, page

    def add_click(app, page, kind, **typed):
        """Open Add item, click the kind's chip, type into the boxes, click Add."""
        app.content.content.controls[0].controls[1].on_click(None)      # Add item
        chips = {chip.label.value: chip for chip in app.add_chips.controls}
        chips[kind].on_select(None)
        for key, text in typed.items():
            app.add_fields[key].value = text
        page.dialogs[-1].actions[1].on_click(None)                       # Add

    def chip_boxes():
        app, page = items_app()
        app.add_dialog(None)
        app.add_chips.controls[2].on_select(None)                       # Camera
        return [key for key, field in app.add_fields.items() if field.visible], app.add_fields["id"].label
    check("Camera chip: only the camera boxes, ID box relabelled", chip_boxes,
          (["id", "type", "location", "switch", "mount_height"], "Camera ID"))

    def added_by_click():
        app, page = items_app()
        add_click(app, page, "Door", id="D9", location="Lab")
        on_disk = storage.load_project("ALPHA", TEMP)
        return (len(page.dialogs), "D9" in on_disk.doors, app.selected.item_id if app.selected else None,
                app.detail.visible, app.rail.selected_index)
    check("Add: saved, pop-up closed, the new item's panel open on Items", added_by_click,
          (0, True, "D9", True, 2))

    def refused_by_click():
        app, page = items_app()
        add_click(app, page, "Door", id="1")
        return len(page.dialogs), app.add_message.value, len(storage.load_project("ALPHA", TEMP).doors)
    check("a problem: red message, pop-up stays open, nothing saved", refused_by_click,
          (1, "door 1 already exists", 2))

    def shown_despite_search():
        app, page = items_app()
        app.search_field.value = "Roof"
        app.on_search(FakeEvent(app.search_field))        # the list shows only door 2
        add_click(app, page, "Camera", id="C1", location="Car park")
        return app.search_text, [tile.title.value for tile in app.item_list.controls if tile.selected]
    check("the search is cleared, so the new item is in the list (highlighted)", shown_despite_search,
          ("", ["C1"]))

    print("\n--- 8h: edit_item_in_project ---")
    # SITE: door 1 (Hall), door 2 (Roof, CFS-ROOF) with reader RDR-2, camera CAM-1 (Car park).
    # edit_site() adds a loose duress button DB-1 (Front desk) and a 2nd camera CAM-2.

    def edit_site():
        app, page = site_app()
        loose = Device("DB-1", "DURESS BUTTON")
        loose.location = "Front desk"
        app.project.add_device(loose)
        app.project.add_camera(Camera("CAM-2", location="Gate"))
        return app

    def find(app, item_id):
        return next(item for item in app.project.all_items() if item.item_id == item_id)

    def edited(item_id, **typed):
        """Edit item_id with the boxes filled in as they'd start, then changed by typed."""
        app = edit_site()
        item = find(app, item_id)
        values = {**app.current_values(item), **typed}
        app.edit_item_in_project(item, values)
        return app, item

    def edit_error(item_id, **typed):
        """The ValueError's message, and whether the item came through untouched."""
        def run():
            app = edit_site()
            item = find(app, item_id)
            before = item.to_dict()
            keys_before = (sorted(app.project.doors), sorted(app.project.cameras), sorted(app.project.devices))
            try:
                app.edit_item_in_project(item, {**app.current_values(item), **typed})
            except ValueError as err:
                keys_after = (sorted(app.project.doors), sorted(app.project.cameras), sorted(app.project.devices))
                untouched = item.to_dict() == before and keys_after == keys_before
                return str(err), "untouched" if untouched else "CHANGED"
            return "no error raised"
        return run

    def door_renamed():
        app, door = edited("2", id="2A", location="Roof east")
        return (sorted(app.project.doors), app.project.doors["2A"] is door, door.location,
                find(app, "RDR-2").door_number)
    check("Door: renamed (its reader follows), location changed", door_renamed,
          (["1", "2A"], True, "Roof east", "2A"))

    def door_same_id():
        app, door = edited("2", location="Roof west")
        return sorted(app.project.doors), door.location
    check("Door: same ID, just a new location", door_same_id, (["1", "2"], "Roof west"))

    def door_blanked():
        app, door = edited("2", location="")
        return door.location
    check("a box emptied on purpose -> blank (not 'keep it')", door_blanked, "")
    check("blank ID -> error, nothing changed", edit_error("2", id="", location="Elsewhere"),
          ("ID can't be empty", "untouched"))
    check("Door: taken number -> error, and the new location NOT applied either",
          edit_error("2", id="1", location="Roof east"), ("door 1 already exists", "untouched"))

    def camera_edited():
        app, cam = edited("CAM-1", id="CAM-1B", type="PTZ", location="Car park north", switch="SW-3",
                          mount_height="20'")
        return (sorted(app.project.cameras), cam.camera_type, cam.location, cam.switch, cam.mount_height)
    check("Camera: renamed, type, location, switch and height changed", camera_edited,
          (["CAM-1B", "CAM-2"], "PTZ", "Car park north", "SW-3", "20'"))
    check("Camera: taken ID -> error, nothing changed", edit_error("CAM-1", id="CAM-2", type="PTZ"),
          ("camera CAM-2 already exists", "untouched"))

    def door_device_edited():
        app, reader = edited("RDR-2", id="RDR-9", type="IRIS READER")
        return (reader in app.project.doors["2"].devices, reader.item_id, reader.device_type,
                reader.location, sorted(app.project.devices))
    check("Device on a door: renamed and retyped, still on its door", door_device_edited,
          (True, "RDR-9", "IRIS READER", "Roof", ["DB-1"]))
    check("Device on a door: ID taken by a loose device -> error, nothing changed",
          edit_error("RDR-2", id="DB-1", type="IRIS READER"), ("device DB-1 already exists", "untouched"))

    def loose_edited():
        app, button = edited("DB-1", id="DB-2", type="PANIC BUTTON", location="Back office")
        return sorted(app.project.devices), app.project.devices["DB-2"] is button, button.device_type, button.location
    check("Loose device: renamed (in project.devices too), retyped, moved", loose_edited,
          (["DB-2"], True, "PANIC BUTTON", "Back office"))
    check("Loose device: ID taken by a door's device -> error, nothing changed",
          edit_error("DB-1", id="RDR-2", location="Back office"), ("device RDR-2 already exists", "untouched"))

    print("\n--- 8h: the Edit pop-up (save_edit) ---")

    def pencil(app):
        """The Edit button in the open panel's top row. (Found by its tooltip since 2026-12-19:
        a device's row also has a Move button, so the positions differ by kind.)"""
        return next(b for b in app.detail.content.controls[0].controls[1].controls if b.tooltip == "Edit")

    def edit_popup(item_id):
        app, page = items_page()
        open_item(app, item_id)
        pencil(app).on_click(None)
        return app, page

    def filled_in():
        app, page = edit_popup("2")
        return {key: field.value for key, field in app.edit_fields.items()}
    check("pencil -> pop-up with the door's boxes, filled in", filled_in,
          {"id": "2", "location": "Roof"})
    check("a door's device has no Location box (but has a Label box)",
          lambda: list(edit_popup("RDR-2")[0].edit_fields), ["id", "type", "label"])

    def saved_by_click():
        app, page = edit_popup("CAM-1")
        app.edit_fields["id"].value = "CAM-9"
        app.edit_fields["location"].value = "  Loading dock "
        page.dialogs[-1].actions[1].on_click(None)                       # Save
        on_disk = storage.load_project("SITE", TEMP)
        panel_name = app.detail.content.controls[1].value
        return (len(page.dialogs), sorted(on_disk.cameras), on_disk.cameras["CAM-9"].location, panel_name,
                [tile.title.value for tile in app.item_list.controls if tile.selected])
    check("Save: saved, pop-up closed, panel and row show the new ID", saved_by_click,
          (0, ["CAM-9"], "Loading dock", "CAM-9", ["CAM-9"]))

    def refused_by_click():
        app, page = edit_popup("2")
        app.edit_fields["id"].value = "1"
        page.dialogs[-1].actions[1].on_click(None)
        return len(page.dialogs), app.edit_message.value, sorted(storage.load_project("SITE", TEMP).doors)
    check("a problem: red message, pop-up stays open, nothing saved", refused_by_click,
          (1, "door 1 already exists", ["1", "2"]))

    print("\n--- 8i: jump_to_stage (click a line of the stage list) ---")

    def stage_lines(app):
        """The clickable stage lines in the open panel."""
        return [c for c in app.detail.content.controls if type(c).__name__ == "Container"]

    def jumped(item_id, index):
        app, page = items_page()
        row_for(app, item_id).on_click(None)
        before = page.updates
        stage_lines(app)[index].on_click(None)              # click that line
        if index == 2:                                       # (2026-12-19) Constrained asks why
            pick_reason(page)
        return app, page, before

    def jump_forward():
        app, page, before = jumped("2", 2)                   # door 2: Not started -> Constrained
        on_disk = storage.load_project("SITE", TEMP).doors["2"]
        return (app.selected.stage, on_disk.stage, row_for(app, "2").trailing.value,
                app.next_button.content, page.updates > before)
    check("click 'Constrained': stage 2, saved, row and Next button updated", jump_forward,
          (2, 2, "Constrained", "Next stage: In progress", True))

    def undo_offered():
        app, page, before = jumped("2", 2)
        bar = page.dialogs[-1]
        return type(bar).__name__, bar.content.value, bar.action
    check("says what happened, with Undo", undo_offered, ("SnackBar", "2 - CFS-ROOF: Constrained (No power)", "Undo"))

    def undone():
        app, page, before = jumped("CAM-1", 3)
        page.dialogs[-1].on_action(None)                     # click Undo
        return app.selected.stage, storage.load_project("SITE", TEMP).cameras["CAM-1"].stage
    check("Undo puts it back where it was (and saves that)", undone, (0, 0))

    def undo_from_middle():
        app, page = items_page()
        open_item(app, "RDR-2")
        app.next_stage(None)                                 # now at stage 1 (In progress)
        stage_lines(app)[2].on_click(None)                   # jump to 2 (Constrained)
        pick_reason(page)
        page.dialogs[-1].on_action(None)                     # Undo
        return app.selected.stage
    check("Undo goes back to the stage it was AT (1), not to the start", undo_from_middle, 1)

    def same_stage():
        app, page = items_page()
        row_for(app, "1").on_click(None)                     # door 1 is Complete (stage 3)
        saved_before = storage.project_path("SITE", TEMP).stat().st_mtime_ns
        stage_lines(app)[3].on_click(None)                   # click the stage it's already at
        saved_after = storage.project_path("SITE", TEMP).stat().st_mtime_ns
        return app.selected.stage, page.dialogs, saved_after == saved_before
    check("clicking the stage it's already at does nothing (no save, no message)", same_stage, (3, [], True))

    def jump_back():
        app, page, before = jumped("1", 1)                   # door 1: Complete -> In progress
        return app.selected.stage, app.selected.is_complete(), app.next_button.disabled
    check("jumping backwards works too (Complete -> In progress)", jump_back, (1, False, False))

    print("\n--- 8i: deleting an item ---")

    def bin_button(app):
        return next(b for b in app.detail.content.controls[0].controls[1].controls if b.tooltip == "Delete")

    def delete_by_click(item_id):
        """Open item_id's panel, click the bin, click Delete. Returns (app, page, what the pop-up said)."""
        app, page = items_page()
        open_item(app, item_id)
        bin_button(app).on_click(None)
        said = [c.value for c in page.dialogs[-1].content.controls]
        page.dialogs[-1].actions[1].on_click(None)          # Delete
        return app, page, said

    def ids(project):
        return sorted(item.item_id for item in project.all_items())

    def asks_first():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        bin_button(app).on_click(None)
        said = [c.value for c in page.dialogs[-1].content.controls]
        page.dialogs[-1].actions[0].on_click(None)          # Cancel
        return said, len(page.dialogs), ids(storage.load_project("SITE", TEMP))
    check("bin -> asks first (and says the door's device goes too); Cancel keeps it", asks_first,
          (["Delete door 2 - CFS-ROOF?", "Its 1 device will be deleted with it.", "This can't be undone."],
           0, ["1", "2", "CAM-1", "RDR-2"]))

    def deleted_door():
        app, page, said = delete_by_click("2")
        return (ids(storage.load_project("SITE", TEMP)), app.selected, app.detail.visible,
                [tile.title.value for tile in app.item_list.controls], page.dialogs[-1].content.value)
    check("door: gone with its device, saved, panel closed, list redrawn, message", deleted_door,
          (["1", "CAM-1"], None, False, ["1", "CAM-1"], "Deleted 2 - CFS-ROOF."))

    def deleted_door_device():
        app, page, said = delete_by_click("RDR-2")
        on_disk = storage.load_project("SITE", TEMP)
        return ids(on_disk), [d.item_id for d in on_disk.doors["2"].devices]
    check("device on a door: only the device goes, the door stays", deleted_door_device,
          (["1", "2", "CAM-1"], []))

    check("camera", lambda: ids(storage.load_project("SITE", TEMP)) if delete_by_click("CAM-1") else None,
          ["1", "2", "RDR-2"])

    def deleted_loose():
        app, page = items_page()
        loose = Device("DB-1", "DURESS BUTTON")
        loose.location = "Front desk"
        app.project.add_device(loose)
        app.save()
        app.refresh_items()
        row_for(app, "DB-1").on_click(None)
        bin_button(app).on_click(None)
        page.dialogs[-1].actions[1].on_click(None)
        return sorted(storage.load_project("SITE", TEMP).devices), ids(app.project)
    check("loose device", deleted_loose, ([], ["1", "2", "CAM-1", "RDR-2"]))

    print("\n--- 8i: deleting a project ---")

    def project_bin(app, name):
        tiles = shown(app)[1:]                               # [0] is the header
        tile = next(t for t in tiles if t.content.title.value == name)
        return tile.content.trailing

    check("each project tile has a delete button", lambda: project_bin(make_app()[0], "BETA").icon,
          ft.Icons.DELETE_OUTLINE)

    def type_to_delete(app, page, name, typed):
        project_bin(app, name).on_click(None)
        app.confirm_field.value = typed
        app.confirm_field.on_change(None)
        return page.dialogs[-1].actions[1]                   # the Delete button

    def needs_name():
        app, page = make_app()
        wrong = type_to_delete(app, page, "BETA", "beta").disabled
        app.confirm_field.value = "BETA"
        app.confirm_field.on_change(None)
        return wrong, page.dialogs[-1].actions[1].disabled
    check("Delete stays grey until the exact name is typed", needs_name, (True, False))

    def project_deleted():
        app, page = make_app()
        type_to_delete(app, page, "BETA", "BETA").on_click(None)
        tiles = [t.content.title.value for t in shown(app)[1:]]
        return (storage.list_projects(TEMP), tiles, [type(d).__name__ for d in page.dialogs],
                page.dialogs[-1].content.value)
    check("deleted: file gone, tile gone, pop-up closed, message", project_deleted,
          (["ALPHA"], ["ALPHA"], ["SnackBar"], "Deleted project BETA."))

    def open_one_deleted():
        app, page = make_app()
        app.open_project("ALPHA")
        app.go_to(0)
        type_to_delete(app, page, "ALPHA", "ALPHA").on_click(None)
        app.go_to(1)                                         # Dashboard
        return app.project, app.selected, shown(app)[1].value
    check("deleting the OPEN project forgets it (Dashboard asks you to open one)", open_one_deleted,
          (None, None, "Open a project first."))

    def other_one_deleted():
        app, page = make_app()
        app.open_project("ALPHA")
        app.go_to(0)
        type_to_delete(app, page, "BETA", "BETA").on_click(None)
        return app.project.name if app.project else None
    check("deleting a DIFFERENT project keeps the open one open", other_one_deleted, "ALPHA")

    print("\n--- doors and their devices (added by Claude, 2026-12-13) ---")
    # Devices on a door have no row of their own: they're listed in their door's panel.

    def labelled_app():
        """SITE, but RDR-2 has the reader label CFS31X-152, so door 2 is named by it."""
        app, page = make_app()
        project = site()
        project.doors["2"].devices[0].label = "CFS31X-152"
        storage.save_project(project, TEMP)
        app.open_project("SITE")
        app.go_to(2)
        return app, page

    check("a door is named by its card reader's label",
          lambda: row_for(labelled_app()[0], "2").title.value, "2 - CFS31X-152")
    check("searching a door device's ID finds its door", lambda: found(text="rdr-2"), ["2"])
    def label_searched():
        app, page = labelled_app()
        app.search_text = "cfs31x"
        return [item.item_id for item in app.matching_items()]
    check("searching a reader label finds its door", label_searched, ["2"])

    def door_panel():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        texts = [c.value for c in app.detail.content.controls if type(c).__name__ == "Text"]
        tile = device_tiles(app)[0]
        return "Devices (1)" in texts, tile.title.value, tile.subtitle.value, tile.trailing.disabled
    check("door panel lists its devices: type, then ID · stage, with an arrow", door_panel,
          (True, "CARD READER", "RDR-2 · CFS-ROOF · Not started", False))

    def empty_door_panel():
        app, page = items_page()
        row_for(app, "1").on_click(None)
        texts = [c.value for c in app.detail.content.controls if type(c).__name__ == "Text"]
        return "No devices on this door." in texts, device_tiles(app)
    check("a door with no devices says so", empty_door_panel, (True, []))

    def device_opened():
        app, page = items_page()
        open_item(app, "RDR-2")
        corner = app.detail.content.controls[0].controls[0]
        return (app.selected.item_id, type(corner).__name__, corner.content,
                [tile.selected for tile in app.item_list.controls])
    check("clicking a device opens it; its door's row stays highlighted; corner links back",
          device_opened, ("RDR-2", "TextButton", "Door 2 - CFS-ROOF", [False, True, False]))

    def back_to_door():
        app, page = items_page()
        open_item(app, "RDR-2")
        app.detail.content.controls[0].controls[0].on_click(None)
        return app.selected.item_id
    check("the corner link goes back to the door", back_to_door, "2")

    def arrow_clicked():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        device_tiles(app)[0].trailing.on_click(None)
        on_disk = storage.load_project("SITE", TEMP).doors["2"].devices[0]
        bar = page.dialogs[-1]
        return (app.selected.item_id, on_disk.stage, device_tiles(app)[0].subtitle.value,
                bar.content.value, bar.action)
    check("the arrow moves the device on, saves, stays on the door, offers Undo", arrow_clicked,
          ("2", 1, "RDR-2 · CFS-ROOF · In progress", "RDR-2: In progress", "Undo"))

    def arrow_undone():
        app, page = items_page()
        row_for(app, "2").on_click(None)
        device_tiles(app)[0].trailing.on_click(None)
        page.dialogs[-1].on_action(None)
        return (storage.load_project("SITE", TEMP).doors["2"].devices[0].stage,
                device_tiles(app)[0].subtitle.value)
    check("Undo puts the device back", arrow_undone, (0, "RDR-2 · CFS-ROOF · Not started"))

    def complete_arrow():
        app, page = items_page()
        app.project.doors["2"].devices[0].set_stage("Complete")
        row_for(app, "2").on_click(None)
        return device_tiles(app)[0].trailing.disabled
    check("a complete device's arrow is greyed out", complete_arrow, True)

    def back_after_delete():
        app, page, said = delete_by_click("RDR-2")
        return app.selected.item_id if app.selected else None, app.detail.visible, device_tiles(app)
    check("deleting a door's device goes back to the door's panel", back_after_delete, ("2", True, []))

    def label_added():
        app, dev = added("Device", id="R1", type="CARD READER", label="CFS31X-152", door="1")
        return dev.label, app.project.doors["1"].name
    check("adding a reader with a label renames its door", label_added, ("CFS31X-152", "1 - CFS31X-152"))

    def label_edited():
        app, page = edit_popup("RDR-2")
        app.edit_fields["label"].value = "X9-002"
        page.dialogs[-1].actions[1].on_click(None)                       # Save
        on_disk = storage.load_project("SITE", TEMP)
        return on_disk.doors["2"].devices[0].label, on_disk.doors["2"].name, row_for(app, "2").title.value
    check("editing a reader's label renames its door (saved, row redrawn)", label_edited,
          ("X9-002", "2 - X9-002", "2 - X9-002"))

    def device_count_subtitle():
        app, page = items_page()
        app.project.doors["2"].add_device(Device("REX-2", "REX"))
        return app.item_tile(app.project.doors["2"]).subtitle.value, app.item_tile(app.project.doors["1"]).subtitle.value
    check("row subtitle counts devices (and skips blanks)", device_count_subtitle,
          ("Door · Roof · 2 devices", "Door · Hall · ⚠ no devices"))   # (2026-12-19) flagged

    print("\n--- a door's stage follows its devices (added by Claude, 2026-12-13) ---")

    def arrow_to_complete():
        app, page = items_page()
        app.project.doors["2"].devices[0].set_stage("In progress")
        row_for(app, "2").on_click(None)
        device_tiles(app)[0].trailing.on_click(None)         # RDR-2: In progress -> Complete
        return (storage.load_project("SITE", TEMP).doors["2"].stage_name(),
                row_for(app, "2").trailing.value, app.next_button.disabled)
    check("door's only device made Complete -> door Complete (saved, row and panel)", arrow_to_complete,
          ("Complete", "Complete", True))

    def device_constrained():
        app, page = items_page()
        open_item(app, "RDR-2")
        app.constrained_button.on_click(None)
        pick_reason(page)
        row = row_for(app, "2")
        after = (storage.load_project("SITE", TEMP).doors["2"].stage_name(), row.trailing.value, row.leading.color)
        page.dialogs[-1].on_action(None)                       # Undo
        return after, storage.load_project("SITE", TEMP).doors["2"].stage_name()
    check("a device Constrained -> door Constrained; Undo puts the door back", device_constrained,
          (("Constrained", "Constrained", theme.CONSTRAINED), "In progress"))

    def added_to_complete_door():
        app, page = items_page()
        app.add_item_to_project("Device", vals(id="DC-1", type="DOOR CONTACT", door="1"))
        return app.project.doors["1"].stage_name()
    check("a new device on a Complete door -> door In progress", added_to_complete_door, "In progress")

    def deleted_constrained_device():
        app, page = items_page()
        app.project.doors["2"].add_device(Device("DC-2", "DOOR CONTACT"))
        app.project.doors["2"].devices[1].set_stage("Complete")
        app.project.doors["2"].devices[0].set_stage("Constrained")
        open_item(app, "RDR-2")
        bin_button(app).on_click(None)
        page.dialogs[-1].actions[1].on_click(None)              # Delete
        return storage.load_project("SITE", TEMP).doors["2"].stage_name()
    check("deleting the constrained device -> door Complete (its other device is)", deleted_constrained_device,
          "Complete")

    print("\n--- 8j: is_phone ---")
    check("a phone (390 px) -> True", lambda: gui.is_phone(390), True)
    check("a laptop (1280 px) -> False", lambda: gui.is_phone(1280), False)
    check("exactly PHONE_WIDTH is wide, one less is a phone",
          lambda: (gui.is_phone(gui.PHONE_WIDTH), gui.is_phone(gui.PHONE_WIDTH - 1)), (False, True))
    check("no size yet (None) -> False, no crash", lambda: gui.is_phone(None), False)

    print("\n--- 8j: on_resize ---")

    def resized(app, page, width):
        """What Flet does when the window changes size: a new page.width, then on_resize."""
        page.width = width
        app.on_resize(None)

    def frame(app, page):
        """Which menus are showing, and where the moon button is."""
        return (app.phone, app.rail.visible, page.navigation_bar is app.nav_bar, page.appbar is app.app_bar,
                app.app_bar.actions == [app.theme_button], app.rail.trailing is app.theme_button)

    def to_phone():
        app, page = items_page()
        resized(app, page, 390)
        return frame(app, page)
    check("narrow -> phone layout: bottom bar and top bar, no rail, moon in the top bar", to_phone,
          (True, False, True, True, True, False))

    def back_to_wide():
        app, page = items_page()
        resized(app, page, 390)
        resized(app, page, 1280)
        return frame(app, page)
    check("wide again -> the rail is back (with the moon), the bars are gone", back_to_wide,
          (False, True, False, False, False, True))

    def only_on_change():
        app, page = items_page()
        resized(app, page, 1280)                       # still wide: nothing to do
        before = page.updates
        resized(app, page, 1100)                       # still wide
        wide_redraws = page.updates - before
        resized(app, page, 390)                        # crosses into phone: redraw
        return wide_redraws, page.updates > before
    check("only a CHANGE of layout redraws (dragging a wide window doesn't)", only_on_change, (0, True))

    def stays_on_page():
        app, page = items_page()                       # on the Items page
        resized(app, page, 390)
        return app.rail.selected_index, app.nav_bar.selected_index, hasattr(app, "item_list") and \
            app.item_list in app.content.content.controls[-1].controls
    check("you stay on the page you were on, redrawn to fit", stays_on_page, (2, 2, True))

    def opens_narrow():
        page = FakePage()
        page.width = 390                               # e.g. opened on a phone
        app = gui.ProXgressApp(page, folder=TEMP)
        return app.phone, page.navigation_bar is app.nav_bar
    check("an app that OPENS narrow starts in the phone layout", opens_narrow, (True, True))

    print("\n--- 8j: the bottom bar (written for you) ---")

    def bottom_bar_clicked():
        app, page = make_app()
        app.open_project("ALPHA")
        app.nav_bar.selected_index = 2                 # what tapping Items does to the bar
        app.on_nav_change(FakeEvent(app.nav_bar))
        return app.rail.selected_index, shown(app)[0].controls[0].value
    check("tapping Items on the bottom bar opens Items (and the rail agrees)", bottom_bar_clicked, (2, "Items"))
    check("go_to sets the bottom bar too",
          lambda: (lambda a: (a.go_to(1), a.nav_bar.selected_index)[1])(make_app()[0]), 1)

    def narrow_popup():
        app, page = items_page()
        resized(app, page, 390)
        open_item(app, "CAM-1")
        bin_button(app).on_click(None)
        return page.dialogs[-1].content.width
    check("pop-ups fit a phone (narrower than the screen)", narrow_popup, 390 - 96)

    print("\n--- 8j: fit_items_page ---")

    def items_layout(app):
        return (app.list_tools.visible, app.item_list.visible, app.detail.visible,
                app.detail.width, bool(app.detail.expand))

    def phone_items(*clicks):
        app, page = items_page()
        resized(app, page, 390)
        for click in clicks:
            click(app)
        return items_layout(app)
    check("phone, nothing open: the list only", phone_items, (True, True, False, 360, False))
    check("phone, a row tapped: the panel only, full width",
          lambda: phone_items(lambda a: row_for(a, "2").on_click(None)), (False, False, True, None, True))
    check("phone, panel closed (X): the list is back",
          lambda: phone_items(lambda a: row_for(a, "2").on_click(None), lambda a: a.close_detail(None)),
          (True, True, False, 360, False))
    check("phone, a door's device opened from its panel: still the panel only",
          lambda: phone_items(lambda a: open_item(a, "RDR-2")), (False, False, True, None, True))

    def turned_sideways():
        app, page = items_page()
        resized(app, page, 390)
        row_for(app, "2").on_click(None)
        resized(app, page, 900)                        # the phone turned sideways: wide enough
        return items_layout(app), app.selected.item_id
    check("panel open, then wide: list and panel side by side again, same item open", turned_sideways,
          ((True, True, True, 360, False), "2"))
    check("wide, a row clicked: unchanged from before step 8j",
          lambda: (lambda a: (row_for(a, "2").on_click(None), items_layout(a))[1])(items_page()[0]),
          (True, True, True, 360, False))

    print("\n--- blank detail lines and phone dashboard cards (2026-12-13, written for you) ---")
    check("is_blank_line: nothing after the label", lambda: gui.is_blank_line("Location: "), True)
    check("is_blank_line: 'none' (any case)",
          lambda: (gui.is_blank_line("Switch: none"), gui.is_blank_line("Switch: None")), (True, True))
    check("is_blank_line: a real value", lambda: gui.is_blank_line("Location: Hall"), False)
    check("is_blank_line: a value that only CONTAINS none", lambda: gui.is_blank_line("Notes: none yet"), False)
    check("is_blank_line: a line with no label", lambda: gui.is_blank_line("hello"), False)

    def panel_lines(item_id):
        app, page = items_page()
        open_item(app, item_id)
        return [c.value for c in app.detail.content.controls
                if type(c).__name__ == "Text" and isinstance(c.value, str) and ":" in c.value]
    check("camera CAM-1 (no switch): no 'Switch: ' line in its panel",
          lambda: any(line.startswith("Switch") for line in panel_lines("CAM-1")), False)
    check("door 2: its real location still shows",
          lambda: [l for l in panel_lines("2") if l.startswith("Location")], ["Location: Roof"])

    def dashboard_cards(width):
        app, page = make_app()
        app.open_project("ALPHA")
        page.width = width
        app.on_resize(None)
        app.go_to(1)
        area = shown(app)[5]                           # after the name row, summary, bar, week line, space
        return type(area).__name__, [card.width for card in area.controls]
    check("wide: 260 px cards in a wrapping Row", lambda: dashboard_cards(1280), ("Row", [260]))
    check("phone: full-width cards in a Column", lambda: dashboard_cards(390), ("Column", [None]))

    print("\n--- step 9: dates in the GUI (written for you; the last two need your 9a-9e) ---")
    from datetime import date
    from proxgress import models
    check("short_date: text or a date", lambda: (gui.short_date("2026-12-07"), gui.short_date(date(2027, 1, 1))),
          ("Mon 7 Dec 2026", "Fri 1 Jan 2027"))

    def with_history(entries):
        door = Door("9")
        door.history = [list(e) for e in entries]
        return door
    many = [[f"2026-12-{day:02d}", "In progress"] for day in range(1, 9)]
    check("history_lines: newest first, at most 5",
          lambda: gui.history_lines(with_history(many)),
          [f"{gui.short_date(f'2026-12-{day:02d}')} · In progress" for day in (8, 7, 6, 5, 4)])
    check("history_lines: none -> []", lambda: gui.history_lines(Door("9")), [])

    def panel_history(app):
        texts = [c.value for c in app.detail.content.controls if type(c).__name__ == "Text"]
        return texts[texts.index("History") + 1:]
    check("the panel has a History section (with a hint when there are no dates)",
          lambda: (lambda a: (open_item(a, "CAM-1"), panel_history(a))[1])(items_page()[0]),
          ["No dated stage changes yet."])

    def panel_after_next():
        app, page = items_page()
        open_item(app, "CAM-1")
        models.today = lambda: date(2026, 12, 13)
        try:
            app.next_button.on_click(None)                 # Next stage: Not started -> In progress
        finally:
            models.today = REAL_TODAY
        return panel_history(app)
    check("after Next stage, the panel shows today's entry (needs 9a)", panel_after_next,
          ["Sun 13 Dec 2026 · In progress"])

    def week_line():
        app, page = make_app()
        app.open_project("ALPHA")
        app.project.doors["1"].history = []                # completed on the REAL today in make_app
        door = app.project.doors["2"]
        models.today = lambda: date(2026, 12, 3)           # Thursday of the week before
        door.set_stage("Complete")
        models.today = lambda: date(2026, 12, 13)          # a Sunday: this week is 7-13 Dec
        try:
            app.go_to(1)
            return shown(app)[3].value
        finally:
            models.today = REAL_TODAY
    check("dashboard: 'Completed this week' line (needs 9c-9e)", week_line,
          "Completed this week (since Mon 7 Dec 2026): 0\nCompleted last week: 1")

    print("\n--- step 10: Back up now (written for you; the click needs your 10a-10b) ---")

    def backup_button(app):
        right = shown(app)[0].controls[1].controls          # the buttons beside "Projects"
        return next(b for b in right if b.content == "Back up now")
    check("Projects page has a Back up now button", lambda: backup_button(make_app()[0]).content, "Back up now")

    def backup_clicked():
        app, page = make_app()
        shutil.rmtree(TEMP / "backups", ignore_errors=True)
        backup_button(app).on_click(None)
        made = sorted((TEMP / "backups").iterdir())
        files = sorted(p.name for p in made[0].iterdir()) if made else []
        return len(made), files, page.dialogs[-1].content.value.startswith("Backed up 2 project(s)")
    check("clicking it backs up the projects (into the TEST folder) and says so", backup_clicked,
          (1, ["ALPHA.json", "BETA.json"], True))

    print("\n--- a reader added by hand brings the standard devices (2026-12-19, written for you) ---")

    def reader_added():
        app, page = alpha_app()
        app.add_dialog(None)
        app.add_kind = "Device"
        for key, value in {"id": "R-9", "type": "CARD READER", "door": "2"}.items():
            app.add_fields[key].value = value
        app.save_new_item(None)
        return ([d.item_id for d in app.project.doors["2"].devices],
                page.dialogs[-1].content.value)
    check("Add item: a card reader on door 2 -> contact, lock and REX, and a message", reader_added,
          (["R-9", "2-DC", "2-LOCK", "2-REX"], "Also added: 2-DC, 2-LOCK, 2-REX"))

    print("\n--- moving a device in the GUI (2026-12-19, written for you) ---")

    def move_button(app):
        top = app.detail.content.controls[0].controls[1].controls
        return next((b for b in top if b.tooltip == "Move to another door"), None)
    check("a device's panel has a Move button; a door's doesn't",
          lambda: (lambda a: (open_item(a, "RDR-2"), move_button(a) is not None,
                              (row_for(a, "1").on_click(None), move_button(a))[1])[1:])(items_page()[0]),
          (True, None))

    def moved_in_gui(typed):
        app, page = items_page()
        open_item(app, "RDR-2")
        move_button(app).on_click(None)
        app.move_field.value = typed
        app.confirm_move(None)
        on_disk = storage.load_project("SITE", TEMP)
        return (app.selected.item_id, app.selected.door_number, page.dialogs[-1].content.value
                if type(page.dialogs[-1]).__name__ == "SnackBar" else app.move_message.value,
                [d.item_id for d in on_disk.doors["1"].devices])
    check("Move to door 1: moved, saved, panel stays on the device, message", lambda: moved_in_gui("1"),
          ("RDR-2", "1", "Moved RDR-2 to door 1 - CFS-ROOF.", ["RDR-2"]))
    check("Move to a door that doesn't exist: the error stays in the pop-up", lambda: moved_in_gui("9")[2],
          "no door 9")

    print("\n--- dashboard: completed per week (2026-12-19, written for you) ---")

    def weekly_chart():
        app, page = make_app()
        app.open_project("ALPHA")
        app.project.doors["1"].history = []                # completed on the REAL today in make_app
        models.today = lambda: date(2026, 12, 3)
        app.project.doors["2"].set_stage("Complete")
        models.today = lambda: date(2026, 12, 13)
        try:
            app.go_to(1)
            card = shown(app)[-1].content.content
            columns = card.controls[-1].controls
            return (card.controls[0].value, len(columns), [c.controls[0].value for c in columns][-3:],
                    [c.controls[2].value for c in columns][-2:])
        finally:
            models.today = REAL_TODAY
    check("the last card: 8 weeks, current week on the right, counts and dates", weekly_chart,
          ("Completed per week", 8, ["0", "1", "0"], ["30\nNov", "7\nDec"]))

    print("\n--- Select mode: bulk stage changes (2026-12-19, written for you) ---")

    def selecting():
        app, page = items_page()
        app.select_button.on_click(None)
        return app, page

    check("Select: tick boxes on the rows, the bar appears, the panel closes",
          lambda: (lambda a: (type(a.item_list.controls[0].leading).__name__, a.bulk_bar.visible,
                              a.select_button.content, a.detail.visible))(selecting()[0]),
          ("Checkbox", True, "Done", False))

    def ticked():
        app, page = selecting()
        row_for(app, "2").on_click(None)                   # a tap ticks instead of opening
        row_for(app, "CAM-1").on_click(None)
        row_for(app, "2").on_click(None)                   # tapped again: unticked
        return [i.item_id for i in app.chosen], app.bulk_bar.controls[0].controls[0].value, app.selected
    check("tapping rows ticks and unticks them; the bar counts them", ticked, (["CAM-1"], "1 selected", None))
    check("stage buttons are greyed out until something is ticked",
          lambda: all(b.disabled for b in selecting()[0].bulk_bar.controls[2].controls), True)

    def all_shown():
        app, page = selecting()
        app.filter = "Door"
        app.bulk_bar.controls[0].controls[1].on_click(None)    # Select all shown
        return [i.item_id for i in app.chosen]
    check("Select all shown ticks what the filter shows", all_shown, ["1", "2"])

    def applied():
        app, page = selecting()
        row_for(app, "2").on_click(None)
        row_for(app, "CAM-1").on_click(None)
        complete = next(b for b in app.bulk_bar.controls[2].controls if b.content == "Complete")
        complete.on_click(None)
        on_disk = storage.load_project("SITE", TEMP)
        return (on_disk.doors["2"].stage_name(), on_disk.doors["2"].devices[0].stage_name(),
                on_disk.cameras["CAM-1"].stage_name(), app.selecting, page.dialogs[-1].content.value,
                page.dialogs[-1].action)
    check("a stage button: all ticked set (a door's devices too), saved, Select mode ends, Undo offered",
          applied, ("Complete", "Complete", "Complete", False, "Set 2 items to Complete.", "Undo"))

    def undone():
        app, page = selecting()
        row_for(app, "2").on_click(None)
        row_for(app, "CAM-1").on_click(None)
        next(b for b in app.bulk_bar.controls[2].controls if b.content == "Complete").on_click(None)
        page.dialogs[-1].on_action(None)
        on_disk = storage.load_project("SITE", TEMP)
        return (on_disk.doors["2"].stage_name(), on_disk.doors["2"].devices[0].stage_name(),
                on_disk.cameras["CAM-1"].stage_name())
    check("Undo puts them all back (and saves)", undone, ("Not started", "Not started", "Not started"))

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
