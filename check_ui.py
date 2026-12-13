"""Checks for proxgress/ui.py.   Run from the ProXgress folder:  python check_ui.py

Uses made-up data only.
"""

import io

from rich.console import Console
from rich.table import Table

from proxgress import ui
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


def make_project():
    """A small made-up project: 2 doors (one with 2 devices) and 1 camera = 5 items."""
    project = Project("PHX-TEST")
    door1 = Door("D101", "Main Lobby")
    door1.add_device(Device("CR-101", "Card reader"))
    door1.add_device(Device("DC-101", "Door contact"))
    door2 = Door("D102", "Server Room")
    project.add_door(door1)
    project.add_door(door2)
    project.add_camera(Camera("CAM-01", "Dome", "Parking Lot"))
    door1.set_stage("Complete")
    project.cameras["CAM-01"].set_stage("Complete")
    door2.advance()                      # D102 -> In progress
    return project


def table_text(table):
    """Draw a rich table into a string instead of the screen, so we can look inside it."""
    buffer = io.StringIO()
    Console(file=buffer, width=120).print(table)
    return buffer.getvalue()


print("--- parse_menu_choice ---")
options = ["1", "2", "3", "q"]
check("plain choice", lambda: ui.parse_menu_choice("2", options), "2")
check("spaces stripped", lambda: ui.parse_menu_choice("  3 ", options), "3")
check("uppercase allowed", lambda: ui.parse_menu_choice("Q", options), "q")
check("not an option -> None", lambda: ui.parse_menu_choice("7", options), None)
check("empty -> None", lambda: ui.parse_menu_choice("", options), None)

print("\n--- item_kind ---")
check("Door", lambda: ui.item_kind(Door("D1")), "Door")
check("Device", lambda: ui.item_kind(Device("CR-1", "Card reader")), "Device")
check("Camera", lambda: ui.item_kind(Camera("CAM-1")), "Camera")

print("\n--- find_item ---")
project = make_project()
check("finds a door", lambda: ui.find_item(project, "D102").location, "Server Room")
check("finds a device inside a door", lambda: ui.find_item(project, "DC-101").device_type, "Door contact")
check("finds a camera", lambda: ui.find_item(project, "CAM-01").camera_type, "Dome")
check("ignores case", lambda: ui.find_item(project, "cr-101").item_id, "CR-101")
check("returns the real object (not a copy)",
      lambda: ui.find_item(project, "D101") is project.doors["D101"], True)
check_raises("nothing matches", lambda: ui.find_item(project, "X999"),
             ValueError, "nothing called X999")

print("\n--- progress_bar ---")
check("0%", lambda: ui.progress_bar(0), "░" * 20)
check("100%", lambda: ui.progress_bar(100), "█" * 20)
check("50%", lambda: ui.progress_bar(50), "█" * 10 + "░" * 10)
check("33.3% rounds to 7 filled", lambda: ui.progress_bar(33.3), "█" * 7 + "░" * 13)
check("custom width", lambda: ui.progress_bar(40, width=10), "████░░░░░░")
check("always the full width", lambda: len(ui.progress_bar(66.7)), 20)

print("\n--- project_summary ---")
check("2 of 5 complete", lambda: ui.project_summary(make_project()), "PHX-TEST: 2 of 5 complete (40.0%)")
check("empty project", lambda: ui.project_summary(Project("EMPTY")), "EMPTY: 0 of 0 complete (0.0%)")

print("\n--- items_table ---")
items = make_project().all_items()
check("returns a rich Table", lambda: isinstance(ui.items_table(items), Table), True)
check("column headers", lambda: [c.header for c in ui.items_table(items).columns],
      ["ID", "Type", "Location", "Stage"])
check("one row per item", lambda: ui.items_table(items).row_count, 5)
check("uses the title", lambda: ui.items_table(items, title="Doors").title, "Doors")
check("shows each item's stage", lambda: all(word in table_text(ui.items_table(items))
                                             for word in ["In progress", "Complete", "Not started"]), True)
check("shows type and location", lambda: all(word in table_text(ui.items_table(items))
                                             for word in ["Device", "Server Room", "DC-101"]), True)
check("empty list -> table with no rows", lambda: ui.items_table([]).row_count, 0)
