"""ProXgress: the terminal app.   Run from the ProXgress folder:  python main.py

HOW A MENU LOOP WORKS (main_menu below is a finished example: read it first)
    while True:                  # keep showing the menu until the user quits
        show the options
        ask what they want       # input()
        if they quit:  break     # break jumps out of the loop
        otherwise do the action, then loop round and show the menu again

    Any action can go wrong (a typo'd project name, say). The storage functions RAISE
    ValueError for that, and the menu CATCHES it and prints the message, so one mistake
    doesn't crash the whole app. That's why we wrote clear error messages in storage.py.

YOUR PART (step 3a): new_project, open_project, remove_project.
    Each one is: ask a question -> call storage -> print what happened.
    STEP 3b: the action functions further down (see the box above show_items).
"""

from rich.console import Console
from rich.theme import Theme
from proxgress import backup, importer, models, photos, reports, storage, ui
from proxgress.models import Camera, Device, Door, Project

console = Console(theme=Theme({"repr.number": "bold bright_red"}))    # rich's print: console.print("[bold]text[/bold]") understands colour tags


def show_projects():
    """Print the saved projects, or a note if there are none yet."""
    names = storage.list_projects()
    if not names:
        console.print("[dim]No saved projects yet.[/dim]")
        return
    for name in names:
        console.print(f"  • {name}")


def new_project():
    """Ask for a name, create the Project, save it, then open it with project_menu(project).

    - name = input("New project name: ").strip()
    - Guard: if the name is empty, print a message and return.
    - Guard: if the name is already in storage.list_projects(), print a message and return
      (otherwise you'd overwrite an existing job!)
    - Otherwise: make the Project, save it with storage.save_project, print a "created" message,
      and then call project_menu(project).
    """
    name = input ("New project name: ").strip()
    if not name:
        console.print("[red]name cannot be blank[/red]")
        return
    if name in storage.list_projects():
        console.print(f"[red]{name} already exists[/red]")
        return
    if name in storage.NOT_PROJECTS:              # (2026-12-20, Claude) e.g. "users": the accounts file
        console.print(f"[red]{name} is a name the app uses itself: pick another[/red]")
        return
    project = Project(name)
    storage.save_project(project)
    console.print(f"[green]Created {name}.[/green]")
    project_menu(project)


def open_project():
    """Ask for a project name, load it, and open it with project_menu(project).

    storage.load_project raises ValueError if there's no such project. Catch it with
    try/except, print the message, and return. Don't let it crash the app.
    Hint:  except ValueError as e:  then  console.print(f"[red]{e}[/red]")
    """
    name = input("Project name: ").strip()
    try:
        project = storage.load_project(name)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return
    project_menu(project)


def remove_project():
    """Ask for a project name and delete it, but only after the user confirms.

    - Ask: input(f"Delete {name}? Type yes to confirm: ")
      Only delete if they typed "yes" (strip and lowercase what they typed first).
      Otherwise print "Cancelled." and return.
    - storage.delete_project raises ValueError if the project doesn't exist. Catch it
      and print it, the same way as open_project.
    """
    name = input("Project to delete: ").strip()
    if name not in storage.list_projects():
        console.print(f"[red]Project: {name} does not exist[/red]")
        return
    answer = input(f"Delete {name}? Type yes to confirm: ")
    if answer.lower().strip() != "yes":
        console.print("Cancelled.")
        return
    try:
        storage.delete_project(name)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return
    console.print(f"[green]Deleted {name}.[/green]")


# ---------------------------------------------------------------------------------------------
# STEP 3b: INSIDE A PROJECT
#
# Every action below takes the open project, asks its questions with input(), and then
#     RETURNS True   if it changed the project   (so project_menu knows to save)
#     RETURNS False  if nothing changed          (bad input, cancelled, or it only displayed)
# None of them save or call storage. project_menu does the saving in ONE place, so you
# can't forget it in one action. That also lets check_menu.py test them without touching data/.
#
# Errors: Project, InstallItem and ui.find_item already RAISE ValueError with clear messages
# ("door D101 already exists", "D101 is already complete", "nothing called X9"...).
# Catch them with  except ValueError as e:  print e in red, and return False.
#
# Check them with:  python check_menu.py   (it types the answers for you)
# ---------------------------------------------------------------------------------------------

def status_line(project):
    """The coloured progress line: green bar, red project name, green counts.

    The ui functions return PLAIN text (so checks and exports get clean text);
    the colour tags are added here, where it gets printed.
    """
    bar = ui.progress_bar(project.progress())
    filled = bar.count("█")
    summary = ui.project_summary(project)          # "NAME: 2 of 5 complete (40.0%)"
    rest = summary[len(project.name) + 2:]         # "2 of 5 complete (40.0%)"
    return (f"[bright_green]{bar[:filled]}[/bright_green][green]{bar[filled:]}[/green]  "
            f"[bold bright_red]{project.name}:[/bold bright_red] [bright_green]{rest}[/bright_green]")


def show_items(project):
    """Print every item as a table (ui.items_table), then the progress bar and the summary
    on one line underneath. Use the project's name as the table title. Return False.
    """
    console.print(ui.items_table(project.all_items(), title=f"[bold bright_red]{project.name}[/bold bright_red]"))
    console.print(status_line(project), highlight=False)
    return False


def add_door(project):
    """Ask "Door number: " then "Location: ", add the Door to the project, return True.

    - Guard: empty door number -> print a message, return False.
    - project.add_door raises ValueError if the number is taken: catch it, print e, return False.

    (Step 7 added a "CAD ID (optional)" question; removed 2026-12-19 with CAD IDs.)
    """
    number = input("Door number: ").strip()
    location = input("Location: ").strip()
    if not number:
        console.print("[red]Door number can't be empty[/red]")
        return False
    try:
        project.add_door(Door(number, location))   # create a door and add it to the project in 1 line
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    return True


def add_camera(project):
    """Ask "Camera ID: ", "Camera type: ", "Location: ", add the Camera, return True.

    Same pattern as add_door: guard the empty ID, catch the ValueError from project.add_camera.
    """
    camera_id = input("Camera ID: ").strip()
    camera_type = input("Camera Type: ").strip()
    location = input("Location: ").strip()
    if not camera_id:
        console.print("[red]Camera ID can't be empty[/red]")
        return False
    try:
        project.add_camera(Camera(camera_id, camera_type, location))
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    return True


def add_device(project):
    """Add a device to an existing door. Return True if added.

    1. Ask "Door number: ". If it isn't a key in project.doors, print f"no door {number}"
       and return False.
    2. Ask "Device ID: " then "Device type: ". Guard an empty ID (print, return False).
    3. Make the Device (just ID and type) and add it to the door. add_device links it, so its
       location and door number come from the door automatically (step 3d).

    STEP 6: a LOOSE device (no door):
    - Change the first question to "Door number (Enter for none): ".
    - Only check project.doors when a number WAS typed (blank is allowed now).
    - After the ID and type questions (and the empty-ID guard), if there's no door number:
      ask "Location: ", set the device's location, and project.add_device(device).
      add_device raises ValueError for a taken ID: catch, print e, return False.
      Otherwise return True.
    - With a door number, it works exactly as before.
    """
    number = input("Door number (Enter for none): ").strip()
    if number and number not in project.doors:
        console.print(f"[red] no door {number}[/red]")
        return False
    device_id = input("Device ID: ").strip()
    device_type = input("Device type: ").strip()
    if not device_id:
        console.print("[red]Device ID can't be empty[/red]")
        return False
    device = Device(device_id, device_type)
    if not number:                                   # no door: a loose device
        device.location = input("Location: ").strip()
        try:
            project.add_device(device)               # raises ValueError if the ID is taken
        except ValueError as e:
            console.print(f"[red]{e}[/red]")
            return False
        return True
    # (2026-12-19, Claude) add_door_device checks the ID against EVERY device in the project
    # (before, a device on another door could share it) and syncs the door's stage.
    try:
        project.add_door_device(number, device)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    # (2026-12-19, Claude) A reader added by hand gets the door contact / lock / REX too,
    # the same rule as the import (importer.add_standard_devices). Any other device: nothing.
    extra = importer.add_standard_devices(project, project.doors[number]) if importer.is_reader(device) else []
    if extra:
        console.print("Also added: " + ", ".join(f"{d.item_id} ({d.device_type})" for d in extra))
    return True


def advance_item(project):
    """Ask "ID: ", move that item on one stage, print its new stage, return True.

    ui.find_item raises ValueError for an unknown ID, and item.advance() raises ValueError
    if it's already complete. One try/except can catch both.
    """
    item_id = input("ID: ").strip()
    try:
        item = ui.find_item(project, item_id)
        item.advance()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    console.print(f"{item.item_id} -> {item.stage_name()}")
    return True


def add_note(project):
    """Ask "ID: " then "Note: ", add the note to that item, return True.

    - Unknown ID: catch, print e, return False.
    - Guard: empty note -> print a message, return False.
    """
    item_id = input("ID: ").strip()
    try:
        item = ui.find_item(project, item_id)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    note = input("Note: ").strip()
    if not note:
        console.print("[red]Note can't be empty[/red]")
        return False
    item.add_note(note)
    return True


def search_items(project):
    """Ask "Search for: ", then print a table of the matches (title: f"Search: {text}").

    If there are no matches, print "no matches" instead of an empty table.
    It only displays, so it always returns False.
    """
    text = input("Search for: ").strip()
    results = project.search(text)
    if not results:
        console.print("no matches")
    else:
        console.print(ui.items_table(results, title=f"Search: {text}"))
    return False


def ask_reason():
    """(2026-12-19, Claude, at Joseph's request) Ask WHY something is Constrained: a numbered
    list of models.CONSTRAINT_REASONS, then a few optional words. Returns the reason text,
    e.g. "Waiting on another trade: drywall", or None for a bad number (nothing is changed)."""
    for number, reason in enumerate(models.CONSTRAINT_REASONS, start=1):
        console.print(f" {number}) {reason}")
    try:
        choice = int(input("Why is it constrained? Reason number: "))
    except ValueError:
        console.print("[red]type a number[/red]")
        return None
    if choice < 1 or choice > len(models.CONSTRAINT_REASONS):
        console.print(f"[red]pick 1 to {len(models.CONSTRAINT_REASONS)}[/red]")
        return None
    detail = input("More detail (Enter for none): ")
    return models.with_detail(models.CONSTRAINT_REASONS[choice - 1], detail)


def set_item_stage(project):
    """Ask "ID: ", show that item's stages as a numbered list, ask "Stage number: ", set it.

    Print the list starting at 1, one per line, like:   1) Not started
        Hint: enumerate(item.STAGES, start=1)
    The user types a number, but item.STAGES counts from 0: so number 1 is item.STAGES[0].
    - int("abc") raises ValueError, so the same except can catch a non-number.
    - Guard: number below 1 or above len(item.STAGES) -> print a message, return False.
    Return True once the stage is set.
    """
    item_id = input("ID: ").strip()
    try:
        item = ui.find_item(project, item_id)
        for number, stage in enumerate(item.STAGES, start=1):
            console.print(f" {number}) {stage}")
        choice = int(input("Stage number: "))
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    if choice < 1 or choice > len(item.STAGES):
        console.print(f"[red]pick 1 to {len(item.STAGES)}[/red]")
        return False
    stage = item.STAGES[choice - 1]             # subtract 1 from choice since our list index starts at 0
    if stage == "Constrained":                  # (2026-12-19) say why
        reason = ask_reason()
        if reason is None:
            return False
        item.constrain(reason)
    else:
        item.set_stage(stage)
    return True


def delete_item(project):
    """Ask "ID: ", confirm with f"Delete {item_id}? Type yes to confirm: ", then delete it.

    How to delete depends on what kind of item it is (use isinstance):
        Door   -> project.delete_door(...)     (its devices go with it)
        Camera -> project.delete_camera(...)
        Device -> remove it from its door's devices list:
                  project.doors[device.door_number].devices.remove(device)
                  STEP 6: a LOOSE device (item.door is None) -> project.delete_device(...)
    Unknown ID: catch, print e, return False. Not confirmed: print "Cancelled.", return False.
    """
    item_id = input("ID: ").strip()
    try:
        item = ui.find_item(project, item_id)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    answer = input(f"Delete {item.item_id}? Type yes to confirm: ").strip()
    if answer.lower() != "yes":
        console.print("Cancelled.")
        return False
    # (2026-12-19, Claude) Project.delete_item does the if/elif for every kind, and remembers
    # the ID so a re-import doesn't bring it back.
    gone = photos.item_photos(item)          # (2026-12-19) its photos (a door's devices' too)
    project.delete_item(item)
    for entry in gone:                       # the files go too; backups keep their copies
        photos.delete_photo(project.name, entry["file"])
    return True


def view_item(project):
    """Ask "ID: ", then print everything about that item. Return False (it only displays).

    - Unknown ID: catch, print e, return False.
    - Print each line from item.details() (the method you write in models.py).
    - Then the notes, numbered from 1, like:
          Notes:
            1. Needs a ladder
            2. Waiting on the electrician
      or "Notes: none" if there aren't any.
    """
    item_id = input("ID: ").strip()
    try:
        item = ui.find_item(project, item_id)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    for line in item.details():
        console.print(line)
    if not item.notes:
        console.print("Notes: none")
    else:
        console.print("Notes:")
        for number, note in enumerate(item.notes, start=1):
            console.print(f" {number}. {note}")
    # (2026-12-19, Claude, at Joseph's request) The dates from step 9: when it was completed,
    # and its stage changes, newest first (the same list the GUI's panel shows).
    done_on = item.completed_on()
    if done_on is not None:
        by = item.completed_by()                           # (2026-12-19)
        console.print(f"Completed on: {done_on.isoformat()}" + (f" by {by}" if by else ""))
    if item.history:
        console.print("History:")
        for entry in reversed(item.history[-5:]):          # the last 5, newest first
            who = models.entry_who(entry)                  # (2026-12-19) who, if recorded
            console.print(f"  {entry[0]}  {entry[1]}" + (f"  ({who})" if who else ""))
    else:
        console.print("History: no dated stage changes yet")
    return False


def edit_item(project):
    """Fix a typo'd location or ID. Ask "ID: ", find the item, then ask two questions where
    pressing Enter on its own KEEPS the current value:

        new_location = input(f"Location [{item.location}]: ").strip()
        new_id       = input(f"ID [{item.item_id}]: ").strip()

    - Step 3d: a Device's location comes from its door, so for a Device DON'T ask the
      location question at all (ask only the ID). Use isinstance to skip it.
      STEP 6: skip it only for a Device that's ON a door. A loose device (item.door is None)
      has its own location, so DO ask.
    - (Step 7 asked doors a CAD ID question here; removed 2026-12-19 with CAD IDs.)
    - If new_location isn't empty: change item.location.
    - If new_id isn't empty and isn't the same as item.item_id, rename it (use isinstance):
          Door   -> project.rename_door(old, new)     (keeps project.doors in step)
          Camera -> project.rename_camera(old, new)
          Device -> just change item.item_id  (devices live in a list, not a dict)
                    STEP 6: a LOOSE device lives in project.devices, a dict, so it needs
                    project.rename_device(old, new), like a camera.
      rename_door/rename_camera raise ValueError if the new ID is taken: catch, print e,
      return False.
      (2026-12-19, Claude) Any device, loose or on a door, now goes through
      project.rename_device, which checks the new ID against every device. And the rename
      now happens BEFORE the location change, so a refused rename changes nothing.
    - Return True if anything changed, False if both answers were empty.
      Hint: start with  changed = False  and set it to True as you make each change.
    """
    item_id = input("ID: ").strip()

    try:
        item = ui.find_item(project, item_id)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    
    new_location = ""

    if not (isinstance(item, Device) and item.door is not None):
        new_location = input(f"Location [{item.location}]: ").strip()

    new_id = input(f"ID [{item.item_id}]: ").strip()
    changed = False

    # (2026-12-19, Claude) The rename comes FIRST: it's the only step that can be refused.
    # Before, the location was changed first, so a refused rename (taken ID) returned
    # False but left the new location on the item, to be saved by the next change.
    # gui.py's edit_item_in_project does it in this order too.
    if new_id and new_id != item.item_id:
        try:
            if isinstance(item, Door):
                project.rename_door(item.item_id, new_id)
            elif isinstance(item, Camera):
                project.rename_camera(item.item_id, new_id)
            else:                                  # (2026-12-19, Claude) any device, loose or on
                project.rename_device(item.item_id, new_id)   # a door: rename_device checks them all
        except ValueError as e:
            console.print(f"[red]{e}[/red]")
            return False
        changed = True

    if new_location:
        item.location = new_location
        changed = True

    return changed

def import_pdf(project):
    """Import doors, devices and cameras from a drawing PDF, with a PREVIEW before anything changes.

    1. Ask "PDF file: ". Strip spaces AND quote marks from both ends: dragging a file into
       the terminal pastes its path wrapped in quotes.  Hint: .strip().strip("'\"")
    2. Ask "Schedule pages (e.g. 73-90, Enter for all): " and turn it into a list with
       importer.parse_page_range.
    3. Read the rows with importer.read_pdf_rows(path, pages). It can take a minute or two,
       so show a spinner while it works:
           with console.status("Reading the PDF..."):
               rows = ...
    4. Steps 2 and 3 can raise FileNotFoundError (no such file) or ValueError (bad page
       range, page past the end). Catch both in one except:  except (FileNotFoundError, ValueError) as e:
       print e, return False.
    5. PREVIEW: import into a COPY of the project, so the real one isn't touched yet:
           preview = Project.from_dict(project.to_dict())
       Run importer.import_rows on the copy and print each line of importer.format_report.
    6. If the preview adds nothing (no doors, devices or cameras): print "Nothing new to import."
       and return False. Don't ask to confirm.
    7. Ask "Import these? Type yes to confirm: ". Not "yes" -> print "Cancelled.", return False.
    8. Run importer.import_rows on the REAL project, print "Imported.", return True
       (project_menu saves it).
    """
    path = input("PDF file: ").strip().strip("'\"")
    try:
        pages = importer.parse_page_range(input("Schedule pages (e.g. 73-90, Enter for all): "))
        with console.status("Reading the PDF..."):
            rows = importer.read_pdf_rows(path, pages)
    except (FileNotFoundError, ValueError) as e:
        console.print(f"[red]{e}[/red]")
        return False
    preview = Project.from_dict(project.to_dict())
    report = importer.import_rows(preview, rows)
    for line in importer.format_report(report):
        console.print(line)

    # (2026-12-13, Claude) labels_added: a re-import that only fills in reader labels still counts
    # (2026-12-19) a revised drawing may only change details: that counts too
    changed = len(report["changed"])
    if report["doors_added"] + report["devices_added"] + report["cameras_added"] + report["labels_added"] + changed == 0:  # the + are adding all of these together since they are all integers
        console.print("Nothing new to import.")
        return False
    answer = input(f"Import {path}? Type yes to confirm: ").strip()
    if answer.lower() != "yes":
        console.print("Cancelled.")
        return False
    update = False
    if changed:                                   # (2026-12-19, Claude) re-importing a revised drawing
        update = input(f"Also update the {changed} changed details from the drawing? Type yes to update: "
                       ).strip().lower() == "yes"

    importer.import_rows(project, rows, update_changed=update)
    console.print("[green]Imported.[/green]")
    return True


def show_report(project):
    """Print the "Progress by type" table, then a stages table for each type that has items.
    Return False (nothing changed, so nothing to save).

    - Guard: no items at all -> print "Nothing to report yet." and return False.
    - Print reports.progress_table(items).
    - Then for each tuple in reports.kind_progress(items), print reports.stages_table(items, kind).
      Hint: you only need the kind from each tuple:  for kind, done, total, percent in ...:
    """
    items = project.all_items()
    if not items:
        console.print("Nothing to report yet.")
        return False
    console.print(reports.progress_table(items))
    for kind, done, total, percent in reports.kind_progress(items):
        console.print(reports.stages_table(items, kind))
    # (2026-12-19, Claude) Completions per week, from the step 9 dates.
    console.print(reports.weekly_table(items, models.today()))
    # (2026-12-19, Claude, at Joseph's request) Why things are constrained, and empty doors.
    reasons = reports.constraint_counts(items)
    if reasons:
        console.print("Constrained by:")
        for reason, count in reasons:
            console.print(f"  {count:>4}  {reason}")
    empty = reports.empty_doors(items)
    if empty:
        console.print(f"[yellow]Doors with no devices ({len(empty)}): "
                      + ", ".join(door.item_id for door in empty) + "[/yellow]")
    # (2026-12-19, Claude, at Joseph's request) Cameras by switch closet.
    closets = reports.closet_progress(items)
    if len(closets) > 1:
        console.print("Cameras by switch closet:")
        for closet, done, total, percent, constrained in closets:
            extra = f"  ({constrained} constrained)" if constrained else ""
            console.print(f"  {closet:<20} {done:>4} of {total:<4} {percent:>5.1f}%{extra}")
    return False


def export_report(project, weekly=False):
    """Export every item to an Excel report (.xlsx; was CSV until 2026-12-19) in reports.EXPORT_DIR. Return False (the project didn't change).

    1. Guard: no items -> print "Nothing to export yet." and return False.
    2. Ask f"File name (Enter for {project.name}): ". Strip it. Blank -> use project.name.
       If it doesn't end with ".xlsx", add ".xlsx" to the end.
    3. Make the folder:  reports.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
       (parents=True also makes data/ if it's missing.) Then  path = reports.EXPORT_DIR / name
    4. If path.exists(): ask f"{path.name} already exists. Type yes to replace it: "
       Anything but yes -> print "Cancelled." and return False.
    5. count = reports.export_xlsx(project.all_items(), path, project.name)
       Print f"[green]Exported {count} items to {path}[/green]" and return False.
    (2026-12-19, Claude) weekly=True: the weekly report instead (see weekly_report), named
    "<project> week <monday>" unless another name is typed.
    """
    items = project.all_items()
    if not items:
        console.print("Nothing to export yet.")
        return False
    default = weekly_file_stem(project.name) if weekly else project.name
    name = input(f"File name (Enter for {default}): ").strip() or default
    # (2026-12-19, Claude) The report is an Excel file now (coloured stage cells): .xlsx,
    # and an old ".csv" typed out of habit is swapped for it.
    name = name.removesuffix(".csv")
    if not name.endswith(".xlsx"):
        name = f"{name}.xlsx"
    reports.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = reports.EXPORT_DIR/name
    if path.exists():
        replace = input(f"{path.name} already exists. Type yes to replace it: ")
        if replace.lower() != "yes":
            console.print("Cancelled.")
            return False
    if weekly:
        count = reports.export_weekly_xlsx(items, path, project.name, models.today())
        console.print(f"[green] Weekly report ({count} completed this week) saved to {path}[/green]")
        return False
    count = reports.export_xlsx(items, path, project.name)
    console.print(f"[green] Exported {count} items to {path}[/green]")
    return False


def weekly_file_stem(project_name):
    """(2026-12-19) The weekly report's file name to start with: "PHX53 week 2026-12-14"
    (the Monday of this week)."""
    return f"{project_name} week {reports.week_start(models.today()).isoformat()}"


def weekly_report(project):
    """(2026-12-19, Claude, at Joseph's request) 17) Weekly report: an Excel file for the GC
    with what was completed this week, what's newly constrained, and what's still open.
    The same questions as 14) Export report."""
    return export_report(project, weekly=True)

def move_device(project):
    """(2026-12-19, Claude, at Joseph's request) Move a device to another door, or make it
    loose (Enter for no door). Return True if it moved. Project.move_device does the work and
    raises ValueError for anything wrong: print it and return False, like the other actions."""
    device_id = input("Device ID: ").strip()
    device = project.find_device(device_id)
    if device is None:
        console.print(f"[red]no device {device_id}[/red]")
        return False
    now = f"door {device.door.name}" if device.door is not None else "loose"
    console.print(f"{device_id} ({device.device_type}) is {now}.")
    number = input("Move to door number (Enter for no door): ").strip()
    try:
        project.move_device(device_id, number)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return False
    console.print(f"Moved {device_id} to " + (f"door {project.doors[number].name}." if number else "no door (loose)."))
    return True


def set_many_stages(project):
    """(2026-12-19, Claude, at Joseph's request) Set the stage of many items at once.
    Ask a search ("level 2", "dome", Enter for everything) and which kind (doors, devices,
    cameras, or all), show how many match, ask the stage, and ask to confirm with yes.
    models.set_stage_many does the work: a door takes its devices with it (except to
    Constrained). Return True if anything was set."""
    text = input("Search (Enter for everything): ").strip()
    kinds = {"d": Door, "v": Device, "c": Camera}
    kind = input("Only d) doors, v) devices, c) cameras (Enter for all): ").strip().lower()
    if kind and kind not in kinds:
        console.print("[red]pick d, v, c, or Enter for all[/red]")
        return False
    items = [item for item in project.search(text) if not kind or isinstance(item, kinds[kind])]
    if not items:
        console.print("Nothing matches.")
        return False
    console.print(f"{len(items)} items match, e.g. " + ", ".join(item.name for item in items[:5])
                  + (" ..." if len(items) > 5 else ""))
    for number, stage in enumerate(models.STAGES, start=1):
        console.print(f" {number}) {stage}")
    try:
        choice = int(input("Stage number: "))
    except ValueError:
        console.print("[red]type a number[/red]")
        return False
    if choice < 1 or choice > len(models.STAGES):
        console.print(f"[red]pick 1 to {len(models.STAGES)}[/red]")
        return False
    stage = models.STAGES[choice - 1]
    reason = ""
    if stage == "Constrained":                  # (2026-12-19) say why, once for all of them
        reason = ask_reason()
        if reason is None:
            return False
    if input(f"Set all {len(items)} to {stage}? Type yes to confirm: ").strip().lower() != "yes":
        console.print("Cancelled.")
        return False
    models.set_stage_many(items, stage, reason)
    console.print(f"Set {len(items)} items to {stage}.")
    return True


# A dict of FUNCTIONS: the values are the functions themselves (no brackets, so not called yet).
#     ACTIONS["2"]           -> the add_door function
#     ACTIONS["2"](project)  -> calls add_door(project)
# This replaces a long if/elif chain like main_menu's: to add a menu option, add one line here.
ACTIONS = {
    "1": show_items,
    "2": add_door,
    "3": add_device,
    "4": add_camera,
    "5": advance_item,
    "6": set_item_stage,
    "7": add_note,
    "8": search_items,
    "9": delete_item,
    "10": view_item,
    "11": edit_item,
    "12": import_pdf,
    "13": show_report,
    "14": export_report,
    "15": move_device,             # (2026-12-19, Claude)
    "16": set_many_stages,         # (2026-12-19, Claude)
    "17": weekly_report,           # (2026-12-19, Claude)
}


MENU = ("[bright_red]1[/bright_red]) Show items  [bright_red]2[/bright_red]) Add door  [bright_red]3[/bright_red]) Add device  [bright_red]4[/bright_red]) Add camera  [bright_red]5[/bright_red]) Advance stage  [bright_red]6[/bright_red]) Set stage\n"
        "[bright_red]7[/bright_red]) Add note  [bright_red]8[/bright_red]) Search  [bright_red]9[/bright_red]) Delete item  [bright_red]10[/bright_red]) View item  [bright_red]11[/bright_red]) Edit item  [bright_red]12[/bright_red]) Import PDF\n"
        "[bright_red]13[/bright_red]) Report  [bright_red]14[/bright_red]) Export report  [bright_red]15[/bright_red]) Move device\n"
        "[bright_red]16[/bright_red]) Set stage for many  [bright_red]17[/bright_red]) Weekly report  b) Back")


def project_menu(project):
    """The loop inside a project. Finished example: it calls your action functions."""
    while True:
        console.print("\n" + status_line(project), highlight=False)
        console.print(MENU)

        choice = ui.parse_menu_choice(input("> "), list(ACTIONS) + ["b"])

        if choice is None:
            console.print("[red]Pick a number from the menu, or b to go back.[/red]")
        elif choice == "b":
            break
        else:
            changed = ACTIONS[choice](project)    # look up the function, then call it
            if changed:                           # autosave: only when something changed
                storage.save_project(project)
                console.print("[bright_green]saved[/bright_green]")


def main_menu():
    """The top-level loop. Finished example: read it before writing your functions."""
    while True:
        console.print("\n[bold][black]Pro[bright_red]X[/bright_red]gress[/black][/bold]", style="bold on bright_white")
        console.print("\n[bold dark_red]Saved projects:[bold /dark_red]")
        show_projects()
        console.print("[bright_red]1[/bright_red]) Open project   [bright_red]2[/bright_red]) New project   [bright_red]3[/bright_red]) Delete project   q) Quit")

        choice = ui.parse_menu_choice(input("> "), ["1", "2", "3", "q"])

        if choice is None:                     # guard: they typed something that isn't on the menu
            console.print("[red]Please pick 1, 2, 3 or q.[/red]")
        elif choice == "q":
            console.print("Bye!")
            break                              # leave the while loop, so main_menu ends
        elif choice == "1":
            open_project()
        elif choice == "2":
            new_project()
        elif choice == "3":
            remove_project()


if __name__ == "__main__":
    # (Step 10, Claude) The daily backup (see proxgress/backup.py). Here, not in main_menu,
    # so check_menu.py never makes one.
    message = backup.auto_backup()
    if message:
        console.print(f"[dim]{message}[/dim]")
    try:
        main_menu()
    except (KeyboardInterrupt, EOFError):     # Ctrl+C / Ctrl+D quits cleanly instead of a traceback
        console.print("\nBye!")
