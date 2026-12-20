"""Checks for proxgress/reports.py and the show_report / export_report actions in main.py.
Run from the ProXgress folder:   python check_reports.py

Made-up data only. Exports go to a temporary folder that is deleted at the end,
so your data/ folder is never touched.
"""

import csv
import io
import shutil
import tempfile
from datetime import date
from pathlib import Path

from rich.console import Console
from rich.table import Table

import main
from proxgress import models, reports
REAL_TODAY = models.today
from proxgress.models import CAMERA_STAGES, DEVICE_STAGES, DOOR_STAGES, Camera, Device, Door, Project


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


def make_project():
    """D101 (Complete, with CR-101 and DC-101), D102 (In progress), CAM-01 (Complete) = 5 items.
    CR-101 has two notes. CAM-01's location has a comma in it, to test the CSV quoting."""
    project = Project("PHX-TEST")
    door1 = Door("D101", "Main Lobby")
    reader = Device("CR-101", "Card reader")
    reader.add_note("needs a new back box")
    reader.add_note("check strike")
    door1.add_device(reader)
    door1.add_device(Device("DC-101", "Door contact"))
    door2 = Door("D102", "Server Room")
    project.add_door(door1)
    project.add_door(door2)
    project.add_camera(Camera("CAM-01", "Dome", "Parking Lot, north"))
    door1.set_stage("Complete")
    door2.advance()
    project.cameras["CAM-01"].set_stage("Complete")
    return project


def doors_only():
    project = Project("DOORS-ONLY")
    project.add_door(Door("D1", "Hall"))
    return project


def ids(items):
    return [item.item_id for item in items]


def table_text(table):
    buffer = io.StringIO()
    Console(file=buffer, width=120).print(table)
    return buffer.getvalue()


def headers(table):
    return [str(column.header) for column in table.columns]


def run(action, project, answers):
    """Call action(project) with fake typed answers. Returns (what it returned, what it printed)."""
    answers = list(answers)

    def fake_input(prompt=""):
        if not answers:
            raise RuntimeError(f"asked an extra question ({prompt!r}) that the check had no answer for")
        return answers.pop(0)

    buffer = io.StringIO()
    main.input = fake_input
    main.console = Console(file=buffer, width=120)
    result = action(project)
    return result, buffer.getvalue()


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


TEMP = Path(tempfile.mkdtemp())
reports.EXPORT_DIR = TEMP / "exports"     # main.py reads reports.EXPORT_DIR, so it sees this too

try:
    items = make_project().all_items()

    print("--- items_of_kind ---")
    check("doors", lambda: ids(reports.items_of_kind(items, "Door")), ["D101", "D102"])
    check("devices", lambda: ids(reports.items_of_kind(items, "Device")), ["CR-101", "DC-101"])
    check("cameras", lambda: ids(reports.items_of_kind(items, "Camera")), ["CAM-01"])
    check("none of that kind -> []", lambda: reports.items_of_kind(doors_only().all_items(), "Camera"), [])

    print("\n--- stage_counts ---")
    doors = [item for item in items if type(item) is Door]
    expected_doors = {stage: 0 for stage in DOOR_STAGES}
    expected_doors["In progress"] = 1
    expected_doors["Complete"] = 1
    check("door counts", lambda: reports.stage_counts(doors, DOOR_STAGES), expected_doors)
    check("every stage, in order", lambda: list(reports.stage_counts(doors, DOOR_STAGES)), DOOR_STAGES)
    check("no items -> all zeros", lambda: reports.stage_counts([], CAMERA_STAGES),
          {stage: 0 for stage in CAMERA_STAGES})
    devices = [item for item in items if type(item) is Device]
    check("device counts", lambda: reports.stage_counts(devices, DEVICE_STAGES)["Not started"], 2)

    print("\n--- kind_progress ---")
    check("all three types", lambda: reports.kind_progress(items),
          [("Door", 1, 2, 50.0), ("Device", 0, 2, 0.0), ("Camera", 1, 1, 100.0)])
    check("skips types with no items", lambda: reports.kind_progress(doors_only().all_items()),
          [("Door", 0, 1, 0.0)])
    check("no items -> []", lambda: reports.kind_progress([]), [])

    def third():
        project = Project("THIRDS")
        for n in range(3):
            project.add_door(Door(f"D{n}"))
        project.doors["D0"].set_stage("Complete")
        return reports.kind_progress(project.all_items())
    check("rounds to 1 decimal place", third, [("Door", 1, 3, 33.3)])

    print("\n--- item_row ---")
    # (2026-12-19) "Completed on" sits between Complete and Notes. make_project completes the
    # camera on the real today, so its row expects today's date.
    project = make_project()
    check("door row", lambda: reports.item_row(project.doors["D102"]),
          ["D102", "", "Door", "", "Server Room", "", "In progress", "no", "", ""])
    check("device row: its door, notes joined", lambda: reports.item_row(project.doors["D101"].devices[0]),
          ["CR-101", "", "Device", "", "Main Lobby", "D101", "Not started", "no", "",
           "needs a new back box | check strike"])
    check("camera row", lambda: reports.item_row(project.cameras["CAM-01"]),
          ["CAM-01", "", "Camera", "Dome", "Parking Lot, north", "", "Complete", "yes",
           models.today().isoformat(), ""])
    check("device not on a door", lambda: reports.item_row(Device("DU-1", "Duress button")),
          ["DU-1", "", "Device", "", "", "", "Not started", "no", "", ""])
    check("10 values, all strings (step 7; Camera code 2026-12-13; Completed on 2026-12-19)",
          lambda: [type(v) for v in reports.item_row(project.doors["D101"])], [str] * 10)

    def completed_on_column():
        door = Door("D9", "Hall")
        models.today = lambda: date(2026, 12, 15)
        try:
            door.set_stage("Complete")
        finally:
            models.today = REAL_TODAY
        old = Door.from_dict({"item_id": "D8", "location": "", "stage": "Complete", "notes": [],
                              "cad_id": "", "devices": []})          # completed before step 9
        return reports.CSV_HEADER[8], reports.item_row(door)[8], reports.item_row(old)[8]
    check("Completed on: the date (2026-12-15), blank when there's no date", completed_on_column,
          ("Completed on", "2026-12-15", ""))

    print("\n--- export_csv ---")
    TEMP_FILE = TEMP / "test.csv"
    check("returns the item count", lambda: reports.export_csv(items, TEMP_FILE), 5)
    check("header first", lambda: read_csv(TEMP_FILE)[0], reports.CSV_HEADER)
    check("one line per item", lambda: [row[0] for row in read_csv(TEMP_FILE)[1:]],
          ids(items))
    check("Camera code column: a camera's code, blank for doors and devices",
          lambda: (reports.CSV_HEADER[3], [row[3] for row in read_csv(TEMP_FILE)[1:]]),
          ("Camera code", ["", "", "", "", "Dome"]))
    check("a comma in a value survives", lambda: read_csv(TEMP_FILE)[-1][4], "Parking Lot, north")   # column 4 since Camera code
    check("no blank lines between rows", lambda: len(TEMP_FILE.read_text().splitlines()), 6)
    check("no items -> just the header, returns 0",
          lambda: (reports.export_csv([], TEMP_FILE), read_csv(TEMP_FILE)), (0, [reports.CSV_HEADER]))

    print("\n--- progress_table ---")
    check("returns a Table", lambda: isinstance(reports.progress_table(items), Table), True)
    check("title", lambda: reports.progress_table(items).title, "Progress by type")
    check("columns", lambda: headers(reports.progress_table(items)), ["Type", "Done", "Total", "Percent"])
    check("one row per type", lambda: reports.progress_table(items).row_count, 3)
    check("shows the numbers", lambda: all(t in table_text(reports.progress_table(items))
                                           for t in ["Device", "50.0%", "100.0%"]), True)

    print("\n--- stages_table ---")
    check("title", lambda: reports.stages_table(items, "Door").title, "Door stages")
    check("columns", lambda: headers(reports.stages_table(items, "Door")), ["Stage", "Count"])
    check("one row per door stage", lambda: reports.stages_table(items, "Door").row_count, len(DOOR_STAGES))
    check("camera stages", lambda: reports.stages_table(items, "Camera").row_count, len(CAMERA_STAGES))
    check("shows a stage name", lambda: "Constrained" in table_text(reports.stages_table(items, "Camera")), True)

    print("\n--- show_report (main.py) ---")
    check("returns False", lambda: run(main.show_report, make_project(), [])[0], False)
    check("prints all the tables", lambda: all(t in run(main.show_report, make_project(), [])[1] for t in
          ["Progress by type", "Door stages", "Device stages", "Camera stages"]), True)
    check("skips types with no items", lambda: "Camera stages" in run(main.show_report, doors_only(), [])[1], False)
    check("empty project -> message, False", lambda: (lambda r: (r[0], "Nothing to report yet." in r[1]))(
          run(main.show_report, Project("EMPTY"), [])), (False, True))

    print("\n--- export_report (main.py) ---")
    exports = reports.EXPORT_DIR

    def export(answers, project=None):
        return run(main.export_report, project or make_project(), answers)

    check("Enter -> PHX-TEST.csv, returns False",
          lambda: (export([""])[0], (exports / "PHX-TEST.csv").exists()), (False, True))
    check("says how many and where", lambda: "Exported 5 items" in export(["week1"])[1], True)
    check("adds .csv", lambda: (exports / "week1.csv").exists(), True)
    check("doesn't double .csv", lambda: (export(["week2.csv"]), (exports / "week2.csv").exists(),
                                          (exports / "week2.csv.csv").exists())[1:], (True, False))
    check("the file has every item", lambda: len(read_csv(exports / "week2.csv")), 6)

    def decline():
        (exports / "old.csv").write_text("keep me\n")
        result, output = export(["old", "no"])
        return result, "Cancelled." in output, (exports / "old.csv").read_text()
    check("exists + no -> Cancelled., file kept", decline, (False, True, "keep me\n"))

    def replace():
        (exports / "old.csv").write_text("keep me\n")
        export(["old", "yes"])
        return read_csv(exports / "old.csv")[0]
    check("exists + yes -> replaced", replace, reports.CSV_HEADER)
    check("empty project -> message, no questions", lambda: (lambda r: (r[0], "Nothing to export yet." in r[1]))(
          export([], Project("EMPTY"))), (False, True))
    check("in the menu as 13 and 14", lambda: (main.ACTIONS.get("13"), main.ACTIONS.get("14")),
          (main.show_report, main.export_report))
finally:
    shutil.rmtree(TEMP)
