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

from openpyxl import load_workbook
from rich.console import Console
from rich.table import Table

import main
from proxgress import models, reports, theme
REAL_TODAY = models.today
from proxgress.models import CAMERA_STAGES, DEVICE_STAGES, DOOR_STAGES, Camera, Device, Door, Project, today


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


def read_xlsx(path):
    """(2026-12-19) The Excel report as {tab name: [row, row, ...]}, each row a list of values."""
    book = load_workbook(path)
    return {ws.title: [list(row) for row in ws.iter_rows(values_only=True)] for ws in book}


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
          ["D102", "Door", "", "Server Room", "", "In progress", "no", "", ""])
    check("device row: its door, notes joined", lambda: reports.item_row(project.doors["D101"].devices[0]),
          ["CR-101", "Device", "", "Main Lobby", "D101", "Not started", "no", "",
           "needs a new back box | check strike"])
    check("camera row", lambda: reports.item_row(project.cameras["CAM-01"]),
          ["CAM-01", "Camera", "Dome", "Parking Lot, north", "", "Complete", "yes",
           models.today().isoformat(), ""])
    check("device not on a door", lambda: reports.item_row(Device("DU-1", "Duress button")),
          ["DU-1", "Device", "", "", "", "Not started", "no", "", ""])
    check("9 values, all strings (Camera code 2026-12-13; Completed on and no CAD ID 2026-12-19)",
          lambda: [type(v) for v in reports.item_row(project.doors["D101"])], [str] * 9)

    def completed_on_column():
        door = Door("D9", "Hall")
        models.today = lambda: date(2026, 12, 15)
        try:
            door.set_stage("Complete")
        finally:
            models.today = REAL_TODAY
        old = Door.from_dict({"item_id": "D8", "location": "", "stage": "Complete", "notes": [],
                              "cad_id": "", "devices": []})          # completed before step 9
        return reports.CSV_HEADER[7], reports.item_row(door)[7], reports.item_row(old)[7]
    check("Completed on: the date (2026-12-15), blank when there's no date", completed_on_column,
          ("Completed on", "2026-12-15", ""))

    print("\n--- export_csv ---")
    TEMP_FILE = TEMP / "test.csv"
    check("returns the item count", lambda: reports.export_csv(items, TEMP_FILE), 5)
    check("header first", lambda: read_csv(TEMP_FILE)[0], reports.CSV_HEADER)
    check("one line per item", lambda: [row[0] for row in read_csv(TEMP_FILE)[1:]],
          ids(items))
    check("Camera code column: a camera's code, blank for doors and devices",
          lambda: (reports.CSV_HEADER[2], [row[2] for row in read_csv(TEMP_FILE)[1:]]),
          ("Camera code", ["", "", "", "", "Dome"]))
    check("a comma in a value survives", lambda: read_csv(TEMP_FILE)[-1][3], "Parking Lot, north")   # the Location column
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

    # (2026-12-19) The export is an Excel report now (.xlsx), with a tab per kind.
    check("Enter -> PHX-TEST.xlsx, returns False",
          lambda: (export([""])[0], (exports / "PHX-TEST.xlsx").exists()), (False, True))
    check("says how many and where", lambda: "Exported 5 items" in export(["week1"])[1], True)
    check("adds .xlsx", lambda: (exports / "week1.xlsx").exists(), True)
    check("doesn't double .xlsx", lambda: (export(["week2.xlsx"]), (exports / "week2.xlsx").exists(),
                                           (exports / "week2.xlsx.xlsx").exists())[1:], (True, False))
    check("an old .csv habit becomes .xlsx", lambda: (export(["week4.csv"]), (exports / "week4.xlsx").exists(),
                                                      (exports / "week4.csv").exists())[1:], (True, False))
    check("the file has every item, a tab per kind",
          lambda: {tab: len(rows) - 1 for tab, rows in read_xlsx(exports / "week2.xlsx").items()
                   if tab not in ("Summary", "All items")}, {"Doors": 2, "Devices": 2, "Cameras": 1})

    def decline():
        (exports / "old.xlsx").write_text("keep me\n")
        result, output = export(["old", "no"])
        return result, "Cancelled." in output, (exports / "old.xlsx").read_text()
    check("exists + no -> Cancelled., file kept", decline, (False, True, "keep me\n"))

    def replace():
        (exports / "old.xlsx").write_text("keep me\n")
        export(["old", "yes"])
        return read_xlsx(exports / "old.xlsx")["Doors"][0][0]
    check("exists + yes -> replaced", replace, "Door")
    check("empty project -> message, no questions", lambda: (lambda r: (r[0], "Nothing to export yet." in r[1]))(
          export([], Project("EMPTY"))), (False, True))
    print("\n--- export_xlsx: the Excel report (2026-12-19) ---")
    XLSX = TEMP / "report.xlsx"

    def board_project():
        project = make_project()
        project.add_door_device("D102", Device("LNL-1100-1/017", "Door contact"))
        project.doors["D102"].devices[0].set_stage("Constrained")
        return project

    check("returns the item count", lambda: reports.export_xlsx(board_project().all_items(), XLSX, "PHX-TEST"), 6)
    check("tabs: All items, Summary, Doors, Devices, Cameras", lambda: list(read_xlsx(XLSX)),
          ["All items", "Summary", "Doors", "Devices", "Cameras"])
    check("the file opens on All items", lambda: load_workbook(XLSX).active.title, "All items")
    check("All items: each door, its devices under it, then cameras, with stages",
          lambda: [row[:4] for row in read_xlsx(XLSX)["All items"]],
          [["Item", "Type", "Location", "Stage"],
           ["Doors and their devices", None, None, None],
           ["D101", "Door, 2 devices", "Main Lobby", "Complete"],
           ["    CR-101", "Card reader", "Main Lobby", "Not started"],
           ["    DC-101", "Door contact", "Main Lobby", "Not started"],
           ["D102", "Door, 1 device", "Server Room", "Constrained"],
           ["    017", "Door contact", "Server Room", "Constrained"],
           ["Cameras", None, None, None],
           ["Dome-CAM-01", "Camera", "Parking Lot, north", "Complete"]])

    def all_items_colours():
        ws = load_workbook(XLSX)["All items"]
        return (ws.cell(3, 1).font.bold, ws.cell(4, 4).fill.fgColor.rgb[-6:],
                ws.cell(6, 4).fill.fgColor.rgb[-6:], ws.cell(2, 1).fill.fgColor.rgb[-6:])
    check("All items: door rows bold, Stage cells coloured, section rows charcoal", all_items_colours,
          (True, theme.NOT_STARTED.lstrip("#"), theme.CONSTRAINED.lstrip("#"), theme.CHARCOAL.lstrip("#")))

    def loose_section():
        project = make_project()
        project.add_device(Device("SPARE-1", "Motion sensor"))
        return [row[0] for row in reports.all_rows(project.all_items()) if row[0] == "section"], \
            [values[0] for kind, values in reports.all_rows(project.all_items())][-3:]
    check("loose devices get their own section, before cameras", loose_section,
          (["section", "section", "section"], ["SPARE-1", "Cameras", "Dome-CAM-01"]))
    check("Doors tab", lambda: read_xlsx(XLSX)["Doors"],
          [["Door", "Reader label", "Location", "Devices", "Stage", "Constrained by", "Completed on", "Photos",
            "Notes"],
           ["D101", None, "Main Lobby", 2, "Complete", None, today().isoformat(), None, None],
           ["D102", None, "Server Room", 1, "Constrained", "017: no reason given", None, None, None]])
    check("Devices tab: the panel board is left out of the ID", lambda: [row[:3] for row in read_xlsx(XLSX)["Devices"]],
          [["Door", "Device", "Type"], ["D101", "CR-101", "Card reader"], ["D101", "DC-101", "Door contact"],
           ["D102", "017", "Door contact"]])
    check("notes joined with |", lambda: read_xlsx(XLSX)["Devices"][1][-1], "needs a new back box | check strike")
    check("Cameras tab", lambda: read_xlsx(XLSX)["Cameras"][1][:3], ["Dome-CAM-01", "Dome", "Parking Lot, north"])

    def stage_cell(tab, row):
        ws = load_workbook(XLSX)[tab]
        cell = ws.cell(row, ws[1].index(next(c for c in ws[1] if c.value == "Stage")) + 1)
        return cell.value, cell.fill.fgColor.rgb[-6:], cell.font.color.rgb[-6:]
    check("a Stage CELL is filled with the stage colour (white text)", lambda: stage_cell("Doors", 2),
          ("Complete", theme.DONE.lstrip("#"), "FFFFFF"))
    check("Constrained is purple", lambda: stage_cell("Doors", 3)[:2], ("Constrained", theme.CONSTRAINED.lstrip("#")))
    check("In progress (amber) gets dark text", lambda: (reports.stage_font("In progress").color.rgb[-6:],
          reports.stage_fill("In progress").fgColor.rgb[-6:]), ("121315", theme.IN_PROGRESS.lstrip("#")))

    def header_and_freeze():
        ws = load_workbook(XLSX)["Devices"]
        return ws["A1"].font.bold, ws["A1"].fill.fgColor.rgb[-6:], ws.freeze_panes, ws.auto_filter.ref
    check("dark bold header, frozen, filter arrows", header_and_freeze, (True, "121315", "A2", "A1:J4"))   # J: + Photos (2026-12-19)
    check("summary: progress per type", lambda: read_xlsx(XLSX)["Summary"][3:7],
          [["Type", "Complete", "Total", "Percent"], ["Doors", 1, 2, 0.5], ["Devices", 0, 3, 0], ["Cameras", 1, 1, 1]])
    check("summary: stage counts", lambda: [row[:4] for row in read_xlsx(XLSX)["Summary"][8:13]],
          [["Stage", "Doors", "Devices", "Cameras"], ["Not started", 0, 2, 0], ["In progress", 0, 0, 0],
           ["Constrained", 1, 1, 0], ["Complete", 1, 0, 1]])

    def reasons_in_report():
        project = board_project()
        project.find_device("LNL-1100-1/017").constrain("Waiting on another trade: drywall")
        project.add_door(Door("D103"))                       # no devices
        reports.export_xlsx(project.all_items(), XLSX, "PHX-TEST")
        book = read_xlsx(XLSX)
        return (book["Devices"][3][5:7], book["Doors"][2][5], book["All items"][6][4],
                [row[:2] for row in book["Summary"][-5:]])
    check("(2026-12-19) Constrained by: on every tab, board left out; Summary counts reasons, lists empty doors",
          reasons_in_report,
          (["Constrained", "Waiting on another trade: drywall"], "017: Waiting on another trade: drywall",
           "Waiting on another trade: drywall",
           [["Constrained by", "Items"], ["Waiting on another trade", 1], [None, None],
            ["Doors with no devices (1): their stage can't follow devices", None], ["D103", None]]))

    def doors_only_tabs():
        reports.export_xlsx(doors_only().all_items(), XLSX, "DOORS-ONLY")
        return list(read_xlsx(XLSX))
    check("only tabs for kinds the job has", doors_only_tabs, ["All items", "Summary", "Doors"])

    check("in the menu as 13 and 14", lambda: (main.ACTIONS.get("13"), main.ACTIONS.get("14")),
          (main.show_report, main.export_report))
finally:
    shutil.rmtree(TEMP)
