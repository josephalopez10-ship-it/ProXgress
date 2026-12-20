"""Checks for step 9: dates on stage changes (models.py 9a-9c, reports.py 9d-9e).
Run from the ProXgress folder:   python check_history.py

Made-up data only. The save/load check uses a temporary folder, never data/.

The checks need to know what "today" is, so they swap models.today for a fake one:
    on("2026-12-13", door.advance)     # runs door.advance() as if it were 13 Dec 2026
"""

import shutil
import tempfile
from datetime import date
from pathlib import Path

from proxgress import models, reports, storage
from proxgress.models import Camera, Device, Door, Project

REAL_TODAY = models.today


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


def on(day, action, *args):
    """Run action(*args) as if today were `day` ("2026-12-13"), then put the real today back."""
    models.today = lambda: date.fromisoformat(day)
    try:
        return action(*args)
    finally:
        models.today = REAL_TODAY


def door_done_on(day, number="101"):
    """A door taken to Complete on `day` (In progress and Complete both logged that day)."""
    door = Door(number, "Hall")
    on(day, door.advance)
    on(day, door.advance)
    return door


TEMP = Path(tempfile.mkdtemp())
try:
    print("--- 9a: log_stage (every stage change is dated) ---")
    check("a new item has an empty history", lambda: Door("101").history, [])
    check("new devices and cameras start empty too",
          lambda: (Device("RDR-1", "CARD READER").history, Camera("0001", "KBO").history), ([], []))

    def two_advances():
        door = Door("101")
        on("2026-12-13", door.advance)
        on("2026-12-15", door.advance)
        return door.history
    check("advance twice -> two dated entries, oldest first", two_advances,
          [["2026-12-13", "In progress"], ["2026-12-15", "Complete"]])

    def each_entry_is_a_list():
        door = Door("101")
        on("2026-12-13", door.advance)
        return type(door.history[0]).__name__
    check("each entry is a list [date text, stage name]", each_entry_is_a_list, "list")

    def same_stage():
        door = Door("101")
        on("2026-12-13", door.set_stage, "In progress")
        on("2026-12-14", door.set_stage, "In progress")      # no change: nothing logged
        return door.history
    check("setting the SAME stage again logs nothing", same_stage, [["2026-12-13", "In progress"]])

    def jumps_and_undo():
        door = Door("101")
        on("2026-12-13", door.set_stage, "Constrained")
        on("2026-12-14", door.go_back)
        old = door.stage
        on("2026-12-14", door.set_stage, "Complete")
        door.stage = old                                       # what the GUI's Undo does
        return [stage for day, stage in door.history]
    check("set_stage, go_back and Undo (item.stage = old) are all logged", jumps_and_undo,
          ["Constrained", "In progress", "Complete", "In progress"])

    def door_follows_device():
        door = Door("101", "Hall")
        reader = Device("RDR-1", "CARD READER")
        door.add_device(reader)
        on("2026-12-13", reader.set_stage, "Complete")         # the door follows: Complete too
        return reader.history, door.history
    check("a door that changes because of its device gets a dated entry too", door_follows_device,
          ([["2026-12-13", "Complete"]], [["2026-12-13", "Complete"]]))

    print("\n--- 9b: saving and loading the history ---")

    def saved():
        return door_done_on("2026-12-13").to_dict()
    check("to_dict has a 'history' key", lambda: saved()["history"],
          [["2026-12-13", "In progress"], ["2026-12-13", "Complete"]])

    def saved_copy():
        door = door_done_on("2026-12-13")
        data = door.to_dict()
        data["history"].append(["x", "y"])                     # changing the saved dict...
        data["history"][0][1] = "changed"
        return door.history                                    # ...must not change the door
    check("to_dict saves a COPY (the list and each entry)", saved_copy,
          [["2026-12-13", "In progress"], ["2026-12-13", "Complete"]])

    def loaded_later():
        data = door_done_on("2026-12-13").to_dict()
        return on("2027-01-05", Door.from_dict, data).history  # loaded weeks later
    check("from_dict brings the history back, with NO extra 'loaded today' entry", loaded_later,
          [["2026-12-13", "In progress"], ["2026-12-13", "Complete"]])

    def loaded_copy():
        data = door_done_on("2026-12-13").to_dict()
        door = Door.from_dict(data)
        data["history"][0][1] = "changed"
        return door.history[0][1]
    check("from_dict copies it too", loaded_copy, "In progress")

    def old_file():
        data = {"item_id": "101", "location": "Hall", "stage": "Complete", "notes": [],
                "cad_id": "", "devices": []}                   # saved before step 9: no "history"
        return on("2027-01-05", Door.from_dict, data).history
    check("a file saved before step 9 loads with an empty history", old_file, [])

    def device_and_camera():
        reader = Device("RDR-1", "CARD READER")                # a loose device
        camera = Camera("0001", "KBO", "Car park")
        on("2026-12-13", reader.advance)
        on("2026-12-14", camera.advance)
        return (on("2027-01-05", Device.from_dict, reader.to_dict()).history,
                on("2027-01-05", Camera.from_dict, camera.to_dict()).history)
    check("devices and cameras save and load theirs too", device_and_camera,
          ([["2026-12-13", "In progress"]], [["2026-12-14", "In progress"]]))

    def whole_project():
        project = Project("HIST")
        door = door_done_on("2026-12-13")
        reader = Device("RDR-1", "CARD READER")
        door.add_device(reader)
        project.add_door(door)
        on("2026-12-14", reader.advance)
        storage.save_project(project, TEMP)
        back = on("2027-01-05", storage.load_project, "HIST", TEMP)
        return back.doors["101"].history, back.doors["101"].devices[0].history
    check("a whole project saved and loaded keeps every history", whole_project,
          ([["2026-12-13", "In progress"], ["2026-12-13", "Complete"], ["2026-12-14", "In progress"]],
           [["2026-12-14", "In progress"]]))

    print("\n--- 9c: completed_on ---")
    check("complete -> the date it was completed (a date, not text)",
          lambda: door_done_on("2026-12-13").completed_on(), date(2026, 12, 13))

    def not_complete():
        door = Door("101")
        on("2026-12-13", door.advance)
        return door.completed_on()
    check("not complete -> None", not_complete, None)
    check("never changed -> None", lambda: Door("101").completed_on(), None)

    def completed_then_reopened():
        door = door_done_on("2026-12-13")
        on("2026-12-14", door.go_back)                         # a mis-click put right
        return door.completed_on()
    check("completed, then moved back -> None (it isn't complete now)", completed_then_reopened, None)

    def completed_twice():
        door = door_done_on("2026-12-13")
        on("2026-12-14", door.go_back)
        on("2026-12-16", door.advance)
        return door.completed_on()
    check("completed again later -> the LATEST date", completed_twice, date(2026, 12, 16))

    def complete_but_no_dates():
        data = {"item_id": "101", "location": "Hall", "stage": "Complete", "notes": [],
                "cad_id": "", "devices": []}
        return Door.from_dict(data).completed_on()
    check("complete from before step 9 (no history) -> None, no crash", complete_but_no_dates, None)

    print("\n--- 9d: week_start ---")
    check("a Sunday -> the Monday before", lambda: reports.week_start(date(2026, 12, 13)), date(2026, 12, 7))
    check("a Monday -> itself", lambda: reports.week_start(date(2026, 12, 7)), date(2026, 12, 7))
    check("a Wednesday", lambda: reports.week_start(date(2026, 12, 9)), date(2026, 12, 7))
    check("across a month end (Tue 1 Dec 2026)", lambda: reports.week_start(date(2026, 12, 1)),
          date(2026, 11, 30))
    check("across a year end (Fri 1 Jan 2027)", lambda: reports.week_start(date(2027, 1, 1)),
          date(2026, 12, 28))

    print("\n--- 9e: completed_between ---")

    def sample():
        early = door_done_on("2026-12-06", "1")                # the Sunday before
        monday = door_done_on("2026-12-07", "2")               # first day of the week
        open_door = Door("3")
        on("2026-12-08", open_door.advance)                    # started, not complete
        sunday = door_done_on("2026-12-13", "4")               # last day of the week
        undated = Door.from_dict({"item_id": "5", "location": "", "stage": "Complete",
                                  "notes": [], "cad_id": "", "devices": []})
        camera = Camera("0001", "KBO", "Car park")
        on("2026-12-10", camera.advance)
        on("2026-12-10", camera.advance)
        return [early, monday, open_door, sunday, undated, camera]

    def ids(items):
        return [item.item_id for item in items]
    check("both ends count; not-complete, undated and earlier items don't",
          lambda: ids(reports.completed_between(sample(), date(2026, 12, 7), date(2026, 12, 13))),
          ["2", "4", "0001"])
    check("one day", lambda: ids(reports.completed_between(sample(), date(2026, 12, 6), date(2026, 12, 6))),
          ["1"])
    check("a range with nothing in it -> []",
          lambda: reports.completed_between(sample(), date(2027, 1, 1), date(2027, 1, 31)), [])
    check("no items -> []", lambda: reports.completed_between([], date(2026, 12, 7), date(2026, 12, 13)), [])

    print("\n--- weekly_completions (2026-12-19, written by Claude) ---")
    check("8 weeks, oldest first, the last is this week (up to today)",
          lambda: [(m.isoformat(), n) for m, n in reports.weekly_completions(sample(), date(2026, 12, 13))][-3:],
          [("2026-11-23", 0), ("2026-11-30", 1), ("2026-12-07", 3)])
    check("weeks=3 -> 3 rows; Mondays even across a month end",
          lambda: [m.isoformat() for m, n in reports.weekly_completions(sample(), date(2026, 12, 2), weeks=3)],
          ["2026-11-16", "2026-11-23", "2026-11-30"])
    check("the current week stops at today (a later completion isn't counted yet)",
          lambda: reports.weekly_completions(sample(), date(2026, 12, 9), weeks=1), [(date(2026, 12, 7), 1)])
    check("no items -> zeros", lambda: [n for m, n in reports.weekly_completions([], date(2026, 12, 13))], [0] * 8)

finally:
    models.today = REAL_TODAY
    shutil.rmtree(TEMP, ignore_errors=True)
