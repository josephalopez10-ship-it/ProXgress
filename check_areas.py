"""Checks for cameras by switch closet and free space (2026-12-19, Claude, at Joseph's request).

Run from the ProXgress folder:   python check_areas.py

Made-up cameras and a temporary folder only: the real data/ folder is never touched.
"""

import asyncio
import io
import shutil
import tempfile
from pathlib import Path

from openpyxl import load_workbook

import gui
import main
from proxgress import reports, storage
from proxgress.models import Camera, Door, Project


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


def cam(camera_id, switch, stage=None, reason=None):
    camera = Camera(camera_id, "Dome", switch=switch)
    if reason is not None:
        camera.constrain(reason)
    elif stage:
        camera.set_stage(stage)
    return camera


# ---------------------------------------------------------------- the closet of a camera
check("closet = the middle part of the switch name",
      lambda: reports.camera_closet(cam("1", "SWX01-AB12.34.C1-D1SWA001")), "AB12.34.C1")
check("a closet code with a '-' in it stays whole",
      lambda: reports.camera_closet(cam("1", "SWX01-AB12-B.C1-D1SWA001")), "AB12-B.C1")
check("no switch, or one without 3 parts -> (no switch)",
      lambda: [reports.camera_closet(cam("1", s)) for s in ("", "SW1", "A-B")], ["(no switch)"] * 3)
check("spaces around it are ignored", lambda: reports.camera_closet(cam("1", "  S-AB1-T  ")), "AB1")

project = Project("SITE")
project.add_door(Door("101"))
for camera in (cam("0001", "S1-ZZ9.01.A1-P1", "Complete"), cam("0002", "S1-ZZ9.01.A1-P2"),
               cam("0003", "S2-AA1.02.B1-P1", reason="No power"), cam("0004", "S2-AA1.02.B1-P2", "Complete"),
               cam("0005", "S2-AA1.02.B1-P3", "Complete"), cam("0006", "")):
    project.add_camera(camera)
items = project.all_items()
check("closet_progress: per closet, sorted, (no switch) last, with constrained counts",
      lambda: reports.closet_progress(items),
      [("AA1.02.B1", 2, 3, 66.7, 1), ("ZZ9.01.A1", 1, 2, 50.0, 0), ("(no switch)", 0, 1, 0.0, 0)])
check("no cameras -> []", lambda: reports.closet_progress([Door("1")]), [])
check("search: a closet finds its cameras",
      lambda: [c.item_id for c in project.cameras.values() if c.matches("aa1.02.b1")], ["0003", "0004", "0005"])

# ---------------------------------------------------------------- the reports
TEMP = Path(tempfile.mkdtemp())
reports.export_xlsx(items, TEMP / "r.xlsx", "SITE")
summary = [list(row) for row in load_workbook(TEMP / "r.xlsx")["Summary"].iter_rows(values_only=True)]
start = next(i for i, row in enumerate(summary) if row[0] == "Cameras by switch closet")
check("Excel Summary: a 'Cameras by switch closet' table",
      lambda: summary[start][:5] + summary[start + 1][:5],
      ["Cameras by switch closet", "Complete", "Total", "Percent", "Constrained", "AA1.02.B1", 2, 3, 0.667, 1])
one = Project("ONE")
one.add_camera(cam("1", "S-X1-P"))
one.add_camera(cam("2", "S-X1-Q"))
reports.export_xlsx(one.all_items(), TEMP / "one.xlsx", "ONE")
check("all cameras on one closet: no table (it says nothing)",
      lambda: any(row[0] == "Cameras by switch closet"
                  for row in load_workbook(TEMP / "one.xlsx")["Summary"].iter_rows(values_only=True)), False)
out = io.StringIO()
main.console.file = out
main.show_report(project)
check("terminal report: a line per closet",
      lambda: ("Cameras by switch closet:" in out.getvalue(), "AA1.02.B1" in out.getvalue(),
               "(1 constrained)" in out.getvalue()), (True, True, True))

# ---------------------------------------------------------------- free space
check("space_left: a number of bytes, for a folder that doesn't exist yet too",
      lambda: (storage.space_left(TEMP) > 0, storage.space_left(TEMP / "not" / "yet") == storage.space_left(TEMP)),
      (True, True))
check("space_text", lambda: (storage.space_text(41 * storage.GB + storage.GB // 4), storage.space_text(850 * 1024 ** 2)),
      ("41.2 GB", "850 MB"))


# ---------------------------------------------------------------- the app (gui.py)
class FakePage:
    def __init__(self, web=True):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs = [], []
        self.updates, self.width, self.web = 0, None, web
        self.navigation_bar = self.appbar = self.on_resize = None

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


def find_card(app, title):
    for control in app.content.content.controls:
        inner = getattr(getattr(control, "content", None), "content", None)
        texts = getattr(inner, "controls", [])
        if texts and getattr(texts[0], "value", None) == title:
            return inner
    return None


storage.save_project(project, TEMP)
gui.SHARED_PROJECTS.clear()
page = FakePage()
app = gui.ProXgressApp(page, TEMP, user="joseph")
app.open_project("SITE")
card = find_card(app, "Cameras by switch closet")
check("dashboard: a 'Cameras by switch closet' card, one line per closet",
      lambda: [row.content.controls[0].value for row in card.controls[2:]], ["AA1.02.B1", "ZZ9.01.A1", "(no switch)"])
check("a line: bar at its percent, 'done/total · N constrained'",
      lambda: (card.controls[2].content.controls[1].value, card.controls[2].content.controls[2].value),
      (0.667, "2/3 · 1 constrained"))
card.controls[2].on_click(None)
check("tapping a closet: Items page, Cameras filter, that closet's cameras only",
      lambda: (app.filter, app.search_text, [i.item_id for i in app.matching_items()]),
      ("Camera", "AA1.02.B1", ["0003", "0004", "0005"]))
app.open_project("SITE")
find_card(app, "Cameras by switch closet").controls[-1].on_click(None)
check("tapping (no switch): just the Cameras filter",
      lambda: (app.filter, app.search_text), ("Camera", ""))

real_space, real_picker = storage.space_left, gui.ft.FilePicker
try:
    # (2026-12-21) The space line is for admins only; crew see only the low-space warning.
    # There's no users.json in TEMP, so the app treats "joseph" as crew: can_manage is set by hand.
    storage.space_left = lambda folder=None: 40 * storage.GB
    app.can_manage = True
    app.open_project("SITE")
    line = app.content.content.controls[4]
    check("admin dashboard: 'Space left on the Pi: 40.0 GB'", lambda: line.value, "Space left on the Pi: 40.0 GB")
    app.can_manage = False
    app.open_project("SITE")
    hidden = app.content.content.controls[4]
    check("crew dashboard, plenty of space: an empty hidden box (no number), same layout",
          lambda: (type(hidden).__name__, hidden.visible, hidden.content,
                   find_card(app, "Cameras by switch closet") is not None), ("Container", False, None, True))
    storage.space_left = lambda folder=None: storage.GB
    for who, manage in (("admin", True), ("crew", False)):
        app.can_manage = manage
        app.open_project("SITE")
        low = app.content.content.controls[4]
        check(f"under 2 GB: a red warning ({who} too)",
              lambda: (low.controls[0].icon == gui.ft.Icons.WARNING_AMBER, low.controls[1].value.startswith(
                  "Space left on the Pi: 1.0 GB. Running low")), (True, True))
    app.can_manage = True

    class FakePicker:
        def __init__(self, *args, **kwargs):
            pass

        async def pick_files(self, **kwargs):
            return [type("F", (), {"name": "a.jpg", "bytes": b"x", "path": None})()]

    gui.ft.FilePicker = FakePicker
    storage.space_left = lambda folder=None: 100 * 1024 ** 2
    app.go_to(2)
    camera = app.project.cameras["0001"]
    app.select_item(camera)
    asyncio.run(app.add_photos(None))
    check("under 500 MB: photos refused (saves keep working), nothing added",
          lambda: (page.dialogs[-1].content.value.startswith("Not enough space on the Pi for photos (100 MB left)"),
                   camera.photos), (True, []))
finally:
    storage.space_left = real_space
    gui.ft.FilePicker = real_picker

shutil.rmtree(TEMP)
