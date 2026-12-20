"""Reports and export: progress by type, stage breakdowns, and a CSV file for Excel.

THE BIG PICTURE
    show_report (in main.py) prints two kinds of table:

        Progress by type                     Door stages
        Type    Done  Total  Percent         Stage            Count
        Door    1     2      50.0%           Not started      0
        Device  0     2      0.0%            Rough-in         1
        Camera  1     1      100.0%          ...

    export_report (in main.py) writes every item to a .csv file. A CSV ("comma separated
    values") file is plain text that Excel, LibreOffice and Google Sheets open as a spreadsheet:

        ID,Type,Location,Door,Stage,Complete,Notes
        D101,Door,Main Lobby,,Complete,yes,
        CR-101,Device,Main Lobby,D101,Not started,no,needs a new back box

    Like ui.py, these functions take values and RETURN results. They never print or ask questions.
    main.py does that part. Same reason as before: the checks can test them.

NEW IDEA: the csv module
    Python's csv module writes rows for you, and adds quote marks when a value contains
    a comma (like "Lobby, east side"). Don't try to join values with "," yourself.

        import csv
        with open(path, "w", newline="") as f:     # newline="" stops blank lines on Windows
            writer = csv.writer(f)
            writer.writerow(["ID", "Type"])        # one list -> one line of the file
            writer.writerow(["D101", "Door"])

NEW IDEA: isinstance
    isinstance(item, Device) is True if item is a Device. It also works for subclasses:
    isinstance(door, InstallItem) is True, because a Door IS an InstallItem.

NEW IDEA: a dict as a lookup table of classes
    KINDS maps each type name to its class, so you can get that class's stage list:
        KINDS["Camera"].STAGES   -> the CAMERA_STAGES list
    It also fixes the order the report lists the types in: Door, Device, Camera.

Run the checks from the ProXgress folder:  python check_reports.py
CONFIDENTIAL: exports of real jobs go in data/exports/, which git ignores. Don't share them.
"""

import csv
from datetime import timedelta   # step 9d uses it

from rich.table import Table

from proxgress.models import Camera, Device, Door
from proxgress.storage import DATA_DIR
from proxgress.ui import item_kind

KINDS = {"Door": Door, "Device": Device, "Camera": Camera}

CSV_HEADER = ["ID", "Type", "Camera code", "Location", "Door", "Stage", "Complete",
              "Completed on", "Notes"]
# (Step 7 added a "CAD ID" column; removed 2026-12-19 with CAD IDs, at Joseph's request.)
# (2026-12-13, Claude, at Joseph's request) "Camera code" after "Type": KBO, KBW... for a
# camera, "" for anything else.
# (2026-12-19, Claude, at Joseph's request) "Completed on" after "Complete": the date it was
# completed, as 2026-12-19 (Excel and Google Sheets read that as a date), or "" if it isn't
# complete or was completed before step 9 (no date was kept then). 9 values in all.

EXPORT_DIR = DATA_DIR / "exports"     # inside data/, so git never uploads an export


def items_of_kind(items, kind):
    """Return a list of only the items of that kind ("Door", "Device" or "Camera"), in the same order.

        items_of_kind(project.all_items(), "Door")   -> [D101, D102]
    Hint: a list comprehension with an if, and item_kind() from ui.py.
    """
    return [item for item in items if item_kind(item) == kind]


def stage_counts(items, stages):
    """Return a dict: every stage name in stages -> how many of the items are at that stage.

    Every stage is in the dict, in order, even when its count is 0:
        stage_counts([door1, door2], DOOR_STAGES)
            -> {"Not started": 0, "Rough-in": 1, "Cable pulled": 0, ..., "Complete": 1}
    Hint: start with every count at 0 (a dict comprehension), then loop over the items
          and add 1 to the count for item.stage_name().
    """
    counts = {stage: 0 for stage in stages}
    for item in items:
        counts[item.stage_name()] += 1
    return counts


def kind_progress(items):
    """Return a list of tuples, one per type that HAS items, in KINDS order:
        (kind, done, total, percent)

        kind_progress(project.all_items())
            -> [("Door", 1, 2, 50.0), ("Device", 0, 2, 0.0), ("Camera", 1, 1, 100.0)]

    - done = how many of that kind are complete. total = how many of that kind there are.
    - percent = done / total * 100, rounded to 1 decimal place (like Project.progress).
    - Skip a type with no items, so you never divide by zero.
    Hint: loop over KINDS (a loop over a dict gives its keys) and use items_of_kind().
    """
    result = []
    for kind in KINDS:
        group = items_of_kind(items, kind)
        if not group:
            continue
        done = sum(item.is_complete() for item in group)
        total = len(group)
        result.append((kind, done, total, round(done / total * 100, 1)))
    return result


# ---------- step 9: dates (completed this week) ----------

def week_start(day):
    """STEP 9d. The Monday of day's week (a week runs Monday to Sunday).
        week_start(date(2026, 12, 13))   -> date(2026, 12, 7)     (a Sunday -> the Monday before)
        week_start(date(2026, 12, 7))    -> date(2026, 12, 7)     (already a Monday: itself)

    NEW IDEA: timedelta (a length of time)
        from datetime import timedelta
        timedelta(days=3)                       -> 3 days
        date(2026, 12, 13) - timedelta(days=6)  -> date(2026, 12, 7)   (date maths just works,
                                                    even across the end of a month or year)
        day.weekday()                           -> 0 for Monday, 1 for Tuesday ... 6 for Sunday

    Hint: one line. weekday() is also how many days you are PAST Monday.
    """
    return day - timedelta(days=day.weekday())


def completed_between(items, start, end):
    """STEP 9e. The items completed from start to end (both dates included), in the same order.

        completed_between(project.all_items(), date(2026, 12, 7), date(2026, 12, 13))
            -> [door 101, camera 0001]      (completed_on() between 7 and 13 Dec)

    An item with no completed_on() (None) is never included: check for None BEFORE comparing,
    because None < date(...) crashes. Python can chain comparisons:
        start <= d <= end       means       start <= d and d <= end
    Hint: a list comprehension with an if, like items_of_kind. Call completed_on() once per
    item if you can (a for loop with a variable is fine too).
    """
    return [item for item in items if (d :=item.completed_on()) and start <= item.completed_on() <= end]


def weekly_completions(items, day, weeks=8):
    """(2026-12-19, Claude, at Joseph's request) How many items were completed in each of
    the last `weeks` weeks, oldest first, ending with the week `day` is in:
        [(date(2026, 10, 26), 0), ..., (date(2026, 12, 14), 12)]    (each week's Monday, count)
    Built from week_start (9d) and completed_between (9e). The current week only counts up
    to `day`. Items completed before step 9 have no date, so they're in no week."""
    this_monday = week_start(day)
    result = []
    for back in range(weeks - 1, -1, -1):        # weeks-1, ..., 1, 0  (oldest week first)
        monday = this_monday - timedelta(days=7 * back)
        sunday = monday + timedelta(days=6)
        result.append((monday, len(completed_between(items, monday, min(sunday, day)))))
    return result


def weekly_table(items, day, weeks=8):
    """(2026-12-19, Claude) A rich Table "Completed per week" for the terminal's report:
    one row per week, with a bar of # marks (scaled so the busiest week has 30)."""
    rows = weekly_completions(items, day, weeks)
    most = max(count for monday, count in rows) or 1     # "or 1": never divide by zero
    table = Table(title="Completed per week")
    for header in ["Week of", "Done", ""]:
        table.add_column(header)
    for monday, count in rows:
        table.add_row(f"{monday.day} {monday:%b}", str(count), "#" * round(count / most * 30))
    return table


def item_row(item):
    """Return one row for the CSV file: a list of 7 strings, matching CSV_HEADER.
    (It has grown since: Camera code and Completed on were added, and the CAD ID column
    taken out again. CSV_HEADER above is the current list: 9 values.)

        ID         item.item_id
        Type       item_kind(item)
        Location   item.location
        Door       the device's door_number for a Device, "" for anything else
        Stage      item.stage_name()
        Complete   "yes" or "no"
        Notes      all the notes joined with " | "   ("" if there are none)

        item_row(reader) -> ["CR-101", "Device", "Main Lobby", "D101", "Not started", "no", ""]
    Hint: isinstance(item, Device), and " | ".join(...) works on an empty list too.
    """
    
    name = item.item_id
    type_kind = item_kind(item)
    location = item.location
    door = item.door_number if isinstance(item, Device) else ""
    stage = item.stage_name()
    complete = "yes" if item.is_complete() else "no"
    notes = " | ".join(item.notes)
    # (2026-12-13) The camera's type code (KBO, KBW...). Doors and devices have no
    # camera_type, so they get "" (the same isinstance idea as door above).
    code = item.camera_type if isinstance(item, Camera) else ""
    # (2026-12-19, Claude) completed_on() (step 9c) gives a date or None. A date becomes text
    # with isoformat(); None becomes "". Both cases in one line with "if ... else".
    done_on = item.completed_on()
    completed = done_on.isoformat() if done_on is not None else ""
    row = [name, type_kind, code, location, door, stage, complete, completed, notes]
    return row


def export_csv(items, path):
    """Write CSV_HEADER, then one item_row per item, to the file at path.
    Return how many items were written (not counting the header).
    See "NEW IDEA: the csv module" at the top of this file.
    """
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_HEADER)
        for item in items:
            writer.writerow(item_row(item))
    return len(items)


def progress_table(items):
    """Return a rich Table titled "Progress by type", with columns
    "Type", "Done", "Total", "Percent", and one row per tuple from kind_progress(items).

    Every value in add_row must be a str: str(done), and percent shown as f"{percent}%".
    """
    table = Table(title="Progress by type")
    for header in ["Type", "Done", "Total", "Percent"]:
        table.add_column(header)

    for kind, done, total, percent in kind_progress(items):
        table.add_row(kind, str(done), str(total), f"{percent}%")
    return table


def stages_table(items, kind):
    """Return a rich Table titled f"{kind} stages", with columns "Stage" and "Count".

    One row per stage of that kind, in order, using stage_counts() on just that kind's items
    and KINDS[kind].STAGES for the stage list.
    Hint: for stage, count in counts.items():
    """
    table = Table(title=f"{kind} stages")
    for header in ["Stage", "Count"]:
        table.add_column(header)
    counts = stage_counts(items_of_kind(items, kind), KINDS[kind].STAGES)
    for stage, count in counts.items():
        table.add_row(stage, str(count))
    return table