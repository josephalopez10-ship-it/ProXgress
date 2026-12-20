"""Checks for item names (step 7) and the terminal tidy-ups of 2026-12-19.
Run from the ProXgress folder:   python check_names.py

(This was check_cad.py. CAD IDs were removed on 2026-12-19 at Joseph's request; the checks
about names, search, find_item and the CSV that still apply were kept here, rewritten to
use reader labels, which is how doors are named now.)

    names    InstallItem.name, Door.name from the reader label, Door.matches
    saving   old files that still have a "cad_id" load, and nothing saves one now
    details  no CAD ID line; a loose device has no empty "Door:" line
    ui       items_table shows names, find_item accepts a name
    main.py  add_door and edit_item don't ask for a CAD ID
    CSV      no CAD ID column; rows match the header

Made-up data only; nothing is saved.
"""

import io
import json

from rich.console import Console

import main
from proxgress import reports, ui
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


LABEL = "CFS31X-101"


def labelled_door():
    """Door 101.1 with a card reader labelled CFS31X-101."""
    door = Door("101.1", "Level 1")
    door.add_device(Device("R-1", "CARD READER", LABEL))
    return door


def make_project():
    """101.1 (reader R-1, labelled), 101.2 (no devices), camera C-1."""
    project = Project("NAME-TEST")
    project.add_door(labelled_door())
    project.add_door(Door("101.2", "Level 1"))
    project.add_camera(Camera("C-1", "DOME", "Yard"))
    return project


def table_text(table):
    buffer = io.StringIO()
    Console(file=buffer, width=150).print(table)
    return buffer.getvalue()


def run(action, project, answers):
    answers = list(answers)

    def fake_input(prompt=""):
        if not answers:
            raise RuntimeError(f"asked an extra question ({prompt!r}) that the check had no answer for")
        return answers.pop(0)

    buffer = io.StringIO()
    main.input = fake_input
    main.console = Console(file=buffer, width=150)
    result = action(project)
    return result, buffer.getvalue()


def scenario(action, answers, look):
    def go():
        project = make_project()
        result, output = run(action, project, answers)
        return look(project, result, output)
    return go


print("--- names ---")
check("a camera with no type code: its ID", lambda: Camera("C-1").name, "C-1")
check("a device's name is its ID", lambda: Device("R-1", "CARD READER").name, "R-1")
check("a door with a labelled reader", lambda: labelled_door().name, f"101.1 - {LABEL}")
check("a door without one: just the number", lambda: Door("101.2").name, "101.2")
check("doors have no cad_id any more", lambda: hasattr(Door("101.2"), "cad_id"), False)


def renamed():
    door = labelled_door()
    door.item_id = "101.9"
    return door.name
check("the name follows a renamed door", renamed, f"101.9 - {LABEL}")

check("search: number and location still match, any case",
      lambda: (labelled_door().matches("101.1"), labelled_door().matches("LEVEL"), labelled_door().matches("zzz")),
      (True, True, False))

print("\n--- saving ---")
check("to_dict has no cad_id", lambda: "cad_id" in labelled_door().to_dict(), False)
check("an old file WITH a cad_id still loads (it's ignored)", lambda: Door.from_dict(
      {"item_id": "9", "location": "Hall", "stage": "Complete", "notes": [], "cad_id": "OLD-1",
       "devices": []}).name, "9")


def round_trip():
    data = json.loads(json.dumps(make_project().to_dict()))
    return Project.from_dict(data).doors["101.1"].name
check("save and load keeps the name", round_trip, f"101.1 - {LABEL}")

print("\n--- details ---")
check("door details: no CAD ID line", lambda: any(l.startswith("CAD ID") for l in Door("101.2").details()), False)
check("a device shows its door's name",
      lambda: f"Door: 101.1 - {LABEL}" in make_project().doors["101.1"].devices[0].details(), True)
check("a loose device: no empty \"Door:\" line (2026-12-19)",
      lambda: any(l.startswith("Door:") for l in Device("X", "SOUNDER").details()), False)

print("\n--- ui ---")
check("items_table shows the door's name", lambda: f"101.1 - {LABEL}" in table_text(
      ui.items_table(make_project().all_items())), True)
check("find_item by number", lambda: ui.find_item(make_project(), "101.1").item_id, "101.1")
check("find_item by full name, any case", lambda: ui.find_item(make_project(), f"101.1 - {LABEL.lower()}").item_id,
      "101.1")

print("\n--- main.py: no CAD ID questions ---")
check("add_door asks number and location only", scenario(main.add_door, ["101.3", "Level 2"],
      lambda p, r, o: (r, p.doors["101.3"].location)), (True, "Level 2"))
check("edit_item on a door asks location and ID only", scenario(main.edit_item, ["101.2", "Level 3", ""],
      lambda p, r, o: (r, p.doors["101.2"].location)), (True, "Level 3"))
check("cameras: Enter twice changes nothing", scenario(main.edit_item, ["C-1", "", ""], lambda p, r, o: r), False)

print("\n--- CSV ---")
check("no CAD ID column", lambda: "CAD ID" in reports.CSV_HEADER, False)
check("header starts ID, Type", lambda: reports.CSV_HEADER[:2], ["ID", "Type"])
check("a door row starts with its ID and type", lambda: reports.item_row(labelled_door())[:2], ["101.1", "Door"])
check("row length matches the header", lambda: len(reports.item_row(labelled_door())), len(reports.CSV_HEADER))

print("\n--- view_item shows dates (2026-12-19) ---")
from datetime import date
from proxgress import models


def viewed_dates():
    project = make_project()
    real = models.today
    models.today = lambda: date(2026, 12, 15)
    try:
        project.cameras["C-1"].advance()
        models.today = lambda: date(2026, 12, 16)
        project.cameras["C-1"].advance()
    finally:
        models.today = real
    result, output = run(main.view_item, project, ["C-1"])
    lines = [line.strip() for line in output.splitlines()]
    return ("Completed on: 2026-12-16" in lines, lines[lines.index("History:") + 1:lines.index("History:") + 3])
check("view_item: completed date and history, newest first", viewed_dates,
      (True, ["2026-12-16  Complete", "2026-12-15  In progress"]))
check("view_item: no dates yet -> says so", scenario(main.view_item, ["101.2"],
      lambda p, r, o: ("History: no dated stage changes yet" in o, "Completed on" in o)), (True, False))

print("\n--- a reader added by hand gets the standard devices (2026-12-19) ---")
from proxgress import importer

check("main.py: a card reader on an empty door -> contact, lock and REX too",
      scenario(main.add_device, ["101.2", "R-2", "CARD READER"],
               lambda p, r, o: (r, [(d.item_id, d.device_type) for d in p.doors["101.2"].devices],
                                "Also added: 101.2-DC" in o)),
      (True, [("R-2", "CARD READER"), ("101.2-DC", "DOOR CONTACT"), ("101.2-LOCK", "LOCK"),
              ("101.2-REX", "REX")], True))
check("main.py: a 2nd card reader on a door -> door contact and lock (no REX: you badge out)",
      scenario(main.add_device, ["101.1", "R-3", "CARD READER"],
               lambda p, r, o: [d.item_id for d in p.doors["101.1"].devices]),
      ["R-1", "R-3", "101.1-DC", "101.1-LOCK"])
check("main.py: a door contact by hand -> nothing extra",
      scenario(main.add_device, ["101.2", "DC-9", "DOOR CONTACT"],
               lambda p, r, o: [d.item_id for d in p.doors["101.2"].devices]), ["DC-9"])


def taken_standard_id():
    project = make_project()
    project.add_device(Device("101.2-REX", "SOUNDER"))         # a loose device already uses that ID
    project.add_door_device("101.2", Device("R-2", "CARD READER"))
    added = importer.add_standard_devices(project, project.doors["101.2"])
    return [d.item_id for d in added], len(project.device_ids()) == len(
        [d for d in project.all_items() if isinstance(d, Device)])
check("add_standard_devices skips an ID that's taken anywhere (no duplicates)", taken_standard_id,
      (["101.2-DC", "101.2-LOCK"], True))
check("is_reader: card and iris readers, any capitals",
      lambda: [importer.is_reader(Device("x", t)) for t in ("Card Reader", "IRIS READER", "REX", "")],
      [True, True, False, False])
