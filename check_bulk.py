"""Checks for bulk stage changes (2026-12-19, written by Claude at Joseph's request):
models.set_stage_many / undo_many and main.py's "16) Set stage for many".
Run from the ProXgress folder:   python check_bulk.py

Made-up data only; nothing is saved.
"""

import io

from rich.console import Console

import main
from proxgress import models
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


def stages(project):
    return {item.item_id: item.stage_name() for item in project.all_items()}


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


print("--- set_stage_many ---")


def cameras_complete():
    project = make_project()
    models.set_stage_many(list(project.cameras.values()), "Complete")
    return project.cameras["C-1"].stage_name(), project.cameras["C-2"].stage_name()
check("sets every item given", cameras_complete, ("Complete", "Complete"))


def door_takes_devices():
    project = make_project()
    models.set_stage_many([project.doors["L2-1"]], "Complete")
    return stages(project)["L2-1"], stages(project)["R-21"], stages(project)["X-21"], stages(project)["R-31"]
check("a door takes its devices with it (and only its own)", door_takes_devices,
      ("Complete", "Complete", "Complete", "Not started"))


def door_constrained():
    project = make_project()
    models.set_stage_many([project.doors["L2-1"]], "Constrained")
    return stages(project)["L2-1"], stages(project)["R-21"]
check("Constrained: only the door, not every device on it", door_constrained, ("Constrained", "Not started"))


def unknown():
    project = make_project()
    try:
        models.set_stage_many(list(project.cameras.values()), "Finished")
    except ValueError as e:
        return str(e), stages(project)["C-1"]
    return "no error"
check("an unknown stage -> ValueError, nothing changed", unknown, ("unknown stage: Finished", "Not started"))

print("\n--- undo_many ---")


def undone():
    project = make_project()
    project.find_device("X-21").set_stage("In progress")         # door L2-1 follows: In progress
    project.cameras["C-2"].set_stage("Constrained")
    before = stages(project)
    changed = models.set_stage_many([project.doors["L2-1"], *project.cameras.values()], "Complete")
    models.undo_many(changed)
    return stages(project) == before, stages(project)["L2-1"], stages(project)["C-2"]
check("undo puts EVERY item back exactly (doors, devices, cameras)", undone, (True, "In progress", "Constrained"))


def undo_untouched_door():
    project = make_project()
    changed = models.set_stage_many([project.doors["L3-1"]], "Complete")
    models.undo_many(changed)
    return stages(project)["L3-1"], stages(project)["R-31"]
check("undo on a door that hadn't started: back to Not started (not In progress)", undo_untouched_door,
      ("Not started", "Not started"))

print("\n--- main.py: 16) Set stage for many ---")


def menu(answers):
    project = make_project()
    result, output = run(main.set_many_stages, project, answers)
    return result, stages(project), output


check("search + kind: the Level 2 cameras only",
      lambda: (lambda r, s, o: (r, s["C-1"], s["C-2"], s["L2-1"], "1 items match" in o))(
          *menu(["level 2", "c", "4", "yes"])),
      (True, "Complete", "Not started", "Not started", True))
check("doors on Level 3, In progress (their devices too)",
      lambda: (lambda r, s, o: (r, s["L3-1"], s["R-31"], s["L2-1"]))(*menu(["level 3", "d", "2", "yes"])),
      (True, "In progress", "In progress", "Not started"))
check("not confirmed -> Cancelled, nothing changed",
      lambda: (lambda r, s, o: (r, "Cancelled." in o, set(s.values())))(*menu(["", "", "4", "no"])),
      (False, True, {"Not started"}))
check("nothing matches -> says so", lambda: (lambda r, s, o: (r, "Nothing matches." in o))(*menu(["zzz", ""])),
      (False, True))
check("a bad kind -> message, False", lambda: menu(["", "x"])[0], False)
check("a stage number out of range -> message, False",
      lambda: (lambda r, s, o: (r, "pick 1 to 4" in o))(*menu(["", "", "9"])), (False, True))
