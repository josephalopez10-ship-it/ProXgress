"""Checks for re-importing a revised drawing (2026-12-19, written by Claude at Joseph's request):
Project.removed / delete_item / was_removed, and import_rows' "changed", "not_on_drawing" and
"previously_deleted" (plus update_changed). Run from the ProXgress folder:
    python check_reimport.py
Made-up rows only (the same layout as check_import.py); nothing is saved.
"""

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


def ac_row(door, device_type, number, door_type="X1"):
    return ["ACCESS CONTROL", "TST1", "MDF", "MDF.E1", "IDF2", door, device_type, door_type, number,
            "2C", "Z-9", "1", "", ""]


def cam_row(number, camera_type="DOME", switch="SW-1", height="9' - 6\""):
    return ["VIDEO", "TST1", "NVR1", "1", "IDF2", switch, camera_type, number, "J", "Z-9", "7", height, "", ""]


DRAWING = [ac_row("D1", "CARD READER", "001"), ac_row("D2", "CARD READER", "002"),
           cam_row("0101"), cam_row("0102")]


def first_import():
    project = Project("RE")
    importer.import_rows(project, DRAWING)
    return project


print("--- Project.removed ---")


def deleted_ids():
    project = first_import()
    project.delete_item(project.find_device("D1-REX"))        # a device on a door
    project.delete_item(project.cameras["0102"])
    project.delete_item(project.doors["D2"])                  # its devices go with it
    return sorted(project.removed)
check("delete_item remembers every kind (a door's devices too)", deleted_ids,
      ["camera:0102", "device:AC-002", "device:D1-REX", "device:D2-DC", "device:D2-LOCK",
       "device:D2-REX", "door:D2"])


def door_device_deleted():
    project = first_import()
    project.delete_item(project.find_device("D1-REX"))
    return [d.item_id for d in project.doors["D1"].devices]
check("delete_item takes a door's device off its door", door_device_deleted, ["AC-001", "D1-DC", "D1-LOCK"])


def saved():
    project = first_import()
    project.delete_item(project.cameras["0102"])
    copy = Project.from_dict(project.to_dict())
    return copy.removed, "removed" in first_import().to_dict()
check("removed is saved and loaded (and left out when empty)", saved, ({"camera:0102"}, False))


def added_back():
    project = first_import()
    project.delete_item(project.cameras["0102"])
    project.add_camera(Camera("0102"))
    return project.was_removed("camera", "0102")
check("adding it again by hand takes it off the list", added_back, False)


def renamed():
    project = first_import()
    project.rename_camera("0101", "0101A")
    report = importer.import_rows(project, DRAWING)
    return sorted(project.cameras), report["previously_deleted"]
check("a renamed item isn't added back under its old ID", renamed,
      (["0101A", "0102"], ["camera 0101"]))

print("\n--- re-import: previously deleted ---")


def reimport_after_delete():
    project = first_import()
    project.delete_item(project.find_device("D1-REX"))
    project.delete_item(project.cameras["0102"])
    report = importer.import_rows(project, DRAWING)
    return (report["devices_added"], report["cameras_added"], report["previously_deleted"],
            [d.item_id for d in project.doors["D1"].devices])
check("deleted items (a standard REX too) stay deleted", reimport_after_delete,
      (0, 0, ["camera 0102"], ["AC-001", "D1-DC", "D1-LOCK"]))


def deleted_door():
    project = first_import()
    project.delete_item(project.doors["D2"])
    report = importer.import_rows(project, DRAWING)
    return "D2" in project.doors, report["previously_deleted"]
check("a deleted door's devices aren't added back (nor the door)", deleted_door,
      (False, ["device AC-002 (CARD READER)"]))

print("\n--- re-import: changed on the drawing ---")
REVISED = [ac_row("D1", "IRIS READER", "001", "X9"), ac_row("D2", "CARD READER", "002"),
           cam_row("0101", "PTZ", "SW-2", "12' - 0\""), cam_row("0102")]


def changes_listed():
    project = first_import()
    report = importer.import_rows(project, REVISED)
    return report["changed"], project.find_device("AC-001").device_type, project.cameras["0101"].switch
check("listed, but not applied without update_changed", changes_listed,
      (["AC-001: type CARD READER -> IRIS READER",
        "AC-001: label X1-001 -> X9-001",
        "DOME-0101: type DOME -> PTZ", "DOME-0101: switch SW-1 -> SW-2",
        "DOME-0101: mount height 9' - 6\" -> 12' - 0\""],
       "CARD READER", "SW-1"))


def changes_applied():
    project = first_import()
    report = importer.import_rows(project, REVISED, update_changed=True)
    camera = project.cameras["0101"]
    return (project.find_device("AC-001").device_type, project.find_device("AC-001").label,
            camera.camera_type, camera.switch, camera.mount_height, report["changes_applied"],
            importer.format_report(report)[-6])
check("update_changed=True applies them (and the report says updated)", changes_applied,
      ("IRIS READER", "X9-001", "PTZ", "SW-2", "12' - 0\"", True, "Changed on the drawing (updated): 5"))


def blank_kept():
    project = first_import()
    report = importer.import_rows(project, [cam_row("0101", "", "", ""), cam_row("0102")], update_changed=True)
    return report["changed"], project.cameras["0101"].switch
check("a blank on the drawing never wipes what the app has", blank_kept, ([], "SW-1"))

print("\n--- re-import: not on this drawing ---")


def missing():
    project = first_import()
    project.add_door(Door("D9"))                                   # added by hand
    report = importer.import_rows(project, [ac_row("D1", "CARD READER", "001"), cam_row("0101")])
    return report["not_on_drawing"], sorted(project.doors)
check("listed (standard devices left out), never deleted", missing,
      (["door D2 - X1-002", "device AC-002", "door D9", "camera DOME-0102"], ["D1", "D2", "D9"]))


def camera_pages_only():
    project = first_import()
    report = importer.import_rows(project, [cam_row("0101")])
    return report["not_on_drawing"]
check("only camera pages read: doors and devices aren't listed as missing", camera_pages_only,
      ["camera DOME-0102"])
