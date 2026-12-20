"""Checks for the weekly report (2026-12-19, written by Claude at Joseph's request):
reports.weekly_rows / newly_constrained / export_weekly_xlsx, and main.py's "17) Weekly report".
Run from the ProXgress folder:   python check_weekly.py

Made-up data only; files go in a temporary folder that's deleted at the end.
"""

import io
import shutil
import tempfile
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from rich.console import Console

import main
from proxgress import models, reports
from proxgress.models import Camera, Device, Door, Project

REAL_TODAY = models.today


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


def on(day, action):
    """Do action as if it were day (so the history gets that date)."""
    models.today = lambda: day
    action()


def make_project():
    """Saturday 19 Dec 2026 is "today"; the week started Monday 14 Dec.
    Completed: CAM 0001 on 9 Dec (last week), CAM 0002 on 15 Dec, RDR-1 on 16 Dec.
    Constrained: REX board device on 17 Dec (drywall), CAM 0003 on 18 Dec (no power),
    CAM 0004 on 10 Dec (last week, still constrained: not new)."""
    p = Project("WEEK")
    for number in ["101", "102"]:
        p.add_door(Door(number))
    p.add_door_device("101", Device("RDR-1", "CARD READER"))
    p.add_door_device("102", Device("LNL-1/004", "REX"))
    for i in range(1, 6):
        p.add_camera(Camera(f"{i:04}", "KBO"))
    on(date(2026, 12, 9), lambda: p.cameras["0001"].set_stage("Complete"))
    on(date(2026, 12, 15), lambda: p.cameras["0002"].set_stage("Complete"))
    on(date(2026, 12, 16), lambda: p.find_device("RDR-1").set_stage("Complete"))
    on(date(2026, 12, 17), lambda: p.find_device("LNL-1/004").constrain("Waiting on another trade: drywall"))
    on(date(2026, 12, 18), lambda: p.cameras["0003"].constrain("No power"))
    on(date(2026, 12, 10), lambda: p.cameras["0004"].constrain("No access"))
    models.today = lambda: date(2026, 12, 19)
    return p


TEMP = Path(tempfile.mkdtemp())
reports.EXPORT_DIR = TEMP / "exports"
SAT = date(2026, 12, 19)
try:
    print("--- weekly_rows ---")
    rows = lambda: reports.weekly_rows(make_project().all_items(), SAT)
    check("the week starts on Monday", lambda: rows()["start"], date(2026, 12, 14))
    check("completed this week, oldest first (door 101 followed its reader)", lambda: rows()["completed"],
          [["KBO-0002", "Camera", "", "2026-12-15", ""], ["101", "Door", "", "2026-12-16", ""],
           ["RDR-1", "CARD READER", "101", "2026-12-16", ""]])
    check("newly constrained: this week only, board left out, door not counted twice",
          lambda: rows()["constrained"],
          [["004", "REX", "102", "Waiting on another trade: drywall", "2026-12-17", ""],
           ["KBO-0003", "Camera", "", "No power", "2026-12-18", ""]])
    check("still open per kind", lambda: rows()["open"],
          [["Doors", 0, 0, 1, 1, 2, 0.5], ["Devices", 0, 0, 1, 1, 2, 0.5], ["Cameras", 1, 0, 2, 2, 5, 0.4]])

    print("\n--- export_weekly_xlsx ---")
    PATH = TEMP / "week.xlsx"

    def written():
        count = reports.export_weekly_xlsx(make_project().all_items(), PATH, "WEEK", SAT)
        ws = load_workbook(PATH)["This week"]
        column_a = [row[0] for row in ws.iter_rows(values_only=True)]
        return count, ws.title, column_a[1], [text for text in column_a if text and "(" in str(text)
                                                and "week" in str(text)]
    check("one tab, the dates, and the section titles with counts", written,
          (3, "This week", "Weekly report: Mon 14 Dec to Sat 19 Dec 2026",
           ["Completed this week (3)", "Newly constrained this week (2)"]))

    def quiet_week():
        project = Project("QUIET")
        project.add_camera(Camera("0001"))
        reports.export_weekly_xlsx(project.all_items(), PATH, "QUIET", SAT)
        column_a = [row[0] for row in load_workbook(PATH)["This week"].iter_rows(values_only=True)]
        return "Nothing completed yet this week." in column_a, "Nothing new is constrained this week." in column_a
    check("a quiet week says so", quiet_week, (True, True))

    print("\n--- main.py: 17) Weekly report ---")

    def terminal():
        answers = [""]
        main.input = lambda prompt="": answers.pop(0)
        buffer = io.StringIO()
        main.console = Console(file=buffer, width=200)
        result = main.weekly_report(make_project())
        path = reports.EXPORT_DIR / "WEEK week 2026-12-14.xlsx"
        return result, path.exists(), "Weekly report (3 completed this week)" in buffer.getvalue()
    check("Enter -> 'WEEK week 2026-12-14.xlsx', says how many", terminal, (False, True, True))
    check("in the menu as 17", lambda: (main.ACTIONS.get("17"), "17[/bright_red]) Weekly report" in main.MENU),
          (main.weekly_report, True))
finally:
    models.today = REAL_TODAY
    shutil.rmtree(TEMP)
