"""Checks for WHO CHANGED WHAT (2026-12-19, Claude, at Joseph's request).

Run from the ProXgress folder:   python check_who.py

Every stage change records who made it (the signed-in name in the web version). Made-up
items and a temporary folder only: the real data/ folder is never touched.
"""

import builtins
import io
import shutil
import tempfile
import threading
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

import gui
import main
from proxgress import models, reports, storage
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


real_today = models.today
models.today = lambda: date(2026, 12, 16)          # a Wednesday; the week starts Mon 14 Dec

# ---------------------------------------------------------------- the model
door = Door("101")
reader = Device("RDR-1", "CARD READER")
door.add_device(reader)
reader.advance()
check("outside any 'with': no name (old 2-item entries)", lambda: reader.history[-1], ["2026-12-16", "In progress"])
with models.changes_by("sam"):
    reader.set_stage("Complete")
check("inside changes_by('sam'): the name is the 3rd item",
      lambda: reader.history[-1], ["2026-12-16", "Complete", "sam"])
check("the door that followed its reader records sam too", lambda: door.history[-1], ["2026-12-16", "Complete", "sam"])
check("completed_by", lambda: (reader.completed_by(), door.completed_by()), ("sam", "sam"))
check("after the 'with', no name again", lambda: models.CHANGED_BY.get(), "")
with models.changes_by("joseph"):
    with models.changes_by("sam"):
        pass
    inner_done = models.CHANGED_BY.get()
check("nested: the outer name comes back", lambda: inner_done, "joseph")
try:
    with models.changes_by("sam"):
        raise RuntimeError("boom")
except RuntimeError:
    pass
check("an error inside still puts it back", lambda: models.CHANGED_BY.get(), "")
with models.changes_by(None):
    none_name = models.CHANGED_BY.get()
check("changes_by(None) means no name", lambda: none_name, "")
check("entry_who", lambda: (models.entry_who(["d", "s"]), models.entry_who(["d", "s", "kim"])), ("", "kim"))
check("completed_by: not complete -> ''", lambda: Camera("C-1").completed_by(), "")
with models.changes_by("kim"):
    reader.restore_stage(1)
check("Undo is recorded with who undid it", lambda: reader.history[-1], ["2026-12-16", "In progress", "kim"])
check("a door's Undo follows too", lambda: door.history[-1][2], "kim")
copy = Door.from_dict(door.to_dict())
check("saved and loaded back, names kept", lambda: copy.history, door.history)
check("old files (2-item entries) still load", lambda: Door.from_dict(
    {**Door("5").to_dict(), "history": [["2026-12-01", "In progress"]]}).history, [["2026-12-01", "In progress"]])

# Two phones at the same moment, in two threads: each change gets its own name.
items = {"sam": Camera("C-sam"), "kim": Camera("C-kim")}
both_inside = threading.Barrier(2)


def phone(name):
    with models.changes_by(name):
        both_inside.wait()                 # both names are "set" at the same time now
        items[name].advance()


threads = [threading.Thread(target=phone, args=(name,)) for name in items]
[t.start() for t in threads]
[t.join() for t in threads]
check("two phones at once: each change has its own name",
      lambda: (items["sam"].history[-1][2], items["kim"].history[-1][2]), ("sam", "kim"))

with models.changes_by("sam"):
    changed = models.set_stage_many([Camera("C-2"), Camera("C-3")], "Complete")
check("bulk changes record the name", lambda: [item.history[-1][2] for item, _, _ in changed], ["sam", "sam"])

# ---------------------------------------------------------------- showing it
cam = Camera("C-9")
cam.advance()
with models.changes_by("sam"):
    cam.set_stage("Complete")
check("panel History shows who, newest first",
      lambda: gui.history_lines(cam), ["Wed 16 Dec 2026 · Complete · sam", "Wed 16 Dec 2026 · In progress"])

project = Project("SITE")
project.add_camera(cam)
answers = iter(["C-9"])
real_input, builtins.input = builtins.input, lambda prompt="": next(answers)
out = io.StringIO()
main.console.file = out
try:
    main.view_item(project)
finally:
    builtins.input = real_input
shown = out.getvalue()
check("terminal View item: 'Completed on ... by sam' and '(sam)' in History",
      lambda: ("Completed on: 2026-12-16 by sam" in shown, "2026-12-16  Complete  (sam)" in shown,
               "2026-12-16  In progress\n" in shown), (True, True, True))

# ---------------------------------------------------------------- weekly report
week = Project("WEEK")
for number, who in (("201", "sam"), ("202", "kim"), ("203", "sam"), ("204", "")):
    d = Door(number)
    week.add_door(d)
    with models.changes_by(who):
        d.set_stage("Complete")
blocked = Camera("C-50")
week.add_camera(blocked)
with models.changes_by("kim"):
    blocked.constrain("No power")
data = reports.weekly_rows(week.all_items(), models.today())
check("weekly: completed rows end with who", lambda: [row[-1] for row in data["completed"]], ["sam", "kim", "sam", ""])
check("weekly: newly constrained rows end with who", lambda: data["constrained"][0][-1], "kim")
check("weekly: by person, most first (no name left out)", lambda: data["by_person"], [["sam", 2], ["kim", 1]])
check("people_counts with no names -> []", lambda: reports.people_counts([Door("1")]), [])
TEMP = Path(tempfile.mkdtemp())
reports.export_weekly_xlsx(week.all_items(), TEMP / "week.xlsx", "WEEK", models.today())
cells = [c for row in load_workbook(TEMP / "week.xlsx")["This week"].iter_rows(values_only=True) for c in row if c]
check("weekly Excel: Who columns and a 'by person' table",
      lambda: (cells.count("Who"), "Completed this week, by person" in cells, "Person" in cells), (2, True, True))


# ---------------------------------------------------------------- the app (gui.py)
class FakePage:
    """Enough of a Flet page for the app (like check_web's)."""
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


site = Project("SITE")
site.add_door(Door("1"))
site.add_door_device("1", Device("RDR-1", "CARD READER"))
site.add_camera(Camera("C-1"))
storage.save_project(site, TEMP)
gui.SHARED_PROJECTS.clear()

app = gui.ProXgressApp(FakePage(), TEMP, user="sam", shared=False)
app.open_project("SITE")
app.go_to(2)
camera = app.project.cameras["C-1"]
app.select_item(camera)
app.next_stage(None)
check("app: Next stage records the signed-in name", lambda: camera.history[-1][1:], ["In progress", "sam"])
app.back_stage(None)
check("app: Back one stage too", lambda: camera.history[-1][2], "sam")
app.jump_to_stage(camera.STAGES.index("Complete"))
check("app: tapping a stage too", lambda: camera.history[-1][1:], ["Complete", "sam"])
check("app: saved to the file with the name",
      lambda: storage.load_project("SITE", TEMP).cameras["C-1"].history[-1][2], "sam")
door1 = app.project.doors["1"]
app.select_item(door1)
app.advance_device(door1.devices[0])
check("app: a device's arrow in a door's panel, the door follows, both sam",
      lambda: (door1.devices[0].history[-1][2], door1.history[-1][2]), ("sam", "sam"))
check("app: the panel's History shows it",
      lambda: any("· sam" in line for line in gui.history_lines(door1)), True)

desk = gui.ProXgressApp(FakePage(web=False), TEMP)              # the desktop window: no sign-in
desk.open_project("SITE")
desk.go_to(2)
cam2 = desk.project.cameras["C-1"]
desk.select_item(cam2)
desk.back_stage(None)
check("desktop window (nobody signed in): no name", lambda: len(cam2.history[-1]), 2)
check("after the handlers, no name is left behind", lambda: models.CHANGED_BY.get(), "")

models.today = real_today
shutil.rmtree(TEMP)
