"""Checks for saving and loading: the to_dict/from_dict methods in proxgress/models.py,
and proxgress/storage.py.   Run from the ProXgress folder:  python check_storage.py

Uses made-up data in a temporary folder: your real data/ folder is never touched.
"""

import json
import tempfile
from pathlib import Path

from proxgress import storage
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


def sample_project():
    job = Project("TEST01")
    door = Door("101", location="Level 1")
    reader = Device("050", "CARD READER")
    reader.set_stage("Constrained")
    door.add_device(reader)
    door.add_device(Device("051", "DOOR CONTACT"))
    door.set_stage("Constrained")
    door.add_note("Frame wrong size")
    job.add_door(door)
    job.add_door(Door("102", location="Level 2"))
    cam = Camera("0140", camera_type="KBW", location="Hall", switch="SW-1", mount_height="9' - 6\"")
    cam.set_stage("Constrained")
    cam.add_note("Check focus at night")
    job.add_camera(cam)
    return job


def without_history(data):
    """(Step 9) The saved dict minus "history", which check_history.py checks."""
    return {k: v for k, v in data.items() if k != "history"}


def run_checks():
    print("--- 1. to_dict ---")

    def reader_dict():
        door = Door("101", location="Level 1")
        d = Device("050", "CARD READER")
        door.add_device(d)
        d.set_stage("Constrained")
        d.add_note("a")
        return d.to_dict()
    check("Device.to_dict (no location or door_number: the door has them)", lambda: without_history(reader_dict()),
          {"item_id": "050", "stage": "Constrained", "notes": ["a"], "device_type": "CARD READER"})

    def notes_copied():
        d = Device("050", "LOCK")
        saved = d.to_dict()
        d.add_note("added after saving")
        return saved["notes"]
    check("to_dict saves a COPY of the notes", notes_copied, [])

    def camera_dict():
        c = Camera("0140", camera_type="KBW", location="Hall", switch="SW-1", mount_height="9'")
        return c.to_dict()
    check("Camera.to_dict", lambda: without_history(camera_dict()),
          {"item_id": "0140", "location": "Hall", "stage": "Not started", "notes": [],
           "camera_type": "KBW", "switch": "SW-1", "mount_height": "9'"})

    def door_dict():
        d = Door("101", location="Level 1")
        d.add_device(Device("050", "CARD READER"))
        data = d.to_dict()
        return (data["item_id"], data["stage"], [dev["item_id"] for dev in data["devices"]])
    check("Door.to_dict (includes devices)", door_dict, ("101", "Not started", ["050"]))

    def project_dict():
        data = sample_project().to_dict()
        return (data["name"], sorted(d["item_id"] for d in data["doors"]),
                [c["item_id"] for c in data["cameras"]])
    check("Project.to_dict", project_dict, ("TEST01", ["101", "102"], ["0140"]))
    check("Project.to_dict works with json", lambda: type(json.dumps(sample_project().to_dict())), str)

    print("--- 2. from_dict ---")

    def restore():
        d = Door("101")
        d.restore_progress({"stage": "Constrained", "notes": ["a", "b"]})
        return (d.stage_name(), d.notes)
    check("restore_progress", restore, ("Constrained", ["a", "b"]))

    def device_round_trip():
        original = Device("050", "CARD READER")
        original.set_stage("Constrained")
        copy = Device.from_dict(original.to_dict())
        return (type(copy).__name__, copy.item_id, copy.device_type, copy.stage_name())
    check("Device.from_dict", device_round_trip, ("Device", "050", "CARD READER", "Constrained"))

    def old_format_device():
        old = {"item_id": "050", "location": "Level 1", "stage": "Mounted", "notes": [],   # an old stage too
               "device_type": "CARD READER", "door_number": "101"}
        copy = Device.from_dict(old)
        return (copy.item_id, copy.device_type, copy.stage_name())
    check("Device.from_dict still reads OLD saved files (old stage names load as In progress, 2026-12-13)",
          old_format_device, ("050", "CARD READER", "In progress"))

    def loaded_device_follows_door():
        copy = Door.from_dict(sample_project().doors["101"].to_dict())
        reader = copy.devices[0]
        return (reader.door is copy, reader.location, reader.door_number)
    check("loaded devices are linked to their door", loaded_device_follows_door, (True, "Level 1", "101"))

    def camera_round_trip():
        original = Camera("0140", camera_type="KBW", location="Hall", switch="SW-1", mount_height="9'")
        original.set_stage("Constrained")
        original.add_note("x")
        copy = Camera.from_dict(original.to_dict())
        return (type(copy).__name__, copy.camera_type, copy.switch, copy.mount_height,
                copy.stage_name(), copy.notes)
    check("Camera.from_dict", camera_round_trip, ("Camera", "KBW", "SW-1", "9'", "Constrained", ["x"]))

    def door_round_trip():
        original = sample_project().doors["101"]
        copy = Door.from_dict(original.to_dict())
        return (type(copy).__name__, copy.stage_name(), copy.notes,
                [(type(d).__name__, d.item_id, d.stage_name()) for d in copy.devices])
    check("Door.from_dict (devices rebuilt as Device objects)", door_round_trip,
          ("Door", "Constrained", ["Frame wrong size"],
           [("Device", "050", "Constrained"), ("Device", "051", "Not started")]))

    def project_round_trip():
        copy = Project.from_dict(sample_project().to_dict())
        return (copy.name, sorted(copy.doors), sorted(copy.cameras), copy.progress(),
                type(copy.cameras["0140"]).__name__, copy.cameras["0140"].notes)
    check("Project.from_dict", project_round_trip,
          ("TEST01", ["101", "102"], ["0140"], 0.0, "Camera", ["Check focus at night"]))

    print("--- 3. storage.py ---")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "data"     # doesn't exist yet: save_project must create it

        check("project_path", lambda: storage.project_path("PHX53", Path("data")),
              Path("data/PHX53.json"))
        check("list_projects (no folder yet)", lambda: storage.list_projects(folder), [])

        def first_save():
            path = storage.save_project(sample_project(), folder)
            return (path == folder / "TEST01.json", path.exists())
        check("save_project (creates folder and file)", first_save, (True, True))

        check("saved file is readable JSON (indent=2)",
              lambda: (folder / "TEST01.json").read_text().startswith('{\n  "name": "TEST01"'), True)

        def load_back():
            job = storage.load_project("TEST01", folder)
            door = job.doors["101"]
            return (job.name, door.stage_name(), door.notes, door.devices[0].stage_name(),
                    job.cameras["0140"].stage_name())
        check("load_project", load_back,
              ("TEST01", "Constrained", ["Frame wrong size"], "Constrained", "Constrained"))

        def second_save_makes_backup():
            job = storage.load_project("TEST01", folder)
            job.doors["102"].set_stage("Complete")
            storage.save_project(job, folder)
            backup = json.loads((folder / "TEST01.json.bak").read_text())
            current = storage.load_project("TEST01", folder)
            old_stage = [d for d in backup["doors"] if d["item_id"] == "102"][0]["stage"]
            return (old_stage, current.doors["102"].stage_name())
        check("save_project backs up the previous version", second_save_makes_backup,
              ("Not started", "Complete"))

        def two_projects():
            storage.save_project(Project("ALPHA"), folder)
            return storage.list_projects(folder)
        check("list_projects (sorted, no .bak files)", two_projects, ["ALPHA", "TEST01"])

        check_raises("load_project (missing)", lambda: storage.load_project("NOPE", folder),
                     ValueError, "no saved project: NOPE")

        def delete():
            storage.delete_project("ALPHA", folder)
            return storage.list_projects(folder)
        check("delete_project", delete, ["TEST01"])
        check_raises("delete_project (missing)", lambda: storage.delete_project("NOPE", folder),
                     ValueError, "no saved project: NOPE")


if __name__ == "__main__":
    run_checks()
