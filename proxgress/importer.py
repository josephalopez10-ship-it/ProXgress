"""Import doors, devices and cameras from the riser schedules in a drawing set (PDF).

THE BIG PICTURE: what happens when you import, in order
    1. read_pdf_rows   opens the PDF and collects every table row that's real data
                       -> a big list of rows (each row is a list of cell strings)
    2. import_rows     goes through those rows ONE AT A TIME. For each row it:
         a. parse_row       picks out just the cells we care about -> a small dict
         b. device_item_id  builds the device's ID (e.g. "AC-017")
         c. adds a Door / Device / Camera to the project, or skips the row and says why
       ...and keeps score in a "report" dict as it goes.
    3. format_report   turns that score into lines you can print.
    clean() is a little helper used everywhere a cell is read.

    The functions are like stations on an assembly line: each does ONE job and hands
    its result to the next. That's why each can be checked on its own.

HOW THE DRAWINGS LOOK
    The riser schedule sheets are tables. pdfplumber reads each table as a list of rows,
    and each row as a list of cells (strings, or None for an empty cell):

        ["ACCESS CONTROL", "BLDG1", "MDF", "MDF.E1", "IDF2", "D101", "CARD READER", "X1", "017", ...]
         [0] system                                         [5] door  [6] type          [8] ID

    Only rows whose FIRST cell is a system name we know are data. Titles, headers and
    notes are skipped.

THE COLUMN MAP (COLUMNS, below)
    Each system has its own columns, so COLUMNS says where each field lives. It's a dict
    of dicts:  COLUMNS["ALARM"]["door"] -> 6  means "in an ALARM row, the door is cell 6".
    If a future drawing set puts columns in a different order, change the numbers here
    and nothing else.

ITEM IDs
    The same number means different things in different schedules: reader 017 and
    alarm point 017 are different devices, and alarm points restart at 001 on every
    panel board. So imported devices get IDs that can't clash:
        ACCESS CONTROL  -> "AC-017"               (reader IDs are unique on their own)
        ALARM           -> "LNL-1100-1/017"       (board, then the point on that board)
        VIDEO           -> "0017"                 (camera IDs are already unique)

READER LABELS (added by Claude, 2026-12-13)
    An ACCESS CONTROL row also has a DOOR TYPE (cell 7), e.g. "CFS31X". With the device ID
    it makes the device's label: "CFS31X" + "152" -> "CFS31X-152". A door is named after
    its card reader's label (see models.py, Door.name): "131.2 - CFS31X-152".
    Re-importing a drawing fills in labels on readers that were imported before labels
    existed (counted in report["labels_added"]); a label that's already set is left alone.

STANDARD DOOR DEVICES (added by Claude, 2026-12-13, at Joseph's request)
    Every reader door has a door contact and a lock, and a one-reader door also has a
    REX (request-to-exit), whether or not the schedule lists them:
        1 card reader                               -> door contact, lock, REX
        2 card readers, or card reader + iris       -> door contact, lock (no REX: you
                                                       badge out instead)
        anything else (no reader, rack reader only,  -> nothing added
        iris reader only)
    After the rows are imported, standard_devices_needed() says which of these each door
    is missing; a device the schedule already has counts (e.g. "DOOR/GATE CONTACT" is
    the door contact). The added ones get IDs from the door: "131.2-DC", "131.2-LOCK",
    "131.2-REX". They count in devices_added, and report["standard_added"] says how many
    there were. Every door in the project is checked, so a re-import fills in doors
    imported before this rule existed (and puts back one that was deleted).

CHECKING ROWS (added by Claude, 2026-12-19, at Joseph's request)
    Drawing sets have oddities, so every data row is checked before it's imported:
    - A row missing what's needed to make its item (no camera ID; no device ID or device
      type; an ALARM row with no panel board) is SKIPPED and listed in the report under
      "Rows skipped (missing information)", so nothing half-made gets in (an empty device
      ID used to become a device called "AC-").
    - A row whose building code (cell 1) differs from what most rows say is still
      IMPORTED, but listed under "Different building code (imported, check these)". It may
      be a typo on the drawing, or a genuine other building: a person should look.
    row_problem() and building_code() do the checking; long lists show the first 10.

RE-IMPORTING A REVISED DRAWING (added by Claude, 2026-12-19, at Joseph's request)
    When the riser schedule is revised, importing it again shows what changed BEFORE
    anything is applied (both apps import into a copy first, as a preview):
    - "Changed on the drawing": a device's type or label, or a camera's type, switch or
      mount height, that's different on the new drawing. Listed always; applied only when
      import_rows is called with update_changed=True (the preview asks).
    - "Not on this drawing": items in the project that the drawing doesn't have. Only
      listed, never deleted (the pages read may not be the whole set). The standard
      door contacts / locks / REXes are left out of this list (they're never on it).
    - "Deleted before, not added back": items you deleted (or renamed away) in the app.
      Project.removed remembers them, so a re-import no longer brings them back. That
      includes the standard devices: a REX you deleted stays deleted.

WHAT GETS SKIPPED (and reported, never silently lost)
    - rows already in the project (duplicates): so importing the same PDF twice is safe
    - devices with no door ("N/A"): power fail, tamper switches, duress buttons...
      A DOOR device's location is its door, so these need a different home. For now
      they're listed in the report.

Run the checks from the ProXgress folder:  python check_import.py
"""

import re
from collections import Counter

import pdfplumber

from proxgress.models import Camera, Device, Door

# Where each field lives in a row, per system. Indexes count from 0.
COLUMNS = {
    "ACCESS CONTROL": {"door": 5, "device_type": 6, "door_type": 7, "device_id": 8},
    "ALARM": {"board": 5, "door": 6, "device_type": 7, "device_id": 9},
    "VIDEO": {"switch": 5, "camera_type": 6, "camera_id": 7, "mount_height": 11},
}


def clean(cell):
    """Tidy one table cell into a plain string.

    pdfplumber gives None for an empty cell, and multi-line cells contain "\\n".
        clean(None)            -> ""
        clean("  D101 ")       -> "D101"
        clean("HEAD END\\nLOC") -> "HEAD END LOC"
    """
    if not cell:                                  # None or "" (an empty cell)...
        return ""                                 # ...always becomes "" so callers get a string
    return cell.replace("\n", " ").strip()        # line breaks -> spaces, then trim both ends


def parse_row(row):
    """Turn one table row into a dict of the fields we need, using COLUMNS.

    Return None for an empty row, or if its first cell (cleaned) isn't a system in COLUMNS.
    Otherwise return {"system": ..., plus one key per field in COLUMNS[system]}:
        parse_row(["ALARM", "B1", "MDF", "MDF.E1", "IDF2", "LNL-1100-1", "D101",
                   "DOOR CONTACT", "X", "004", "C", "Z-1", "2", "", ""])
        -> {"system": "ALARM", "board": "LNL-1100-1", "door": "D101",
            "device_type": "DOOR CONTACT", "device_id": "004"}
    Clean every value. If a row is too short to have a column, use "" for that field.
    Hint: loop over COLUMNS[system].items() to get each (field name, index) pair.
    """
    if not row:                                   # an empty row: nothing to read
        return None
    system = clean(row[0])                        # the first cell says which schedule: "ALARM"...
    if system not in COLUMNS:                     # a title, header or notes row, not data
        return None

    # Example, an ACCESS CONTROL row: COLUMNS["ACCESS CONTROL"] is
    #     {"door": 5, "device_type": 6, "device_id": 8}
    # so the loop runs 3 times, with (name, index) = ("door", 5), then ("device_type", 6),
    # then ("device_id", 8). Each time it copies the cell at that index into the dict.
    fields = {"system": system}                   # start the result with the system name
    for name, index in COLUMNS[system].items():
        if index < len(row):                      # does the row actually have that cell?
            fields[name] = clean(row[index])      # yes: e.g. fields["door"] = "D101"
        else:
            fields[name] = ""                     # no (row too short): leave it blank
    return fields                                 # e.g. {"system": "ACCESS CONTROL", "door": "D101",
                                                  #       "device_type": "CARD READER", "device_id": "017"}


# The devices every reader door has (see STANDARD DOOR DEVICES above):
# (ID ending, device type, a pattern that spots one the schedule already lists)
#
# The patterns are REGULAR EXPRESSIONS ("regex"), a mini-language for searching text.
# re.search(pattern, text) is True-ish when the pattern is found anywhere in text:
#     "CONTACT"                  matches "DOOR CONTACT", "DOOR/GATE CONTACT"
#     "LOCK|STRIKE"              | means OR: "MAG LOCK", "ELECTRIC STRIKE"
#     "\bREX\b|REQUEST TO EXIT"  \b is a word edge, so "REX" alone or "REX MOTION",
#                                but not a word that merely contains R-E-X
# The r in front of the quotes (a "raw string") keeps Python from treating \b as an
# escape code: the backslash reaches the regex as it is.
STANDARD_DEVICES = [
    ("DC", "DOOR CONTACT", r"CONTACT"),
    ("LOCK", "LOCK", r"LOCK|STRIKE"),
    ("REX", "REX", r"\bREX\b|REQUEST TO EXIT"),
]


def standard_devices_needed(door):
    """The (ID ending, device type) pairs door should have but doesn't, e.g.
    [("LOCK", "LOCK"), ("REX", "REX")] for a door with one card reader and a contact."""
    # Every device type on the door, in capitals so "Card Reader" and "CARD READER" match.
    types = [device.device_type.upper() for device in door.devices]
    card_readers = types.count("CARD READER")     # list.count(x): how many times x is in it
    iris_readers = types.count("IRIS READER")
    # Which standard devices this kind of door should have (by their ID endings):
    if card_readers == 1 and iris_readers == 0:   # one reader: you badge in, push the REX out
        wanted = ("DC", "LOCK", "REX")
    elif card_readers >= 2 or (card_readers >= 1 and iris_readers >= 1):   # read in AND out:
        wanted = ("DC", "LOCK")                                            # no REX
    else:                                         # no reader, rack reader, iris only: none
        return []
    # Keep each wanted one that the door DOESN'T already have. Reading the comprehension:
    #   for ending, device_type, pattern in STANDARD_DEVICES    each (DC/LOCK/REX) triple,
    #   if ending in wanted                                     that this door should have,
    #   and not any(re.search(pattern, t) for t in types)      and that no device matches
    # (unpacking: each triple's three parts go straight into three names, like a, b = 1, 2)
    return [(ending, device_type) for ending, device_type, pattern in STANDARD_DEVICES
            if ending in wanted and not any(re.search(pattern, t) for t in types)]


READER_TYPES = ("CARD READER", "IRIS READER")    # adding one of these by hand brings the extras


def is_reader(device):
    """(2026-12-19, Claude) True for a card or iris reader (any capitals)."""
    return device.device_type.upper() in READER_TYPES


def add_standard_devices(project, door):
    """(2026-12-19, Claude, at Joseph's request) Give door the standard devices it's missing
    (see standard_devices_needed), with IDs like "131.2-REX", and return the new devices.
    Used when a reader is added BY HAND (main.py's Add device, the GUI's Add item); the
    import does the same thing in its own loop. An ID that's already taken anywhere in the
    project is skipped, so this never makes a duplicate. The door's stage is re-checked."""
    taken = project.device_ids()
    added = []
    for ending, device_type in standard_devices_needed(door):
        item_id = f"{door.item_id}-{ending}"
        if item_id in taken:
            continue
        device = Device(item_id, device_type)
        door.add_device(device)
        added.append(device)
    door.sync_with_devices()
    return added


def building_code(row):
    """(2026-12-19, Claude) A data row's building code, cell 1 (e.g. "BLDG1"), or "".
    It's the same column in every system's schedule."""
    return clean(row[1]) if len(row) > 1 else ""


def row_problem(fields):
    """(2026-12-19, Claude) Why a parsed row can't be imported, or "" if it's fine.
        VIDEO with no camera ID                  -> "no camera ID"
        a device with no device ID               -> "no device ID"
        a device with no device type             -> "no device type"
        ALARM with no panel board                -> "no panel board" (its ID needs the board)
    """
    if fields["system"] == "VIDEO":
        return "" if fields["camera_id"] else "no camera ID"
    if not fields["device_id"]:
        return "no device ID"
    if not fields["device_type"]:
        return "no device type"
    if fields["system"] == "ALARM" and not fields["board"]:
        return "no panel board"
    return ""


def describe_row(fields):
    """(2026-12-19, Claude) A short description of a row for the report, from whatever it
    has: e.g. "ACCESS CONTROL, door 131.2, CARD READER"."""
    parts = [fields["system"]]
    if fields.get("door") and fields["door"] != "N/A":
        parts.append(f"door {fields['door']}")
    for key in ("device_type", "camera_type", "device_id", "camera_id"):
        if fields.get(key):
            parts.append(fields[key])
    return ", ".join(parts)


def device_label(fields):
    """An ACCESS CONTROL device's label: f"{door_type}-{device_id}", e.g. "CFS31X-152".
    "" for other systems, or when the row has no door type."""
    # .get: older row layouts (and the other systems) have no "door_type" key at all
    if fields["system"] != "ACCESS CONTROL" or not fields.get("door_type"):
        return ""
    return f"{fields['door_type']}-{fields['device_id']}"


def device_item_id(fields):
    """Build the item ID for a device from parse_row's dict (see ITEM IDs at the top).
        ACCESS CONTROL -> f"AC-{device_id}"
        ALARM          -> f"{board}/{device_id}"
    """
    if fields["system"] == "ACCESS CONTROL":
        return f"AC-{fields['device_id']}"                   # "017" -> "AC-017"
    # Otherwise it's ALARM: point numbers restart on every board, so put the board first
    return f"{fields['board']}/{fields['device_id']}"         # -> "LNL-1100-1/004"


def import_rows(project, rows, update_changed=False):
    """Add the rows' doors, devices and cameras to the project. Return a report dict:

        {"doors_added": 0, "devices_added": 0, "cameras_added": 0,
         "duplicates": [],       # item IDs that were already in the project
         "not_on_a_door": [],    # f"{item_id} {device_type}" for devices whose door is "N/A" or ""
         "ignored": 0}           # rows parse_row returned None for

    For each row (parse it first):
    - VIDEO: make a Camera(camera_id, camera_type, switch=..., mount_height=...) and add it.
    - ACCESS CONTROL / ALARM:
        1. door is "N/A" or "" -> add to not_on_a_door, move on.
           STEP 6: don't skip it any more. Add it as a LOOSE device:
               project.add_device(Device(item_id, device_type))   (no location: the schedule has none)
           then put it on the guest list, add 1 to devices_added, AND still add it to
           not_on_a_door (so the report lists which devices have no door).
           Do the duplicate check BEFORE this step now, so a repeated loose row is caught too.
        2. door not in the project yet -> add a new Door (no location: the schedule has none).
        3. add Device(item_id, device_type) to that door.
    - Any item ID already in the project (or added earlier in this import) -> add it to
      duplicates and don't add it again. Doors don't count as duplicates: many rows share a door.

    Hint: before the loop, make a SET of every item_id already in the project. Checking
    "x in a_set" is instant, and you add each new ID to the set as you go.
    """
    # The scoreboard: counts (numbers) and lists of what was skipped. Filled in as we go.
    report = {"doors_added": 0, "devices_added": 0, "cameras_added": 0,
              "duplicates": [], "not_on_a_door": [], "ignored": 0, "labels_added": 0,
              "standard_added": 0,
              "skipped_rows": [],       # (2026-12-19) rows missing what's needed, and why
              "other_building": [],     # (2026-12-19) imported, but with an unusual building code
              "changed": [],            # (2026-12-19) "AC-017: type CARD READER -> IRIS READER"
              "changes_applied": update_changed,
              "not_on_drawing": [],     # (2026-12-19) in the project, not on this drawing
              "previously_deleted": []}  # (2026-12-19) deleted in the app: not added back

    # (2026-12-19, Claude) The building code most data rows have. Counter counts how many
    # times each value appears; most_common(1) gives [(value, count)] for the top one.
    codes = Counter(building_code(row) for row in rows if parse_row(row) is not None)
    usual_building = codes.most_common(1)[0][0] if codes else ""

    # Every ID already in the project, in a SET (a list with no repeats, and instant "in" checks).
    # Think of it as a guest list: before letting an item in, check it isn't already on the list.
    seen = {item.item_id for item in project.all_items()}
    # Devices already in the project, by ID: a re-import can fill in their missing labels.
    # A DICT comprehension: like a list comprehension, but key: value pairs -> {"AC-017": <Device>, ...}
    devices_before = {item.item_id: item for item in project.all_items() if isinstance(item, Device)}
    items_before = project.all_items()            # (2026-12-19) for "Not on this drawing"
    on_drawing = {"door": set(), "device": set(), "camera": set()}   # every ID the rows name

    def compare(item, field, label, new):
        """(2026-12-19) A field that's different on the drawing: list it, and change it if
        update_changed. A blank on the drawing never wipes what the app has."""
        old = getattr(item, field)
        if new and old != new:
            report["changed"].append(f"{item.name}: {label} {old or '(blank)'} -> {new}")
            if update_changed:
                setattr(item, field, new)

    for row in rows:                              # one row = one device or camera
        fields = parse_row(row)                   # the cells we need, as a dict (or None)
        if fields is None:                        # a title/header row: count it, move on
            report["ignored"] += 1
            continue                              # continue = skip to the NEXT row

        # (2026-12-19, Claude) Check the row before making anything from it.
        problem = row_problem(fields)
        if problem:                               # can't make an item from it: skip, say why
            report["skipped_rows"].append(f"{describe_row(fields)}: {problem}")
            continue
        code = building_code(row)
        if usual_building and code != usual_building:     # imported below, but listed
            report["other_building"].append(f"{describe_row(fields)} (building {code or 'blank'}, "
                                            f"most rows say {usual_building})")

        # ---- cameras ----
        if fields["system"] == "VIDEO":
            camera_id = fields["camera_id"]
            on_drawing["camera"].add(camera_id)
            if project.was_removed("camera", camera_id):  # (2026-12-19) deleted in the app
                report["previously_deleted"].append(f"camera {camera_id}")
                continue
            if camera_id in seen:                 # already on the guest list?
                report["duplicates"].append(camera_id)
                # (2026-12-19) Already in the project: has the drawing changed it?
                camera = project.cameras.get(camera_id)
                if camera is not None:
                    compare(camera, "camera_type", "type", fields["camera_type"])
                    compare(camera, "switch", "switch", fields["switch"])
                    compare(camera, "mount_height", "mount height", fields["mount_height"])
                continue                          # don't add it twice
            project.add_camera(Camera(camera_id, fields["camera_type"],
                                      switch=fields["switch"], mount_height=fields["mount_height"]))
            seen.add(camera_id)                   # now on the guest list
            report["cameras_added"] += 1
            continue                              # camera done; the device code below is skipped

        # ---- devices (ACCESS CONTROL or ALARM); only rows that aren't VIDEO get here ----
        item_id = device_item_id(fields)          # e.g. "AC-017" or "LNL-1100-1/004"
        label = device_label(fields)              # e.g. "CFS31X-152" ("" if none)
        on_drawing["device"].add(item_id)
        if fields["door"] not in ("N/A", ""):
            on_drawing["door"].add(fields["door"])
        # (2026-12-19) Deleted in the app (the device, or its whole door): don't bring it back.
        if project.was_removed("device", item_id) or project.was_removed("door", fields["door"]):
            report["previously_deleted"].append(f"device {item_id} ({fields['device_type']})")
            continue
        if item_id in seen:                       # already imported (or a repeated row)
            report["duplicates"].append(item_id)
            # A duplicate isn't always useless: if the device was imported before labels
            # existed, this row can still give it one. (.get: None if it isn't a device,
            # e.g. a repeated row within this same import.)
            earlier = devices_before.get(item_id)
            if earlier is not None and label and not earlier.label:
                earlier.label = label             # imported before labels existed: fill it in
                report["labels_added"] += 1
            elif earlier is not None:             # (2026-12-19) has the drawing changed it?
                compare(earlier, "device_type", "type", fields["device_type"])
                compare(earlier, "label", "label", label)
            continue
        door_number = fields["door"]
        if door_number in ("N/A", ""):            # no door: no home for it yet (a door device's
            report["not_on_a_door"].append(f"{item_id} {fields['device_type']}")  # location IS its door)
            project.add_device(Device(item_id, fields["device_type"], label))
            seen.add(item_id)
            report["devices_added"] += 1
            continue
        if door_number not in project.doors:      # first time we've met this door:
            door = Door(door_number)              #   make it (the schedule gives no location)
            project.add_door(door)                #   and put it in the project
            report["doors_added"] += 1
        # The door exists now (old or brand new): put the device on it. add_device also
        # links the device to its door, so its location and door_number work.
        project.doors[door_number].add_device(Device(item_id, fields["device_type"], label))
        seen.add(item_id)                         # on the guest list, so a repeat gets caught
        report["devices_added"] += 1

    # (2026-12-13) The door contact / lock / REX every reader door has, schedule or not.
    # This runs AFTER the loop over rows, so each door already has all its schedule devices
    # (its readers might be spread over several rows, or even several pages).
    # project.doors.values(): every Door in the dict (the values, without the keys).
    for door in project.doors.values():
        for ending, device_type in standard_devices_needed(door):
            item_id = f"{door.item_id}-{ending}"          # e.g. "131.2-REX"
            if item_id in seen:                           # (an ID that's somehow taken)
                continue
            if project.was_removed("device", item_id):    # (2026-12-19) you deleted it: stays deleted
                continue
            door.add_device(Device(item_id, device_type))
            seen.add(item_id)
            report["devices_added"] += 1
            report["standard_added"] += 1
        door.sync_with_devices()          # (2026-12-13) new devices can change the door's stage

    # (2026-12-19) What the project has that this drawing doesn't (only listed, never deleted).
    # A drawing with no rows of a kind says nothing about that kind (e.g. only the camera
    # pages were read): those items aren't listed. Standard devices are never on a drawing.
    for item in items_before:
        kind = {"Door": "door", "Device": "device", "Camera": "camera"}[type(item).__name__]
        if not on_drawing[kind] or item.item_id in on_drawing[kind] or is_standard_device(item):
            continue
        report["not_on_drawing"].append(f"{type(item).__name__.lower()} {item.name}")
    return report                                 # after ALL rows: hand back the scoreboard


def is_standard_device(item):
    """(2026-12-19) True for a door contact / lock / REX the importer added itself: its ID is
    the door number plus -DC, -LOCK or -REX (see STANDARD DOOR DEVICES)."""
    return (isinstance(item, Device) and item.door is not None
            and item.item_id in {f"{item.door.item_id}-{end}" for end in ("DC", "LOCK", "REX")})


def read_pdf_rows(path, pages=None):
    """Open the PDF and return every table row whose first cell is a system in COLUMNS.

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables():
                    for row in table:
                        ...

    Keep the rows as they are (lists of cells): import_rows does the parsing.
    Skip empty rows. A missing file raises FileNotFoundError by itself: let it.

    STEP 4c: add a second parameter, pages=None.
    - pages is None  -> read every page (what it does now)
    - pages is a list of page NUMBERS as people count them, e.g. [73, 74, 75]
      -> read only those. Page 73 is pdf.pages[72] (people count from 1, lists from 0).
    - a number past the end -> raise ValueError(f"no page {n}: the PDF has {len(pdf.pages)} pages")
    Why: extract_tables is slow on floor plans (lots of lines to analyse). A 136-sheet set
    takes many minutes; just the 18 schedule sheets take about a minute or two.
    """
    rows = []                                     # every data row from every page goes here
    with pdfplumber.open(path) as pdf:            # open the PDF (closed automatically at the end)
        if pages is None:
            chosen = pdf.pages
        else:
            chosen = []
            for n in pages:
                if n > len(pdf.pages):
                    raise ValueError(f"no page {n}: the PDF has {len(pdf.pages)} pages")
                chosen.append(pdf.pages[n - 1])
        for page in chosen:
            for table in page.extract_tables():   # ...each page can have several tables...
                for row in table:                 # ...and each table has rows (lists of cells)
                    # keep it only if it isn't empty AND starts with a system we know
                    # (that throws away titles, headers and notes)
                    if row and clean(row[0]) in COLUMNS:
                        rows.append(row)          # kept as-is: import_rows parses it later

    return rows

def parse_page_range(text):
    """Turn what the user types into a sorted list of page numbers, or None for "all pages".

        parse_page_range("")                 -> None     (Enter on its own = every page)
        parse_page_range("75")               -> [75]
        parse_page_range("73-77")            -> [73, 74, 75, 76, 77]
        parse_page_range("73-75, 80, 90-91") -> [73, 74, 75, 80, 90, 91]
    Spaces anywhere are fine. No repeats, sorted.
    Anything else -> raise ValueError(f"bad page range: {text}"), including:
        letters ("abc"), a backwards range ("90-73"), or page 0.

    Hints:
    - text.split(",") gives the parts; each part is either "80" or "73-75".
    - "73-75".split("-") -> ["73", "75"]
    - int(" 73 ") works (int ignores spaces around the number), and int("abc") raises
      ValueError. Catch that and raise your own ValueError with the message above,
      so the user sees "bad page range: abc" instead of Python's wording.
    - range(73, 76) is 73, 74, 75: the end is NOT included, so add 1.
    - A set gets rid of repeats; sorted(a_set) gives a sorted list back.
    """
    if not text.strip():
        return None
    pages = set()
    try:
        for part in text.split(","):
            if "-" in part:
                start, end = part.split("-")
                start, end = int(start), int(end)
            else:
                start = end = int(part)
            if start < 1 or end < start:
                raise ValueError
            pages.update(range(start, end + 1))
    except ValueError:
        raise ValueError(f"bad page range: {text}") from None
    return sorted(pages)

def format_report(report):
    """Turn import_rows' report into lines to print:
        ["Doors added: 3", "Devices added: 7", "Cameras added: 2",
         "Duplicates skipped: 1", "Added without a door: 2"]
    Then, if there are any, one line per not_on_a_door entry, indented with 2 spaces.
    STEP 6: they're imported now, so the 5th line becomes  "Added without a door: 2"
    """
    lines = [
        f"Doors added: {report['doors_added']}",          # these three are numbers already
        f"Devices added: {report['devices_added']}",
        f"Cameras added: {report['cameras_added']}",
        f"Duplicates skipped: {len(report['duplicates'])}",           # these two are LISTS,
        f"Added without a door: {len(report['not_on_a_door'])}"      # so len() counts them
    ]
    if report.get("labels_added"):                 # only when a re-import filled some in
        lines.append(f"Reader labels filled in: {report['labels_added']}")
    if report.get("standard_added"):               # door contacts / locks / REXes (2026-12-13):
        # not on the schedule, and already counted in "Devices added", so listed right under it
        lines.insert(2, f"  of those, standard door contacts / locks / REXes: {report['standard_added']}")
    for entry in report["not_on_a_door"]:          # then list each skipped device by name,
        lines.append(f"  {entry}")                # indented so it sits under its heading
    # (2026-12-19, Claude) The row checks. .get: reports made before this have no such keys.
    for key, heading in (("skipped_rows", "Rows skipped (missing information)"),
                         ("other_building", "Different building code (imported, check these)"),
                         # (2026-12-19) re-importing a revised drawing
                         ("changed", "Changed on the drawing" + (" (updated)" if report.get("changes_applied")
                                                                 else " (not changed in the app yet)")),
                         ("not_on_drawing", "Not on this drawing (left as they are: check these)"),
                         ("previously_deleted", "Deleted before, not added back")):
        entries = report.get(key, [])
        if entries:
            lines.append(f"{heading}: {len(entries)}")
            lines += [f"  {entry}" for entry in entries[:10]]          # the first 10...
            if len(entries) > 10:
                lines.append(f"  ... and {len(entries) - 10} more")   # ...and how many more
    return lines