"""Checks for reasons on Constrained items (2026-12-19, written by Claude at Joseph's request):
models.constrain / blocked_by / restore_stage / reason_group / with_detail, saving and loading
the reason, set_stage_many with a reason (and its Undo), reports.constraint_counts and
empty_doors, and main.py's "16) Set stage for many" asking why.
Run from the ProXgress folder:   python check_reasons.py

Made-up data only; nothing is saved.
"""

import io

from rich.console import Console

import main
from proxgress import models, reports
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


def make_project():
    """Door L2-1 (Level 2) with a reader and a REX; door L3-1 (Level 3) with a reader;
    cameras C-1 (Level 2) and C-2 (Level 3)."""
    project = Project("BULK")
    for number, level in (("L2-1", "Level 2"), ("L3-1", "Level 3")):
        project.add_door(Door(number, level))
    project.add_door_device("L2-1", Device("R-21", "CARD READER"))
    project.add_door_device("L2-1", Device("X-21", "REX"))
    project.add_door_device("L3-1", Device("R-31", "CARD READER"))
    project.add_camera(Camera("C-1", "DOME", "Level 2"))
    project.add_camera(Camera("C-2", "DOME", "Level 3"))
    return project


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

print("--- reason_group and with_detail ---")
check("a picked reason", lambda: models.reason_group("No power"), "No power")
check("a reason with detail", lambda: models.reason_group("Waiting on another trade: drywall"),
      "Waiting on another trade")
check("typed words that aren't a reason -> Other", lambda: models.reason_group("lift broken"), "Other")
check("blank -> No reason given", lambda: models.reason_group(""), "No reason given")
check("with_detail adds the words", lambda: models.with_detail("No access", "  locked room "),
      "No access: locked room")
check("with_detail, no words", lambda: models.with_detail("No access", "  "), "No access")

print("\n--- constrain, blocked_by, clearing ---")


def constrained_camera():
    camera = Camera("C-9")
    camera.constrain("No power")
    return camera.stage_name(), camera.constraint, camera.blocked_by()
check("constrain sets the stage and the reason", constrained_camera, ("Constrained", "No power", "No power"))


def cleared():
    camera = Camera("C-9")
    camera.constrain("No power")
    camera.advance()                      # Constrained -> In progress
    return camera.stage_name(), camera.constraint, camera.blocked_by()
check("leaving Constrained clears the reason", cleared, ("In progress", "", ""))


def door_from_device():
    project = make_project()
    project.find_device("X-21").constrain("Wrong or missing part")
    door = project.doors["L2-1"]
    return door.stage_name(), door.constraint, door.blocked_by()
check("a door Constrained by its device shows the device's reason", door_from_device,
      ("Constrained", "", "X-21: Wrong or missing part"))


def door_own_reason():
    project = make_project()
    project.doors["L3-1"].constrain("No access")
    return project.doors["L3-1"].blocked_by(), project.find_device("R-31").stage_name()
check("a door's own reason wins; its devices aren't touched", door_own_reason, ("No access", "Not started"))


def restored():
    camera = Camera("C-9")
    camera.constrain("No power")
    old = camera.stage, camera.constraint
    camera.set_stage("Complete")
    camera.restore_stage(*old)
    return camera.stage_name(), camera.constraint
check("restore_stage brings back the stage AND the reason", restored, ("Constrained", "No power"))

print("\n--- saving and loading ---")


def round_trip():
    project = make_project()
    project.cameras["C-1"].constrain("Waiting on the client: picking a colour")
    copy = Project.from_dict(project.to_dict())
    return copy.cameras["C-1"].constraint, copy.cameras["C-1"].stage_name()
check("the reason is saved and loaded", round_trip, ("Waiting on the client: picking a colour", "Constrained"))
check("no reason -> no 'constraint' key (old files look the same)",
      lambda: "constraint" in Camera("C-1").to_dict(), False)


def old_file():
    data = Camera("C-1").to_dict()
    data["stage"] = "Constrained"         # saved before reasons existed
    return Camera.from_dict(data).constraint, "Constrained by: no reason given" in Camera.from_dict(data).details()
check("an old Constrained item loads with no reason", old_file, ("", True))

print("\n--- set_stage_many with a reason, and Undo ---")


def bulk_reason():
    project = make_project()
    changed = models.set_stage_many(list(project.cameras.values()), "Constrained", "No power")
    after = [(c.stage_name(), c.constraint) for c in project.cameras.values()]
    models.undo_many(changed)
    return after, [(c.stage_name(), c.constraint) for c in project.cameras.values()]
check("every item gets the reason; Undo clears it", bulk_reason,
      ([("Constrained", "No power")] * 2, [("Not started", "")] * 2))


def bulk_undo_keeps_old_reason():
    project = make_project()
    camera = project.cameras["C-1"]
    camera.constrain("No access")
    changed = models.set_stage_many([camera], "Complete")
    models.undo_many(changed)
    return camera.stage_name(), camera.constraint
check("Undo of Complete brings back the old reason", bulk_undo_keeps_old_reason, ("Constrained", "No access"))

print("\n--- reports: constraint_counts and empty_doors ---")


def counts():
    project = make_project()
    project.find_device("R-21").constrain("No power")       # door L2-1 follows: not counted again
    project.find_device("R-31").constrain("No power: panel off")
    project.cameras["C-1"].constrain("No access")
    project.add_door(Door("L9-1"))
    project.doors["L9-1"].constrain("")                      # set by hand, no reason
    return reports.constraint_counts(project.all_items())
check("counted by reason, most first; a door that follows its device isn't counted twice", counts,
      [("No power", 2), ("No access", 1), ("No reason given", 1)])
check("nothing constrained -> []", lambda: reports.constraint_counts(make_project().all_items()), [])


def empty():
    project = make_project()
    project.add_door(Door("L4-1"))
    project.move_device("R-31", "L2-1")                      # L3-1 is now empty too
    return [door.item_id for door in reports.empty_doors(project.all_items())]
check("doors with no devices", empty, ["L3-1", "L4-1"])

print("\n--- main.py: set many to Constrained asks why ---")


def many_constrained():
    project = make_project()
    result, output = run(main.set_many_stages, project, ["", "c", "3", "6", "", "yes"])
    return result, [(c.stage_name(), c.constraint) for c in project.cameras.values()]
check("16 -> Constrained -> reason 6 -> both cameras", many_constrained,
      (True, [("Constrained", "Waiting on the client")] * 2))


def many_bad_reason():
    project = make_project()
    result, output = run(main.set_many_stages, project, ["", "c", "3", "x"])
    return result, [c.stage_name() for c in project.cameras.values()]
check("a bad reason number -> nothing changed", many_bad_reason, (False, ["Not started"] * 2))


def terminal_report():
    project = make_project()
    project.cameras["C-1"].constrain("No power")
    project.add_door(Door("L9-1"))
    result, output = run(main.show_report, project, [])
    return result, "Constrained by:" in output, "1  No power" in output, "Doors with no devices (1): L9-1" in output
check("13) Report: reasons and empty doors at the end", terminal_report, (False, True, True, True))
