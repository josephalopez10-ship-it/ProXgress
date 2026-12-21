"""ProXgress desktop app (step 8). Run from the ProXgress folder:   python gui.py

THE BIG PICTURE
    main.py (the terminal app) runs TOP TO BOTTOM: ask a question, wait, answer, repeat.
    A GUI is EVENT-DRIVEN: it draws the screen, then waits. When you click something, Flet
    calls the function you attached to it (its "handler"), e.g.

        ft.IconButton(icon=ft.Icons.DARK_MODE, on_click=self.toggle_theme)

    No brackets after self.toggle_theme: you're handing Flet the method, not calling it.
    Flet calls it later, on each click, passing an event object (e) describing the click.

    Every handler follows the same three steps:
        1. change some data         (self.project, page.theme_mode, ...)
        2. change some controls     (a button's icon, the content area, ...)
        3. self.page.update()       (send the changes to the screen; until then nothing redraws)

HOW THIS FILE IS LAID OUT
    One class, ProXgressApp. It keeps the app's state on self (the page, the open project),
    so every handler can reach it. The layout:

        +-----------+------------------------------------------+
        | ProXgress |                                          |
        | Projects  |   self.content: whichever page is shown  |
        | Dashboard |   (show_projects, show_dashboard, ...)   |
        | Items     |                                          |
        |   [moon]  |                                          |
        +-----------+------------------------------------------+
         self.rail (NavigationRail)

    Your models.py, storage.py and ui.py are used exactly as they are: the GUI is just a
    different way to show them, like main.py is.

STEP 8a (done): toggle_theme, project_tile and open_project.
STEP 8b (done): the dashboard: kind_card, stage_row and the cards line in show_dashboard.
STEP 8c (done): the Items page: matching_items, item_tile and on_search.
STEP 8d (done): the detail panel: on_click in item_tile, stage_step, next_stage, back_stage.
STEP 8e (done): import from a drawing PDF: added_total, preview_import, apply_import.
STEP 8f (done): export to a CSV file: export_file_name, save_export.
STEP 8g (done): add an item: add_item_to_project, save_new_item.
STEP 8h (done): edit an item: edit_item_in_project, save_edit.
STEP 8i (done): set a stage directly, delete an item, delete a project.
STEP 8j (done): the phone layout: is_phone, on_resize and fit_items_page
    (see PHONE LAYOUT at the end of this docstring).
STEP 9 (set up 2026-12-13): dates on stage changes. Your part is in models.py (9a-9c)
    and reports.py (9d-9e); check_history.py checks it. This file only SHOWS the dates
    (written by Claude): a History list in the detail panel (history_lines, short_date) and
    "Completed this week / last week" on the dashboard (week_text).
STEP 10 (set up 2026-12-19): backups. Your part is in proxgress/backup.py (10a-10d);
    check_backup.py checks it. Here: the Back up now button (backup_now) and the daily
    backup in main() at the bottom of this file (written by Claude).
    Checks: python check_gui.py    (no window opens; it uses a fake page)
    Run the real app: python gui.py

LAYOUT: HOW CONTROLS ARE ARRANGED (step 8b)
    Flet places controls with a few "layout" controls that hold other controls:

        ft.Column([a, b, c])     a, b, c stacked top to bottom
        ft.Row([a, b, c])        a, b, c side by side, left to right
        ft.Container(content=x, padding=20)
                                 ONE control with space around it (a box you can pad and colour)
        ft.Card(content=x)       ONE control on a raised, rounded card

    You nest them to build a screen. One dashboard card is a Card holding a Container
    (for the padding) holding a Column (to stack three things):

        ft.Card(content=ft.Container(padding=20, content=ft.Column([...three controls...])))

        +------------------------------+
        |  Door                        |   <- ft.Text
        |  38 of 60 done               |   <- ft.Text
        |  [==========-------]         |   <- ft.ProgressBar
        +------------------------------+

    Sizes: width=150 fixes a control's width in pixels. expand=True inside a Row means
    "take all the space the others leave". ProgressBar(value=...) wants 0 to 1, not 0 to 100.

CONTROLS THAT CHANGE AS YOU USE THEM (step 8c)
    The Items page keeps a few controls on self, so later handlers can change them:

        self.search_field    the search box (a TextField)
        self.item_list       the list of item rows (a ListView: it scrolls on its own)
        self.count_text      "12 items" under the filters

    What the user has chosen is kept as plain data on self, NOT read back from the screen:

        self.search_text     what's typed in the search box ("" = nothing)
        self.filter          which chip is selected: "All", "Door", "Device", "Camera" or "Not complete"

    Every change follows the same loop, whichever control started it:

        typing / clicking a chip  ->  update self.search_text or self.filter
                                  ->  self.refresh_items():  matching_items() -> new rows -> page.update()

    That way there's ONE place (refresh_items) that redraws the list, however you got there.

DOORS AND THEIR DEVICES (added by Claude, 2026-12-13, at Joseph's request)
    Doors are named "<number> - <card reader label>", e.g. "131.2 - CFS31X-152" (see
    Door.name in models.py; the label comes from the riser schedule's DOOR TYPE + DEVICE ID).
    A device ON a door has no row of its own in the Items list: it lives in its door's
    panel, which lists every device with its type and stage, plus a quick Next-stage arrow.
    Clicking a device there opens it in the panel (stages, edit, delete, notes), with a
    "<- Door ..." link back. Its door's row stays highlighted meanwhile.
    Searching a device's ID, type or label finds its door. Loose devices (no door) keep
    their own rows.

CHANGING DATA FROM THE GUI (step 8d)
    Until now the GUI only SHOWED your data. The detail panel CHANGES it (stages, notes), so
    every handler that changes something follows the same four steps:

        1. change the data          self.selected.advance()
        2. save it                  self.save()           <- straight away, so a closed window
                                                              or a flat laptop battery loses nothing
        3. rebuild the panel        self.show_detail()
        4. rebuild the list         self.refresh_items()  (it ends with page.update())

    Step 4 matters: the row in the list shows the stage too, so it must be redrawn as well.
    self.selected is the item whose panel is open (None = no panel).

IMPORTING A PDF (step 8e)
    The same job as the terminal's "12 Import PDF" (main.py's import_pdf), in a pop-up:

        Dashboard: [Import PDF]
            -> pop-up: file (Browse...) + schedule pages + [Read PDF]
            -> preview_import   reads the PDF and imports into a COPY: nothing changes yet
            -> pop-up shows the report (doors / devices / cameras that WOULD be added)
            -> [Import N items] -> apply_import   imports into the REAL project and saves

    The rows read in the preview are kept in self.pending_rows, so apply_import doesn't
    have to read the slow PDF a second time.

    NEW IDEA: a job that takes a long time. Reading 18 schedule pages takes over a minute.
    A handler that just did the work would freeze the window for all that time: no
    redraws, no clicks, the operating system may even call it "not responding". So the
    handler (read_pdf, written for you) is an ASYNC method, and hands the slow part to a
    separate thread:

        rows, report = await asyncio.to_thread(self.preview_import, path, page_text)

    "await" means: pause this handler until the thread finishes, and keep the window
    working meanwhile (the spinner keeps spinning). Your preview_import is an ordinary
    function: it doesn't need to know it runs in a thread.

EXPORTING A CSV (step 8f)
    The same job as the terminal's "14 Export report" (main.py's export_report), in a pop-up:

        Dashboard: [Export report]   (greyed out while the project has no items)
            -> pop-up: file name (the project's name to start with) + [Export]
            -> save_export writes every item to data/exports/<name>.xlsx with
               reports.export_xlsx (an Excel file since 2026-12-19; was CSV), closes the pop-up and says where the file went

    NEW IDEA: asking "are you sure?" with the SAME button. The terminal asked a second
    question ("Type yes to replace it"). A pop-up can't wait for an answer like input()
    does: a handler runs and finishes. So when the file already exists, save_export
    doesn't write anything; it calls ask_replace (written for you), which shows a warning,
    turns the button into "Replace" and sets self.replace_ok = True. The NEXT click runs
    save_export again, and this time self.replace_ok says "the user has seen the warning".

        click 1:  file exists, replace_ok False  ->  ask_replace(), stop
        click 2:  file exists, replace_ok True   ->  write it

    Typing a different name puts everything back (export_name_changed): the warning was
    about the OLD name.

ADDING AN ITEM (step 8g)
    The terminal's "2 Add door", "3 Add device" and "4 Add camera", as ONE pop-up:

        Items: [Add item]
            -> pop-up: chips  Door | Device | Camera  pick which boxes are shown
            -> [Add] -> save_new_item -> add_item_to_project -> saved, pop-up closed,
                        and the new item's detail panel opens

    The pop-up has every box (ID, type, label, door, location, switch, height); the chip
    hides the ones that kind doesn't use. add_values() reads them all into one dict:

        {"id": "D101", "type": "", "location": "Main lobby", "label": "",
         "door": "", "switch": "", "mount_height": ""}

    already stripped of spaces. add_item_to_project picks out the keys its kind needs.

    NEW IDEA: one place that says no. main.py's add_door printed its own error and returned
    False; add_device did the same, and so did add_camera. Here add_item_to_project RAISES
    ValueError for every problem (blank ID, taken ID, no such door) and doesn't show
    anything. The ONE handler that calls it, save_new_item, catches it and puts the
    message in red in the pop-up. The rules live in one function, the showing in another:
    the same split as preview_import (raises) and read_pdf (shows).

EDITING AN ITEM (step 8h)
    The terminal's "11 Edit item", from the detail panel:

        detail panel: [pencil] -> pop-up with the item's boxes, FILLED IN with what it has now
            -> [Save] -> save_edit -> edit_item_in_project -> saved, panel and list redrawn

    Same boxes and same dict as Add item (edit_values() is add_values() for this pop-up),
    but only the boxes this item can change. A device on a door has no Location box: its
    location is its door's. (Moving a device to another door isn't possible yet.)

    Two differences from the terminal version:
    - The boxes start FILLED IN, so a blank box means "make this blank", not "keep it".
      (A blank ID is still an error: everything needs an ID.)
    - NEW IDEA: check before you change. If the new ID is taken, NOTHING may change, not
      even the location that was typed correctly. Otherwise the item is left half-edited
      in memory, and the next save writes that half-edit to the file.
      So the ONE step that can fail (the rename) goes FIRST. If it raises, nothing else
      has been touched yet. The rest (location, type...) are plain assignments that can't
      fail, so they come after.
      (main.py's edit_item changes the location first, then renames. Spot the bug?)

SETTING A STAGE DIRECTLY (step 8i)
    Each line of the panel's stage list can be clicked: jump_to_stage(index) moves the
    item straight to that stage (the terminal's "6 Set stage").

    NEW IDEA: Undo instead of "are you sure?". A tap on the wrong line is easy on a phone,
    and easy to fix. So there's no question first; the message at the bottom says what
    happened and has an Undo button. To undo, you need what it was BEFORE, so jump_to_stage
    remembers the old stage in a variable before changing it, and hands it to offer_undo.

DELETING (step 8i)
    Deleting can't be undone, so it DOES ask first, in a pop-up:
        item:     panel's bin button -> "Delete door 2? Its 1 device goes with it." -> [Delete]
        project:  bin button on its tile -> type the project's name -> [Delete]
                  (a whole job deserves more than one click; the button stays grey until
                  the name is typed exactly)
    After deleting a project, if it was the OPEN one, the app must forget it: otherwise the
    Dashboard and Items pages would still show a project whose file is gone, and the next
    change would save it all back again.

PHONE LAYOUT (step 8j)
    The app is used on a laptop AND a phone on site. On a narrow screen the side menu
    and a 360 px panel beside the list don't fit, so the window changes shape:

        wide (laptop)                            phone (narrower than PHONE_WIDTH)
        +------+-------------------+------+      +---------------------+
        | rail |  list             |panel |      | ProXgress   [moon]  |  self.app_bar (top)
        |      |                   |      |      +---------------------+
        |      |                   |      |      |  list   OR   panel  |  one at a time,
        +------+-------------------+------+      |  (the X goes back)  |  full width
                                                 +---------------------+
                                                 | Projects Dash Items |  self.nav_bar (bottom)
                                                 +---------------------+

    NEW IDEA: EVENTS FROM THE WINDOW ITSELF
    Buttons aren't the only things with handlers. The page has on_resize: Flet calls it
    every time the window changes size (many times a second while you drag its edge), and
    page.width is the new width in pixels. On a phone it fires once, when the app opens,
    and again when the phone is turned sideways.

    Three parts, and who does what:
        is_phone(width)     you   is this width a phone?          (a plain function: no self)
        on_resize(e)        you   did the answer CHANGE? then re-arrange and redraw
        apply_layout()      done  swaps rail <-> bottom bar + top bar, sets the padding
        fit_items_page()    you   the Items page: list and panel side by side, or one at a time
    Both menus stay in step (on_nav_change and go_to set both), so turning the phone, or
    dragging the laptop window narrow, keeps you on the page you were on.
"""

import asyncio
import io
import threading
import time
from datetime import date, timedelta
from pathlib import Path

import flet as ft

from proxgress import backup, importer, models, photos, reports, storage, theme, ui, users
from proxgress.models import Camera, Device, Door, Project

FILTERS = {"All": "All", "Door": "Doors", "Device": "Loose devices", "Camera": "Cameras",
           "Not complete": "Not complete", "Constrained": "Constrained"}   # filter key -> the chip's label
KIND_ICONS = {"Door": ft.Icons.DOOR_FRONT_DOOR, "Device": ft.Icons.SENSORS, "Camera": ft.Icons.VIDEOCAM}
PAGE_SIZE = 100     # rows per page on the Items page (a big job has thousands). Was
                    # SHOW_LIMIT = 200 with no way past it; pages added 2026-12-19 (Claude).
PHONE_WIDTH = 700   # step 8j: a window narrower than this (in pixels) gets the phone layout
                    # (phones are about 360-430 wide; a small laptop window is still 800+)


def short_date(text):
    """(Step 9, Claude) "2026-12-07" -> "Mon 7 Dec 2026", for history lines and the dashboard.
    Also takes a date object. strftime turns a date into text using codes: %a = short day
    name, %b = short month name, %Y = the year. d.day is the day number without a leading 0."""
    d = date.fromisoformat(text) if isinstance(text, str) else text
    return f"{d:%a} {d.day} {d:%b %Y}"


def history_lines(item, most=5):
    """(Step 9, Claude) The item's last few stage changes, NEWEST first, as text:
        ["Tue 15 Dec 2026 · Complete", "Sun 13 Dec 2026 · In progress"]
    [-most:] takes the last `most` entries; reversed() walks them backwards."""
    # (2026-12-19) An entry may have a 3rd item, who made the change: shown after the stage.
    return [f"{short_date(entry[0])} · {entry[1]}" + (f" · {models.entry_who(entry)}" if models.entry_who(entry) else "")
            for entry in reversed(item.history[-most:])]


def is_blank_line(line):
    """True for a details() line with no real value after its label, e.g. "Location: " or
    "Switch: none". The panel hides these (2026-12-13, Claude).
        is_blank_line("Location: ")      -> True
        is_blank_line("Switch: none")    -> True
        is_blank_line("Location: Lobby") -> False
    """
    label, colon, value = line.partition(":")     # "Switch", ":", " none"
    return bool(colon) and value.strip().lower() in ("", "none")


def is_phone(width):
    """STEP 8j. True when a window this wide (in pixels) needs the phone layout: narrower
    than PHONE_WIDTH.

        is_phone(390)    -> True     (a phone held upright)
        is_phone(1280)   -> False    (a laptop)
        is_phone(700)    -> False    (exactly PHONE_WIDTH is NOT narrower: wide)
        is_phone(None)   -> False    (before the window has a size, Flet gives None:
                                      treat it as wide, the layout the app starts in)

    Like added_total, it's a plain function (no self): it needs nothing from the app,
    so it can be checked on its own.
    Hint: None < 700 is an error in Python 3, so check for None FIRST. "is None" is the
    way to ask, and "and" stops early: in  a and b,  b isn't even looked at when a is False.
    """

    return width is not None and width < PHONE_WIDTH


def added_total(report):
    """STEP 8e. How many items an import report says were added: doors + devices + cameras.

        added_total({"doors_added": 3, "devices_added": 7, "cameras_added": 2,
                     "duplicates": ["AC-017"], "not_on_a_door": [], "ignored": 4})   -> 12

    Only the three ..._added numbers count. Duplicates were skipped, not added, and the
    not_on_a_door devices are already counted in devices_added.
    (main.py's import_pdf adds the same three numbers: this gives that sum a name.)
    """
    return sum([report["doors_added"], report["devices_added"], report["cameras_added"]])


def export_file_name(text, project_name):
    """STEP 8f. Turn what's typed in the File name box into the name of the report file:

        export_file_name("", "ALPHA")            -> "ALPHA.xlsx"    (blank: the project's name)
        export_file_name("   ", "ALPHA")         -> "ALPHA.xlsx"    (only spaces counts as blank)
        export_file_name(" week1 ", "ALPHA")     -> "week1.xlsx"    (spaces trimmed, .xlsx added)
        export_file_name("week2.xlsx", "ALPHA")  -> "week2.xlsx"    (not .xlsx.xlsx)
        export_file_name("week3.csv", "ALPHA")   -> "week3.xlsx"    (an old habit: .csv swapped)

    (2026-12-19, Claude, at Joseph's request: the report is now an Excel file with coloured
    stage cells, so ".csv" became ".xlsx". removesuffix(".csv") takes ".csv" off the end if
    it's there, and does nothing if it isn't.)

    This is step 2 of main.py's export_report, without the input(): the text comes in as
    a parameter instead, and the name goes back with return instead of into a variable.
    """
    name = (text.strip() or project_name).removesuffix(".csv")
    if not name.endswith(".xlsx"):
        name = f"{name}.xlsx"
    return name



# ---------- The web version: several phones at once (2026-12-19, Claude, at Joseph's request) ----------
# In the web version every browser that connects gets its own ProXgressApp, but they all run
# in ONE Python program. If each loaded its own copy of a project, two phones saving would
# overwrite each other's changes (the last save wins). So in the web version they SHARE one
# Project object per project (SHARED_PROJECTS), saves take turns (SAVE_LOCK: a lock lets only
# one thread through at a time), and after a save the others are told to redraw (pubsub:
# Flet's way to send a message to the other sessions).
SHARED_PROJECTS = {}            # (folder, project name) -> Project

# (2026-12-19, Claude) PHOTOS FROM A PHONE'S BROWSER travel to the server over the app's
# own live connection (pick_files(with_data=True)). That connection refuses any single
# message over 16 MB, and a full-resolution phone photo can be bigger, so the web server
# is started with a 128 MB limit (raise_message_limit, below). Flet's separate HTTP upload
# was tried first, but its browser side couldn't read the picked file (tested 2026-12-19).
MESSAGE_LIMIT = 128 * 1024 * 1024    # several photos picked at once come as ONE message
SAVE_LOCK = threading.Lock()
FAILED_SIGN_INS = {}            # name -> (wrong tries in a row, time.time() of the last one)
MAX_TRIES, LOCKOUT_SECONDS = 5, 300
# (2026-12-20, Claude, at Joseph's request) SIGN-IN EXPIRY. A phone's sign-in now ends by
# itself: SIGN_IN_HOURS after signing in, or as soon as that account is removed or its
# password changed (python -m proxgress.users ...). Every CHECK_SECONDS each signed-in
# phone asks sign_in_problem(); if there's a reason, it's sent back to the sign-in screen
# with that reason. Before this, a phone stayed signed in until the service restarted.
SIGN_IN_HOURS = 12
CHECK_SECONDS = 60


class ProXgressApp:
    def __init__(self, page, folder=storage.DATA_DIR, user=None, shared=False):
        # Runs ONCE when the app starts: set up the window, build the parts that never go away
        # (the side menu and the content area), then show the first page.
        # self.<name> is the app's memory: every handler can read and change it later.
        self.page = page            # the window itself
        self.folder = folder        # where the project files are (the checks pass a test folder)
        self.project = None         # the open Project, or None before one is opened
        self.search_text = ""       # step 8c: what's typed in the Items search box
        self.filter = "All"         # step 8c: which filter chip is selected
        self.selected = None        # step 8d: the item whose detail panel is open, or None
        self.extra_added = []       # (2026-12-19) standard devices the last Add item brought along
        self.selecting = False      # (2026-12-19) the Items page's Select mode (bulk stage changes)
        self.chosen = []            # (2026-12-19) the items ticked in Select mode, in tick order
        self.page_number = 0        # (2026-12-19) which page of the Items list, counting from 0
        self.pending_rows = None    # step 8e: rows read by the import preview, waiting for "Import"
        self.pdf_upload = None      # (2026-12-21) web version: (file name, the PDF's bytes) from Browse
        self.replace_ok = False     # step 8f: True once the "already exists" warning has been shown
        self.add_kind = "Door"      # step 8g: which chip is selected in the Add item pop-up
        self.add_to_door = None     # (2026-12-21) the door whose panel opened Add device, or None
        self.phone = False          # step 8j: True while the phone layout is showing
        # (2026-12-19) The web version: who signed in (None in the desktop window), and whether
        # projects are shared with the other phones. Crew (not admin) can't create or delete
        # projects; the desktop window can do everything.
        self.user = user
        self.shared = shared
        self.can_manage = user is None or users.is_admin(user, folder)
        if shared:
            page.pubsub.subscribe(self.on_other_change)
        # (2026-12-20) Sign-in expiry (see SIGN_IN_HOURS): when this sign-in started, and the
        # account's password hash then, so a changed password can be noticed later.
        self.signed_in_at = time.time()
        self.password_hash = users.load_users(folder).get(user, {}).get("hash") if user else None
        self.signed_out = False
        self.watcher = None
        if user:
            self.watcher = page.run_task(self.watch_sign_in)
            page.on_close = self.on_page_close

        # Window settings. The two themes are colour sets from theme.py; theme_mode picks one.
        page.title = "ProXgress"
        page.theme = theme.light_theme()
        page.dark_theme = theme.dark_theme()
        page.theme_mode = ft.ThemeMode.DARK   # (2026-12-19, at Joseph's request) dark to start with
        page.padding = 0            # no gap round the window's edge: the menu touches the side

        # The moon/sun button. Kept on self so toggle_theme can change its icon later.
        # on_click=self.toggle_theme (no brackets): "call this method when it's clicked".
        # It shows what a click switches TO: the app starts dark, so the sun (light mode).
        self.theme_button = ft.IconButton(icon=ft.Icons.LIGHT_MODE, tooltip="Light mode",
                                          on_click=self.toggle_theme)
        # (2026-12-19) Signed in (web version): a person button to sign out, beside the moon/sun.
        self.corner_buttons = [self.theme_button]
        if user:
            self.corner_buttons.append(ft.IconButton(ft.Icons.LOGOUT, tooltip=f"Signed in as {user}. Sign out",
                                                     on_click=self.sign_out))
        # The side menu. selected_index is which entry is highlighted (0 = Projects).
        # destinations = its entries; leading = what's above them (the logo); trailing = below them.
        self.rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.ALL,
            leading=ft.Container(theme.logo(), padding=ft.Padding.only(top=16, bottom=8)),
            trailing=self.rail_corner(),
            destinations=[
                ft.NavigationRailDestination(icon=ft.Icons.FOLDER_OUTLINED, selected_icon=ft.Icons.FOLDER,
                                             label="Projects"),
                ft.NavigationRailDestination(icon=ft.Icons.SPEED_OUTLINED, selected_icon=ft.Icons.SPEED,
                                             label="Dashboard"),
                ft.NavigationRailDestination(icon=ft.Icons.LIST_ALT_OUTLINED, selected_icon=ft.Icons.LIST_ALT,
                                             label="Items"),
            ],
            on_change=self.on_nav_change,      # runs when you click an entry
        )
        # Step 8j: the phone's menus. Built now, but only put on the page by apply_layout
        # when the window is narrow. The bottom bar has the same three entries as the rail.
        self.nav_bar = ft.NavigationBar(
            selected_index=0,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.FOLDER_OUTLINED, selected_icon=ft.Icons.FOLDER,
                                            label="Projects"),
                ft.NavigationBarDestination(icon=ft.Icons.SPEED_OUTLINED, selected_icon=ft.Icons.SPEED,
                                            label="Dashboard"),
                ft.NavigationBarDestination(icon=ft.Icons.LIST_ALT_OUTLINED, selected_icon=ft.Icons.LIST_ALT,
                                            label="Items"),
            ],
            on_change=self.on_nav_change,      # the same handler as the rail
        )
        self.app_bar = ft.AppBar(title=theme.logo(), actions=[])   # the logo (+ moon) along the top
        # The big area on the right. Each show_... method swaps what's inside it.
        self.content = ft.Container(expand=True, padding=24)
        # The thin line between the rail and the content: kept on self so apply_layout can hide it.
        self.rail_line = ft.VerticalDivider(width=1)
        # Put it all in the window: menu | thin line | content, side by side in a Row.
        page.add(ft.Row([self.rail, self.rail_line, self.content], expand=True))
        self.show_projects()        # the first page you see
        # Step 8j: Flet calls on_resize whenever the window changes size. Calling it once
        # now too picks the right layout if the app OPENS narrow (e.g. on a phone).
        page.on_resize = self.on_resize
        self.on_resize(None)

    def rail_corner(self):
        """(2026-12-19) What goes under the side menu: the moon/sun alone (desktop), or the
        moon/sun with Sign out under it (web version)."""
        if len(self.corner_buttons) == 1:
            return self.theme_button
        return ft.Column(self.corner_buttons, tight=True)

    def set_content(self, *controls):
        # Replace what's in the content area with these controls, stacked in a Column that
        # scrolls if they don't fit, then redraw. Most pages use this.
        self.content.content = ft.Column(list(controls), spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)
        self.page.update()

    def on_nav_change(self, e):
        # The menu that was clicked has already updated its selected_index when this runs.
        # Step 8j: there are two menus now (the rail and the phone's bottom bar), so read
        # the index from whichever one was clicked (e.control), then set BOTH to it, so
        # they agree if the layout switches. e is None when called from code (go_to,
        # on_resize): then the rail's index is the current page.
        index = e.control.selected_index if e is not None else self.rail.selected_index
        self.rail.selected_index = self.nav_bar.selected_index = index
        # Pick which show_ method to call: a list of methods (no brackets), then [index]() calls one.
        pages = [self.show_projects, self.show_dashboard, self.show_items]
        pages[index]()

    # ---------- Phone layout (step 8j) ----------
    def apply_layout(self):
        """Switch the window's frame between wide and phone, from self.phone. (Written for you.)
        Only the frame: the page inside is redrawn by whoever calls this (on_resize)."""
        phone = self.phone
        self.rail.visible = not phone          # the side menu only when wide...
        self.rail_line.visible = not phone
        # ...the bottom bar and top bar only on a phone. None takes a bar off the page.
        self.page.navigation_bar = self.nav_bar if phone else None
        self.page.appbar = self.app_bar if phone else None
        # A control can only be in ONE place on screen, so the moon/sun button moves:
        # into the top bar on a phone, back to the bottom of the rail when wide.
        # (2026-12-19) corner_buttons: the moon/sun, plus Sign out in the web version.
        if phone:
            self.rail.trailing = None
            self.app_bar.actions = list(self.corner_buttons)
        else:
            self.app_bar.actions = []
            self.rail.trailing = self.rail_corner()
        self.content.padding = 12 if phone else 24     # less empty edge on a small screen

    def dialog_width(self, wanted):
        """How wide a pop-up's contents can be: wanted, or less on a phone so it fits.
        (Pop-ups keep about 40 px of margin each side, so leave a bit more than that.)"""
        if self.phone and self.page.width:
            return min(wanted, self.page.width - 96)
        return wanted

    def on_resize(self, e):
        """STEP 8j. Flet calls this every time the window changes size (and __init__ calls it
        once, with e = None). Switch layouts when the window crosses PHONE_WIDTH:
 
            1. phone = is_phone(self.page.width)
            2. if phone is the same as self.phone: return
                   Why: while a laptop window is being dragged this runs many times a
                   second. Re-drawing the whole page each time would make dragging jerky,
                   and most of those calls don't change anything. Only a CHANGE matters.
            3. self.phone = phone
            4. self.apply_layout()             (the frame: menus and padding)
            5. self.on_nav_change(None)        (redraw the page you're on, so it fits too;
                                                that ends with page.update())

        Hint: you never need e here: the new width is self.page.width.
        """
        phone = is_phone(self.page.width)                              # STEP 8j: replace this line
        if phone == self.phone:
            return
        self.phone = phone
        self.apply_layout()
        self.on_nav_change(None)

    def toggle_theme(self, e):
        """STEP 8a. The handler for the moon/sun button. Flip between light and dark:

            light now -> page.theme_mode = ft.ThemeMode.DARK,  button icon ft.Icons.LIGHT_MODE,
                         tooltip "Light mode"   (the button shows what a click will switch TO)
            dark now  -> page.theme_mode = ft.ThemeMode.LIGHT, button icon ft.Icons.DARK_MODE,
                         tooltip "Dark mode"
        Then self.page.update().  The button is self.theme_button (.icon and .tooltip).
        """
        # The button shows what a click will switch TO: a sun while dark, a moon while light.
        if self.page.theme_mode == ft.ThemeMode.LIGHT:
            self.page.theme_mode = ft.ThemeMode.DARK
            self.theme_button.icon = ft.Icons.LIGHT_MODE
            self.theme_button.tooltip = "Light mode"
        else:
            self.page.theme_mode = ft.ThemeMode.LIGHT
            self.theme_button.icon = ft.Icons.DARK_MODE
            self.theme_button.tooltip = "Dark mode"

        self.page.update()          # nothing on screen changes until this


    # ---------- Projects page ----------
    def show_projects(self):
        names = storage.list_projects(self.folder)
        # The title on the left, the New project button on the right (SPACE_BETWEEN pushes
        # them to opposite ends of the Row).
        # (Step 10, Claude) "Back up now" beside New project; wrap=True so on a phone they
        # drop under the title instead of squashing it.
        header = ft.Row([ft.Text("Projects", size=28, weight=ft.FontWeight.BOLD),
                         ft.Row([ft.OutlinedButton("Back up now", icon=ft.Icons.BACKUP,
                                                   on_click=self.backup_now, disabled=not names),
                                 ft.FilledButton("New project", icon=ft.Icons.ADD,
                                                 on_click=self.new_project_dialog,
                                                 visible=self.can_manage)], wrap=True)],   # (2026-12-19) admins
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)
        if not names:
            self.set_content(header, ft.Text("No projects yet. Click New project to start one."))
            return
        # One tile per project. The * unpacks the list, so set_content gets each tile
        # as its own argument (header, tile1, tile2, ...) instead of one list.
        self.set_content(header, *[self.project_tile(name) for name in names])

    def backup_now(self, e):
        """(Step 10, Claude) The Back up now button: a backup even if there's one today
        already (e.g. before a big import), then remove the oldest. Uses Joseph's
        make_backup (10b) through the same pieces auto_backup uses."""
        root = backup.backup_root_for(self.folder)
        try:
            path, count = backup.make_backup(self.folder, root, backup.now())
            backup.prune_backups(root)
            message = f"Backed up {count} project(s) to {path}"
        except OSError as error:               # e.g. the USB stick isn't plugged in
            message = f"Backup failed: {error}"
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))

    def project_tile(self, name):
        """STEP 8a. Return one clickable row for the Projects page:

            ft.Card(content=ft.ListTile(
                leading=ft.Icon(ft.Icons.FOLDER),
                title=ft.Text(name, weight=ft.FontWeight.BOLD),
                trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                on_click=...,
            ))

        on_click needs a function that takes the event (e) and opens THIS project. A lambda
        makes a tiny one-line function right where you need it:
            lambda e: self.open_project(name)
        (on_click=self.open_project wouldn't work: Flet would pass it the event, not the name.)

        STEP 8i: replace the chevron on the right with a delete button:
            trailing=ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete project", on_click=...)
        on_click: a lambda that calls self.delete_project_dialog(name), the same idea as the
        tile's own on_click. (The tile and the button are separate controls: clicking the
        button runs only the button's on_click, not the tile's.)
        """
        return ft.Card(content=ft.ListTile(
            leading=ft.Icon(ft.Icons.FOLDER),
            title=ft.Text(name, weight=ft.FontWeight.BOLD),
            # Step 8i: a delete button on the right. Its own lambda, so it opens the delete
            # pop-up for THIS project; clicking it doesn't also open the project.
            trailing=ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete project",
                                   on_click=lambda e: self.delete_project_dialog(name),
                                   visible=self.can_manage),       # (2026-12-19) admins only
            on_click=lambda e: self.open_project(name)     # each tile remembers its own name
        ))

    def open_project(self, name):
        """STEP 8a. Load the project called name into self.project, then show its dashboard:
            - storage.load_project(name, self.folder)    (pass the folder: the checks use a test one)
            - highlight "Dashboard" in the rail: self.rail.selected_index = 1
            - self.show_dashboard()    (it calls page.update() for you)
        """
        self.project = self.load_project(name)                    # remembered for every page
        self.selected = None        # step 8d: an item from the OLD project must not stay open
        # highlight Dashboard (2026-12-19: on the phone's bottom bar too; it stayed on Projects)
        self.rail.selected_index = self.nav_bar.selected_index = 1
        self.show_dashboard()


    def load_project(self, name):
        """(2026-12-19) The project called name: from the file, or in the web version the copy
        every phone shares (loaded from the file the first time anyone opens it)."""
        if not self.shared:
            return storage.load_project(name, self.folder)
        key = (str(self.folder), name)
        with SAVE_LOCK:
            if key not in SHARED_PROJECTS:
                SHARED_PROJECTS[key] = storage.load_project(name, self.folder)
            return SHARED_PROJECTS[key]

    def tell_others(self, message):
        """(2026-12-19) Web version: tell the other phones something changed, e.g.
        {"project": "PHX53"} (redraw it) or {"projects": True} (the list of projects)."""
        if self.shared:
            self.page.pubsub.send_others(message)

    def on_other_change(self, message):
        """(2026-12-19) Another phone changed something (see tell_others): redraw this one.
        An item open here that the other phone deleted is closed; so is a deleted project."""
        if not isinstance(message, dict):
            return
        if message.get("deleted") and self.project is not None and self.project.name == message["deleted"]:
            self.project, self.selected = None, None
            self.go_to(0)
            self.page.show_dialog(ft.SnackBar(ft.Text(f"Project {message['deleted']} was deleted on another device.")))
            return
        if message.get("project") and (self.project is None or self.project.name != message["project"]):
            return                             # a project this phone hasn't got open
        if self.selected is not None and self.project is not None and not any(
                item is self.selected for item in self.project.all_items()):
            self.selected = None
        if self.selecting:                     # don't throw away someone's ticks mid-way
            return
        self.on_nav_change(None)               # redraw whichever page is showing
        if self.selected is not None and self.rail.selected_index == 2:
            self.show_detail()

    def sign_out(self, e, reason=""):
        """(2026-12-19) The Sign out button (web version): back to the sign-in screen.
        (2026-12-20) Also used when the sign-in ends by itself; reason is shown there."""
        self.signed_out = True
        if self.watcher is not None:
            self.watcher.cancel()              # stop the expiry check (a no-op from inside it)
            self.watcher = None
        self.page.pubsub.unsubscribe_all()
        self.page.pop_dialog()                 # an open pop-up would stay over the sign-in screen
        self.page.controls.clear()
        self.page.navigation_bar = self.page.appbar = self.page.on_resize = self.page.on_close = None
        show_sign_in(self.page, self.folder, reason)

    def sign_in_problem(self, now=None):
        """(2026-12-20) Why this sign-in should end now, as a message, or "" if it's fine:
        too old (SIGN_IN_HOURS), the account removed, or its password changed."""
        account = users.load_users(self.folder).get(self.user)
        if account is None:
            return "Your account was removed."
        if account.get("hash") != self.password_hash:
            return "Your password was changed. Sign in with the new one."
        if (now or time.time()) - self.signed_in_at >= SIGN_IN_HOURS * 3600:
            return f"Signed out after {SIGN_IN_HOURS} hours. Sign in again."
        return ""

    async def watch_sign_in(self):
        """(2026-12-20) Runs in the background while a phone is signed in: every
        CHECK_SECONDS, ends the sign-in if sign_in_problem() gives a reason."""
        while not self.signed_out:
            await asyncio.sleep(CHECK_SECONDS)
            if self.signed_out:
                return
            reason = self.sign_in_problem()
            if reason:
                self.watcher = None            # this task is ending anyway
                try:
                    self.sign_out(None, reason)
                except Exception:              # the phone went away meanwhile: nothing to show
                    self.signed_out = True
                return

    def on_page_close(self, e):
        """(2026-12-20) Flet closed this phone's session (gone for a while): stop the check."""
        self.signed_out = True
        if self.watcher is not None:
            self.watcher.cancel()
            self.watcher = None

    def new_project_dialog(self, e):
        # A pop-up box (AlertDialog) asking for a name. Its buttons get their own handlers.
        name_field = ft.TextField(label="Project name", autofocus=True)

        # A function defined INSIDE this method: it can still see name_field, so the
        # Create button's handler can read what was typed.
        def create(e):
            name = name_field.value.strip()
            if not name:
                name_field.error = "Name can't be blank"        # red text under the box
                self.page.update()
                return
            if name in storage.list_projects(self.folder):
                name_field.error = f"{name} already exists"
                self.page.update()
                return
            if name in storage.NOT_PROJECTS:                    # (2026-12-20) e.g. "users"
                name_field.error = f"{name} is a name the app uses itself: pick another"
                self.page.update()
                return
            with SAVE_LOCK:                                     # (2026-12-19) see SAVE_LOCK
                storage.save_project(Project(name), self.folder)
            self.page.pop_dialog()                              # close the pop-up
            self.tell_others({"projects": True})
            self.open_project(name)

        name_field.on_submit = create          # pressing Enter in the box does the same as Create
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("New project"),
            content=name_field,
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Create", on_click=create)],
        ))

    # ---------- Dashboard and Items (steps 8b and 8c) ----------
    def no_project(self, title):
        # Shown by Dashboard and Items when no project is open yet.
        self.set_content(ft.Text(title, size=28, weight=ft.FontWeight.BOLD),
                         ft.Text("Open a project first."),
                         ft.OutlinedButton("Go to Projects", icon=ft.Icons.FOLDER, on_click=lambda e: self.go_to(0)))

    def go_to(self, index):
        # Switch pages from code, as if that menu entry had been clicked.
        self.rail.selected_index = index       # on_nav_change(None) reads the rail, and sets
        self.on_nav_change(None)               # the bottom bar to match (step 8j)

    def show_dashboard(self):
        if self.project is None:
            self.no_project("Dashboard")
            return
        items = self.project.all_items()
        percent = self.project.progress()
        progress = reports.kind_progress(items)   # [("Door", 38, 60, 63.3), ("Camera", ...), ...]

        # STEP 8b: replace [] with a list comprehension that makes one kind_card per tuple in
        # progress. A for loop can unpack each tuple into 4 names at once:
        #     for kind, done, total, kind_percent in progress:
        # (kind_percent, not percent: that name is already the whole project's percent.)
        cards = [self.kind_card(kind, done, total, kind_percent) for kind, done, total, kind_percent in progress]

        # The parts every dashboard has: name, summary line, overall bar. Kept in a list so
        # both set_content calls below can use them (*top unpacks it).
        top = [
            # The name on the left, the Import (8e) and Export (8f) buttons on the right.
            # wrap=True: on a narrow (phone) screen the buttons drop onto their own line
            # instead of squashing. Export is greyed out while there's nothing to export.
            ft.Row([ft.Text(self.project.name, size=28, weight=ft.FontWeight.BOLD),
                    ft.Row([ft.OutlinedButton("Import PDF", icon=ft.Icons.UPLOAD_FILE,
                                              on_click=self.import_dialog),
                            ft.OutlinedButton("Export report", icon=ft.Icons.SAVE_ALT,
                                              on_click=self.export_dialog, disabled=not items),
                            # (2026-12-19) the same pop-up, for the weekly report
                            ft.OutlinedButton("Weekly report", icon=ft.Icons.DATE_RANGE,
                                              on_click=lambda e: self.export_dialog(e, weekly=True),
                                              disabled=not items)],
                           wrap=True)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Text(ui.project_summary(self.project)),
            ft.ProgressBar(value=percent / 100, color=theme.status_color(percent), bar_height=12,
                           border_radius=6),
            self.week_text(items),             # step 9: "Completed this week ..."
            self.space_line(),                 # (2026-12-19) free space on the Pi
        ]
        if not progress:                       # no items: no cards or charts to draw
            self.set_content(*top, ft.Text("No items yet. Click Import PDF to read them from a drawing set."))
            return
        if self.phone:
            # (2026-12-13, Claude) On a phone a 260 px card leaves an empty strip on the
            # right, so drop the fixed width and stack the cards in a Column that stretches
            # each one across the screen. on_resize redraws this page when the layout flips.
            for card in cards:
                card.width = None
            card_area = ft.Column(cards, spacing=12,
                                  horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        else:
            card_area = ft.Row(cards, wrap=True, spacing=16, run_spacing=16)  # wrap: cards flow onto a new line
        self.set_content(
            *top,
            card_area,
            *[self.stages_card(row[0]) for row in progress],          # one stage chart per type
            self.attention_card(items),                                # (2026-12-19) why blocked
            *self.closet_card(items),                                  # (2026-12-19) cameras by closet
            self.weekly_card(items),                                   # (2026-12-19) per week
        )

    def attention_card(self, items):
        """(2026-12-19, Claude, at Joseph's request) "Needs attention": how many items are
        Constrained for each reason (reports.constraint_counts), as purple bars, and how many
        doors have no devices (reports.empty_doors). Click the purple button to see them all
        in the Items list (the Constrained filter)."""
        counts = reports.constraint_counts(items)
        empty = reports.empty_doors(items)
        title = ft.Text("Needs attention", size=16, weight=ft.FontWeight.BOLD)
        most = max([count for reason, count in counts], default=0)
        rows = [self.stage_row(reason, count, most, theme.CONSTRAINED) for reason, count in counts]
        if not rows:
            rows = [ft.Text("Nothing is constrained.", italic=True, size=13)]
        else:
            rows.append(ft.TextButton("See constrained items", icon=ft.Icons.BLOCK,
                                      on_click=lambda e: self.show_filtered("Constrained")))
        if empty:
            rows.append(ft.Text(f"⚠ {len(empty)} door{'s' if len(empty) != 1 else ''} with no devices "
                                "(their stage can't follow devices): " + ", ".join(d.item_id for d in empty[:5])
                                + (" ..." if len(empty) > 5 else ""), size=13))
        return ft.Card(content=ft.Container(padding=20, content=ft.Column([title, *rows], spacing=8)))

    def space_line(self):
        """(2026-12-19, Claude) "Space left on the Pi: 41.2 GB", in red with a warning when it's
        under storage.LOW_SPACE (photos fill the card; a full card makes saving fail).
        (2026-12-21, at Joseph's request) Admins only (and the desktop window): crew see
        nothing, except the red warning when space runs low, since their photos would stop.
        For crew it's an empty, hidden Container (no number in it at all), so the dashboard
        keeps the same layout for everyone."""
        free = storage.space_left(self.folder)
        if free >= storage.LOW_SPACE and not self.can_manage:
            return ft.Container(visible=False)
        if free < storage.LOW_SPACE:
            return ft.Row([ft.Icon(ft.Icons.WARNING_AMBER, color=ft.Colors.ERROR, size=18),
                           ft.Text(f"Space left on the Pi: {storage.space_text(free)}. Running low: "
                                   "delete old exports or photos, or free some space.",
                                   color=ft.Colors.ERROR, size=13, expand=True)])
        return ft.Text(f"Space left on the Pi: {storage.space_text(free)}", size=12, italic=True)

    def closet_card(self, items):
        """(2026-12-19, Claude, at Joseph's request) "Cameras by switch closet": one line per
        closet (the middle part of the switch name, reports.camera_closet) with its progress.
        Tap a line to see that closet's cameras. Returned as a list ([] = no card) because a
        job with no cameras, or all on one closet, has nothing to show."""
        closets = reports.closet_progress(items)
        if len(closets) < 2:
            return []
        rows = []
        for closet, done, total, percent, constrained in closets:
            extra = f" · {constrained} constrained" if constrained else ""
            rows.append(ft.Container(
                ft.Row([ft.Text(closet, width=130 if self.phone else 170, size=13),
                        ft.ProgressBar(value=percent / 100, color=theme.status_color(percent), bar_height=12,
                                       border_radius=3, expand=True),
                        ft.Text(f"{done}/{total}{extra}", size=12, width=110 if extra else 70)]),
                ink=True, border_radius=6, padding=ft.Padding.symmetric(vertical=6 if self.phone else 2, horizontal=4),
                tooltip=f"Show the cameras on {closet}",
                on_click=lambda e, closet=closet: self.show_closet(closet)))
        title = ft.Text("Cameras by switch closet", size=16, weight=ft.FontWeight.BOLD)
        hint = ft.Text("From the middle part of each camera's switch name. Tap one to see its cameras.",
                       size=12, italic=True)
        return [ft.Card(content=ft.Container(padding=20, content=ft.Column([title, hint, *rows], spacing=4)))]

    def show_closet(self, closet):
        """(2026-12-19) The Items page showing only that closet's cameras (search matches a
        camera's switch name). A camera with no switch: just the Cameras filter."""
        self.filter, self.page_number = "Camera", 0
        self.search_text = "" if closet == reports.NO_CLOSET else closet
        self.go_to(2)

    def show_filtered(self, key):
        """(2026-12-19) Go to the Items page with one filter chip on, e.g. "Constrained"."""
        self.filter, self.search_text, self.page_number = key, "", 0
        self.go_to(2)

    def week_text(self, items):
        """(Step 9, Claude) Two lines:  "Completed this week (since Mon 7 Dec 2026): 12"
                                         "Completed last week: 30"
        Uses Joseph's week_start (9d) and completed_between (9e). A week is Monday-Sunday.
        Items completed before step 9 have no date, so they're in neither count."""
        day = models.today()
        start = reports.week_start(day)
        this_week = len(reports.completed_between(items, start, day))
        # Last week: the Monday 7 days before this one, up to the Sunday just before it.
        last_week = len(reports.completed_between(items, start - timedelta(days=7),
                                                  start - timedelta(days=1)))
        # \n starts a new line inside the text: two short lines fit a phone better than one long one.
        return ft.Text(f"Completed this week (since {short_date(start)}): {this_week}\n"
                       f"Completed last week: {last_week}", size=14)

    def kind_card(self, kind, done, total, percent):
        """STEP 8b. Return one progress card for a type of item, e.g.
                kind_card("Door", 38, 60, 63.3)

            ft.Card(width=260, content=ft.Container(padding=20, content=ft.Column([
                1. ft.Text of the kind, e.g. "Door"            (size=14 looks right)
                2. ft.Text like "38 of 60 done"                (an f-string; size=24, bold)
                3. ft.ProgressBar(value=..., color=..., bar_height=8, border_radius=4)
            ], spacing=8)))

        For the bar:
            value  percent is 0-100, but a ProgressBar wants 0-1  (so 63.3 -> 0.633)
            color  theme.status_color(percent) gives green, amber or grey
        Bold text: weight=ft.FontWeight.BOLD (as in project_tile). Remember return.
        """
        # Card (the raised box) > Container (padding inside it) > Column (3 things stacked).
        return ft.Card(width=260, content=ft.Container(padding=20, content=ft.Column([
            ft.Text(kind, size=14),
            ft.Text(f"{done} of {total} done", size=24, weight=ft.FontWeight.BOLD),
            ft.ProgressBar(value=percent / 100, color=theme.status_color(percent), bar_height=8, border_radius=4)
        ], spacing=8)))

    def stage_row(self, stage, count, most, color):
        """STEP 8b. Return one line of a "by stage" chart: the stage name, a bar, the count.
                stage_row("Rough-in", 4, 10, theme.IN_PROGRESS)

            Rough-in          [========------------]    4
            ^ ft.Text,         ^ ft.ProgressBar,         ^ ft.Text of the count
              width=150          expand=True               (a str!), width=40

        Return ft.Row([text, bar, text]).
        The bar is sized against the BIGGEST stage (most), so the longest bar is full:
            value = count / most        (4 of 10 -> 0.4)
            but if most is 0 (no items at all), dividing would crash: use 0 then.
        Bar style: color=color, bar_height=14, border_radius=3, expand=True.
        """
        if most == 0:
            value = 0.0
        else:
            value = count / most
        # Name | bar | count, side by side. Fixed widths on the two texts line the bars up
        # from row to row; expand=True lets the bar fill the space between them.
        return ft.Row([
            ft.Text(stage, width=150),
            ft.ProgressBar(value=value, color=color, bar_height=14, border_radius=3, expand=True),
            ft.Text(str(count), width=40)
        ])

    def weekly_card(self, items, weeks=8):
        """(2026-12-19, Claude, at Joseph's request) "Completed per week": a column chart of the
        last 8 weeks (reports.weekly_completions), the current week on the right.
        Flet 1.1 has no chart control built in, so each column is drawn from plain controls:
            a Column of [the count, a coloured Container as tall as the count, the week's date]
        and the columns sit side by side in a Row, lined up along the bottom (END)."""
        rows = reports.weekly_completions(items, models.today(), weeks)
        most = max(count for monday, count in rows)
        tallest = 120                          # pixels for the busiest week
        columns = []
        for monday, count in rows:
            height = round(count / most * tallest) if most else 0
            columns.append(ft.Column(
                [ft.Text(str(count), size=12),
                 ft.Container(height=max(height, 2), width=20, border_radius=4,     # 2: a sliver for 0
                              bgcolor=theme.DONE if count else ft.Colors.OUTLINE_VARIANT),
                 # two lines ("14" over "Dec") so 8 weeks fit across a phone
                 ft.Text(f"{monday.day}\n{monday:%b}", size=10, text_align=ft.TextAlign.CENTER)],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4))
        title = ft.Text("Completed per week", size=16, weight=ft.FontWeight.BOLD)
        hint = [] if most else [ft.Text("No dated completions yet: they're counted from now on.",
                                        italic=True, size=13)]
        chart = ft.Row(columns, vertical_alignment=ft.CrossAxisAlignment.END, spacing=8,
                       scroll=ft.ScrollMode.AUTO)        # scrolls sideways if the screen is narrow
        return ft.Card(content=ft.Container(padding=20, content=ft.Column([title, *hint, chart], spacing=12)))

    def stages_card(self, kind):
        """A card with one stage_row per stage, e.g. "Doors by stage". (Written for you.)"""
        stages = reports.KINDS[kind].STAGES
        counts = reports.stage_counts(reports.items_of_kind(self.project.all_items(), kind), stages)
        most = max(counts.values())            # the biggest stage: its bar is drawn full
        rows = []
        for stage in stages:                   # each stage in its own colour (theme.STAGE_COLORS)
            color = theme.STAGE_COLORS.get(stage, theme.IN_PROGRESS)
            rows.append(self.stage_row(stage, counts[stage], most, color))
        title = ft.Text(f"{kind}s by stage", size=16, weight=ft.FontWeight.BOLD)
        return ft.Card(content=ft.Container(padding=20, content=ft.Column([title, *rows], spacing=8)))
                                                                    # [title, *rows]: the title, then every row

    # ---------- Items page (step 8c) ----------
    def show_items(self):
        if self.project is None:
            self.no_project("Items")
            return
        # The controls that change later are kept on self, so the handlers can reach them.
        # value=self.search_text: coming back to Items keeps what you'd typed.
        self.search_field = ft.TextField(
            value=self.search_text, hint_text="Search by number, ID, label or location",
            prefix_icon=ft.Icons.SEARCH, dense=True,
            # The rounded outline. (Was border_radius=24, which Flet 1.0 deprecated and
            # 1.3 removes; fixed 2026-12-13 by Claude.)
            border=ft.OutlineInputBorder(border_radius=24),
            on_change=self.on_search,          # runs on EVERY key you type
        )
        self.chips = ft.Row([self.filter_chip(key) for key in FILTERS], wrap=True, spacing=8)
        self.count_text = ft.Text()                            # filled in by refresh_items
        # (2026-12-19, Claude) Select mode: tick several rows, then set all their stages at once.
        # The Select button sits beside the count; the bar under them appears in Select mode.
        self.select_button = ft.TextButton("Select", icon=ft.Icons.CHECKLIST, on_click=self.toggle_selecting)
        self.bulk_bar = ft.Column(spacing=8, visible=False)    # filled in by refresh_bulk_bar
        # (2026-12-19, Claude) Pages: < Page 2 of 29 >. Hidden when everything fits on one page.
        self.prev_button = ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Previous page",
                                         on_click=lambda e: self.go_to_page(self.page_number - 1))
        self.next_button_page = ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Next page",
                                              on_click=lambda e: self.go_to_page(self.page_number + 1))
        self.page_text = ft.Text()
        self.pager = ft.Row([self.prev_button, self.page_text, self.next_button_page],
                            alignment=ft.MainAxisAlignment.CENTER, spacing=4)
        # Step 8j: the search box, chips and count in one Column, so fit_items_page can hide
        # all three at once (on a phone, while the panel is open).
        self.list_tools = ft.Column([self.search_field, self.chips,
                                     ft.Row([self.count_text, self.select_button],
                                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                     self.pager, self.bulk_bar], spacing=12)
        self.item_list = ft.ListView(spacing=2, expand=True)   # empty for now: refresh_items fills it
        # Step 8d: the detail panel, on the right of the list. visible=False hides it until
        # an item is clicked; show_detail fills it and shows it.
        self.detail = ft.Container(width=360, padding=20, border_radius=12,
                                   bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, visible=False)
        # Not set_content: its Column scrolls, and a ListView can't sit inside something that
        # scrolls too. Here only the list scrolls, so the search box stays at the top.
        self.content.content = ft.Column(
            # The title on the left, Add item (step 8g) on the right.
            [ft.Row([ft.Text("Items", size=28, weight=ft.FontWeight.BOLD),
                     ft.FilledButton("Add item", icon=ft.Icons.ADD, on_click=self.add_dialog)],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
             self.list_tools,
             # list | panel, side by side. expand=True on the Row gives it all the height left.
             ft.Row([self.item_list, self.detail], expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.START, spacing=16)],
            spacing=12, expand=True,
        )
        self.show_detail()                     # coming back to Items keeps the open panel
        self.refresh_items()                   # fill the list for the first time (and redraw)

    def filter_chip(self, key):
        # A Chip is a small pill-shaped toggle. selected = drawn highlighted.
        # on_select runs when it's clicked; the lambda remembers which chip this is (key).
        return ft.Chip(label=ft.Text(FILTERS[key]), selected=key == self.filter,
                       on_select=lambda e: self.set_filter(key))

    def set_filter(self, key):
        self.filter = key
        self.page_number = 0                   # (2026-12-19) a new filter starts at page 1
        # zip pairs each chip on screen with its key ("All", "Door", ...), in the same order.
        for chip, chip_key in zip(self.chips.controls, FILTERS):
            chip.selected = chip_key == key        # only the clicked chip stays selected
        self.refresh_items()

    def refresh_items(self):
        """Redraw the list from self.search_text and self.filter. Every change ends here."""
        found = self.matching_items()
        # (2026-12-19, Claude) Only ONE PAGE of rows is drawn, so a job with thousands of items
        # stays quick. Page 0 is found[0:100], page 1 is found[100:200], and so on.
        # -(-a // b) is "a divided by b, rounded UP": 250 items -> 3 pages. max(1, ...): an
        # empty list still has one (empty) page.
        pages = max(1, -(-len(found) // PAGE_SIZE))
        self.page_number = min(self.page_number, pages - 1)   # e.g. the list shrank after a delete
        start = self.page_number * PAGE_SIZE
        shown = found[start:start + PAGE_SIZE]
        self.item_list.controls = [self.item_tile(item) for item in shown]
        if pages > 1:                          # "101-200 of 2823 items"
            self.count_text.value = f"{start + 1}-{start + len(shown)} of {len(found)} items"
        else:
            self.count_text.value = f"{len(found)} items"
        self.pager.visible = pages > 1
        self.page_text.value = f"Page {self.page_number + 1} of {pages}"
        self.prev_button.disabled = self.page_number == 0
        self.next_button_page.disabled = self.page_number >= pages - 1
        self.refresh_bulk_bar()                # (2026-12-19) "N selected" and the stage buttons
        self.page.update()                     # send the new rows and count to the screen

    def stage_color(self, item):
        """The stage's colour: grey, amber, purple (Constrained) or green (like the dashboard)."""
        # .get(key, default): the stage's colour, or amber for a stage name not in the dict.
        return theme.STAGE_COLORS.get(item.stage_name(), theme.IN_PROGRESS)

    def matching_items(self):
        """STEP 8c. Return a list of the project's items that pass BOTH the filter and the search,
        in the order self.project.all_items() gives them.

        Think of it as keep-or-skip for each item. SKIP it (continue) when:
            - self.filter is "Door", "Device" or "Camera" and the item is a different kind
                  (ui.item_kind(item) gives "Door", "Device" or "Camera")
            - self.filter is "Not complete" and the item IS complete      (item.is_complete())
            - it doesn't match the search                                 (item.matches(self.search_text))
        Otherwise KEEP it (append it to the result).

        "All" skips nothing. And you don't need a special case for an empty search:
            item.matches("") is always True, because "" is "in" every string.
        Hint: self.filter in ("Door", "Device", "Camera") tests for any of the three at once.
        """
        result = []
        for item in self.project.all_items():
            # (2026-12-13) A device on a door is shown inside its door's panel, not as a row.
            if isinstance(item, Device) and item.door is not None:
                continue
            if self.filter in ("Door", "Device", "Camera") and self.filter != ui.item_kind(item):
                continue
            if self.filter == "Not complete" and item.is_complete():
                continue
            # (2026-12-13) Constrained: the item, or for a door, one of its devices.
            # Read it as: skip the item when the Constrained chip is on AND the item is
            # NOT (constrained itself, OR a door with any constrained device).
            # The brackets matter: "not" applies to everything inside them.
            if self.filter == "Constrained" and not (item.is_constrained() or (
                    isinstance(item, Door) and any(d.is_constrained() for d in item.devices))):
                continue
            # (2026-12-13) A door also matches when one of its devices does, so searching a
            # reader's ID or label finds the door it's on.
            # any(...) stops at the first device that matches, so a big door is still quick.
            found = item.matches(self.search_text) or (
                isinstance(item, Door) and any(d.matches(self.search_text) for d in item.devices))
            if not found:
                continue
            result.append(item)
        return result

    def item_tile(self, item):
        """STEP 8c. Return one row of the list for an item, a ListTile like project_tile's:

            [icon]  260.3 - PHX53-CFS11X-303               Devices mounted
                    Door · Level 1 lobby

            leading   ft.Icon(<the kind's icon>, color=self.stage_color(item))
                          the icon comes from the KIND_ICONS dict (top of this file):
                          KIND_ICONS["Door"] -> ft.Icons.DOOR_FRONT_DOOR
            title     ft.Text(item.name, weight=ft.FontWeight.BOLD)
            subtitle  ft.Text(f"... · ...")  the kind, " · ", then item.location
            trailing  ft.Text(item.stage_name())

        Use ui.item_kind(item) for the kind (you need it twice: store it in a variable first).

        STEP 8d: add two more things to the ListTile, so a row can be clicked and highlighted:
            on_click   a lambda that calls self.select_item(item)       (like project_tile's)
            selected   True for the row whose panel is open:  item is self.selected
                       ("is" asks "the very same object?", which is what you want here)
        """
        kind = ui.item_kind(item)              # worked out once, used twice below
        # (2026-12-13) The second line skips a blank location (no dangling "Door ·"), and a
        # door says how many devices it has, since they no longer have rows of their own.
        parts = [kind, item.location]
        if isinstance(item, Door) and item.devices:
            count = len(item.devices)
            # "1 device" but "2 devices": the one-line if/else adds an s only when needed.
            parts.append(f"{count} device{'s' if count > 1 else ''}")
        elif isinstance(item, Door):           # (2026-12-19) its stage can't follow devices
            parts.append("⚠ no devices")
        if item.is_constrained():              # (2026-12-19) why it's blocked
            parts.append(f"⊘ {item.blocked_by() or 'no reason given'}")
        # Highlighted when it's open, or when one of ITS devices is open in the panel
        # (the device has no row of its own, so its door's row shows where you are).
        # isinstance comes first: if nothing is open, self.selected is None, and "and" stops
        # there without ever asking None for a .door (which would be an error).
        open_here = item is self.selected or (
            isinstance(self.selected, Device) and self.selected.door is item)
        # (2026-12-19, Claude) Select mode: a tick box instead of the icon, and a tap ticks the
        # row instead of opening it. "item in self.chosen" compares objects, like "is".
        if self.selecting:
            return ft.ListTile(
                leading=ft.Checkbox(value=item in self.chosen,
                                    on_change=lambda e: self.toggle_chosen(item)),
                title=ft.Text(item.name, weight=ft.FontWeight.BOLD),
                subtitle=ft.Text(" · ".join(part for part in parts if part)),
                trailing=ft.Text(item.stage_name(), color=self.stage_color(item)),
                on_click=lambda e: self.toggle_chosen(item),
                selected=item in self.chosen,
            )
        # A ListTile is a ready-made row: icon on the left, two lines of text, something on the right.
        return ft.ListTile(
            leading=ft.Icon(KIND_ICONS[kind], color=self.stage_color(item)),
            title=ft.Text(item.name, weight=ft.FontWeight.BOLD),
            # join only the parts that aren't blank: "Door · 2 devices", never "Door ·  · ..."
            subtitle=ft.Text(" · ".join(part for part in parts if part)),
            trailing=ft.Text(item.stage_name()),
            on_click=lambda e: self.select_item(item),
            selected=open_here
        )

    # ---------- Select mode: bulk stage changes (2026-12-19, Claude, at Joseph's request) ----------
    def toggle_selecting(self, e):
        """The Select / Done button: turn Select mode on or off. Turning it on closes the panel
        (a tap now ticks a row instead of opening it); turning it off forgets the ticks."""
        self.selecting = not self.selecting
        self.chosen = []
        self.select_button.content = "Done" if self.selecting else "Select"
        self.select_button.icon = ft.Icons.CLOSE if self.selecting else ft.Icons.CHECKLIST
        if self.selecting:
            self.selected = None
            self.show_detail()
        self.refresh_items()

    def toggle_chosen(self, item):
        """A tap on a row in Select mode: tick it, or untick it if it was ticked."""
        if item in self.chosen:
            self.chosen.remove(item)
        else:
            self.chosen.append(item)
        self.refresh_items()

    def choose_all_shown(self, e):
        """"Select all shown": tick every row on the current page (what the search, filter and
        page show). To tick more, tick this page, go to the next, and Select all shown again."""
        start = self.page_number * PAGE_SIZE
        on_page = self.matching_items()[start:start + PAGE_SIZE]
        self.chosen += [item for item in on_page if item not in self.chosen]   # adds, never removes
        self.refresh_items()

    def go_to_page(self, number):
        """(2026-12-19, Claude) The < and > buttons: show another page of the list, from the top."""
        self.page_number = max(0, number)      # refresh_items keeps it below the last page
        self.refresh_items()
        # Back to the top row of the new page. scroll_to is async in Flet 1.1 (it waits for the
        # app to answer), so page.run_task starts it in the background instead of us waiting.
        self.page.run_task(self.item_list.scroll_to, offset=0)

    def refresh_bulk_bar(self):
        """Fill in the bar under the count: how many are ticked, Select all shown, and one
        button per stage. Hidden outside Select mode. The stage buttons are greyed out until
        something is ticked."""
        self.bulk_bar.visible = self.selecting
        if not self.selecting:
            return
        stage_buttons = [ft.OutlinedButton(stage, on_click=lambda e, stage=stage: self.apply_bulk(stage),
                                           disabled=not self.chosen,
                                           style=ft.ButtonStyle(color=theme.STAGE_COLORS.get(stage)))
                         for stage in models.STAGES]
        self.bulk_bar.controls = [
            ft.Row([ft.Text(f"{len(self.chosen)} selected", weight=ft.FontWeight.BOLD),
                    ft.TextButton("Select all shown", on_click=self.choose_all_shown)], wrap=True),
            ft.Text("Set them all to:", size=13),
            ft.Row(stage_buttons, wrap=True, spacing=8),
        ]

    def apply_bulk(self, stage):
        """A stage button in Select mode: set every ticked item to stage (models.set_stage_many:
        a door takes its devices with it, except to Constrained), save once, leave Select mode,
        and offer Undo for the lot."""
        if stage == "Constrained":             # (2026-12-19) ask why first, then come back here
            self.reason_dialog(f"Why are these {len(self.chosen)} constrained?",
                               lambda reason: self.finish_bulk(stage, reason))
            return
        self.finish_bulk(stage)

    def finish_bulk(self, stage, reason=""):
        """apply_bulk's second half, after the reason pop-up when it's Constrained."""
        count = len(self.chosen)
        with self.as_me():                     # (2026-12-19) history records who
            changed = models.set_stage_many(self.chosen, stage, reason)
        self.save()
        self.selecting = True                  # toggle_selecting flips it off and tidies up
        self.toggle_selecting(None)
        self.page.show_dialog(ft.SnackBar(
            ft.Text(f"Set {count} item{'s' if count != 1 else ''} to {stage}."), action="Undo",
            on_action=lambda e: self.undo_bulk(changed)))

    def undo_bulk(self, changed):
        """Undo's handler for a bulk change: put every item back, then save and redraw."""
        with self.as_me():
            models.undo_many(changed)
        self.save()
        self.show_detail()
        self.refresh_items()

    def on_search(self, e):
        """STEP 8c. The search box's handler: Flet calls it after every key you type.

        e.control is the control that fired the event: here, the search TextField itself,
        and e.control.value is the text in it right now.
            1. save that text in self.search_text
            2. call self.refresh_items()   (it redraws the list AND calls page.update())
        """
        self.search_text = e.control.value     # e.control = the search box; .value = its text
        self.page_number = 0                   # (2026-12-19) a new search starts at page 1
        self.refresh_items()

    # ---------- Detail panel (step 8d) ----------
    def as_me(self):
        """(2026-12-19, Claude) Wrap a change in  with self.as_me():  so its history entries
        record who made it: the signed-in name in the web version, none in the desktop window
        (see changes_by in models.py)."""
        return models.changes_by(self.user or "")

    def save(self):
        """Write the open project to its file (with the .bak backup, as always).
        (2026-12-19) Saves take turns (SAVE_LOCK), and the other phones are told to redraw."""
        with SAVE_LOCK:
            storage.save_project(self.project, self.folder)
        self.tell_others({"project": self.project.name})

    def select_item(self, item):
        """Open the panel for item. Called by a row's on_click."""
        self.selected = item
        self.show_detail()
        self.refresh_items()                   # redraw the rows, so the clicked one is highlighted

    def close_detail(self, e):
        self.selected = None
        self.show_detail()                     # with nothing selected, this hides the panel
        self.refresh_items()

    def show_detail(self):
        """Rebuild the panel from self.selected. Doesn't call page.update(): the caller does
        (usually through refresh_items), so the screen redraws once, not twice."""
        item = self.selected
        if item is None:
            self.detail.visible = False
            self.fit_items_page()              # step 8j: on a phone, the list comes back
            return
        kind = ui.item_kind(item)

        # The lines details() gives (Location, Device type, Label, Door, Switch...), minus the
        # three the panel already shows in its own way.
        info = [ft.Text(line, size=13) for line in item.details()
                if not line.startswith(("ID:", "Type:", "Stage:", "Devices:", "Door:", "Photos:"))
                and not is_blank_line(line)]
        # (2026-12-13) "Devices:" is shown as a proper list below, and a door device's
        # "Door:" is the link in the top-left corner instead.
        # is_blank_line also drops lines with nothing to say, like "Location: " or
        # "Switch: none" (2026-12-13, Claude). The terminal app still shows them.

        # One stage_step per stage, top to bottom. enumerate gives each stage's index (0, 1, 2...).
        # Step 8i: each one sits in a clickable Container (ink = the ripple when it's tapped).
        # index=index in the lambda: each line remembers ITS OWN index. Without it, every
        # lambda would see index as it is when the loop has finished: the last stage.
        steps = [ft.Container(self.stage_step(index, stage), border_radius=8, ink=True,
                              # step 8j: taller lines on a phone, so a finger hits the right one
                              padding=ft.Padding.symmetric(vertical=12 if self.phone else 4, horizontal=6),
                              tooltip=f"Set to {stage}",
                              on_click=lambda e, index=index: self.jump_to_stage(index))
                 for index, stage in enumerate(item.STAGES)]

        # The big button says what it will do. disabled=True greys it out and ignores clicks.
        if item.is_complete():
            label = "Complete"
        else:
            label = f"Next stage: {item.next_stage_name()}"    # (2026-12-13) skips Constrained
        self.next_button = ft.FilledButton(label, icon=ft.Icons.ARROW_FORWARD, height=52,
                                           disabled=item.is_complete(), on_click=self.next_stage)
        self.back_button = ft.TextButton("Back one stage", icon=ft.Icons.UNDO,
                                         disabled=item.stage == 0, on_click=self.back_stage)
        # (2026-12-13) Mark it blocked. The Next button then reads "Next stage: In progress".
        # (2026-12-19) It asks why (reason_dialog). Already Constrained: it changes the reason.
        self.constrained_button = ft.OutlinedButton(
            "Change reason" if item.is_constrained() else "Constrained", icon=ft.Icons.BLOCK,
            tooltip="Blocked: pick why", disabled=item.is_complete(), on_click=self.mark_constrained)

        # Notes: one line each, or a hint when there are none. Then a box to add one
        # (pressing Enter in the box does the same as the send button).
        notes = [ft.Text(f"• {note}", size=14) for note in item.notes]
        if not notes:
            notes = [ft.Text("No notes yet.", italic=True, size=14)]
        self.note_field = ft.TextField(hint_text="Add a note", dense=True, expand=True,
                                       on_submit=self.add_note)

        # (2026-12-13) Top-left: the kind, or for a device on a door, a link back to the door.
        # It's a button that opens the door, the same way clicking the door's row would.
        # door=item.door: the lambda keeps its own copy of the door (same trick as index=index
        # in the stage list below), so it doesn't depend on what item means later.
        if isinstance(item, Device) and item.door is not None:
            corner = ft.TextButton(f"Door {item.door.name}", icon=ft.Icons.ARROW_BACK,
                                   tooltip="Back to the door",
                                   on_click=lambda e, door=item.door: self.select_item(door))
        else:
            corner = ft.Text(kind.upper(), size=12, weight=ft.FontWeight.BOLD)
        # (2026-12-13) A door lists its devices: type, ID/label, stage, and a Next-stage arrow.
        # Built as a list (empty for cameras and devices), then unpacked into the panel with
        # *devices below, like *info and *steps. An empty list adds nothing.
        devices = []
        if isinstance(item, Door):
            devices = [ft.Divider(), ft.Text(f"Devices ({len(item.devices)})", weight=ft.FontWeight.BOLD)]
            devices += [self.device_tile(device) for device in item.devices]   # += adds a list's items on the end
            if not item.devices:
                devices.append(ft.Text("No devices on this door.", italic=True, size=14))
            # (2026-12-21, Claude, at Joseph's request) Add a device straight onto this door:
            # the Add item pop-up, set to Device with this door filled in (add_device_to_door).
            devices.append(ft.TextButton("Add device", icon=ft.Icons.ADD,
                                         tooltip=f"Add a device to door {item.item_id}",
                                         on_click=lambda e, door=item: self.add_dialog(e, door)))

        # (2026-12-19, Claude) A device gets a Move button (to another door, or off its door).
        move_button = []
        if isinstance(item, Device):
            move_button = [ft.IconButton(ft.Icons.SWAP_HORIZ, tooltip="Move to another door",
                                         on_click=self.move_dialog)]
        self.detail.content = ft.Column([
            # The kind (or the link back to the door) on the left; Edit (step 8h), Delete
            # (step 8i) and close (X) buttons on the right.
            ft.Row([corner,
                    ft.Row([*move_button,                  # (2026-12-19) devices only: [] for others
                            ft.IconButton(ft.Icons.EDIT, tooltip="Edit", on_click=self.edit_dialog),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete",
                                          on_click=self.delete_item_dialog),          # step 8i
                            ft.IconButton(ft.Icons.CLOSE, tooltip="Close", on_click=self.close_detail)],
                           spacing=0)],
                   # wrap (2026-12-19): with a long door link and the Move button, the buttons
                   # drop under the link on a phone instead of pushing Close off the edge
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Text(item.name, size=20, weight=ft.FontWeight.BOLD),
            *info,
            *devices,                          # (2026-12-13) near the top, so they're seen first
            ft.Divider(),                      # a thin horizontal line
            *steps,
            self.next_button,
            ft.Row([self.constrained_button, self.back_button], wrap=True),
            ft.Divider(),
            ft.Text("Notes", weight=ft.FontWeight.BOLD),
            *notes,
            ft.Row([self.note_field,
                    ft.IconButton(ft.Icons.SEND, tooltip="Add note", on_click=self.add_note)]),
            ft.Divider(),
            *self.photo_section(item),         # (2026-12-19) Photos: thumbnails + Add photo
            # (Step 9, Claude) When each stage was reached, newest first. Empty until step 9a
            # works, and for changes made before step 9 (no dates were kept then).
            ft.Divider(),
            ft.Text("History", weight=ft.FontWeight.BOLD),
            *([ft.Text(line, size=13) for line in history_lines(item)]
              or [ft.Text("No dated stage changes yet.", italic=True, size=13)]),
        ], spacing=8, scroll=ft.ScrollMode.AUTO)   # the panel scrolls on its own if it's long
        self.detail.visible = True
        self.fit_items_page()                  # step 8j: on a phone, the panel takes the whole page

    def fit_items_page(self):
        """STEP 8j. Arrange the Items page for the screen. show_detail calls this every time
        it opens, changes or closes the panel, after it has set self.detail.visible.

        Four controls to set:
            self.list_tools     the search box, filter chips and count   (.visible)
            self.item_list      the rows                                 (.visible)
            self.detail         the panel           (.visible, .width, .expand)

            wide (not self.phone)       everything as it was before step 8j:
                list_tools and item_list visible
                detail.width = 360, detail.expand = False
                detail.visible: leave it alone (show_detail has set it already)

            phone, no item open         the list only (detail is already hidden)
                list_tools and item_list visible

            phone, an item open         the panel only, the whole width
                list_tools and item_list hidden
                detail.width = None (no fixed width), detail.expand = True

        Notice the list parts are hidden in only ONE of the three cases: phone AND an item
        open. So each .visible can be ONE line: visible = not (that case).
        "An item is open" is  self.selected is not None.
        Hint: put the case in a variable first, e.g.  panel_only = self.phone and ...
        For the panel's size, an if / else on that same variable is the clearest.
        """
        panel_only = self.phone and self.selected is not None
        self.list_tools.visible = not panel_only
        self.item_list.visible = not panel_only 
        if panel_only:
            self.detail.width =  None
            self.detail.expand = True
        else:
            self.detail.width = 360
            self.detail.expand = False
        
    def device_tile(self, device):
        """(2026-12-13) One device in its door's panel. Click it to open the device; the
        arrow moves it on one stage without leaving the door."""
        # The second line: ID · label · stage (the label is often blank: join skips it below).
        extra = [device.item_id, device.label, device.stage_name()]
        # The arrow's tooltip (the hint you see when the mouse rests on it).
        if device.is_complete():
            arrow_tip = "Complete"
        else:
            arrow_tip = f"Next stage: {device.next_stage_name()}"
        return ft.ListTile(
            dense=True, content_padding=ft.Padding.only(left=4),
            leading=ft.Icon(KIND_ICONS["Device"], color=self.stage_color(device)),
            # "a or b": a if it isn't blank, otherwise b. A device with no type shows its ID.
            title=ft.Text(device.device_type or device.item_id, weight=ft.FontWeight.BOLD),
            subtitle=ft.Text(" · ".join(part for part in extra if part)),
            # Two things to click: the arrow (moves the device on, the door stays open) and the
            # rest of the row (opens the device in the panel). Flet sends a click on the arrow
            # to the arrow only, not to the row underneath it.
            trailing=ft.IconButton(ft.Icons.ARROW_FORWARD, tooltip=arrow_tip, disabled=device.is_complete(),
                                   on_click=lambda e: self.advance_device(device)),
            on_click=lambda e: self.select_item(device),
        )

    def mark_constrained(self, e):
        """(2026-12-13) The Constrained button: mark the open item blocked, with Undo.
        (2026-12-19, Claude, at Joseph's request) It asks WHY first (reason_dialog)."""
        item = self.selected
        self.reason_dialog(f"Why is {item.name} constrained?",
                           lambda reason: self.constrain_item(item, reason), item.constraint)

    def constrain_item(self, item, reason):
        """The reason pop-up's Save: mark item Constrained with that reason, with Undo."""
        old, old_reason = item.stage, item.constraint   # BEFORE changing it: Undo needs them
        with self.as_me():                     # (2026-12-19) history records who
            item.constrain(reason)             # a door device also makes its door Constrained (models.py)
        self.save()                            # then the usual steps: save, redraw panel and list
        self.show_detail()
        self.refresh_items()
        self.offer_undo(f"{item.name}: Constrained ({reason or 'no reason given'})", item, old, old_reason)

    # ---------- Why is it constrained? (2026-12-19, Claude, at Joseph's request) ----------
    def reason_dialog(self, title, on_save, current=""):
        """A pop-up to pick why something is Constrained (models.CONSTRAINT_REASONS), with a
        box for a few more words. Save calls on_save(reason text), e.g.
            "Waiting on another trade: drywall"      or just      "No power"
        current: the reason it has now, so "Change reason" starts on it."""
        group = models.reason_group(current) if current else models.CONSTRAINT_REASONS[0]
        if group not in models.CONSTRAINT_REASONS:
            group = "Other"
        # The words after "reason: " (or a whole typed reason, for Other) go in the box.
        extra = current.split(": ", 1)[1] if ": " in current else ("" if current == group else current)
        self.reason_choice = ft.RadioGroup(value=group, content=ft.Column(
            [ft.Radio(value=reason, label=reason) for reason in models.CONSTRAINT_REASONS], spacing=0))
        self.reason_field = ft.TextField(label="More detail (optional)", value=extra, dense=True,
                                         hint_text="e.g. drywall, lift broken, part on order")
        self.reason_save = lambda e: self.save_reason(on_save)
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(title),
            content=ft.Column([self.reason_choice, self.reason_field], tight=True,
                              width=self.dialog_width(400), spacing=8, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Save", on_click=self.reason_save)],
        ))

    def save_reason(self, on_save):
        """The reason pop-up's Save button: close it, then hand the reason text on."""
        reason = models.with_detail(self.reason_choice.value, self.reason_field.value or "")
        self.page.pop_dialog()
        on_save(reason)

    def advance_device(self, device):
        """(2026-12-13) The arrow on a device in its door's panel: one stage on, with Undo."""
        if device.is_complete():               # the arrow is greyed out then, but be safe anyway
            return
        old, old_reason = device.stage, device.constraint   # for Undo
        with self.as_me():
            device.advance()                   # the device, not self.selected (that's the door)
        self.save()
        self.show_detail()                     # the door's panel again, with the device's new stage
        self.refresh_items()                   # the door's row too: its stage may have followed
        self.offer_undo(f"{device.name}: {device.stage_name()}", device, old, old_reason)

    def add_note(self, e):
        """Add what's typed in the note box to the open item, save, and redraw the panel."""
        text = self.note_field.value.strip()
        if not text:                           # ignore an empty box
            return
        if self.user:                          # (2026-12-19) web version: who wrote it
            text = f"{self.user}: {text}"
        self.selected.add_note(text)
        self.save()
        self.show_detail()                     # a new, empty note box and the new note in the list
        self.page.update()

    # ---------- photos (2026-12-19, Claude, at Joseph's request) ----------
    # Crew and admins can both add and delete photos. Newest first, no limit. The files live
    # in data/photos/<project>/ (proxgress/photos.py); the item keeps one entry per photo.

    def photo_section(self, item):
        """The panel's Photos part: a heading with the Add photo button, then a small
        picture per photo (tap one to open it), or a hint when there are none."""
        self.photo_button = ft.TextButton("Add photo", icon=ft.Icons.ADD_A_PHOTO,
                                          tooltip="Take a photo or choose one", on_click=self.add_photos)
        self.photo_ring = ft.ProgressRing(width=18, height=18, stroke_width=2, visible=False)
        self.photo_status = ft.Text("", size=12, italic=True, visible=False)
        thumbs = [self.photo_thumb(entry) for entry in item.photos]
        return [
            ft.Row([ft.Text(f"Photos ({len(item.photos)})", weight=ft.FontWeight.BOLD),
                    ft.Row([self.photo_ring, self.photo_button], spacing=4)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                   key=ft.ScrollKey("photos")),   # so back_to_photos can scroll here
            self.photo_status,
            ft.Row(thumbs, wrap=True, spacing=6, run_spacing=6) if thumbs
            else ft.Text("No photos yet.", italic=True, size=14),
        ]

    def photo_thumb(self, entry):
        """One small square picture. entry=entry: each one remembers its own photo."""
        data = photos.read_bytes(photos.thumb_path(self.project.name, entry["file"], self.folder))
        size = 84 if self.phone else 96
        if data is None:                       # file missing (deleted elsewhere, or a restore)
            picture = ft.Icon(ft.Icons.BROKEN_IMAGE, size=40)
        else:
            picture = ft.Image(src=data, width=size, height=size, fit=ft.BoxFit.COVER)
        return ft.Container(picture, width=size, height=size, border_radius=6,
                            clip_behavior=ft.ClipBehavior.HARD_EDGE, ink=True,
                            alignment=ft.Alignment.CENTER, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                            tooltip=entry.get("caption") or "Open photo",
                            on_click=lambda e, entry=entry: self.show_photo(entry))

    def back_to_photos(self):
        """Redraw the panel after a photo change, and scroll it back down to the Photos part.
        (Redrawing builds a new panel, which starts at the top: on a phone, the photos would
        be off the screen every time.) scroll_to is async, so it goes through run_task."""
        self.show_detail()
        self.page.update()
        self.page.run_task(self.detail.content.scroll_to, scroll_key="photos", duration=0)

    def set_photo_busy(self, text):
        """While photos are being added: spinner and a line of progress; text "" = done."""
        busy = bool(text)
        self.photo_ring.visible = self.photo_status.visible = busy
        self.photo_status.value = text
        self.photo_button.disabled = busy
        self.page.update()

    async def add_photos(self, e):
        """The Add photo button. On a phone the browser offers the camera or the gallery;
        on the desktop it's the usual "choose a file" window. Several at once is fine."""
        item, project_name = self.selected, self.project.name
        # with_data=True: in a browser, the phone sends the pictures themselves (it has no
        # file path the Pi could open). The desktop window gets paths instead.
        # cancel_upload_on_window_blur=False: on a phone, opening the CAMERA takes the focus
        # away from the browser, which Flet would otherwise treat as "cancelled".
        files = await ft.FilePicker().pick_files(
            dialog_title="Choose photos", file_type=ft.FilePickerFileType.IMAGE, allow_multiple=True,
            with_data=self.page.web, cancel_upload_on_window_blur=False)
        if not files:                          # cancelled
            return
        if storage.space_left(self.folder) < storage.PHOTO_RESERVE:   # (2026-12-19) keep saves working
            self.page.show_dialog(ft.SnackBar(ft.Text(
                f"Not enough space on the Pi for photos ({storage.space_text(storage.space_left(self.folder))} "
                "left). Free some space first."), duration=6000))
            self.page.update()
            return
        pictures = [(f.name, f.bytes if f.bytes is not None else photos.read_bytes(f.path) if f.path else None)
                    for f in files]

        added, problems = 0, []
        self.set_photo_busy(f"Adding {len(files)} photo{'s' if len(files) > 1 else ''}...")
        for name, data in pictures:
            if data is None:
                problems.append(f"{name}: could not be read")
                continue
            try:
                # In a thread: shrinking a big photo takes a second, and the app (other
                # phones too) shouldn't freeze meanwhile.
                file_name = await asyncio.to_thread(photos.save_photo, data, project_name, self.folder)
            except ValueError as error:
                problems.append(f"{name}: {error}")
                continue
            item.add_photo(file_name, by=self.user or "")
            added += 1
        if added:
            self.save()
        self.set_photo_busy("")
        message = f"Added {added} photo{'s' if added != 1 else ''} to {item.name}."
        if problems:
            message += " Not added: " + "; ".join(problems)
        self.page.show_dialog(ft.SnackBar(ft.Text(message), duration=6000 if problems else 4000))
        if self.selected is item:              # still open: redraw it with the new pictures
            self.back_to_photos()
        else:
            self.page.update()

    def show_photo(self, entry):
        """A photo full size, who added it and when, its caption (editable), and Delete."""
        item = self.selected
        data = photos.read_bytes(photos.photo_path(self.project.name, entry["file"], self.folder))
        width = self.dialog_width(720)
        if data is None:
            picture = ft.Text("This photo's file is missing.", italic=True)
        else:
            picture = ft.Image(src=data, width=width, fit=ft.BoxFit.CONTAIN)
        caption_field = ft.TextField(label="Caption (optional)", value=entry.get("caption", ""),
                                     max_length=80, dense=True, width=width)
        who = f"Added by {entry['by']}, " if entry.get("by") else "Added "
        self.photo_caption_field = caption_field

        def save_caption(e):
            item.set_caption(entry["file"], caption_field.value or "")
            self.save()
            self.page.pop_dialog()
            if self.selected is item:
                self.back_to_photos()
            else:
                self.page.update()

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(item.name),
            content=ft.Column([picture, ft.Text(f"{who}{entry.get('at', '')}", size=12, italic=True),
                               caption_field],
                              tight=True, width=width, spacing=8, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Delete", icon=ft.Icons.DELETE_OUTLINE,
                                   style=ft.ButtonStyle(color=ft.Colors.ERROR),
                                   on_click=lambda e: self.confirm_delete_photo(item, entry)),
                     ft.TextButton("Close", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Save caption", on_click=save_caption)],
        ))

    def confirm_delete_photo(self, item, entry):
        """Ask before deleting (the photo dialog is replaced by this question)."""
        def delete(e):
            item.remove_photo(entry["file"])
            self.save()
            photos.delete_photo(self.project.name, entry["file"], self.folder)
            self.page.pop_dialog()
            self.page.show_dialog(ft.SnackBar(ft.Text(f"Photo deleted from {item.name}.")))
            if self.selected is item:
                self.back_to_photos()
            else:
                self.page.update()

        self.page.pop_dialog()
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Delete this photo?"),
            content=ft.Text("It's removed for everyone. (A backup that already has it keeps "
                            "its copy.)", width=self.dialog_width(380)),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Delete", icon=ft.Icons.DELETE,
                                     style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR),
                                     on_click=delete)],
        ))

    def stage_step(self, index, stage):
        """STEP 8d. Return one line of the panel's stage list, for the stage at position index:

            ✔  Not started           index BELOW the item's stage: done
            ◉  In progress           index EQUAL to the item's stage: where it is now (bold)
            ○  Complete              index ABOVE the item's stage: still to do
            (2026-12-13: Constrained is never ticked, and shows ⊘ when it's the current stage)

        Return ft.Row([icon, text]). The item is self.selected; its stage number is
        self.selected.stage (0 = the first stage, like index).

            done       ft.Icon(ft.Icons.CHECK_CIRCLE, color=theme.DONE)
            now        ft.Icon(ft.Icons.ADJUST, color=self.stage_color(self.selected))
                           (stage_color: amber while in progress, green once it's complete,
                            grey at "Not started")
            to do      ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, color=theme.NOT_STARTED)
            text       ft.Text(stage), with weight=ft.FontWeight.BOLD only for "now"

        Hint: if / elif / else on index compared with self.selected.stage. For the text, you can
        set a variable (weight = ft.FontWeight.BOLD or ft.FontWeight.NORMAL) in each branch.
        """
        current = self.selected.stage

        # (2026-12-13) Constrained is a side-track (see models.py), so it never gets a tick
        # for being "passed", and when it's the current stage it shows a block sign.
        # "!=" means "is not equal to".
        if index < current and stage != "Constrained":
            icon = ft.Icon(ft.Icons.CHECK_CIRCLE, color=theme.DONE)
            weight = ft.FontWeight.NORMAL
        elif index == current:
            now_icon = ft.Icons.BLOCK if stage == "Constrained" else ft.Icons.ADJUST   # ⊘ or ◉
            icon = ft.Icon(now_icon, color=self.stage_color(self.selected))
            weight = ft.FontWeight.BOLD
        else:
            icon = ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, color=theme.NOT_STARTED)
            weight = ft.FontWeight.NORMAL
        return ft.Row([icon, ft.Text(stage, weight=weight)])

    def next_stage(self, e):
        """STEP 8d. The big button's handler: move the open item on one stage.
        The four steps (see CHANGING DATA at the top of the file):
            1. self.selected.advance()       (your method from step 1)
            2. self.save()
            3. self.show_detail()
            4. self.refresh_items()
        The button is greyed out when the item is complete, so advance() can't be clicked
        into its "already complete" error.
        """
        with self.as_me():                     # (2026-12-19) history records who
            self.selected.advance()
        self.save()
        self.show_detail()
        self.refresh_items()

    def back_stage(self, e):
        """STEP 8d. "Back one stage", for a stage clicked by mistake. The same four steps as
        next_stage, but step 1 moves the stage DOWN by one. There's no method for that, so
        change self.selected.stage yourself.
        Never below 0: if the stage is already 0, do nothing at all (return straight away).
        """
        if self.selected.stage == 0:
            return
        with self.as_me():
            self.selected.go_back()            # (2026-12-13) was stage -= 1: see PREVIOUS_STAGE in models.py
        self.save()
        self.show_detail()
        self.refresh_items()

    # ---------- Import from a PDF (step 8e) ----------
    def import_dialog(self, e):
        """The Import PDF button's handler: open the pop-up that asks for the file and pages.
        (2026-12-21) In the web version the box can't be typed in: a typed path would be a
        file on the Pi, not on the phone. Browse sends the phone's PDF itself (browse_pdf)."""
        self.pdf_upload = None
        self.path_field = ft.TextField(label="Drawing PDF", expand=True, read_only=self.page.web,
                                       hint_text="Tap Browse to choose the PDF" if self.page.web
                                       else "Click Browse, or paste the file's path")
        self.browse_button = ft.OutlinedButton("Browse", icon=ft.Icons.FOLDER_OPEN, on_click=self.browse_pdf)
        self.pages_field = ft.TextField(label="Schedule pages", hint_text="e.g. 73-90",
                                        helper="Only the riser schedule sheets. Blank = every page (very slow).",
                                        on_submit=self.read_pdf)
        self.import_message = ft.Text()        # errors, or "Reading the PDF..."
        self.import_ring = ft.ProgressRing(width=20, height=20, visible=False)   # a spinner
        self.cancel_button = ft.TextButton("Cancel", on_click=self.close_import)
        self.read_button = ft.FilledButton("Read PDF", icon=ft.Icons.SEARCH, on_click=self.read_pdf)
        # modal=True: clicking outside the pop-up doesn't close it (it could be mid-read).
        self.import_box = ft.AlertDialog(
            modal=True,
            title=ft.Text("Import from a drawing PDF"),
            content=ft.Column([ft.Row([self.path_field, self.browse_button]),
                               self.pages_field,
                               ft.Row([self.import_ring, self.import_message])],
                              tight=True, width=self.dialog_width(480), spacing=16),
            actions=[self.cancel_button, self.read_button],
        )
        self.page.show_dialog(self.import_box)

    async def browse_pdf(self, e):
        """Open the computer's own "choose a file" window, and put the chosen file's path in
        the box. async + await: the app waits for you to pick, without freezing the window.
        (On Linux this needs the zenity program, which Raspberry Pi OS has.)
        (2026-12-21, Claude) WEB VERSION: a phone's browser never tells the app where a file
        is (path is None), so with_data=True sends the PDF's bytes instead, like photos do.
        They're kept in memory only (self.pdf_upload), never saved on the Pi, and forgotten
        when the pop-up closes. Up to the connection's limit (MESSAGE_LIMIT, 128 MB)."""
        files = await ft.FilePicker().pick_files(dialog_title="Choose the drawing PDF",
                                                 file_type=ft.FilePickerFileType.CUSTOM,
                                                 allowed_extensions=["pdf"],
                                                 with_data=self.page.web,
                                                 cancel_upload_on_window_blur=False)
        if files:                              # an empty list = the window was cancelled
            if self.page.web:
                self.pdf_upload = (files[0].name, files[0].bytes)
                self.path_field.value = files[0].name
            else:
                self.path_field.value = files[0].path
            self.import_message.value = ""
            self.page.update()

    def set_reading(self, reading):
        """While the PDF is being read: spinner on, everything that could interfere greyed out."""
        self.import_ring.visible = reading
        for control in (self.path_field, self.browse_button, self.pages_field,
                        self.cancel_button, self.read_button):
            control.disabled = reading

    async def read_pdf(self, e):
        """The Read PDF button's handler. Runs your preview_import in a thread (see IMPORTING A
        PDF at the top of the file), then shows its report, or the error if it raised one."""
        self.set_reading(True)
        self.import_message.value = "Reading the PDF... this can take a minute or two."
        self.import_message.color = None
        self.page.update()                     # show the spinner BEFORE the slow part starts
        try:
            rows, report = await asyncio.to_thread(
                self.preview_import, self.path_field.value or "", self.pages_field.value or "")
        except (FileNotFoundError, ValueError) as err:     # the mistakes preview_import expects
            message = str(err)
        except Exception as err:                           # anything else: not a readable PDF
            message = f"Couldn't read that file as a PDF ({type(err).__name__})."
        else:                                  # no exception: show the preview
            self.pending_rows = rows
            self.show_import_preview(report)
            return
        self.set_reading(False)
        self.import_message.value = message
        self.import_message.color = ft.Colors.ERROR
        self.page.update()

    def show_import_preview(self, report):
        """Swap the pop-up's contents for the preview report, with Import / Cancel buttons."""
        lines = [ft.Text(line, size=13) for line in importer.format_report(report)]
        total = added_total(report)
        # (2026-12-13) A re-import can change nothing but reader labels: that still needs applying.
        # .get(key, 0): 0 if the report has no "labels_added" (e.g. a report made by older code).
        labels = report.get("labels_added", 0)
        # (2026-12-19, Claude) A revised drawing may change details of items already in the
        # project. They're listed in the report; this tick box says whether to update them.
        changed = len(report.get("changed", []))
        self.update_changed_box = ft.Checkbox(
            label=f"Also update the {changed} changed detail{'s' if changed != 1 else ''} from the drawing",
            value=True, visible=changed > 0)
        if total == 0 and labels == 0 and changed == 0:
            note = ft.Text("Nothing new to import.", weight=ft.FontWeight.BOLD)
            actions = [ft.FilledButton("Close", on_click=self.close_import)]
        else:
            note = ft.Text("Nothing has changed yet. Import to add these to the project.",
                           weight=ft.FontWeight.BOLD)
            actions = [ft.TextButton("Cancel", on_click=self.close_import),
                       # Says what it'll do: import items if there are any, else just fill in labels.
                       ft.FilledButton(f"Import {total} items" if total else
                                       f"Fill in {labels} labels" if labels else "Apply changes",
                                       icon=ft.Icons.DOWNLOAD_DONE,
                                       on_click=self.apply_import)]
        self.import_box.title = ft.Text("Import preview")
        # The list of devices without a door can be long: this part scrolls, the note doesn't.
        # Its height fits the lines (about 20 px each), up to 300 px; past that it scrolls.
        self.import_box.content = ft.Column(
            [note, ft.Column(lines, spacing=2, scroll=ft.ScrollMode.AUTO, height=min(300, 20 * len(lines))),
             self.update_changed_box],         # (2026-12-19) hidden when nothing changed
            tight=True, width=self.dialog_width(480), spacing=12)
        self.import_box.actions = actions
        self.page.update()

    def close_import(self, e):
        self.pending_rows = None               # forget the preview's rows
        self.pdf_upload = None                 # (2026-12-21) and the phone's PDF, if any
        self.page.pop_dialog()

    def preview_import(self, path, page_text):
        """STEP 8e. Read the PDF and try the import on a COPY of the project. Return a tuple:
        (rows, report). The real project must not change.

        This is the first half of main.py's import_pdf, without the input() and print():
        the pop-up already has what the user typed, and read_pdf shows the report.
            1. Tidy the path: strip spaces AND quote marks from both ends (a path pasted
               from a file manager often comes wrapped in quotes). Copy the .strip() line
               from main.py's import_pdf (this docstring would have to write it with a
               doubled backslash, which isn't what goes in the code).
            2. If the path is now empty, raise ValueError("Choose a PDF file first.")
            3. pages = importer.parse_page_range(page_text)
            4. rows = importer.read_pdf_rows(path, pages)
            5. The copy:  preview = Project.from_dict(self.project.to_dict())
               report = importer.import_rows(preview, rows)
            6. return rows, report

        Don't catch any errors here: read_pdf catches FileNotFoundError and ValueError and
        shows the message in red in the pop-up. That's why step 2 RAISES rather than returning.
        """
        path = path.strip().strip("'\"")
        if not path:
            raise ValueError("Choose a PDF file first.")
        pages = importer.parse_page_range(page_text)
        # (2026-12-21) Web version: read the PDF Browse sent (in memory). A typed path is
        # refused there: it would read a file on the Pi, not one from the phone.
        if self.page.web:
            if self.pdf_upload is None or self.pdf_upload[0] != path:
                raise ValueError("Tap Browse to choose the PDF.")
            if not self.pdf_upload[1]:
                raise ValueError("The PDF didn't arrive. Tap Browse and choose it again.")
            path = io.BytesIO(self.pdf_upload[1])          # pdfplumber reads it like a file
        rows = importer.read_pdf_rows(path, pages)
        preview = Project.from_dict(self.project.to_dict())
        report = importer.import_rows(preview, rows)
        return rows, report
    
    def apply_import(self, e):
        """STEP 8e. The "Import N items" button's handler: do the import for real.
        The rows are in self.pending_rows (read_pdf kept them from the preview).

        The four steps from CHANGING DATA, plus closing the pop-up:
            1. importer.import_rows(self.project, self.pending_rows)
               (keep what it returns: report = ...)
            2. self.save()
            3. self.close_import(None)     (closes the pop-up and forgets the rows)
            4. self.show_dashboard()       (new cards and bars; it calls page.update())
        Then say what happened at the bottom of the window. A SnackBar is a short message
        that slides up and disappears by itself:
            5. self.page.show_dialog(ft.SnackBar(ft.Text(f"Imported {...} items.")))
               with added_total(report) in the {...}
        """
        # (2026-12-19) update_changed: the preview's tick box (getattr: False if it never showed)
        box = getattr(self, "update_changed_box", None)
        with self.as_me():                     # new devices can change doors' stages
            report = importer.import_rows(self.project, self.pending_rows,
                                          update_changed=bool(box and box.visible and box.value))
        self.save()
        self.close_import(None)
        self.show_dashboard()
        self.page.show_dialog(ft.SnackBar(ft.Text(f"Imported {added_total(report)} items.")))

    # ---------- Export to CSV (step 8f) ----------
    def export_dialog(self, e, weekly=False):
        """The Export report button's handler: open the pop-up that asks for a file name.
        (2026-12-19) weekly=True: the Weekly report button, the same pop-up for the weekly
        report (what was completed and newly constrained this week, and what's still open)."""
        self.replace_ok = False
        self.export_weekly = weekly
        start = reports.week_start(models.today())
        name = f"{self.project.name} week {start.isoformat()}" if weekly else self.project.name
        self.export_field = ft.TextField(label="File name", value=name, suffix=".xlsx",
                                         autofocus=True, on_change=self.export_name_changed,
                                         on_submit=self.save_export)   # Enter = click Export
        self.export_message = ft.Text()        # the "already exists" warning goes here
        self.export_button = ft.FilledButton("Export", icon=ft.Icons.SAVE_ALT, on_click=self.save_export)
        count = len(self.project.all_items())
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Weekly report" if weekly else "Export report"),
            content=ft.Column([
                ft.Text(f"An Excel file in {reports.EXPORT_DIR} for the week since {short_date(start)}: "
                        "what was completed, what's newly constrained, and what's still open."
                        if weekly else
                        f"All {count} items go into an Excel report in {reports.EXPORT_DIR}: a summary, "
                        "then a tab each for doors, devices and cameras, stages in colour."),
                ft.Text("It's client data: keep it to the job, like the drawings.", size=12, italic=True),
                self.export_field,
                self.export_message,
            ], tight=True, width=self.dialog_width(480), spacing=12),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()), self.export_button],
        ))

    def ask_replace(self, path):
        """The first click on a name that's taken: warn, and turn Export into Replace.
        (See EXPORTING A CSV at the top of the file.)"""
        self.replace_ok = True                 # the next click means "yes, replace it"
        self.export_message.value = f"{path.name} already exists. Click Replace to write over it."
        self.export_message.color = ft.Colors.ERROR
        self.export_button.content = "Replace"
        self.page.update()

    def export_name_changed(self, e):
        """Typing in the name box: any "already exists" warning was about the old name, so undo it."""
        if self.replace_ok:
            self.replace_ok = False
            self.export_message.value = ""
            self.export_button.content = "Export"
            self.page.update()

    def save_export(self, e):
        """STEP 8f. The Export (or Replace) button's handler: write the CSV file.
        The second half of main.py's export_report, as a handler:

            1. name = export_file_name(<what's in the box>, self.project.name)
                  what's in the box: self.export_field.value
            2. Make the folder and the path, exactly as in export_report:
                  reports.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
                  path = reports.EXPORT_DIR / name
            3. The "are you sure?" (see EXPORTING A CSV at the top of the file):
                  if the path exists AND self.replace_ok is False:
                      self.ask_replace(path), then return (don't write anything yet)
            4. count = reports.export_xlsx(self.project.all_items(), path, self.project.name)   (was export_csv)
            5. self.page.pop_dialog()            (close the pop-up)
            6. self.page.show_dialog(ft.SnackBar(ft.Text(f"Exported {count} items to {path}")))

        No self.save() this time: exporting reads the project, it doesn't change it.
        Hint for step 3: path.exists() is True or False, and "not" flips True/False.
        """
        name = export_file_name(self.export_field.value, self.project.name)
        reports.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        path = reports.EXPORT_DIR / name
        if path.exists() and not self.replace_ok:
            self.ask_replace(path)
            return
        if getattr(self, "export_weekly", False):    # (2026-12-19) the Weekly report button
            count = reports.export_weekly_xlsx(self.project.all_items(), path, self.project.name, models.today())
            message = f"Weekly report ({count} completed this week) saved to {path}"
        else:
            count = reports.export_xlsx(self.project.all_items(), path, self.project.name)
            message = f"Exported {count} items to {path}"
        self.page.pop_dialog()
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))


    # ---------- Add an item (step 8g) ----------
    # Each box: (key in add_values, label). The label of "id" changes with the kind.
    ADD_BOXES = [("id", "Door number"), ("type", "Type (e.g. CARD READER, DOME)"),
                 ("label", "Label (e.g. CFS31X-152)"),
                 ("door", "Door number (blank = loose)"), ("location", "Location"),
                 ("switch", "Switch"), ("mount_height", "Mounting height")]
    # (The "CAD ID (optional)" box for doors was removed 2026-12-19 with CAD IDs.)
    # Which boxes each kind shows. Device "location" is only for a LOOSE device: door_changed
    # hides it while a door number is typed (a door device's location is its door's).
    KIND_BOXES = {"Door": ["id", "location"],
                  "Device": ["id", "type", "label", "door", "location"],
                  "Camera": ["id", "type", "location", "switch", "mount_height"]}
    ID_LABELS = {"Door": "Door number", "Device": "Device ID", "Camera": "Camera ID"}

    def add_dialog(self, e, door=None):
        """The Add item button's handler: open the pop-up, set up for a Door to start with.
        (2026-12-21) door: opened from a door's panel ("Add device"): the pop-up is for a
        Device on that door only (no kind chips, no door box), and saving goes back to the door."""
        self.add_to_door = door
        self.add_fields = {key: ft.TextField(label=label, dense=True, on_submit=self.save_new_item)
                           for key, label in self.ADD_BOXES}
        self.add_fields["door"].on_change = self.door_changed
        self.add_chips = ft.Row([ft.Chip(label=ft.Text(kind), on_select=lambda e, kind=kind: self.set_add_kind(kind))
                                 for kind in self.KIND_BOXES], spacing=8)
        self.add_message = ft.Text(color=ft.Colors.ERROR)       # problems show here, in red
        if door is not None:                   # (2026-12-21) the door is already chosen
            self.add_fields["door"].value = door.item_id
            self.add_chips.visible = False
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Add a device to door {door.item_id}" if door is not None else "Add an item"),
            scrollable=True,       # scrolls only if it doesn't fit (a small phone screen)
            content=ft.Column([self.add_chips, *self.add_fields.values(), self.add_message],
                              tight=True, width=self.dialog_width(420), spacing=12),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=self.save_new_item)],
        ))
        self.set_add_kind("Door" if door is None else "Device")

    def set_add_kind(self, kind):
        """A chip was clicked: highlight it, show only that kind's boxes, relabel the ID box."""
        self.add_kind = kind
        for chip, chip_kind in zip(self.add_chips.controls, self.KIND_BOXES):
            chip.selected = chip_kind == kind
        for key, field in self.add_fields.items():
            field.visible = key in self.KIND_BOXES[kind]
        if self.add_to_door is not None:
            self.add_fields["door"].visible = False            # (2026-12-21) fixed: not typed
        self.add_fields["id"].label = self.ID_LABELS[kind]
        self.add_message.value = ""
        self.door_changed(None)                # also calls page.update()

    def door_changed(self, e):
        """A device on a door takes the door's location, so hide Location while a door is typed."""
        if self.add_kind == "Device":
            self.add_fields["location"].visible = not (self.add_fields["door"].value or "").strip()
        self.page.update()

    def add_values(self):
        """Everything typed in the pop-up, as a dict of stripped strings (see ADDING AN ITEM)."""
        return {key: (field.value or "").strip() for key, field in self.add_fields.items()}

    def device_ids(self):
        """Every device ID in the project: loose ones AND the ones on doors. (project.devices
        alone is only the loose ones, so it can't tell you an ID is taken by a door device.)"""
        # (2026-12-19) The project can answer this itself now.
        return self.project.device_ids()

    def show_new_item(self, item):
        """Show the Items page with item's panel open. The search and filter are cleared,
        so the new item can't be hidden by them."""
        self.search_text = ""
        self.filter = "All"
        self.selected = item
        self.rail.selected_index = 2
        self.show_items()

    def add_item_to_project(self, kind, values):
        """STEP 8g. Make a kind ("Door", "Device" or "Camera") from values (add_values()'s
        dict), add it to self.project and return it. Any problem -> raise ValueError with a
        message for the user (save_new_item shows it); don't print or show anything here.

        Door:    values["id"] blank -> raise ValueError("Door number can't be empty")
                 door = Door(values["id"], values["location"])
                 self.project.add_door(door)        (it raises "door ... already exists" itself)
        Camera:  values["id"] blank -> raise ValueError("Camera ID can't be empty")
                 Camera(values["id"], values["type"], values["location"],
                        values["switch"], values["mount_height"])
                 self.project.add_camera(camera)    (raises for a taken ID itself)
        Device:  1. values["id"] blank -> raise ValueError("Device ID can't be empty")
                 2. ID in self.device_ids() -> raise ValueError(f"device {values['id']} already exists")
                    (project.add_device only checks LOOSE devices, so check all of them here)
                 3. device = Device(values["id"], values["type"])
                 4. values["door"] typed:
                        not in self.project.doors -> raise ValueError(f"no door {values['door']}")
                        otherwise  self.project.doors[values["door"]].add_device(device)
                    values["door"] blank (a loose device):
                        device.location = values["location"]
                        self.project.add_device(device)
        Then return the new item.

        This is main.py's add_door, add_device and add_camera in one, with raise ValueError
        where they had console.print(...) + return False. if / elif / else on kind.
        """
        if kind == "Door":
            if not values["id"]:
                raise ValueError("Door number can't be empty")
            door = Door(values["id"], values["location"])    # (CAD ID removed 2026-12-19)
            self.project.add_door(door)
            return door
        elif kind == "Camera":
            if not values["id"]:
                raise ValueError("Camera ID can't be empty")
            camera = Camera(values["id"], values["type"], values["location"], values["switch"], values["mount_height"])
            self.project.add_camera(camera)
            return camera
        else:
            if not values["id"]:
                raise ValueError("Device ID can't be empty")
            if values["id"] in self.device_ids():
                raise ValueError(f"device {values['id']} already exists")
            device = Device(values["id"], values["type"], values["label"])
            if values["door"]:
                if values["door"] not in self.project.doors:
                    raise ValueError(f"no door {values['door']}")
                self.project.doors[values["door"]].add_device(device)
                device.door.sync_with_devices()    # (2026-12-13) a new device can change the door's stage
                # (2026-12-19, Claude) A reader gets the door's standard devices too (door
                # contact / lock / REX), as on import. save_new_item says what was added.
                if importer.is_reader(device):
                    self.extra_added = importer.add_standard_devices(self.project, device.door)
            else:
                device.location = values["location"]
                self.project.add_device(device)
            return device
                
    def save_new_item(self, e):
        """STEP 8g. The Add button's handler (and Enter in any box).

            1. try:   item = self.add_item_to_project(self.add_kind, self.add_values())
               except ValueError as err:
                   put str(err) in self.add_message.value, self.page.update(), and return
                   (the pop-up stays open, so the user can fix what they typed)
            2. self.save()
            3. self.page.pop_dialog()
            4. self.show_new_item(item)
        """
        self.extra_added = []                  # (2026-12-19) filled in when a reader brings extras
        try:
            with self.as_me():                 # a new device can change its door's stage
                item = self.add_item_to_project(self.add_kind, self.add_values())
        except ValueError as err:
            self.add_message.value = str(err)
            self.page.update()
            return
        self.save()
        self.page.pop_dialog()
        if self.add_to_door is not None:
            # (2026-12-21) Added from a door's panel: stay on the door, its list now longer.
            # item.door, not self.add_to_door: the device went onto the project's door by its
            # number, which is the same door unless another phone reloaded the project meanwhile.
            self.select_item(item.door)
            self.page.show_dialog(ft.SnackBar(ft.Text(
                f"Added {item.item_id} to door {item.door.item_id}."
                + (" Also added: " + ", ".join(d.item_id for d in self.extra_added) if self.extra_added else ""))))
            self.add_to_door = None
            return
        self.show_new_item(item)
        if self.extra_added:                   # e.g. "Also added: 131.2-DC, 131.2-LOCK, 131.2-REX"
            self.page.show_dialog(ft.SnackBar(ft.Text(
                "Also added: " + ", ".join(device.item_id for device in self.extra_added))))


    # ---------- Edit an item (step 8h) ----------
    def edit_boxes(self, item):
        """Which of ADD_BOXES this item can change (see EDITING AN ITEM at the top)."""
        kind = ui.item_kind(item)
        if kind == "Device" and item.door is not None:       # on a door: no Location box
            return ["id", "type", "label"]
        return self.KIND_BOXES[kind] if kind != "Device" else ["id", "type", "label", "location"]

    def current_values(self, item):
        """What the item has now, as an edit_values()-style dict, to fill the boxes in with."""
        return {"id": item.item_id,
                "type": getattr(item, "device_type", None) or getattr(item, "camera_type", ""),
                "location": item.location,
                "label": getattr(item, "label", ""),
                "door": "",
                "switch": getattr(item, "switch", ""),
                "mount_height": getattr(item, "mount_height", "")}
        # getattr(item, "label", "") = item.label if it has one, otherwise "" (only devices do)

    def edit_dialog(self, e):
        """The panel's pencil button: open the pop-up, boxes filled in from self.selected."""
        item = self.selected
        kind = ui.item_kind(item)
        now = self.current_values(item)
        labels = dict(self.ADD_BOXES)
        labels["id"] = self.ID_LABELS[kind]
        labels["type"] = "Type"
        self.edit_fields = {key: ft.TextField(label=labels[key], value=now[key], dense=True,
                                              on_submit=self.save_edit)
                            for key in self.edit_boxes(item)}
        notes = []
        if kind == "Device" and item.door is not None:
            notes = [ft.Text(f"On door {item.door_number}: its location is the door's.", size=12, italic=True)]
        self.edit_message = ft.Text(color=ft.Colors.ERROR)
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Edit {kind.lower()} {item.name}"),
            scrollable=True,       # scrolls only if it doesn't fit (a small phone screen)
            content=ft.Column([*self.edit_fields.values(), *notes, self.edit_message],
                              tight=True, width=self.dialog_width(420), spacing=12),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Save", icon=ft.Icons.SAVE, on_click=self.save_edit)],
        ))

    def edit_values(self):
        """Like add_values(): every box's text, stripped. Boxes this item doesn't have are ""."""
        values = {key: "" for key, label in self.ADD_BOXES}
        for key, field in self.edit_fields.items():
            values[key] = (field.value or "").strip()
        return values

    def edit_item_in_project(self, item, values):
        """STEP 8h. Change item to match values (edit_values()'s dict). Any problem -> raise
        ValueError, and then NOTHING about the item may have changed (see EDITING AN ITEM).

        1. values["id"] blank -> raise ValueError("ID can't be empty")
        2. RENAME FIRST, the only step that can fail. Only if values["id"] != item.item_id:
               Door    -> self.project.rename_door(item.item_id, values["id"])
               Camera  -> self.project.rename_camera(item.item_id, values["id"])
               Device  -> first: ID in self.device_ids() -> raise ValueError(f"device {values['id']} already exists")
                          (as in step 8g: project.rename_device only checks LOOSE devices)
                          then:  loose (item.door is None) -> self.project.rename_device(item.item_id, values["id"])
                                 on a door                 -> item.item_id = values["id"]
           The rename_ methods raise their own ValueError for a taken ID: let it go up.
        3. Then everything else, by kind:
               Door    item.location
               Camera  item.camera_type (from values["type"]), item.location, item.switch,
                       item.mount_height
               Device  item.device_type (from values["type"]), and ONLY for a loose device:
                       item.location  (setting it on a door device raises ValueError)

        Nothing to return. isinstance(item, Door) etc. picks the kind, as in main.py's
        edit_item (Door, Device and Camera are already imported at the top of this file).
        """
        new_id = values["id"]
        if not new_id:
            raise ValueError("ID can't be empty")
        if new_id != item.item_id:
            if isinstance(item, Door):
                self.project.rename_door(item.item_id, new_id)
            elif isinstance(item, Camera):
                self.project.rename_camera(item.item_id, new_id)
            else:
                # (2026-12-19, Claude) rename_device now handles door devices too, and
                # checks the new ID against every device in the project.
                self.project.rename_device(item.item_id, new_id)
        if isinstance(item, Door):
            item.location = values["location"]
        elif isinstance(item, Camera):
            item.camera_type = values["type"]
            item.location = values["location"]
            item.switch = values["switch"]
            item.mount_height = values["mount_height"]
        else:
            item.device_type = values["type"]
            item.label = values["label"]           # (2026-12-13)
            if item.door is None:
                item.location = values["location"]

    def save_edit(self, e):
        """STEP 8h. The Save button's handler (and Enter in any box). Like save_new_item:

            1. try:   self.edit_item_in_project(self.selected, self.edit_values())
               except ValueError as err:   message in self.edit_message, page.update(), return
            2. self.save()
            3. self.page.pop_dialog()
            4. self.show_detail()       (the panel shows the new ID, location...)
            5. self.refresh_items()     (so does the row in the list; it calls page.update())
        """
        try:
            self.edit_item_in_project(self.selected, self.edit_values())
        except ValueError as err:
            self.edit_message.value = str(err)
            self.page.update()
            return
        self.save()
        self.page.pop_dialog()
        self.show_detail()
        self.refresh_items()

        
    # ---------- Set a stage directly, delete an item or a project (step 8i) ----------
    def offer_undo(self, message, item, old_stage, old_reason=""):
        """A message at the bottom of the window with an Undo button that puts item back at
        old_stage. (See SETTING A STAGE DIRECTLY at the top.)
        (2026-12-19) old_reason: its Constrained reason before, so Undo puts that back too."""
        self.page.show_dialog(ft.SnackBar(ft.Text(message), action="Undo",
                                          on_action=lambda e: self.restore_stage(item, old_stage, old_reason)))

    def restore_stage(self, item, old_stage, old_reason=""):
        """Undo's handler: the same four steps as any change."""
        with self.as_me():
            item.restore_stage(old_stage, old_reason)
        self.save()
        self.show_detail()
        self.refresh_items()

    def jump_to_stage(self, index):
        """STEP 8i. A line of the stage list was clicked: move the open item straight to the
        stage at index (0 = the first stage, as in stage_step).

            1. index is the stage it's at already -> return (nothing to do, nothing to save)
            2. item = self.selected
               old = item.stage                 <- BEFORE changing it: Undo needs it
            3. item.stage = index
            4. the usual: self.save(), self.show_detail(), self.refresh_items()
            5. self.offer_undo(f"{item.name}: {item.stage_name()}", item, old)
                  e.g. "131.2 - CFS31X-152: In progress"   with an Undo button
        """
        if index == self.selected.stage:
            return
        item = self.selected
        if item.STAGES[index] == "Constrained":   # (2026-12-19) ask why, like the Constrained button
            self.mark_constrained(None)
            return
        old, old_reason = item.stage, item.constraint
        with self.as_me():
            item.stage = index
        self.save()
        self.show_detail()
        self.refresh_items()
        self.offer_undo(f"{item.name}: {item.stage_name()}", item, old, old_reason)

    # ---------- Move a device (2026-12-19, Claude, at Joseph's request) ----------
    def move_dialog(self, e):
        """The device panel's Move button: ask which door to move it to (blank = no door)."""
        device = self.selected
        now = f"on door {device.door.name}" if device.door is not None else "loose (on no door)"
        self.move_field = ft.TextField(label="Move to door number (blank = no door)", autofocus=True,
                                       on_submit=self.confirm_move)
        self.move_message = ft.Text("", color=ft.Colors.ERROR)
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Move {device.item_id}"),
            content=ft.Column([ft.Text(f"{device.device_type} {device.item_id} is {now}."),
                               self.move_field, self.move_message],
                              tight=True, width=self.dialog_width(420), spacing=8),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Move", icon=ft.Icons.SWAP_HORIZ, on_click=self.confirm_move)],
        ))

    def confirm_move(self, e):
        """The Move button (or Enter): Project.move_device does it, or raises ValueError with
        a message, which stays in the pop-up so it can be fixed. Then save and show the device
        in its new place, with a message."""
        device = self.selected
        number = (self.move_field.value or "").strip()
        try:
            with self.as_me():                 # both doors may change stage
                self.project.move_device(device.item_id, number)
        except ValueError as err:
            self.move_message.value = str(err)
            self.page.update()
            return
        self.save()
        self.page.pop_dialog()
        self.select_item(device)               # its panel again, now showing the new door
        where = f"door {device.door.name}" if device.door is not None else "no door (loose)"
        self.page.show_dialog(ft.SnackBar(ft.Text(f"Moved {device.item_id} to {where}.")))

    def delete_item_dialog(self, e):
        """The panel's bin button: ask first. A door's devices are deleted with it, so say so."""
        item = self.selected
        kind = ui.item_kind(item).lower()
        lines = [ft.Text(f"Delete {kind} {item.name}?", weight=ft.FontWeight.BOLD)]
        if isinstance(item, Door) and item.devices:
            count = len(item.devices)
            lines.append(ft.Text(f"Its {count} device{'s' if count > 1 else ''} will be deleted with it."))
        lines.append(ft.Text("This can't be undone.", italic=True))
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Delete"),
            content=ft.Column(lines, tight=True, width=self.dialog_width(420), spacing=8),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton("Delete", icon=ft.Icons.DELETE,
                                     style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR),
                                     on_click=self.confirm_delete_item)],
        ))

    def delete_item_from_project(self, item):
        """STEP 8i. Take item out of self.project. Which list or dict it lives in depends on
        its kind, exactly as in main.py's delete_item:

            Door              -> self.project.delete_door(item.item_id)   (its devices go with it)
            Camera            -> self.project.delete_camera(item.item_id)
            Device, loose     -> self.project.delete_device(item.item_id)
            Device, on a door -> item.door.devices.remove(item)
                                 (its door's list of devices; item.door IS the Door object)
        Nothing to return. isinstance, and item.door is None for a loose device.
        """
        # (2026-12-19, Claude) One call for every kind now: Project.delete_item does the
        # if/elif above (door, camera, loose or door device) and also remembers the ID, so a
        # re-import of the drawing doesn't bring the item back.
        with self.as_me():                     # a door may change stage when its device goes
            self.project.delete_item(item)

    def confirm_delete_item(self, e):
        """STEP 8i. The pop-up's Delete button.

            1. remember the name for the message:  name = self.selected.name
            2. self.delete_item_from_project(self.selected)
            3. self.save()
            4. self.page.pop_dialog()
            5. self.close_detail(None)     (the panel's item is gone: hide the panel, redraw the list)
            6. self.page.show_dialog(ft.SnackBar(ft.Text(f"Deleted {name}.")))
        Why step 1 first? After step 5, self.selected is None: there's no item left to ask.
        """
        name = self.selected.name
        # (2026-12-13) A device on a door: after deleting it, show its door's panel again.
        # getattr(..., None): doors and cameras have no .door at all, so they get None.
        # Remember the door NOW, like name: after the delete, the device has forgotten it.
        door = getattr(self.selected, "door", None)
        gone = photos.item_photos(self.selected)      # (2026-12-19) a door's devices' photos too
        self.delete_item_from_project(self.selected)
        self.save()
        for entry in gone:                     # the backups keep their copies
            photos.delete_photo(self.project.name, entry["file"], self.folder)
        self.page.pop_dialog()
        if door is not None:
            self.select_item(door)             # back to the door it was on
        else:
            self.close_detail(None)
        self.page.show_dialog(ft.SnackBar(ft.Text(f"Deleted {name}.")))

    def delete_project_dialog(self, name):
        """The bin button on a project's tile: the user must type the name before Delete works."""
        delete_button = ft.FilledButton("Delete", icon=ft.Icons.DELETE, disabled=True,
                                        style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR),
                                        on_click=lambda e: self.remove_project(name))

        def typed(e):                          # on every key: Delete only when the name matches
            delete_button.disabled = (self.confirm_field.value or "").strip() != name
            self.page.update()

        self.confirm_field = ft.TextField(label="Type the project's name to confirm", on_change=typed)
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Delete project {name}?"),
            content=ft.Column([
                ft.Text("Every door, device and camera in it, with their stages and notes, will be "
                        "deleted. Exports already made are kept."),
                ft.Text("(The last backup, the .bak file in the data folder, is kept too, and so are "
                        "its photos, in data/photos.)", size=12, italic=True),
                self.confirm_field,
            ], tight=True, width=self.dialog_width(420), spacing=12),
            actions=[ft.TextButton("Cancel", on_click=lambda e: self.page.pop_dialog()), delete_button],
        ))

    def remove_project(self, name):
        """STEP 8i. The project pop-up's Delete button (it only works once the name is typed).

            1. storage.delete_project(name, self.folder)     (pass the folder: the checks use a test one)
            2. If it's the OPEN project, forget it (see DELETING at the top of the file):
                   self.project is not None and self.project.name == name
                   -> self.project = None  and  self.selected = None
            3. self.page.pop_dialog()
            4. self.show_projects()          (the list without it)
            5. self.page.show_dialog(ft.SnackBar(ft.Text(f"Deleted project {name}.")))
        """
        with SAVE_LOCK:                        # (2026-12-19) web version: shared copy goes too
            storage.delete_project(name, self.folder)
            SHARED_PROJECTS.pop((str(self.folder), name), None)
        self.tell_others({"deleted": name, "projects": True})
        # Was it the open one? Check "is not None" FIRST: if no project is open, the
        # .name on the right would crash, and "and" never gets that far when the left is False.
        if self.project is not None and self.project.name == name:
            self.project = None                # forget it, so no page shows it or saves it back
            self.selected = None               # and nothing from it stays open in the panel
        self.page.pop_dialog()
        self.show_projects()                   # the list, without it
        self.page.show_dialog(ft.SnackBar(ft.Text(f"Deleted project {name}.")))


def show_sign_in(page, folder=storage.DATA_DIR, note=""):
    """(2026-12-19, Claude, at Joseph's request) The web version's first screen: name and
    password (see proxgress/users.py). Right -> the app, shared with the other phones.
    5 wrong tries in a row for a name lock it for 5 minutes.
    (2026-12-20) note: why the last sign-in ended (shown under the boxes), or ""."""
    page.title = "ProXgress"
    page.theme, page.dark_theme = theme.light_theme(), theme.dark_theme()
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    name_field = ft.TextField(label="Name", autofocus=True, width=300)
    password_field = ft.TextField(label="Password", password=True, can_reveal_password=True, width=300)
    message = ft.Text(note, color=ft.Colors.ERROR)

    def sign_in(e):
        name = users.clean_name(name_field.value or "")
        tries, last = FAILED_SIGN_INS.get(name, (0, 0))
        if tries >= MAX_TRIES and time.time() - last < LOCKOUT_SECONDS:
            message.value = "Too many wrong tries. Wait a few minutes and try again."
            page.update()
            return
        user = users.check_password(name, password_field.value or "", folder)
        if user is None:
            FAILED_SIGN_INS[name] = (tries + 1 if tries < MAX_TRIES else 1, time.time())
            message.value = "Wrong name or password."
            password_field.value = ""
            page.update()
            return
        FAILED_SIGN_INS.pop(name, None)
        page.controls.clear()
        ProXgressApp(page, folder, user=user, shared=True)

    name_field.on_submit = password_field.on_submit = sign_in
    if users.load_users(folder):
        form = [name_field, password_field, message, ft.FilledButton("Sign in", icon=ft.Icons.LOGIN, on_click=sign_in)]
    else:                                      # nobody can sign in yet: say how to add someone
        form = [ft.Text("No accounts yet. On the Pi, in the ProXgress folder, run:"),
                ft.Text(".venv/bin/python -m proxgress.users add YOUR-NAME", selectable=True,
                        font_family="monospace"),
                ft.Text("then reload this page.")]
    page.add(ft.Container(ft.Column([theme.logo(), *form], spacing=16, tight=True,
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                          alignment=ft.Alignment.CENTER, expand=True, padding=24))
    page.update()


def main(page):
    # Flet calls this once the window is open, handing it the page. From here on, nothing
    # runs until something on screen fires a handler.
    # (2026-12-19) In a phone's browser (page.web) the sign-in screen comes first; the
    # desktop window on the Pi opens straight away, as before.
    if page.web:
        show_sign_in(page)
    else:
        ProXgressApp(page)
    # (Step 10, Claude) The daily backup, made here and not in __init__: the checks build
    # ProXgressApp with a test folder, and must never back up (or touch) the real data/.
    message = backup.auto_backup()
    if message:
        page.show_dialog(ft.SnackBar(ft.Text(message)))


def raise_message_limit(limit=MESSAGE_LIMIT):
    """(2026-12-19, Claude) Start the web server with a bigger limit on one message, so a
    big photo from a phone gets through (see MESSAGE_LIMIT). Flet doesn't offer this
    setting, so the web server's settings class (uvicorn.Config) gets it as a default.
    Without it, a photo over 16 MB silently cut that phone off. The desktop window
    doesn't use this server, so it changes nothing there."""
    import uvicorn
    original = uvicorn.Config.__init__
    if getattr(original, "proxgress_limit", False):
        return                                 # already done

    def config_with_limit(self, *args, **kwargs):
        kwargs.setdefault("ws_max_size", limit)
        original(self, *args, **kwargs)

    config_with_limit.proxgress_limit = True
    uvicorn.Config.__init__ = config_with_limit


# (2026-12-19, Claude, at Joseph's request) The browser tab icon, the phone's home-screen
# icon and its name ("ProXgress", not "Flet") come from assets/: favicon.png, icons/ and
# manifest.json. Flet looks there first, before its own web files. The icons are "PX":
# a white P and the brand-red X, on the app's dark background.
ASSETS_DIR = Path(__file__).resolve().parent / "assets"


if __name__ == "__main__":
    raise_message_limit()
    ft.run(main, assets_dir=str(ASSETS_DIR))   # open the window and wait for clicks
