"""Checks for proxgress/importer.py.   Run from the ProXgress folder:  python check_import.py

Uses MADE-UP rows only, and builds its own tiny test PDF in a temporary folder.
Real drawings are never read here.
"""

import tempfile
from pathlib import Path

from fake_pdf import make_test_pdf
from proxgress import importer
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


# ---- made-up schedule rows (same column layout as real riser schedules) ----
TITLE = ["SECURITY RISER SCHEDULE - ACCESS CONTROL - IDF2", None, None, None, None, None,
         None, None, None, None, None, None, None, None]
HEADER = ["SYSTEM", "BLDG", "HEAD END\nLOC", "LISC LOC", "PANEL LOC", "DOOR #", "DEVICE TYPE",
          "DOOR TYPE", "DEVICE ID", "CABLE TYPE", "DETAIL SHEET", "DETAIL #", "NOTES", ""]
AC_READER = ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D101", "CARD READER",
             "X1", "017", "2C", "Z-9", "1", "", ""]
AC_IRIS = ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D101", "IRIS READER",
           "X2", "018", "2D", "Z-9", "2", "", ""]
AC_NO_DOOR = ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "N/A", "CARD READER",
              "X3", "019", "2C", "Z-9", "3", "", ""]
AL_CONTACT = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "D101", "DOOR CONTACT",
              "X", "004", "C", "Z-9", "4", "", ""]
AL_GATE = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "G1", "DOOR CONTACT",
           "X", "005", "C", "Z-9", "4", "", ""]
AL_SOUNDER = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1200-1", "D101", "ALARM SOUNDER",
              "X", "004", "D", "Z-9", "5", "", ""]          # same 004, different board
AL_NO_DOOR = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "N/A", "POWER FAIL",
              "X", "050", "C", "Z-9", "6", "", ""]
CAM_DOME = ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-IDF2-01", "DOME", "0101", "J", "Z-9",
            "7", "9' - 6\"", "", ""]
CAM_BULLET = ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-IDF2-02", "BULLET", "0102", "J", "Z-9",
              "7", "12' - 0\"", ""]                         # one column shorter: still fine

ALL_ROWS = [TITLE, HEADER, AC_READER, AC_IRIS, AC_NO_DOOR, AL_CONTACT, AL_GATE, AL_SOUNDER,
            AL_NO_DOOR, CAM_DOME, CAM_BULLET, AC_READER]   # AC_READER twice: a duplicate


def imported(rows=ALL_ROWS, project=None):
    """Run import_rows on a project (a fresh one by default). Returns (project, report)."""
    project = project or Project("TEST")
    report = importer.import_rows(project, rows)
    return project, report


print("--- clean ---")
check("None -> empty string", lambda: importer.clean(None), "")
check("strips spaces", lambda: importer.clean("  D101 "), "D101")
check("newline -> space", lambda: importer.clean("HEAD END\nLOC"), "HEAD END LOC")
check("already clean", lambda: importer.clean("CARD READER"), "CARD READER")

print("\n--- parse_row ---")
check("access control row", lambda: importer.parse_row(AC_READER),
      {"system": "ACCESS CONTROL", "door": "D101", "device_type": "CARD READER", "door_type": "X1",
       "device_id": "017"})
check("alarm row", lambda: importer.parse_row(AL_CONTACT),
      {"system": "ALARM", "board": "LNL-1100-1", "door": "D101", "device_type": "DOOR CONTACT",
       "device_id": "004"})
check("video row", lambda: importer.parse_row(CAM_DOME),
      {"system": "VIDEO", "switch": "SW-IDF2-01", "camera_type": "DOME", "camera_id": "0101",
       "mount_height": "9' - 6\""})
check("header row -> None", lambda: importer.parse_row(HEADER), None)
check("title row -> None", lambda: importer.parse_row(TITLE), None)
check("first cell empty -> None", lambda: importer.parse_row([None, "x", "y"]), None)
check("empty row -> None", lambda: importer.parse_row([]), None)
check("cells get cleaned", lambda: importer.parse_row([" VIDEO ", "", "", "", "", " SW-1 ", "DOME",
      "0103\n", "", "", "", "10'", "", ""])["camera_id"], "0103")
check("short row -> missing fields are empty", lambda: importer.parse_row(["VIDEO", "TST1"]),
      {"system": "VIDEO", "switch": "", "camera_type": "", "camera_id": "", "mount_height": ""})

print("\n--- device_item_id ---")
check("access control", lambda: importer.device_item_id(importer.parse_row(AC_READER)), "AC-017")
check("alarm", lambda: importer.device_item_id(importer.parse_row(AL_CONTACT)), "LNL-1100-1/004")
check("same alarm number, other board", lambda: importer.device_item_id(importer.parse_row(AL_SOUNDER)),
      "LNL-1200-1/004")

print("\n--- import_rows ---")
check("doors added (D101, and G1 from the alarm schedule)", lambda: imported()[1]["doors_added"], 2)
check("devices added (5 on doors + 2 loose, step 6, + D101's lock, 2026-12-13)",
      lambda: imported()[1]["devices_added"], 8)
check("cameras added", lambda: imported()[1]["cameras_added"], 2)
check("duplicates", lambda: imported()[1]["duplicates"], ["AC-017"])
check("not on a door", lambda: imported()[1]["not_on_a_door"],
      ["AC-019 CARD READER", "LNL-1100-1/050 POWER FAIL"])
check("ignored (title + header)", lambda: imported()[1]["ignored"], 2)
check("step 6: no-door rows become loose devices", lambda: list(imported()[0].devices),
      ["AC-019", "LNL-1100-1/050"])
check("step 6: loose device type kept, no location, no door",
      lambda: (lambda d: (d.device_type, d.location, d.door_number))(imported()[0].devices["LNL-1100-1/050"]),
      ("POWER FAIL", "", ""))
check("door D101 got its 4 devices (+ its lock: card + iris reader, contact already listed)",
      lambda: [d.item_id for d in imported()[0].doors["D101"].devices],
      ["AC-017", "AC-018", "LNL-1100-1/004", "LNL-1200-1/004", "D101-LOCK"])
check("devices are linked to their door", lambda: imported()[0].doors["G1"].devices[0].door_number, "G1")
check("device type kept", lambda: imported()[0].doors["D101"].devices[1].device_type, "IRIS READER")
check("camera fields", lambda: (lambda c: (c.camera_type, c.switch, c.mount_height))(
      imported()[0].cameras["0101"]), ("DOME", "SW-IDF2-01", "9' - 6\""))

def existing_door_kept():
    project = Project("TEST")
    project.add_door(Door("D101", "Main Lobby"))
    project, report = imported(project=project)
    return report["doors_added"], project.doors["D101"].location, len(project.doors["D101"].devices)
check("existing door is reused, not replaced", existing_door_kept, (1, "Main Lobby", 5))

def existing_camera():
    project = Project("TEST")
    project.add_camera(Camera("0101", "DOME"))
    return imported(project=project)[1]["duplicates"]
check("item already in the project -> duplicate", existing_camera, ["0101", "AC-017"])

def import_twice():
    project, _ = imported()
    _, report = imported(project=project)
    return (report["doors_added"], report["devices_added"], report["cameras_added"],
            len(report["duplicates"]))
check("importing the same rows twice adds nothing", import_twice, (0, 0, 0, 10))

def loose_repeat():
    project, report = imported(rows=[AL_NO_DOOR, AL_NO_DOOR])
    return report["devices_added"], report["duplicates"], list(project.devices)
check("step 6: a repeated loose row is a duplicate", loose_repeat,
      (1, ["LNL-1100-1/050"], ["LNL-1100-1/050"]))
check("empty list -> empty report", lambda: imported(rows=[])[1],
      {"doors_added": 0, "devices_added": 0, "cameras_added": 0, "duplicates": [],
       "not_on_a_door": [], "ignored": 0, "labels_added": 0, "standard_added": 0,
       "skipped_rows": [], "other_building": [],           # (2026-12-19) the row checks
       "changed": [], "changes_applied": False, "not_on_drawing": [], "previously_deleted": []})  # re-import

print("\n--- reader labels (DOOR TYPE + DEVICE ID; added 2026-12-13) ---")
check("an access control device gets door type + ID as its label",
      lambda: [(d.item_id, d.label) for d in imported()[0].doors["D101"].devices],
      [("AC-017", "X1-017"), ("AC-018", "X2-018"), ("LNL-1100-1/004", ""), ("LNL-1200-1/004", ""),
       ("D101-LOCK", "")])
check("the door is named after its CARD READER's label (not the iris reader's)",
      lambda: imported()[0].doors["D101"].name, "D101 - X1-017")
check("a door with no access control devices keeps its plain number",
      lambda: imported()[0].doors["G1"].name, "G1")
check("a loose access control device has a label too",
      lambda: imported()[0].devices["AC-019"].label, "X3-019")

def relabelled():
    """A project imported BEFORE labels existed (labels wiped), then the same rows again."""
    project, first = imported()
    for item in project.all_items():
        if hasattr(item, "label"):
            item.label = ""
    report = importer.import_rows(project, ALL_ROWS)
    return (report["labels_added"], report["devices_added"], project.doors["D101"].name,
            importer.format_report(report)[5])
check("re-import fills in missing labels (adds nothing else) and says so", relabelled,
      (3, 0, "D101 - X1-017", "Reader labels filled in: 3"))

def label_kept():
    project, first = imported()
    project.doors["D101"].devices[0].label = "MY-LABEL"
    report = importer.import_rows(project, ALL_ROWS)
    return report["labels_added"], project.doors["D101"].name
check("a label that's already set is left alone", label_kept, (0, "D101 - MY-LABEL"))

print("\n--- standard door devices (door contact, lock, REX; added 2026-12-13) ---")

def ac_row(door, device_type, number):
    return ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", door, device_type, "X1", number,
            "2C", "Z-9", "1", "", ""]

def al_row(door, device_type, number):
    return ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", door, device_type, "X", number,
            "C", "Z-9", "4", "", ""]

def door_devices(*rows, door="D1"):
    project, report = imported(rows=list(rows))
    return [(d.item_id, d.device_type) for d in project.doors[door].devices]

check("1 card reader -> door contact, lock and REX", lambda: door_devices(ac_row("D1", "CARD READER", "001")),
      [("AC-001", "CARD READER"), ("D1-DC", "DOOR CONTACT"), ("D1-LOCK", "LOCK"), ("D1-REX", "REX")])
check("a contact on the schedule counts (DOOR/GATE CONTACT): only lock + REX added",
      lambda: [i for i, t in door_devices(ac_row("D1", "CARD READER", "001"), al_row("D1", "DOOR/GATE CONTACT", "002"))],
      ["AC-001", "LNL-1100-1/002", "D1-LOCK", "D1-REX"])
check("2 card readers -> door contact and lock, no REX",
      lambda: [i for i, t in door_devices(ac_row("D1", "CARD READER", "001"), ac_row("D1", "CARD READER", "002"))],
      ["AC-001", "AC-002", "D1-DC", "D1-LOCK"])
check("card reader + iris reader -> door contact and lock, no REX",
      lambda: [i for i, t in door_devices(ac_row("D1", "CARD READER", "001"), ac_row("D1", "IRIS READER", "002"))],
      ["AC-001", "AC-002", "D1-DC", "D1-LOCK"])
check("rack reader, iris reader alone, or no reader -> nothing added",
      lambda: (door_devices(ac_row("D1", "RACK READER", "001")), door_devices(ac_row("D1", "IRIS READER", "001")),
               door_devices(al_row("D1", "ALARM SOUNDER", "001"))),
      ([("AC-001", "RACK READER")], [("AC-001", "IRIS READER")], [("LNL-1100-1/001", "ALARM SOUNDER")]))
check("a lock / strike or REX on the schedule counts too",
      lambda: [i for i, t in door_devices(ac_row("D1", "CARD READER", "001"), al_row("D1", "ELECTRIC STRIKE", "002"),
                                          al_row("D1", "REQUEST TO EXIT", "003"))],
      ["AC-001", "LNL-1100-1/002", "LNL-1100-1/003", "D1-DC"])

def standard_twice():
    project, first = imported(rows=[ac_row("D1", "CARD READER", "001")])
    _, second = imported(rows=[ac_row("D1", "CARD READER", "001")], project=project)
    return first["standard_added"], first["devices_added"], second["standard_added"], second["devices_added"]
check("counted in standard_added and devices_added; a re-import adds them once only", standard_twice,
      (3, 4, 0, 0))

def old_door_filled():
    project = Project("TEST")                 # imported before this rule: a reader and nothing else
    project.add_door(Door("D1"))
    project.doors["D1"].add_device(Device("AC-001", "CARD READER"))
    _, report = imported(rows=[CAM_DOME], project=project)        # any re-import
    return report["standard_added"], [d.item_id for d in project.doors["D1"].devices]
def complete_door_reimported():
    project = Project("TEST")                 # D1 finished, with its reader, contact, lock and REX
    project.add_door(Door("D1"))
    for device in (Device("AC-001", "CARD READER"), Device("D1-DC", "DOOR CONTACT"),
                   Device("D1-LOCK", "LOCK"), Device("D1-REX", "REX")):
        device.set_stage("Complete")
        project.doors["D1"].add_device(device)
    project.doors["D1"].set_stage("Complete")
    imported(rows=[al_row("D1", "ALARM SOUNDER", "009")], project=project)   # a new device on it
    return project.doors["D1"].stage_name()
check("a new device on a Complete door -> door In progress (2026-12-13)", complete_door_reimported,
      "In progress")
check("a door already in the project gets them on the next import", old_door_filled,
      (3, ["AC-001", "D1-DC", "D1-LOCK", "D1-REX"]))

print("\n--- read_pdf_rows (made-up test PDF) ---")
with tempfile.TemporaryDirectory() as tmp:
    pdf_path = Path(tmp) / "test_schedule.pdf"
    # page 1: access + alarm rows, page 2: no table (a floor plan), page 3: a camera row
    make_test_pdf(pdf_path, [[HEADER, AC_READER, AL_CONTACT], [], [HEADER, CAM_DOME + [""]]])
    check("returns only the data rows", lambda: [importer.clean(r[0]) for r in importer.read_pdf_rows(pdf_path)],
          ["ACCESS CONTROL", "ALARM", "VIDEO"])
    check("cells come through intact", lambda: [importer.clean(c) for c in importer.read_pdf_rows(pdf_path)[0]],
          AC_READER)
    check("rows work with import_rows", lambda: importer.import_rows(Project("T"), importer.read_pdf_rows(pdf_path))
          ["devices_added"], 4)                    # + D101's lock and REX (2026-12-13)

    print("\n--- read_pdf_rows with pages (step 4c) ---")
    check("pages=None reads every page", lambda: len(importer.read_pdf_rows(pdf_path, None)), 3)
    check("only page 3", lambda: [importer.clean(r[0]) for r in importer.read_pdf_rows(pdf_path, [3])], ["VIDEO"])
    check("pages 1 and 2", lambda: [importer.clean(r[0]) for r in importer.read_pdf_rows(pdf_path, [1, 2])],
          ["ACCESS CONTROL", "ALARM"])

    def page_too_big():
        try:
            importer.read_pdf_rows(pdf_path, [4])
        except ValueError as e:
            return str(e)
        return "no error"
    check("page past the end -> ValueError", page_too_big, "no page 4: the PDF has 3 pages")

def missing_file():
    try:
        importer.read_pdf_rows("no_such_file.pdf")
    except FileNotFoundError:
        return "FileNotFoundError"
    except Exception as e:
        return type(e).__name__
    return "no error"
check("missing file -> FileNotFoundError", missing_file, "FileNotFoundError")

print("\n--- parse_page_range (step 4c) ---")
check("empty -> None (all pages)", lambda: importer.parse_page_range(""), None)
check("spaces only -> None", lambda: importer.parse_page_range("   "), None)
check("one page", lambda: importer.parse_page_range("75"), [75])
check("a range", lambda: importer.parse_page_range("73-77"), [73, 74, 75, 76, 77])
check("ranges and pages mixed", lambda: importer.parse_page_range("73-75, 80, 90-91"), [73, 74, 75, 80, 90, 91])
check("spaces allowed", lambda: importer.parse_page_range(" 73 - 75 ,80 "), [73, 74, 75, 80])
check("sorted, no repeats", lambda: importer.parse_page_range("80, 73-75, 74"), [73, 74, 75, 80])

def bad(text):
    try:
        importer.parse_page_range(text)
    except ValueError as e:
        return str(e)
    return "no error"
check("letters -> ValueError", lambda: bad("abc"), "bad page range: abc")
check("backwards range -> ValueError", lambda: bad("90-73"), "bad page range: 90-73")
check("page 0 -> ValueError", lambda: bad("0-5"), "bad page range: 0-5")

print("\n--- format_report ---")
check("report lines", lambda: importer.format_report(imported()[1]),
      ["Doors added: 2", "Devices added: 8", "  of those, standard door contacts / locks / REXes: 1",
       "Cameras added: 2", "Duplicates skipped: 1", "Added without a door: 2",
       "  AC-019 CARD READER", "  LNL-1100-1/050 POWER FAIL"])
check("nothing skipped -> no extra lines", lambda: importer.format_report(imported(rows=[CAM_DOME])[1]),
      ["Doors added: 0", "Devices added: 0", "Cameras added: 1", "Duplicates skipped: 0",
       "Added without a door: 0"])

print("\n--- checking rows (2026-12-19, written by Claude) ---")
NO_ID = ac_row("D7", "CARD READER", "")                     # no device ID
NO_TYPE = ac_row("D7", "", "070")                           # no device type
NO_BOARD = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "", "D7", "DOOR CONTACT", "X", "071",
            "C", "Z-9", "4", "", ""]                         # alarm point with no board
NO_CAMERA_ID = ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-1", "DOME", "", "J", "Z-9", "7", "9'", "", ""]
OTHER_BLDG = ["ACCESS CONTROL", "TSX9", "MDF", "MDF.E1", "IDF2", "D8", "CARD READER", "X1", "080",
              "2C", "Z-9", "1", "", ""]                      # most rows say TST1


def checked(*extra):
    project, report = imported(rows=ALL_ROWS + list(extra))
    return project, report

check("row_problem: a good row -> \"\"", lambda: importer.row_problem(importer.parse_row(AC_READER)), "")
check("row_problem: each kind of missing information",
      lambda: [importer.row_problem(importer.parse_row(r)) for r in (NO_ID, NO_TYPE, NO_BOARD, NO_CAMERA_ID)],
      ["no device ID", "no device type", "no panel board", "no camera ID"])
check("rows missing information are skipped, not half-imported (no \"AC-\" device)",
      lambda: (lambda p, r: (len(r["skipped_rows"]), "AC-" in {i.item_id for i in p.all_items()},
                             "D7" in p.doors))(*checked(NO_ID, NO_TYPE, NO_BOARD, NO_CAMERA_ID)),
      (4, False, False))
check("skipped rows say what they were and why",
      lambda: checked(NO_TYPE)[1]["skipped_rows"], ["ACCESS CONTROL, door D7, 070: no device type"])
check("an unusual building code: imported, but listed",
      lambda: (lambda p, r: ("AC-080" in {i.item_id for i in p.all_items()}, r["other_building"]))(*checked(OTHER_BLDG)),
      (True, ["ACCESS CONTROL, door D8, CARD READER, 080 (building TSX9, most rows say TST1)"]))
check("the usual rows aren't listed", lambda: checked()[1]["other_building"], [])
check("format_report shows both lists under headings",
      lambda: [l for l in importer.format_report(checked(NO_ID, OTHER_BLDG)[1]) if not l.startswith(("Doors", "Devices",
               "Cameras", "Duplicates", "Added", "  AC-019", "  LNL", "  of those"))],
      ["Rows skipped (missing information): 1", "  ACCESS CONTROL, door D7, CARD READER: no device ID",
       "Different building code (imported, check these): 1",
       "  ACCESS CONTROL, door D8, CARD READER, 080 (building TSX9, most rows say TST1)"])
check("a long list shows 10, then how many more",
      lambda: importer.format_report(imported(rows=[ac_row(f"D{n}", "", f"{n:03}") for n in range(13)])[1])[-2:],
      ["  ACCESS CONTROL, door D9, 009: no device type", "  ... and 3 more"])
