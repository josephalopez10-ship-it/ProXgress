"""Checks for step 7: CAD IDs on doors, and item.name.
Run from the ProXgress folder:   python check_cad.py

    7a  models.py:  InstallItem.name, Door.cad_id / name / matches / to_dict / from_dict / details
    7b  ui.py:      items_table shows names, find_item accepts a name
    7c  main.py:    add_door and edit_item ask for the CAD ID
    7d  reports.py: a "CAD ID" column in the CSV

Made-up data only (the CAD IDs below are invented); nothing is saved.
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


CAD = "TEST-ABC12X-101"


def cad_door():
    return Door("101.1", "Level 1", cad_id=CAD)


def make_project():
    """101.1 (CAD ID, with reader R-1), 101.2 (no CAD ID), camera C-1."""
    project = Project("CAD-TEST")
    door = cad_door()
    door.add_device(Device("R-1", "CARD READER"))
    project.add_door(door)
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


print("--- 7a: name ---")
check("a camera's name is its ID", lambda: Camera("C-1").name, "C-1")
check("a device's name is its ID", lambda: Device("R-1", "CARD READER").name, "R-1")
check("a door with a CAD ID", lambda: cad_door().name, f"101.1 - {CAD}")
check("a door without one: just the number", lambda: Door("101.2").name, "101.2")
check("cad_id defaults to \"\"", lambda: Door("101.2").cad_id, "")
check("cad_id is stored", lambda: cad_door().cad_id, CAD)

def renamed():
    door = cad_door()
    door.item_id = "101.9"
    return door.name
check("the name follows a renamed door", renamed, f"101.9 - {CAD}")

def cad_added_later():
    door = Door("101.2")
    door.cad_id = CAD
    return door.name
check("the name follows a CAD ID added later", cad_added_later, f"101.2 - {CAD}")

print("\n--- 7a: search ---")
check("matches part of the CAD ID, any case", lambda: cad_door().matches("abc12x"), True)
check("still matches the number", lambda: cad_door().matches("101.1"), True)
check("still matches the location", lambda: cad_door().matches("level"), True)
check("no match", lambda: cad_door().matches("zzz"), False)
check("project search finds it by CAD ID", lambda: [i.item_id for i in make_project().search("ABC12X")],
      ["101.1"])

print("\n--- 7a: saving ---")
check("to_dict saves cad_id", lambda: cad_door().to_dict()["cad_id"], CAD)
check("from_dict gets it back", lambda: Door.from_dict(cad_door().to_dict()).cad_id, CAD)
check("an old file without cad_id still loads", lambda: Door.from_dict(
      {"item_id": "9", "location": "", "stage": "Not started", "notes": [], "devices": []}).cad_id, "")

def round_trip():
    data = json.loads(json.dumps(make_project().to_dict()))
    return Project.from_dict(data).doors["101.1"].name
check("save and load keeps the name", round_trip, f"101.1 - {CAD}")

print("\n--- 7a: details ---")
check("door details show the CAD ID", lambda: f"CAD ID: {CAD}" in cad_door().details(), True)
check("no CAD ID -> \"CAD ID: none\"", lambda: "CAD ID: none" in Door("101.2").details(), True)
check("CAD ID line comes before Devices", lambda: [line.split(":")[0] for line in cad_door().details()][-2:],
      ["CAD ID", "Devices"])
check("a device shows its door's name", lambda: f"Door: 101.1 - {CAD}" in make_project().doors["101.1"].devices[0].details(),
      True)
check("a loose device: \"Door: \"", lambda: "Door: " in Device("X", "SOUNDER").details(), True)

print("\n--- 7b: ui ---")
check("items_table shows the door's name", lambda: f"101.1 - {CAD}" in table_text(
      ui.items_table(make_project().all_items())), True)
check("find_item by number", lambda: ui.find_item(make_project(), "101.1").item_id, "101.1")
check("find_item by full name, any case", lambda: ui.find_item(make_project(), f"101.1 - {CAD.lower()}").item_id,
      "101.1")

print("\n--- 7c: add_door (main.py) ---")
check("asks for the CAD ID", scenario(main.add_door, ["101.3", "Level 1", CAD],
      lambda p, r, o: (r, p.doors["101.3"].name)), (True, f"101.3 - {CAD}"))
check("Enter -> no CAD ID", scenario(main.add_door, ["101.3", "Level 1", ""],
      lambda p, r, o: (r, p.doors["101.3"].cad_id)), (True, ""))

print("\n--- 7c: edit_item (main.py) ---")
check("add a CAD ID to a door", scenario(main.edit_item, ["101.2", "", "TEST-ABC12X-102", ""],
      lambda p, r, o: (r, p.doors["101.2"].name)), (True, "101.2 - TEST-ABC12X-102"))
check("Enter keeps the CAD ID", scenario(main.edit_item, ["101.1", "", "", ""],
      lambda p, r, o: (r, p.doors["101.1"].cad_id)), (False, CAD))
check("cameras aren't asked", scenario(main.edit_item, ["C-1", "", ""], lambda p, r, o: r), False)

print("\n--- 7d: CSV (reports.py) ---")
check("header has CAD ID second", lambda: reports.CSV_HEADER[:3], ["ID", "CAD ID", "Type"])
check("a door row has its CAD ID", lambda: reports.item_row(cad_door())[:3], ["101.1", CAD, "Door"])
check("a camera row: blank CAD ID", lambda: reports.item_row(Camera("C-1"))[:3], ["C-1", "", "Camera"])
check("row length matches the header", lambda: len(reports.item_row(cad_door())), len(reports.CSV_HEADER))
