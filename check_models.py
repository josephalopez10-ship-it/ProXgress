"""Checks for proxgress/models.py.  Run from the ProXgress folder:  python check_models.py

The sample data below is made up for testing. Never put real job data in this file.
"""

from proxgress.models import (
    CAMERA_STAGES, DEVICE_STAGES, DOOR_STAGES,
    Camera, Device, Door, InstallItem, Project,
)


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


def run_checks():
    print("--- 1. InstallItem (tested through Door) ---")
    check("attributes", lambda: (lambda d: (d.item_id, d.location, d.stage, d.notes))(
        Door("101", location="Level 1")), ("101", "Level 1", 0, []))
    check("stage_name (start)", lambda: Door("101").stage_name(), "Not started")

    def advance_once():
        d = Door("101")
        d.advance()
        return (d.stage, d.stage_name())
    check("advance", advance_once, (1, "In progress"))

    def set_tested():
        d = Door("101")
        d.set_stage("Constrained")
        return (d.stage_name(), d.is_complete())
    check("set_stage + is_complete (not yet)", set_tested, ("Constrained", False))

    def set_complete():
        d = Door("101")
        d.set_stage("Complete")
        return d.is_complete()
    check("is_complete (yes)", set_complete, True)

    check_raises("set_stage (unknown)", lambda: Door("101").set_stage("Painted"),
                 ValueError, "unknown stage: Painted")

    def advance_past_end():
        d = Door("101")
        d.set_stage("Complete")
        d.advance()
    check_raises("advance (already complete)", advance_past_end,
                 ValueError, "101 is already complete")

    def notes():
        d = Door("101")
        d.add_note("Frame wrong size")
        d.add_note("Waiting on GC")
        return d.notes
    check("add_note", notes, ["Frame wrong size", "Waiting on GC"])

    def separate_notes():
        a, b = Door("101"), Door("102")
        a.add_note("only on 101")
        return b.notes
    check("each item has its own notes", separate_notes, [])

    check("matches (id)", lambda: Door("162.1.2").matches("162.1"), True)
    check("matches (location, any case)",
          lambda: Door("101", location="Level 1 - Sector A").matches("sector a"), True)
    check("matches (no)", lambda: Door("101", location="Level 1").matches("roof"), False)

    def door_str():
        d = Door("101", location="Level 1")
        d.set_stage("Constrained")
        return str(d)
    check("__str__", door_str, "101 (Level 1): Constrained")

    print("--- 2. Door, Device, Camera ---")
    check("Door uses DOOR_STAGES", lambda: Door("101").STAGES, DOOR_STAGES)
    check("Door is an InstallItem", lambda: isinstance(Door("101"), InstallItem), True)

    def door_devices():
        d = Door("101")
        start = list(d.devices)
        d.add_device(Device("050", "CARD READER"))
        return (start, len(d.devices), d.devices[0].device_type)
    check("Door.add_device", door_devices, ([], 1, "CARD READER"))

    def separate_devices():
        a, b = Door("101"), Door("102")
        a.add_device(Device("050", "CARD READER"))
        return b.devices
    check("each door has its own devices", separate_devices, [])

    def device_attrs():
        r = Device("050", "CARD READER")
        return (r.item_id, r.device_type, r.stage_name())
    check("Device attributes", device_attrs, ("050", "CARD READER", "Not started"))
    check("Device uses DEVICE_STAGES", lambda: Device("050", "LOCK").STAGES, DEVICE_STAGES)
    check("Device.matches (type)", lambda: Device("050", "CARD READER").matches("reader"), True)
    check("Device.matches (id still works)", lambda: Device("050", "CARD READER").matches("050"), True)

    def camera_attrs():
        c = Camera("0140", camera_type="KBW", location="Data Hall 01",
                   switch="SW-1", mount_height="7' - 10\"")
        return (c.item_id, c.camera_type, c.location, c.switch, c.mount_height, c.stage_name())
    check("Camera attributes", camera_attrs,
          ("0140", "KBW", "Data Hall 01", "SW-1", "7' - 10\"", "Not started"))
    check("Camera uses CAMERA_STAGES", lambda: Camera("0140").STAGES, CAMERA_STAGES)

    check("every kind has the same 4 stages (2026-12-13)",
          lambda: (DOOR_STAGES == DEVICE_STAGES == CAMERA_STAGES, CAMERA_STAGES),
          (True, ["Not started", "In progress", "Constrained", "Complete"]))

    def walk(*moves, start="Not started"):
        """Set the stage to start, then call each move ("advance" / "go_back"); the stages passed."""
        c = Camera("0140")
        c.set_stage(start)
        seen = []
        for move in moves:
            getattr(c, move)()
            seen.append(c.stage_name())
        return seen
    check("advance skips Constrained: Not started -> In progress -> Complete",
          lambda: walk("advance", "advance"), ["In progress", "Complete"])
    check("advance from Constrained -> In progress (the block is cleared)",
          lambda: walk("advance", start="Constrained"), ["In progress"])
    check("go_back: Complete -> In progress -> Not started -> (stays)",
          lambda: walk("go_back", "go_back", "go_back", start="Complete"), ["In progress", "Not started", "Not started"])
    check("go_back from Constrained -> In progress", lambda: walk("go_back", start="Constrained"), ["In progress"])
    check("next_stage_name / previous_stage_name at the ends",
          lambda: (Camera("1").next_stage_name(), Camera("1").previous_stage_name(),
                   (lambda c: (c.set_stage("Complete"), c.next_stage_name())[1])(Camera("2"))),
          ("In progress", None, None))
    check("is_constrained", lambda: (lambda c: (c.is_constrained(), c.set_stage("Constrained"), c.is_constrained()))(
          Camera("1")), (False, None, True))
    check("Camera.matches (type)", lambda: Camera("0140", camera_type="KBW").matches("kbw"), True)
    print("\n--- a door's stage follows its devices (added 2026-12-13) ---")

    def door_with(*stages, door_stage="Not started"):
        """Door D1 at door_stage with one device per stage in stages (linked, as loading does)."""
        door = Door("D1")
        door.set_stage(door_stage)
        for n, stage in enumerate(stages):
            device = Device(f"X{n}", "LOCK")
            device.set_stage(stage)
            door.add_device(device)
        return door

    def after_change(door, index, stage):
        door.devices[index].set_stage(stage)
        return door.stage_name()
    check("last device Complete -> door Complete",
          lambda: after_change(door_with("Complete", "In progress"), 1, "Complete"), "Complete")
    check("one device Constrained -> door Constrained",
          lambda: after_change(door_with("Complete", "In progress"), 1, "Constrained"), "Constrained")
    check("Constrained wins over Complete",
          lambda: after_change(door_with("Constrained", "In progress"), 1, "Complete"), "Constrained")
    check("constraint cleared -> door back to In progress",
          lambda: after_change(door_with("Constrained", "Complete", door_stage="Constrained"), 0, "In progress"),
          "In progress")
    check("a device starts -> a Not started door goes In progress",
          lambda: after_change(door_with("Not started", "Not started"), 0, "In progress"), "In progress")
    check("a device goes back from Complete -> door no longer Complete",
          lambda: after_change(door_with("Complete", "Complete", door_stage="Complete"), 0, "In progress"),
          "In progress")

    def undo_style():
        door = door_with("Complete", "In progress")
        door.devices[1].stage = 3                   # plain assignment, as the GUI's Undo does
        return door.stage_name()
    check("plain item.stage = ... updates the door too", undo_style, "Complete")

    def removed():
        door = door_with("Complete", "Constrained", door_stage="Constrained")
        door.remove_device(door.devices[1])
        return door.stage_name(), [d.item_id for d in door.devices]
    check("removing the constrained device -> door Complete (the rest are)", removed, ("Complete", ["X0"]))
    check("loading doesn't change a door (add_device doesn't sync)",
          lambda: door_with("Complete", door_stage="In progress").stage_name(), "In progress")
    check("a loose device has no door to update",
          lambda: (lambda d: (d.set_stage("Constrained"), d.stage_name())[1])(Device("L1", "DURESS")), "Constrained")

    check("Camera name: type code in front (2026-12-13)",
          lambda: (Camera("0140", camera_type="KBW").name, Camera("0140").name), ("KBW-0140", "0140"))
    check("Camera.matches its whole name", lambda: Camera("0140", camera_type="KBW").matches("kbw-01"), True)

    print("--- 3. Project ---")

    def sample_project():
        job = Project("TEST01")
        d1 = Door("101", location="Level 1")
        d1.add_device(Device("050", "CARD READER"))
        d1.add_device(Device("051", "DOOR CONTACT"))
        d2 = Door("102", location="Level 2")
        job.add_door(d1)
        job.add_door(d2)
        job.add_camera(Camera("0140", camera_type="KBW", location="Level 1"))
        return job

    check("Project starts empty", lambda: (lambda p: (p.name, p.doors, p.cameras))(Project("TEST01")),
          ("TEST01", {}, {}))
    check("add_door / add_camera", lambda: (lambda p: (sorted(p.doors), sorted(p.cameras)))(sample_project()),
          (["101", "102"], ["0140"]))
    check("doors are found by id", lambda: sample_project().doors["102"].location, "Level 2")

    check_raises("add_door (duplicate)", lambda: sample_project().add_door(Door("101")),
                 ValueError, "door 101 already exists")
    check_raises("add_camera (duplicate)", lambda: sample_project().add_camera(Camera("0140")),
                 ValueError, "camera 0140 already exists")

    def delete_door():
        job = sample_project()
        job.delete_door("102")
        return sorted(job.doors)
    check("delete_door", delete_door, ["101"])
    check_raises("delete_door (missing)", lambda: sample_project().delete_door("999"),
                 ValueError, "no door 999")

    def delete_camera():
        job = sample_project()
        job.delete_camera("0140")
        return job.cameras
    check("delete_camera", delete_camera, {})
    check_raises("delete_camera (missing)", lambda: sample_project().delete_camera("9999"),
                 ValueError, "no camera 9999")

    check("all_items (2 doors + 2 devices + 1 camera)",
          lambda: sorted(item.item_id for item in sample_project().all_items()),
          ["0140", "050", "051", "101", "102"])
    check("search (device type)",
          lambda: [i.item_id for i in sample_project().search("reader")], ["050"])
    check("search (location finds doors, their devices AND cameras)",
          lambda: sorted(i.item_id for i in sample_project().search("level 1")), ["0140", "050", "051", "101"])
    check("search (nothing)", lambda: sample_project().search("roof"), [])

    check("progress (empty project)", lambda: Project("EMPTY").progress(), 0.0)

    def progress_some():
        job = sample_project()
        job.doors["101"].set_stage("Complete")
        job.cameras["0140"].set_stage("Complete")
        return job.progress()
    check("progress (2 of 5 complete)", progress_some, 40.0)

    def progress_third():
        job = Project("T")
        for n in ("1", "2", "3"):
            job.add_door(Door(n))
        job.doors["1"].set_stage("Complete")
        return job.progress()
    check("progress (rounded to 1 decimal)", progress_third, 33.3)


def run_step3c_checks():
    """details() and the rename methods (step 3c)."""
    print("\n--- details ---")

    def door_with_devices():
        door = Door("D101", "Main Lobby")
        door.add_device(Device("CR-101", "Card reader"))
        door.add_device(Device("DC-101", "Door contact"))
        door.advance()
        return door

    check("Door details", lambda: door_with_devices().details(),
          ["ID: D101", "Type: Door", "Location: Main Lobby", "Stage: In progress (2 of 4)",
           "Devices: CR-101, DC-101"])      # (the step 7 CAD ID line was removed 2026-12-19)
    check("Door with no devices", lambda: Door("D9", "Roof").details()[-1], "Devices: none")
    check("Device details", lambda: door_with_devices().devices[0].details(),
          ["ID: CR-101", "Type: Device", "Location: Main Lobby", "Stage: Not started (1 of 4)",
           "Device type: Card reader", "Door: D101"])

    def camera_details():
        cam = Camera("CAM-01", "Dome", "Parking Lot", switch="SW-1", mount_height="12 ft")
        cam.set_stage("Complete")
        return cam.details()
    check("Camera details", camera_details,
          ["ID: CAM-01", "Type: Camera", "Location: Parking Lot", "Stage: Complete (4 of 4)",
           "Camera type: Dome", "Switch: SW-1", "Mount height: 12 ft"])

    print("\n--- rename_door / rename_camera ---")

    def renamed_job():
        job = Project("T")
        job.add_door(door_with_devices())
        job.add_door(Door("D102"))
        job.add_camera(Camera("CAM-01"))
        job.add_camera(Camera("CAM-02"))
        job.rename_door("D101", "D201")
        job.rename_camera("CAM-01", "CAM-11")
        return job

    check("door moved to the new key", lambda: sorted(renamed_job().doors), ["D102", "D201"])
    check("door's item_id changed", lambda: renamed_job().doors["D201"].item_id, "D201")
    check("door kept its stage and devices", lambda: (renamed_job().doors["D201"].stage_name(),
          len(renamed_job().doors["D201"].devices)), ("In progress", 2))
    check("devices follow the door", lambda: [d.door_number for d in renamed_job().doors["D201"].devices],
          ["D201", "D201"])
    check("camera moved to the new key", lambda: sorted(renamed_job().cameras), ["CAM-02", "CAM-11"])
    check("camera's item_id changed", lambda: renamed_job().cameras["CAM-11"].item_id, "CAM-11")

    def job():
        j = Project("T")
        j.add_door(Door("D101"))
        j.add_door(Door("D102"))
        j.add_camera(Camera("CAM-01"))
        j.add_camera(Camera("CAM-02"))
        return j
    check_raises("rename missing door", lambda: job().rename_door("X", "Y"), ValueError, "no door X")
    check_raises("rename door to a taken number", lambda: job().rename_door("D101", "D102"),
                 ValueError, "door D102 already exists")
    check_raises("rename missing camera", lambda: job().rename_camera("X", "Y"), ValueError, "no camera X")
    check_raises("rename camera to a taken ID", lambda: job().rename_camera("CAM-01", "CAM-02"),
                 ValueError, "camera CAM-02 already exists")

    def failed_rename_changes_nothing():
        j = job()
        try:
            j.rename_door("D101", "D102")
        except ValueError:
            pass
        return sorted(j.doors), j.doors["D101"].item_id
    check("a refused rename changes nothing", failed_rename_changes_nothing, (["D101", "D102"], "D101"))



def run_step3d_checks():
    """A door device's location is its door (step 3d)."""
    print("\n--- device location comes from its door (step 3d) ---")

    def reader_on_door():
        door = Door("D101", "Main Lobby")
        reader = Device("CR-101", "Card reader")
        door.add_device(reader)
        return door, reader

    check("add_device links the device to its door",
          lambda: (lambda d, r: r.door is d)(*reader_on_door()), True)
    check("device location = its door's location",
          lambda: reader_on_door()[1].location, "Main Lobby")
    check("device door_number = its door's ID",
          lambda: reader_on_door()[1].door_number, "D101")

    def door_moves():
        door, reader = reader_on_door()
        door.location = "Lobby East"
        return reader.location
    check("door location changes -> device follows", door_moves, "Lobby East")

    def door_renamed():
        job = Project("T")
        door, reader = reader_on_door()
        job.add_door(door)
        job.rename_door("D101", "D201")
        return reader.door_number
    check("door renamed -> device follows", door_renamed, "D201")

    check("device not on a door: door is None", lambda: Device("X1", "Sounder").door, None)
    check("device not on a door: location is empty", lambda: Device("X1", "Sounder").location, "")
    check("device not on a door: door_number is empty", lambda: Device("X1", "Sounder").door_number, "")
    check("search still finds a device by its door's location",
          lambda: reader_on_door()[1].matches("lobby"), True)


if __name__ == "__main__":
    run_checks()
    run_step3c_checks()
    run_step3d_checks()
