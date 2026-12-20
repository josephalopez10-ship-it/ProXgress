"""Checks for the step 3b action functions in main.py.   Run from the ProXgress folder:
    python check_menu.py

HOW IT TESTS input()
    Each check gives a list of answers, e.g. ["D200", "Roof"]. main.input is swapped for a fake
    that hands those answers out one per question, as if you'd typed them. What the action
    prints is caught in a string, so the checks can look inside it.
    Made-up data only; nothing is saved, and your data/ folder is never touched.
"""

import io

from rich.console import Console

import main
from proxgress.models import Camera, Device, Door, Project


def make_project():
    """A small made-up project: D101 (complete, with CR-101 and DC-101), D102 (In progress), CAM-01."""
    project = Project("PHX-TEST")
    door1 = Door("D101", "Main Lobby")
    door1.add_device(Device("CR-101", "Card reader"))
    door1.add_device(Device("DC-101", "Door contact"))
    door2 = Door("D102", "Server Room")
    project.add_door(door1)
    project.add_door(door2)
    project.add_camera(Camera("CAM-01", "Dome", "Parking Lot"))
    door1.set_stage("Complete")
    door2.advance()
    return project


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


def scenario(action, answers, look):
    """Make a fresh project, run the action, then return look(project, result, output)."""
    def go():
        project = make_project()
        result, output = run(action, project, answers)
        return look(project, result, output)
    return go


print("--- show_items ---")
check("returns False", scenario(main.show_items, [], lambda p, r, o: r), False)
check("shows every item", scenario(main.show_items, [],
      lambda p, r, o: all(x in o for x in ["D101", "CR-101", "DC-101", "D102", "CAM-01"])), True)
check("shows the summary", scenario(main.show_items, [],
      lambda p, r, o: "1 of 5 complete (20.0%)" in o), True)
check("shows the progress bar", scenario(main.show_items, [], lambda p, r, o: "████░░░░" in o), True)

print("\n--- add_door ---")
check("adds a door", scenario(main.add_door, ["D200", "Roof", ""],
      lambda p, r, o: (r, p.doors["D200"].location)), (True, "Roof"))
check("taken number -> message, False", scenario(main.add_door, ["D101", "Somewhere", ""],
      lambda p, r, o: (r, "door D101 already exists" in o, len(p.doors))), (False, True, 2))
check("empty number -> False, nothing added", scenario(main.add_door, ["", "", ""],
      lambda p, r, o: (r, len(p.doors))), (False, 2))

print("\n--- add_camera ---")
check("adds a camera", scenario(main.add_camera, ["CAM-09", "PTZ", "Gate"],
      lambda p, r, o: (r, p.cameras["CAM-09"].camera_type, p.cameras["CAM-09"].location)),
      (True, "PTZ", "Gate"))
check("taken ID -> message, False", scenario(main.add_camera, ["CAM-01", "Dome", "X"],
      lambda p, r, o: (r, "camera CAM-01 already exists" in o)), (False, True))
check("empty ID -> False, nothing added", scenario(main.add_camera, ["", "", ""],
      lambda p, r, o: (r, len(p.cameras))), (False, 1))

print("\n--- add_device ---")
check("adds a device to the door", scenario(main.add_device, ["D102", "REX-102", "Request to exit"],
      lambda p, r, o: (r, [d.item_id for d in p.doors["D102"].devices])), (True, ["REX-102"]))
check("device gets the door's number and location", scenario(main.add_device, ["D102", "REX-102", "REX"],
      lambda p, r, o: (p.doors["D102"].devices[0].door_number, p.doors["D102"].devices[0].location)),
      ("D102", "Server Room"))
check("a new device on a Complete door -> door In progress (2026-12-13)",
      scenario(main.add_device, ["D101", "REX-101", "REX"], lambda p, r, o: p.doors["D101"].stage_name()),
      "In progress")
check("unknown door -> message, False", scenario(main.add_device, ["D999", "X", "Y"],
      lambda p, r, o: (r, "no door D999" in o)), (False, True))
check("empty device ID -> False", scenario(main.add_device, ["D102", "", ""],
      lambda p, r, o: (r, len(p.doors["D102"].devices))), (False, 0))

print("\n--- advance_item ---")
check("advances one stage", scenario(main.advance_item, ["D102"],
      lambda p, r, o: (r, p.doors["D102"].stage_name())), (True, "Complete"))   # In progress -> Complete
check("prints the new stage", scenario(main.advance_item, ["D102"], lambda p, r, o: "D102 -> Complete" in o), True)
check("ID ignores case", scenario(main.advance_item, ["d102"],
      lambda p, r, o: p.doors["D102"].stage_name()), "Complete")
check("already complete -> message, False", scenario(main.advance_item, ["D101"],
      lambda p, r, o: (r, "D101 is already complete" in o)), (False, True))
check("unknown ID -> message, False", scenario(main.advance_item, ["X9"],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- add_note ---")
check("adds the note", scenario(main.add_note, ["CAM-01", "Needs a ladder"],
      lambda p, r, o: (r, p.cameras["CAM-01"].notes)), (True, ["Needs a ladder"]))
check("empty note -> False, nothing added", scenario(main.add_note, ["CAM-01", ""],
      lambda p, r, o: (r, p.cameras["CAM-01"].notes)), (False, []))
check("unknown ID -> message, False", scenario(main.add_note, ["X9", "hello"],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- search_items ---")
check("shows the matches only", scenario(main.search_items, ["lobby"],
      lambda p, r, o: ("CR-101" in o, "D101" in o, "CAM-01" in o, "D102" in o)), (True, True, False, False))
check("uses the search title", scenario(main.search_items, ["lobby"], lambda p, r, o: "Search: lobby" in o), True)
check("no matches -> says so", scenario(main.search_items, ["zzz"], lambda p, r, o: "no matches" in o), True)
check("returns False", scenario(main.search_items, ["lobby"], lambda p, r, o: r), False)

print("\n--- set_item_stage ---")
# (2026-12-19) Constrained (3) now asks why: reason 3 (Waiting on another trade) + a detail.
check("sets the chosen stage, with the reason", scenario(main.set_item_stage, ["DC-101", "3", "3", "drywall"],
      lambda p, r, o: (r, p.doors["D101"].devices[1].stage_name(), p.doors["D101"].devices[1].constraint)),
      (True, "Constrained", "Waiting on another trade: drywall"))
check("shows a numbered list (stages, then reasons)", scenario(main.set_item_stage, ["DC-101", "3", "1", ""],
      lambda p, r, o: "1) Not started" in o and "3) Constrained" in o and "1) No power" in o), True)
check("a bad reason number -> False, nothing changed", scenario(main.set_item_stage, ["DC-101", "3", "99"],
      lambda p, r, o: (r, p.doors["D101"].devices[1].stage_name())), (False, "Not started"))
check("another stage asks no reason", scenario(main.set_item_stage, ["DC-101", "4"],
      lambda p, r, o: (r, p.doors["D101"].devices[1].stage_name())), (True, "Complete"))
check("not a number -> False, no crash", scenario(main.set_item_stage, ["DC-101", "abc"],
      lambda p, r, o: (r, p.doors["D101"].devices[1].stage_name())), (False, "Not started"))
check("0 -> False", scenario(main.set_item_stage, ["DC-101", "0"], lambda p, r, o: r), False)
check("too big -> False", scenario(main.set_item_stage, ["DC-101", "99"], lambda p, r, o: r), False)
check("unknown ID -> message, False", scenario(main.set_item_stage, ["X9"],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- delete_item ---")
check("deletes a door", scenario(main.delete_item, ["D102", "yes"],
      lambda p, r, o: (r, list(p.doors))), (True, ["D101"]))
check("deletes a camera", scenario(main.delete_item, ["CAM-01", "yes"],
      lambda p, r, o: (r, list(p.cameras))), (True, []))
check("deletes a device from its door", scenario(main.delete_item, ["CR-101", "yes"],
      lambda p, r, o: (r, [d.item_id for d in p.doors["D101"].devices])), (True, ["DC-101"]))
check("not confirmed -> Cancelled., nothing deleted", scenario(main.delete_item, ["D102", "no"],
      lambda p, r, o: (r, "Cancelled." in o, len(p.doors))), (False, True, 2))
check("unknown ID -> message, False", scenario(main.delete_item, ["X9", "yes"],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- view_item (step 3c) ---")

def with_notes(project):
    project.cameras["CAM-01"].add_note("Needs a ladder")
    project.cameras["CAM-01"].add_note("Waiting on the electrician")
    return project

def view(answers, look, setup=lambda p: p):
    def go():
        project = setup(make_project())
        result, output = run(main.view_item, project, answers)
        return look(project, result, output)
    return go

check("shows the details lines", view(["D101"],
      lambda p, r, o: all(x in o for x in ["ID: D101", "Type: Door", "Devices: CR-101, DC-101"])), True)
check("shows numbered notes", view(["CAM-01"],
      lambda p, r, o: "1. Needs a ladder" in o and "2. Waiting on the electrician" in o, with_notes), True)
check("no notes -> Notes: none", view(["D102"], lambda p, r, o: "Notes: none" in o), True)
check("returns False", view(["D101"], lambda p, r, o: r), False)
check("unknown ID -> message, False", view(["X9"],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- edit_item (step 3c; the CAD ID question step 7 added was removed 2026-12-19) ---")
check("change location only", scenario(main.edit_item, ["D102", "Server Room B", ""],
      lambda p, r, o: (r, p.doors["D102"].location, sorted(p.doors))), (True, "Server Room B", ["D101", "D102"]))
check("Enter twice -> nothing changes, False", scenario(main.edit_item, ["D102", "", ""],
      lambda p, r, o: (r, p.doors["D102"].location)), (False, "Server Room"))
check("rename a door (devices follow)", scenario(main.edit_item, ["D101", "", "D201"],
      lambda p, r, o: (r, sorted(p.doors), [d.door_number for d in p.doors["D201"].devices])),
      (True, ["D102", "D201"], ["D201", "D201"]))
check("rename a camera", scenario(main.edit_item, ["CAM-01", "", "CAM-11"],
      lambda p, r, o: (r, list(p.cameras))), (True, ["CAM-11"]))
check("rename a device (no location question)", scenario(main.edit_item, ["CR-101", "CR-201"],
      lambda p, r, o: (r, [d.item_id for d in p.doors["D101"].devices])), (True, ["CR-201", "DC-101"]))
check("same ID typed again -> not a rename", scenario(main.edit_item, ["D102", "", "D102"],
      lambda p, r, o: (r, sorted(p.doors))), (False, ["D101", "D102"]))
check("taken ID -> message, False", scenario(main.edit_item, ["D102", "", "D101"],
      lambda p, r, o: (r, "door D101 already exists" in o, sorted(p.doors))), (False, True, ["D101", "D102"]))
check("unknown ID -> message, False", scenario(main.edit_item, ["X9", "", ""],
      lambda p, r, o: (r, "nothing called X9" in o)), (False, True))

print("\n--- step 3d: a door device's location is its door ---")
check("edit a door's location -> its devices follow", scenario(main.edit_item, ["D101", "Lobby East", ""],
      lambda p, r, o: (r, [d.location for d in p.doors["D101"].devices])), (True, ["Lobby East", "Lobby East"]))
check("device edit: Enter -> nothing changes, False", scenario(main.edit_item, ["CR-101", ""],
      lambda p, r, o: (r, p.doors["D101"].devices[0].item_id)), (False, "CR-101"))


print("\n--- import_pdf (step 4c) ---")
import tempfile
from pathlib import Path
from fake_pdf import make_test_pdf

_HEADER = ["SYSTEM", "BLDG", "A", "B", "C", "DOOR #", "DEVICE TYPE", "D", "DEVICE ID", "E", "F", "G", "H", ""]
_AC = ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", "D300", "CARD READER", "X1", "030", "2C", "Z-9", "1", "", ""]
_AL = ["ALARM", "TST1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "D300", "DOOR CONTACT", "X", "031", "C", "Z-9", "4", ""]
_CAM = ["VIDEO", "TST1", "NVR1", "1", "IDF2", "SW-9", "DOME", "0300", "J", "Z-9", "7", "9' - 6\"", "", ""]

_tmp = tempfile.TemporaryDirectory()
PDF = str(Path(_tmp.name) / "made_up_schedule.pdf")
make_test_pdf(PDF, [[_HEADER, _AC, _AL], [], [_HEADER, _CAM]])     # page 2 has no table

def imp(answers, look, setup=lambda p: p):
    def go():
        project = setup(make_project())
        result, output = run(main.import_pdf, project, answers)
        return look(project, result, output)
    return go

def already_imported(p):
    from proxgress import importer
    importer.import_rows(p, importer.read_pdf_rows(PDF))
    return p

check("confirm -> imports, True", imp([PDF, "", "yes"],
      lambda p, r, o: (r, [d.item_id for d in p.doors["D300"].devices], list(p.cameras)[-1])),
      (True, ["AC-030", "LNL-1100-1/031", "D300-LOCK", "D300-REX"], "0300"))   # + standard devices (2026-12-13)
check("shows the preview report", imp([PDF, "", "yes"],
      lambda p, r, o: "Devices added: 6" in o and "Cameras added: 1" in o), True)   # 2 rows + 4 standard (2026-12-13)
check("declined -> Cancelled., project untouched", imp([PDF, "", "no"],
      lambda p, r, o: (r, "Cancelled." in o, "D300" in p.doors, len(p.cameras))), (False, True, False, 1))
check("page range is used", imp([PDF, "3", "yes"],
      lambda p, r, o: (r, "D300" in p.doors, "0300" in p.cameras)), (True, False, True))
check("quotes around the path are removed", imp([f"'{PDF}'", "", "yes"], lambda p, r, o: r), True)
check("missing file -> message, False", imp(["no_such_file.pdf", ""],
      lambda p, r, o: (r, "no_such_file.pdf" in o)), (False, True))
check("bad page range -> message, False", imp([PDF, "abc"],
      lambda p, r, o: (r, "bad page range: abc" in o)), (False, True))
check("page past the end -> message, False", imp([PDF, "9"],
      lambda p, r, o: (r, "no page 9" in o)), (False, True))
check("nothing new -> says so, no confirm question", imp([PDF, ""],
      lambda p, r, o: (r, "Nothing new to import." in o), already_imported), (False, True))
