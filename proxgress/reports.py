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
from datetime import date, timedelta   # step 9d uses timedelta; the weekly report, date

from openpyxl import Workbook                       # the Excel report (2026-12-19)
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from rich.table import Table

from proxgress import models    # models.today(): through the module, so the checks can fake it
from proxgress.models import CONSTRAINT_REASONS, Camera, Device, Door, reason_group
from proxgress.theme import CHARCOAL, IN_PROGRESS, INK, STAGE_COLORS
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

def own_constraint(item):
    """(2026-12-19) True if item is Constrained in its OWN right. A door that is only
    Constrained because one of its devices is doesn't count again: the device is counted."""
    if not item.is_constrained():
        return False
    if isinstance(item, Door) and not item.constraint:
        return not any(device.is_constrained() for device in item.devices)
    return True


def constraint_counts(items):
    """(2026-12-19, Claude, at Joseph's request) How many items are blocked by each reason,
    most first: [("No power", 12), ("Waiting on another trade", 5), ...]. Reasons with
    nothing blocked are left out. Ties keep the order of CONSTRAINT_REASONS.
    reason_group (models.py) puts "Waiting on another trade: drywall" with its reason."""
    counts = {}
    for item in items:
        if own_constraint(item):
            group = reason_group(item.constraint)
            counts[group] = counts.get(group, 0) + 1
    order = CONSTRAINT_REASONS + ["No reason given"]
    # sorted by (-count, place in the list): the minus makes bigger counts come first
    return sorted(counts.items(), key=lambda pair: (-pair[1], order.index(pair[0])))


def empty_doors(items):
    """(2026-12-19) Doors with no devices (all moved or deleted, or never had any). Their
    stage can't follow devices any more, so the app points them out."""
    return [door for door in items_of_kind(items, "Door") if not door.devices]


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

# ---------------------------------------------------------------------------------------
# THE EXCEL REPORT (2026-12-19, Claude, at Joseph's request)
#
# A CSV file is plain text: it can't hold colours. So Export now writes an Excel file
# (.xlsx) with the openpyxl package. Excel, LibreOffice and Google Sheets all open it.
#
#     All items every door with its stage, its devices (and theirs) under it, then loose
#               devices, then cameras. The file opens on this tab. (Added at Joseph's request.)
#     Summary   the project, the date, progress per type, and how many of each stage
#     Doors     Door | Reader label | Location | Devices | Stage | Completed on | Photos | Notes
#     Devices   Door | Device | Type | Label | Location | Stage | Completed on | Photos | Notes
#     Cameras   Camera | Code | Location | Switch | Mount height | Stage | Completed on | Photos | Notes
#
# Easier to read than the CSV: one tab per kind with only the columns that kind uses, the
# Stage CELL filled with the app's stage colour, a dark header row that stays put while you
# scroll (freeze panes), a filter arrow on every header, columns sized to fit, light stripes
# on every other row, and printing set to landscape, one page wide.
# The panel board is left out of alarm device IDs: "LNL-1100-1/017" shows as "017" (the
# Door column says where it is). Inside the app the full ID stays, so IDs stay unique.
#
# openpyxl words: a Workbook is the file, a worksheet (ws) is one tab, ws.append(list) adds a
# row under the last one, and ws.cell(row, column) is one cell (both counted from 1).
# A cell's .fill is its background, .font its text style, .alignment where the text sits.
# ---------------------------------------------------------------------------------------

HEADER_FILL = PatternFill("solid", fgColor=INK.lstrip("#"))   # openpyxl wants "121315", no #
HEADER_FONT = Font(bold=True, color="FFFFFF")
STRIPE_FILL = PatternFill("solid", fgColor="F2F3F5")           # every other row, very light grey
THIN = Side(style="thin", color="D0D3D8")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def report_device_id(device):
    """The device ID for the report, without the panel board in front:
        "LNL-1100-1/017" -> "017"        "RDR-2" -> "RDR-2" (no / in it: unchanged)
    split("/") cuts at every /, and [-1] is the last piece."""
    return device.item_id.split("/")[-1]


def report_blocked_by(item):
    """Why it's Constrained, for the report: blocked_by(), but a door that follows its device
    names the device without its panel board, like report_device_id:
        "LNL-1100-1/017: No power" -> "017: No power"      "No access" -> "No access" """
    text = item.blocked_by()
    if isinstance(item, Door) and not item.constraint and ": " in text:
        device_id, reason = text.split(": ", 1)
        return f"{device_id.split('/')[-1]}: {reason}"
    return text


def stage_fill(stage):
    """The background for a Stage cell: the same colour the app uses for that stage."""
    return PatternFill("solid", fgColor=STAGE_COLORS[stage].lstrip("#"))


def stage_font(stage):
    """White text reads well on green, grey and purple; on amber dark text is easier."""
    return Font(bold=True, color="121315" if STAGE_COLORS[stage] == IN_PROGRESS else "FFFFFF")


def date_text(item):
    done_on = item.completed_on()
    return done_on.isoformat() if done_on is not None else ""


def photo_count(item):
    """(2026-12-19) How many photos, for the Photos column: blank when there are none."""
    return len(item.photos) or ""


def door_rows(items):
    return [[door.item_id, door.reader_label(), door.location, len(door.devices),
             door.stage_name(), report_blocked_by(door), date_text(door), photo_count(door),
             " | ".join(door.notes)]
            for door in items_of_kind(items, "Door")]


def device_rows(items):
    return [[device.door_number, report_device_id(device), device.device_type, device.label,
             device.location, device.stage_name(), report_blocked_by(device), date_text(device),
             photo_count(device), " | ".join(device.notes)]
            for device in items_of_kind(items, "Device")]


def camera_rows(items):
    return [[camera.name, camera.camera_type, camera.location, camera.switch, camera.mount_height,
             camera.stage_name(), report_blocked_by(camera), date_text(camera), photo_count(camera),
             " | ".join(camera.notes)]
            for camera in items_of_kind(items, "Camera")]


# (2026-12-19) "Constrained by" after Stage: why it's blocked (blank when it isn't).
# (2026-12-19) "Photos": how many photos the item has (the pictures stay in the app).
SHEETS = [  # (tab name, header, function that makes the rows)
    ("Doors", ["Door", "Reader label", "Location", "Devices", "Stage", "Constrained by", "Completed on",
               "Photos", "Notes"], door_rows),
    ("Devices", ["Door", "Device", "Type", "Label", "Location", "Stage", "Constrained by", "Completed on",
                 "Photos", "Notes"], device_rows),
    ("Cameras", ["Camera", "Code", "Location", "Switch", "Mount height", "Stage", "Constrained by",
                 "Completed on", "Photos", "Notes"], camera_rows),
]


def style_header(ws, row, columns):
    for col in range(1, columns + 1):
        cell = ws.cell(row, col)
        cell.fill, cell.font, cell.border = HEADER_FILL, HEADER_FONT, BOX
        cell.alignment = Alignment(horizontal="center", vertical="center")


def fit_columns(ws, widest=45):
    """Make each column as wide as its longest value (but no wider than `widest`)."""
    for col_cells in ws.columns:
        longest = max(len(str(cell.value)) if cell.value is not None else 0 for cell in col_cells)
        ws.column_dimensions[get_column_letter(col_cells[0].column)].width = min(longest + 3, widest)


def set_printing(ws):
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0    # 1 page wide, as long as needed
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"                                   # the header on every page


def fill_item_sheet(ws, header, rows):
    """One tab of items: header, rows, stripes, coloured Stage cells, frozen header, filters."""
    ws.append(header)
    style_header(ws, 1, len(header))
    stage_col = header.index("Stage") + 1                         # +1: openpyxl counts from 1
    notes_col = header.index("Notes") + 1
    for number, values in enumerate(rows, start=2):
        ws.append(values)
        for col in range(1, len(header) + 1):
            cell = ws.cell(number, col)
            cell.border = BOX
            cell.alignment = Alignment(vertical="top", wrap_text=(col == notes_col))
            if number % 2 == 1:                                   # every other row
                cell.fill = STRIPE_FILL
        stage = ws.cell(number, stage_col)
        stage.fill, stage.font = stage_fill(stage.value), stage_font(stage.value)
        stage.alignment = Alignment(horizontal="center", vertical="top")
    fit_columns(ws)
    ws.column_dimensions[get_column_letter(stage_col)].width = 15
    ws.freeze_panes = "A2"                                        # row 1 stays while you scroll
    ws.auto_filter.ref = ws.dimensions                            # filter arrows on the header
    set_printing(ws)


# (2026-12-19, Claude, at Joseph's request) CAMERAS BY SWITCH CLOSET.
# A camera's switch name has three parts joined by "-":  ABC12-XX12.34.A1-A1ABC123
# The MIDDLE part names the telecom closet the switch is in, so cameras can be grouped by
# it, the "progress by area" the drawings don't otherwise give. (Door numbers don't mean
# a place on this job, so doors aren't grouped.)
NO_CLOSET = "(no switch)"


def camera_closet(camera):
    """The closet part of a camera's switch name, or NO_CLOSET if it doesn't have 3 parts.
        switch "ABC12-XX12.34.A1-A1ABC123"  -> "XX12.34.A1"
        switch "" or "SW1"                  -> "(no switch)"
    Splits on the first and LAST "-", so a closet code containing "-" stays whole."""
    parts = camera.switch.strip().split("-")
    if len(parts) < 3:
        return NO_CLOSET
    return "-".join(parts[1:-1])


def closet_progress(items):
    """[(closet, done, total, percent, constrained), ...] for the cameras in items, one per
    closet, sorted by closet name (NO_CLOSET last). [] when there are no cameras."""
    groups = {}
    for camera in items_of_kind(items, "Camera"):
        groups.setdefault(camera_closet(camera), []).append(camera)
    rows = []
    for closet in sorted(groups, key=lambda name: (name == NO_CLOSET, name)):
        cameras = groups[closet]
        done = sum(1 for camera in cameras if camera.is_complete())
        constrained = sum(1 for camera in cameras if camera.is_constrained())
        rows.append((closet, done, len(cameras), round(100 * done / len(cameras), 1), constrained))
    return rows


def fill_summary(ws, items, title):
    ws.append([title])
    ws["A1"].font = Font(bold=True, size=16)
    ws.append([f"Progress report, {models.today():%a %d %b %Y}"])
    ws["A2"].font = Font(italic=True, color=CHARCOAL.lstrip("#"))
    ws.append([])

    ws.append(["Type", "Complete", "Total", "Percent"])
    style_header(ws, ws.max_row, 4)
    for kind, done, total, percent in kind_progress(items):
        ws.append([kind + "s", done, total, percent / 100])        # 0.5 shows as 50% below
        row = ws.max_row
        ws.cell(row, 4).number_format = "0%"
        for col in range(1, 5):
            ws.cell(row, col).border = BOX
    ws.append([])

    kinds = list(KINDS)                                           # Door, Device, Camera
    ws.append(["Stage"] + [kind + "s" for kind in kinds])
    style_header(ws, ws.max_row, len(kinds) + 1)
    counts = {kind: stage_counts(items_of_kind(items, kind), KINDS[kind].STAGES) for kind in kinds}
    for stage in KINDS["Door"].STAGES:
        ws.append([stage] + [counts[kind].get(stage, 0) for kind in kinds])
        row = ws.max_row
        for col in range(1, len(kinds) + 2):
            ws.cell(row, col).border = BOX
        ws.cell(row, 1).fill, ws.cell(row, 1).font = stage_fill(stage), stage_font(stage)

    # (2026-12-19) Why things are constrained, most first, and doors with no devices.
    reasons = constraint_counts(items)
    if reasons:
        ws.append([])
        ws.append(["Constrained by", "Items"])
        style_header(ws, ws.max_row, 2)
        for reason, count in reasons:
            ws.append([reason, count])
            for col in (1, 2):
                ws.cell(ws.max_row, col).border = BOX
            ws.cell(ws.max_row, 1).fill = stage_fill("Constrained")
            ws.cell(ws.max_row, 1).font = stage_font("Constrained")
    empty = empty_doors(items)
    if empty:
        ws.append([])
        ws.append([f"Doors with no devices ({len(empty)}): their stage can't follow devices"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        ws.append([", ".join(door.item_id for door in empty)])
        ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=False)
    closets = closet_progress(items)                              # (2026-12-19)
    if len(closets) > 1:                                          # one group says nothing
        ws.append([])
        ws.append(["Cameras by switch closet", "Complete", "Total", "Percent", "Constrained"])
        style_header(ws, ws.max_row, 5)
        for closet, done, total, percent, constrained in closets:
            ws.append([closet, done, total, percent / 100, constrained])
            ws.cell(ws.max_row, 4).number_format = "0%"
            for col in range(1, 6):
                ws.cell(ws.max_row, col).border = BOX
    for letter, width in zip("ABCDE", [28, 12, 12, 12, 13]):
        ws.column_dimensions[letter].width = width


ALL_HEADER = ["Item", "Type", "Location", "Stage", "Constrained by", "Completed on", "Photos", "Notes"]
SECTION_FILL = PatternFill("solid", fgColor=CHARCOAL.lstrip("#"))   # "Doors and their devices"
DOOR_FILL = PatternFill("solid", fgColor="E4E6EA")                  # a door's row, a bit darker


def all_rows(items):
    """(2026-12-19, Claude, at Joseph's request: "I still want to see doors and their stage,
    devices and their stages, cameras and their stages") The rows of the All items tab, in
    the order you'd walk the job. Each row is (what kind of row, [values]):

        ("section", ["Doors and their devices"])
        ("door",    ["101 - CFS31X-101", "Door, 3 devices", "Room 101", "In progress", "", "", "", ""])
        ("device",  ["    RDR-101", "CARD READER", "Room 101", "Complete", "", "2026-12-19", 2, ""])
        ...
        ("section", ["Loose devices"]),   then ("device", ...) rows
        ("section", ["Cameras"]),         then ("camera", ...) rows

    The kind says how fill_all_sheet styles the row. A section only appears if it has items.
    """
    def values(item, name, kind_text):
        return [name, kind_text, item.location, item.stage_name(), report_blocked_by(item), date_text(item),
                photo_count(item), " | ".join(item.notes)]

    rows = []
    doors = items_of_kind(items, "Door")
    if doors:
        rows.append(("section", ["Doors and their devices"]))
        for door in doors:
            count = len(door.devices)
            rows.append(("door", values(door, door.name, f"Door, {count} device{'s' if count != 1 else ''}")))
            for device in door.devices:
                # 4 spaces in front: the device sits under its door. (Excel's own indent
                # setting is ignored by LibreOffice, spaces work everywhere.)
                rows.append(("device", values(device, "    " + report_device_id(device), device.device_type)))
    loose = [device for device in items_of_kind(items, "Device") if device.door is None]
    if loose:
        rows.append(("section", ["Loose devices"]))
        rows += [("device", values(device, report_device_id(device), device.device_type)) for device in loose]
    cameras = items_of_kind(items, "Camera")
    if cameras:
        rows.append(("section", ["Cameras"]))
        rows += [("camera", values(camera, camera.name, "Camera")) for camera in cameras]
    return rows


def fill_all_sheet(ws, rows):
    """The All items tab: section rows in charcoal, door rows bold on light grey, a door's
    devices under it, and every Stage cell in its stage colour."""
    ws.append(ALL_HEADER)
    style_header(ws, 1, len(ALL_HEADER))
    columns = len(ALL_HEADER)
    stage_col = ALL_HEADER.index("Stage") + 1
    for number, (kind, values) in enumerate(rows, start=2):
        ws.append(values)
        if kind == "section":
            ws.merge_cells(start_row=number, start_column=1, end_row=number, end_column=columns)
            cell = ws.cell(number, 1)
            cell.fill, cell.font = SECTION_FILL, Font(bold=True, color="FFFFFF", size=12)
            continue                                   # a section row has no stage
        for col in range(1, columns + 1):
            cell = ws.cell(number, col)
            cell.border = BOX
            cell.alignment = Alignment(vertical="top", wrap_text=(col == columns))
            if kind == "door":
                cell.fill, cell.font = DOOR_FILL, Font(bold=True)
        stage = ws.cell(number, stage_col)
        stage.fill, stage.font = stage_fill(stage.value), stage_font(stage.value)
        stage.alignment = Alignment(horizontal="center", vertical="top")
    fit_columns(ws)
    ws.column_dimensions[get_column_letter(stage_col)].width = 15
    ws.freeze_panes = "A2"
    set_printing(ws)


def export_xlsx(items, path, title="ProXgress"):
    """Write the Excel report (see THE EXCEL REPORT above) to path. Return how many items.
    A tab is only made for a kind the project has (a cameras-only job gets no Doors tab).
    The file opens on All items (every door with its devices, then cameras, with stages)."""
    wb = Workbook()
    fill_all_sheet(wb.active, all_rows(items))
    wb.active.title = "All items"
    fill_summary(wb.create_sheet("Summary"), items, title)
    for name, header, make_rows in SHEETS:
        rows = make_rows(items)
        if rows:
            fill_item_sheet(wb.create_sheet(name), header, rows)
    wb.save(path)
    return len(items)


# ---------------------------------------------------------------------------------------
# THE WEEKLY REPORT (2026-12-19, Claude, at Joseph's request)
#
# One tab, "This week", for the GC or PM: what changed since Monday.
#     Completed this week (12)        every item completed Monday..today, with the date
#                                     and who completed it (2026-12-19)
#     ...by person                    how many each person completed (only if names exist)
#     Newly constrained this week (3) items Constrained now, that went Constrained this week
#     Still open                      how many of each kind are Not started / In progress /
#                                     Constrained, and progress so far
# The week is Monday to `day` (today), the same as the dashboard's "Completed this week".
# ---------------------------------------------------------------------------------------

def report_name(item):
    """How an item is named in the reports: a door by its name, a device by its ID without
    the panel board (indented under nothing here, so no spaces), a camera by its name."""
    return report_device_id(item) if isinstance(item, Device) else item.name


def report_type(item):
    """Door / the device's type / Camera."""
    return item.device_type if isinstance(item, Device) else item_kind(item)


def constrained_since(item):
    """The date item last went Constrained (from its history), or None if it isn't
    Constrained or the change has no date (before step 9)."""
    if not item.is_constrained() or not item.history or item.history[-1][1] != "Constrained":
        return None
    return date.fromisoformat(item.history[-1][0])


def newly_constrained(items, start, end):
    """Items Constrained now that went Constrained between start and end (both included).
    A door that only follows its device isn't listed: the device is (see own_constraint)."""
    return [item for item in items if own_constraint(item)
            and constrained_since(item) is not None and start <= constrained_since(item) <= end]


def section(ws, title, columns):
    """A charcoal title row across the table, like the All items sections."""
    ws.append([title])
    row = ws.max_row
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=columns)
    ws.cell(row, 1).fill, ws.cell(row, 1).font = SECTION_FILL, Font(bold=True, color="FFFFFF", size=12)


def table_rows(ws, header, rows, stage_col=None):
    """A header row, then the rows, boxed; the Stage column (1-based) in stage colours."""
    ws.append(header)
    style_header(ws, ws.max_row, len(header))
    for values in rows:
        ws.append(values)
        row = ws.max_row
        for col in range(1, len(header) + 1):
            ws.cell(row, col).border = BOX
            ws.cell(row, col).alignment = Alignment(vertical="top")
        if stage_col:
            cell = ws.cell(row, stage_col)
            cell.fill, cell.font = stage_fill(cell.value), stage_font(cell.value)
            cell.alignment = Alignment(horizontal="center", vertical="top")


def weekly_rows(items, day):
    """What the weekly report shows, as plain lists (the checks read these):
        {"start": monday, "completed": [[name, type, door, date, by], ...],
         "constrained": [[name, type, door, reason, since, by], ...],
         "open": [[kind + "s", not started, in progress, constrained, done, total, percent], ...],
         "by_person": [[name, how many completed], ...]}
    (2026-12-19) "by" is who made the change ("" if not recorded). by_person counts this
    week's completions per name, most first; a door that followed its last device counts
    too (it's one more thing completed). Empty when no names were recorded."""
    start = week_start(day)
    door_of = lambda item: item.door_number if isinstance(item, Device) else ""
    completed = sorted(completed_between(items, start, day), key=lambda item: item.completed_on())
    still_open = []
    for kind, done, total, percent in kind_progress(items):
        counts = stage_counts(items_of_kind(items, kind), KINDS[kind].STAGES)
        still_open.append([kind + "s", counts["Not started"], counts["In progress"], counts["Constrained"],
                           done, total, percent / 100])
    return {
        "start": start,
        "completed": [[report_name(item), report_type(item), door_of(item), item.completed_on().isoformat(),
                       item.completed_by()]
                      for item in completed],
        "constrained": [[report_name(item), report_type(item), door_of(item), report_blocked_by(item) or
                         "no reason given", constrained_since(item).isoformat(), models.entry_who(item.history[-1])]
                        for item in newly_constrained(items, start, day)],
        "open": still_open,
        "by_person": people_counts(completed),
    }


def people_counts(items):
    """(2026-12-19) [[name, how many completed], ...], most first, then A-Z. Items with no
    recorded name are left out."""
    counts = {}
    for item in items:
        who = item.completed_by()
        if who:
            counts[who] = counts.get(who, 0) + 1
    return [[who, n] for who, n in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))]


def export_weekly_xlsx(items, path, title="ProXgress", day=None):
    """Write the weekly report (see THE WEEKLY REPORT above) to path. Return how many items
    were completed this week. day: the last day of the week to report (today by default)."""
    day = day or models.today()
    data = weekly_rows(items, day)
    wb = Workbook()
    ws = wb.active
    ws.title = "This week"
    ws.append([title])
    ws["A1"].font = Font(bold=True, size=16)
    ws.append([f"Weekly report: {data['start']:%a %d %b} to {day:%a %d %b %Y}"])
    ws["A2"].font = Font(italic=True, color=CHARCOAL.lstrip("#"))
    columns = 7
    ws.append([])

    section(ws, f"Completed this week ({len(data['completed'])})", columns)
    if data["completed"]:
        table_rows(ws, ["Item", "Type", "Door", "Completed on", "Who"], data["completed"])
    else:
        ws.append(["Nothing completed yet this week."])
    ws.append([])

    if data["by_person"]:                                   # (2026-12-19) who did what
        section(ws, "Completed this week, by person", columns)
        table_rows(ws, ["Person", "Completed"], data["by_person"])
        ws.append([])

    section(ws, f"Newly constrained this week ({len(data['constrained'])})", columns)
    if data["constrained"]:
        table_rows(ws, ["Item", "Type", "Door", "Constrained by", "Since", "Who"], data["constrained"])
    else:
        ws.append(["Nothing new is constrained this week."])
    ws.append([])

    section(ws, "Still open", columns)
    table_rows(ws, ["Type", "Not started", "In progress", "Constrained", "Complete", "Total", "Percent"],
               data["open"])
    for row in ws.iter_rows(min_row=ws.max_row - len(data["open"]) + 1, min_col=7, max_col=7):
        row[0].number_format = "0%"
    header_row = ws.max_row - len(data["open"])            # colour the three stage headers
    for col, stage in ((2, "Not started"), (3, "In progress"), (4, "Constrained"), (5, "Complete")):
        ws.cell(header_row, col).fill, ws.cell(header_row, col).font = stage_fill(stage), stage_font(stage)
    reasons = constraint_counts(items)
    if reasons:
        ws.append([])
        section(ws, "All constrained items, by reason", columns)
        table_rows(ws, ["Constrained by", "Items"], [list(pair) for pair in reasons])

    for letter, width in zip("ABCDEFG", [30, 22, 12, 34, 12, 10, 10]):
        ws.column_dimensions[letter].width = width
    set_printing(ws)
    ws.print_title_rows = None                              # no repeating header: it has sections
    wb.save(path)
    return len(data["completed"])
