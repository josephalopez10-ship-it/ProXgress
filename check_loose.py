"""Checks for step 6: loose devices (devices that aren't on a door).
Run from the ProXgress folder:   python check_loose.py

    6a  models.py: the Device.location setter, and project.devices
    6b  main.py:   add_device, delete_item and edit_item for loose devices
(6c, the importer, is checked in check_import.py.)

Made-up data only; nothing is saved, and your data/ folder is never touched.
"""

import io
import json

from rich.console import Console

import main
from proxgress import reports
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


def check_raises(name, func, error_type, message):
    try:
        result = func()
    except error_type as e:
        if str(e) == message:
            print(f"[PASS] {name}")
        else:
            print(f"[FAIL] {name}\n        right error, but message was {str(e)!r}, expected {message!r}")
    except Exception as e:
        print(f"[FAIL] {name}\n        expected {error_type.__name__}, got {type(e).__name__}: {e}")
    else:
        print(f"[FAIL] {name}\n        expected {error_type.__name__} to be raised, but got {result!r}")


def loose(device_id="DB-01", device_type="DURESS BUTTON", location="Security office"):
    device = Device(device_id, device_type)
    device.location = location
    return device


def make_project():
    """D101 (with CR-101), a loose duress button DB-01 in the Security office, and CAM-01."""
    project = Project("PHX-TEST")
    door = Door("D101", "Main Lobby")
    door.add_device(Device("CR-101", "Card reader"))
    project.add_door(door)
    project.add_device(loose())
    project.add_camera(Camera("CAM-01", "Dome", "Parking Lot"))
    return project


def ids(items):
    return [item.item_id for item in items]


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


def scenario(action, answers, look):
    def go():
        project = make_project()
        result, output = run(action, project, answers)
        return look(project, result, output)
    return go


print("--- 6a: the location setter ---")
check("a new loose device has no location", lambda: Device("DB-02", "DURESS BUTTON").location, "")
check("set it, read it back", lambda: loose().location, "Security office")

def change_it():
    device = loose()
    device.location = "Gate 3"
    return device.location
check("change it again", change_it, "Gate 3")

def door_device():
    door = Door("D101", "Main Lobby")
    reader = Device("CR-101", "Card reader")
    door.add_device(reader)
    return reader
check("a door device still uses its door's location", lambda: door_device().location, "Main Lobby")
check_raises("setting a door device's location -> ValueError",
             lambda: setattr(door_device(), "location", "x"), ValueError,
             "a door device's location is its door: edit door D101 instead")

def put_on_a_door():
    device = loose()
    Door("D102", "Server Room").add_device(device)
    return device.location
check("a loose device put on a door -> the door's location", put_on_a_door, "Server Room")

print("\n--- 6a: saving a loose device ---")
# (Step 9) "history" is left out here: check_history.py checks it.
check("loose to_dict saves its location",
      lambda: {k: v for k, v in loose().to_dict().items() if k != "history"},
      {"item_id": "DB-01", "location": "Security office", "stage": "Not started", "notes": [],
       "device_type": "DURESS BUTTON"})
check("door device to_dict still has no location", lambda: "location" in door_device().to_dict(), False)
check("from_dict gets the location back", lambda: Device.from_dict(loose().to_dict()).location,
      "Security office")
check("old data with no location -> \"\"", lambda: Device.from_dict(
      {"item_id": "X1", "stage": "Not started", "notes": [], "device_type": "SOUNDER"}).location, "")

print("\n--- 6a: Project.add_device / delete_device / rename_device ---")
check("add_device puts it in project.devices", lambda: list(make_project().devices), ["DB-01"])
check_raises("taken ID -> ValueError", lambda: make_project().add_device(loose()), ValueError,
             "device DB-01 already exists")

def deleted():
    project = make_project()
    project.delete_device("DB-01")
    return project.devices
check("delete_device", deleted, {})
check_raises("delete a missing device -> ValueError", lambda: make_project().delete_device("NOPE"),
             ValueError, "no device NOPE")

def renamed():
    project = make_project()
    project.rename_device("DB-01", "DB-09")
    return list(project.devices), project.devices["DB-09"].item_id
check("rename_device moves the key and the ID", renamed, (["DB-09"], "DB-09"))
check_raises("rename a missing device -> ValueError", lambda: make_project().rename_device("NOPE", "X"),
             ValueError, "no device NOPE")

def rename_taken():
    project = make_project()
    project.add_device(loose("DB-02"))
    project.rename_device("DB-01", "DB-02")
check_raises("rename onto a taken ID -> ValueError", rename_taken, ValueError, "device DB-02 already exists")

print("\n--- 6a: the rest of the app sees loose devices ---")
check("all_items: doors+devices, loose devices, cameras", lambda: ids(make_project().all_items()),
      ["D101", "CR-101", "DB-01", "CAM-01"])
check("search finds a loose device", lambda: ids(make_project().search("duress")), ["DB-01"])

def progress():
    project = make_project()
    project.devices["DB-01"].set_stage("Complete")
    return project.progress()
check("progress counts loose devices", progress, 25.0)
check("Project.to_dict has a devices list", lambda: [d["item_id"] for d in make_project().to_dict()["devices"]],
      ["DB-01"])

def round_trip():
    data = json.loads(json.dumps(make_project().to_dict()))     # exactly what save/load does
    copy = Project.from_dict(data)
    return list(copy.devices), copy.devices["DB-01"].location, ids(copy.all_items())
check("save and load keeps loose devices", round_trip,
      (["DB-01"], "Security office", ["D101", "CR-101", "DB-01", "CAM-01"]))
check("a file from before step 6 (no \"devices\") still loads",
      lambda: Project.from_dict({"name": "OLD", "doors": [], "cameras": []}).devices, {})
check("export row: own location, no door", lambda: reports.item_row(make_project().devices["DB-01"]),
      ["DB-01", "Device", "", "Security office", "", "Not started", "no", "", ""])

print("\n--- 6b: add_device (main.py) ---")
check("Enter for no door -> a loose device, True",
      scenario(main.add_device, ["", "TS-01", "TAMPER SWITCH", "Corridor 2"],
               lambda p, r, o: (r, p.devices["TS-01"].device_type, p.devices["TS-01"].location)),
      (True, "TAMPER SWITCH", "Corridor 2"))
check("taken loose ID -> message, False",
      scenario(main.add_device, ["", "DB-01", "DURESS BUTTON", "Lobby"],
               lambda p, r, o: (r, "device DB-01 already exists" in o, p.devices["DB-01"].location)),
      (False, True, "Security office"))
check("empty ID -> False, no location question",
      scenario(main.add_device, ["", "", ""], lambda p, r, o: (r, list(p.devices))), (False, ["DB-01"]))
check("with a door: works as before",
      scenario(main.add_device, ["D101", "DC-101", "Door contact"],
               lambda p, r, o: (r, ids(p.doors["D101"].devices), list(p.devices))),
      (True, ["CR-101", "DC-101"], ["DB-01"]))
check("unknown door -> message, False", scenario(main.add_device, ["D999", "X", "Y"],
      lambda p, r, o: (r, "no door D999" in o)), (False, True))

print("\n--- 6b: delete_item (main.py) ---")
check("deletes a loose device", scenario(main.delete_item, ["DB-01", "yes"],
      lambda p, r, o: (r, p.devices)), (True, {}))
check("door devices still delete from their door", scenario(main.delete_item, ["CR-101", "yes"],
      lambda p, r, o: (r, p.doors["D101"].devices)), (True, []))

print("\n--- 6b: edit_item (main.py) ---")
check("loose device: asks the location too", scenario(main.edit_item, ["DB-01", "Gate 3", ""],
      lambda p, r, o: (r, p.devices["DB-01"].location)), (True, "Gate 3"))
check("loose device: rename keeps project.devices in step", scenario(main.edit_item, ["DB-01", "", "DB-07"],
      lambda p, r, o: (r, list(p.devices), p.devices["DB-07"].item_id)), (True, ["DB-07"], "DB-07"))
check("door device: still no location question", scenario(main.edit_item, ["CR-101", "CR-109"],
      lambda p, r, o: (r, ids(p.doors["D101"].devices))), (True, ["CR-109"]))
check("view_item shows a loose device", scenario(main.view_item, ["DB-01"],
      lambda p, r, o: "Security office" in o), True)

print("\n--- device IDs are unique across the whole project (2026-12-19, written by Claude) ---")


def two_doors():
    """make_project plus door D102 with its own reader CR-102."""
    project = make_project()
    door = Door("D102", "Server Room")
    door.add_device(Device("CR-102", "Card reader"))
    project.add_door(door)
    return project


check("device_ids: loose AND door devices", lambda: two_doors().device_ids(), {"DB-01", "CR-101", "CR-102"})
check("find_device: on a door, loose, missing",
      lambda: (lambda p: (p.find_device("CR-102").door.item_id, p.find_device("DB-01").location,
                          p.find_device("NOPE")))(two_doors()),
      ("D102", "Security office", None))
check_raises("add_device: an ID used by a DOOR device is taken", lambda: two_doors().add_device(loose("CR-101")),
             ValueError, "device CR-101 already exists")
check_raises("add_door_device: an ID used on ANOTHER door is taken",
             lambda: two_doors().add_door_device("D102", Device("CR-101", "Card reader")),
             ValueError, "device CR-101 already exists")
check_raises("add_door_device: a loose device's ID is taken",
             lambda: two_doors().add_door_device("D102", Device("DB-01", "Duress")),
             ValueError, "device DB-01 already exists")
check_raises("add_door_device: no such door", lambda: two_doors().add_door_device("D999", Device("X", "Y")),
             ValueError, "no door D999")


def added_on_door():
    project = two_doors()
    contact = Device("DC-102", "Door contact")
    project.add_door_device("D102", contact)
    contact.set_stage("Constrained")                       # the door follows its devices
    return ids(project.doors["D102"].devices), contact.door.item_id, project.doors["D102"].stage_name()
check("add_door_device: adds, links, and the door follows it", added_on_door,
      (["CR-102", "DC-102"], "D102", "Constrained"))


def renamed_door_device():
    project = two_doors()
    project.rename_device("CR-102", "CR-109")
    return ids(project.doors["D102"].devices), list(project.devices)
check("rename_device works on a door device too (loose list unchanged)", renamed_door_device,
      (["CR-109"], ["DB-01"]))
check_raises("rename a door device onto another door's device ID -> ValueError",
             lambda: two_doors().rename_device("CR-102", "CR-101"), ValueError, "device CR-101 already exists")
check_raises("rename a loose device onto a door device's ID -> ValueError",
             lambda: two_doors().rename_device("DB-01", "CR-102"), ValueError, "device CR-102 already exists")

check("main.py add_device: a taken ID on a door -> message, False, nothing added",
      scenario(main.add_device, ["D101", "DB-01", "Duress"],
               lambda p, r, o: (r, "device DB-01 already exists" in o, ids(p.doors["D101"].devices))),
      (False, True, ["CR-101"]))
check("main.py edit_item: renaming a door device onto a taken ID -> message, False",
      scenario(main.edit_item, ["CR-101", "DB-01"],
               lambda p, r, o: (r, "device DB-01 already exists" in o, ids(p.doors["D101"].devices))),
      (False, True, ["CR-101"]))
check("main.py edit_item: a refused rename changes NOTHING (not even the location)",
      scenario(main.edit_item, ["DB-01", "Gate 3", "CR-101"],
               lambda p, r, o: (r, p.devices["DB-01"].location)),
      (False, "Security office"))

print("\n--- moving a device (2026-12-19, written by Claude) ---")


def moved(to):
    project = two_doors()
    device = project.move_device("CR-101", to)
    return project, device


check("to another door: off the old one, on the new one, ID kept",
      lambda: (lambda p, d: (ids(p.doors["D101"].devices), ids(p.doors["D102"].devices), d.door_number))(*moved("D102")),
      ([], ["CR-102", "CR-101"], "D102"))
check("to no door: loose, keeps its old door's location",
      lambda: (lambda p, d: (list(p.devices), d.door, d.location, ids(p.doors["D101"].devices)))(*moved("")),
      (["DB-01", "CR-101"], None, "Main Lobby", []))


def loose_to_door():
    project = two_doors()
    project.move_device("DB-01", "D101")
    return list(project.devices), ids(project.doors["D101"].devices), project.doors["D101"].devices[-1].location
check("a loose device onto a door: leaves project.devices, takes the door's location", loose_to_door,
      ([], ["CR-101", "DB-01"], "Main Lobby"))


def stages_follow():
    project = two_doors()
    project.add_door_device("D101", Device("DC-101", "Door contact"))   # so D101 isn't left empty
    project.doors["D101"].devices[0].set_stage("Constrained")      # door D101 becomes Constrained
    project.move_device("CR-101", "D102")
    return project.doors["D101"].stage_name(), project.doors["D102"].stage_name()
check("both doors re-check their stage (the blocked device takes the block with it)", stages_follow,
      ("In progress", "Constrained"))


def keeps_progress():
    project = two_doors()
    device = project.find_device("CR-101")
    device.set_stage("In progress")
    device.add_note("needs a new back box")
    project.move_device("CR-101", "D102")
    return device.stage_name(), device.notes, len(device.history)
check("stage, notes and history go with it", keeps_progress, ("In progress", ["needs a new back box"], 1))
check_raises("no such device", lambda: two_doors().move_device("NOPE", "D101"), ValueError, "no device NOPE")
check_raises("no such door", lambda: two_doors().move_device("CR-101", "D999"), ValueError, "no door D999")
check_raises("already on that door", lambda: two_doors().move_device("CR-101", "D101"), ValueError,
             "CR-101 is already on door D101")
check_raises("already loose", lambda: two_doors().move_device("DB-01", ""), ValueError, "DB-01 is already loose")
check("main.py Move device: to another door", scenario(main.move_device, ["CR-101", "D101"],
      lambda p, r, o: (r, "already on door D101" in o)), (False, True))


def menu_move():
    project = two_doors()
    result, output = run(main.move_device, project, ["CR-102", ""])
    return result, list(project.devices), "Moved CR-102 to no door (loose)." in output
check("main.py Move device: Enter -> loose, saved (True)", menu_move, (True, ["DB-01", "CR-102"], True))
