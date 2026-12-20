"""
The data model: what a Door, Device, Camera and Project ARE, and what they can do.

This file knows nothing about the terminal, files or PDFs. Keeping it separate means
the same classes will work later in a GUI or web app without changes.

NEW IDEA: CLASS ATTRIBUTES
    An attribute set directly in the class body (not in __init__) is SHARED by every
    object of that class. It's a good fit for things that are the same for all doors,
    like the list of install stages:

        class Door(InstallItem):
            STAGES = DOOR_STAGES      # every Door uses this list

    Inside a method you read it the usual way: self.STAGES
    Python looks on the object first, then on its class, then on the parent class,
    the same lookup rule as methods. So InstallItem's methods automatically use
    whichever STAGES list belongs to the object's own class.

NEW IDEA: SAVING OBJECTS (to_dict / from_dict)
    json can only save dicts, lists, strings, numbers, True/False and None. It has no
    idea what a Door is. So each class learns to turn itself INTO a dict, and to build
    itself back FROM one:

        door.to_dict()            -> {"item_id": "101", "location": "Level 1",
                                      "stage": "Tested", "notes": [...], "devices": [...]}
        Door.from_dict(that_dict) -> a brand-new Door with the same data

NEW IDEA: @classmethod
    from_dict has to MAKE a new object, so there's no object yet to call it on.
    Instead, you call it on the CLASS:  Door.from_dict(data)

        class Door(InstallItem):
            @classmethod
            def from_dict(cls, data):        # cls is the class (Door), like self is the object
                door = cls(data["item_id"])  # cls(...) is the same as Door(...)
                ...
                return door

    The @classmethod line above the def is a "decorator": it tells Python this method
    receives the class (cls) instead of an object (self).

NEW IDEA: @property  (step 3d)
    A door device's location IS its door's location. Storing a copy on the device means
    two copies that can drift apart. Instead, the device keeps a link to its Door object
    and WORKS OUT its location every time you ask:

        class Device(InstallItem):
            @property
            def location(self):          # a method...
                return self.door.location

        reader.location                  # ...used like a plain attribute: no ()

    @property is a decorator, like @classmethod. Everything that already says
    item.location (search, tables, details) keeps working without a single change.
    A property with no "setter" is READ-ONLY: reader.location = "x" raises AttributeError.
    That's what we want: to move a device, you change its door.

NEW IDEA: a property SETTER  (step 6)
    Some devices aren't on a door (duress buttons, tamper switches, alarm zone points).
    They need their OWN location. A setter is the method that runs when you ASSIGN to a
    property, so the property can decide what assigning means:

        class Device(InstallItem):
            @property
            def location(self):              # runs for:  x = device.location
                ...
            @location.setter                 # same name, decorated with @<name>.setter
            def location(self, value):       # runs for:  device.location = "Gate 3"
                self._location = value

    The value is stored in self._location. The leading _ is a Python habit that means
    "internal: use the property, not this". It has to be a different name from the
    property, or the setter would call itself forever (the recursion slip from step 3d).

    The rule now reads: "a door device's location is its door; a loose device has its own."

NEW IDEA: OVERRIDING a property  (step 7)
    A subclass can replace a parent's property, exactly like it replaces a method:

        class InstallItem:
            @property
            def name(self):              # every item: its name is its ID
                return self.item_id

        class Door(InstallItem):
            @property
            def name(self):              # but a Door can do better
                ...                      # "260.3 - PHX53-CFS11X-303"

    Code that says item.name (tables, the GUI later) doesn't care what kind of item it has.
    Each item knows how to name itself. The ID stays the KEY (in dicts, imports, find);
    the name is just for SHOWING.
"""


from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime


def today():
    """(Step 9, Claude) Today's date, e.g. date(2026, 12, 13).
    Always get today's date through THIS function, never date.today() directly: the checks
    swap it for a fake one (models.today = lambda: date(2026, 12, 1)) so they can test
    "last week" and "this week" on any real day."""
    return date.today()


# (2026-12-19, Claude, at Joseph's request) WHO CHANGED WHAT.
# Every stage change writes the name of whoever made it into the history:
#     ["2026-12-19", "Complete", "sam"]           (a 3rd item, only when there's a name)
# The app says who is making a change by wrapping it:
#     with models.changes_by("sam"):
#         device.advance()            # the device's entry AND its door's (if the door
#                                     # follows) both get "sam"
# NEW IDEA: a ContextVar is a value that belongs to the code running RIGHT NOW. Two phones
# changing things at the same moment each see their own name, even in different threads,
# which a plain global variable couldn't promise. Outside any "with", it's "" (no name):
# the terminal app, the desktop window, loading a file, the checks.
CHANGED_BY = ContextVar("changed_by", default="")


@contextmanager
def changes_by(name):
    """Inside this "with", stage changes are recorded as made by name."""
    token = CHANGED_BY.set(name or "")
    try:
        yield
    finally:
        CHANGED_BY.reset(token)              # back to what it was, even after an error


def entry_who(entry):
    """The name in a history entry, or "" (entries from before 2026-12-19 have none)."""
    return entry[2] if len(entry) > 2 else ""


def today_time():
    """(2026-12-19) Now, as text for a photo: "2026-12-19 22:15"."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# Install stages. (2026-12-13, at Joseph's request: the company installs the devices and
# cameras, it doesn't rough in or pull cable, so the long per-kind lists became one short
# list for every kind.) Every method below works from this list.
STAGES = [
    "Not started",
    "In progress",
    "Constrained",        # blocked: waiting on someone or something (say why in a note)
    "Complete",
]

# Doors, devices and cameras all use the same stages. The three names are kept because
# reports and the dashboard ask for "the Door stages", "the Camera stages" and so on.
# A = B = C = x is a "chained assignment": all four names now point at the SAME list
# (not three copies), so changing STAGES changes them all.
DOOR_STAGES = DEVICE_STAGES = CAMERA_STAGES = STAGES

# Constrained is a side-track, not a step on the way to Complete, so "next" and "back"
# aren't simply the neighbours in the list. A dict says it directly: look up where you
# are now (the key) to get where you go (the value). "Complete" has no entry in
# NEXT_STAGE, so NEXT_STAGE.get("Complete") gives None: nothing comes after it.
NEXT_STAGE = {                # what the Next stage button does
    "Not started": "In progress",
    "In progress": "Complete",          # skips Constrained
    "Constrained": "In progress",       # the block is cleared: back to work
}
PREVIOUS_STAGE = {            # what Back one stage does (to undo a mis-click)
    "In progress": "Not started",
    "Constrained": "In progress",
    "Complete": "In progress",
}

# Stages from before 2026-12-13. A project saved with one of these loads as "In progress"
# (it had started, and wasn't complete). Curly brackets with no colons make a SET: like a
# list, but "x in a_set" is instant and the order doesn't matter (see restore_progress).
# (2026-12-19, Claude, at Joseph's request) WHY an item is Constrained. Picking Constrained
# asks for one of these; a few words can go after it, e.g. "Waiting on another trade: drywall".
# The report and the dashboard count how many items are blocked by each reason.
CONSTRAINT_REASONS = [
    "No power",
    "Wall or ceiling not ready",
    "Waiting on another trade",
    "Wrong or missing part",
    "No access",
    "Waiting on the client",
    "Other",
]


def reason_group(text):
    """Which CONSTRAINT_REASONS entry a saved reason belongs to, for counting:
        "No power"                                -> "No power"
        "Waiting on another trade: drywall"       -> "Waiting on another trade"
        "the lift is broken" (typed, not picked)  -> "Other"
        ""                                        -> "No reason given"
    """
    if not text:
        return "No reason given"
    for reason in CONSTRAINT_REASONS:
        if text == reason or text.startswith(reason + ":"):
            return reason
    return "Other"


def with_detail(reason, detail):
    """A picked reason plus the few words typed after it (if any):
        with_detail("Waiting on another trade", " drywall ") -> "Waiting on another trade: drywall"
        with_detail("No power", "")                          -> "No power"
    """
    detail = detail.strip()
    return f"{reason}: {detail}" if detail else reason


OLD_STAGES = {"Rough-in", "Cable pulled", "Devices mounted", "Mounted", "Terminated", "Programmed",
              "Online", "Configured", "Aimed & focused", "Tested"}


def set_stage_many(items, stage_name, reason=""):
    """(2026-12-19, Claude, at Joseph's request) Set every item in items to stage_name at
    once, and return what's needed to UNDO it: a list of (item, old stage number), in the
    order they were changed. To undo, put them back in REVERSE order (see undo_many).

    A door takes its devices with it: setting a door to Not started, In progress or
    Complete sets each of its devices too (so the door doesn't jump straight back when its
    devices are re-checked). Constrained is different: one blocked door doesn't mean every
    device on it is blocked, so only the door is set.
    An unknown stage name -> ValueError(f"unknown stage: {stage_name}"), with nothing changed.
    (2026-12-19) reason: why, when stage_name is "Constrained" (see CONSTRAINT_REASONS).
    Each entry of the list is (item, old stage number, old reason), so Undo puts the
    reason back too.
    """
    if stage_name not in STAGES:
        raise ValueError(f"unknown stage: {stage_name}")
    changed = []
    for item in items:
        # Remember the item's stage FIRST: changing a door's devices makes the door follow
        # them (sync_with_devices), so reading it afterwards would record the new stage.
        changed.append((item, item.stage, item.constraint))
        if isinstance(item, Door) and stage_name != "Constrained":
            for device in item.devices:
                changed.append((device, device.stage, device.constraint))
                device.set_stage(stage_name)
        if stage_name == "Constrained":
            item.constrain(reason)
        else:
            item.set_stage(stage_name)
    return changed


def undo_many(changed):
    """(2026-12-19, Claude) Undo set_stage_many: put each item back, last change first."""
    for item, old_stage, old_reason in reversed(changed):
        item.restore_stage(old_stage, old_reason)


class InstallItem:
    """Anything that gets installed and moves through stages. Door, Device and
    Camera all inherit from this, so write the shared behaviour ONCE, here.

        door = Door("162.1.2", location="Level 1 - Sector A")
        door.item_id            -> "162.1.2"
        door.location           -> "Level 1 - Sector A"
        door.stage              -> 0              (an index into self.STAGES)
        door.notes              -> []
        door.stage_name()       -> "Not started"
        door.advance()          # move to the next stage (see NEXT_STAGE)
        door.stage_name()       -> "In progress"
        door.set_stage("Constrained")
        door.is_complete()      -> False
        door.add_note("Frame wrong size, waiting on GC")
        door.notes              -> ["Frame wrong size, waiting on GC"]
        door.matches("sector a")  -> True     (search: case-insensitive)
        str(door)               -> "162.1.2 (Level 1 - Sector A): Constrained"
    """

    STAGES = ["Not started", "Complete"]   # placeholder: each subclass sets its own

    def __init__(self, item_id, stage=0):
        self.item_id = item_id
        self.history = []                     # step 9: BEFORE self.stage, which may log to it
        self.constraint = ""                  # (2026-12-19) why it's Constrained; "" otherwise
        self.stage = stage
        self.notes = []
        self.photos = []                      # (2026-12-19) see proxgress/photos.py

    # (2026-12-13) stage is a property, so EVERY way of changing it (advance, set_stage,
    # go_back, or plain item.stage = 2 as the GUI's Undo does) runs stage_changed().
    # A Device uses that to update its door (see DOOR STAGE FOLLOWS ITS DEVICES in Door).
    #
    # How a property with a SETTER works (you met read-only properties in step 6):
    #     item.stage          -> Python runs the first method below (the "getter")
    #     item.stage = 2      -> Python runs the second one (the "setter"), with value = 2
    # So code elsewhere still just reads and writes item.stage, but every write now
    # passes through our method, where we can do something extra.
    # The number itself is kept in self._stage. It can't be kept in self.stage: that
    # name IS the property, so "self.stage = value" in the setter would call the setter
    # again, forever. The _ in front is the usual Python way to say "inside use only".
    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        # (Step 9, Claude) What the stage was. getattr's 3rd argument is the fallback: in
        # __init__ there's no _stage yet, so old is None and nothing is logged.
        old = getattr(self, "_stage", None)
        self._stage = value                   # store the new stage number...
        if old is not None and old != value:  # a real CHANGE (not a new item, not the same stage)
            self.log_stage()                  # STEP 9a: write down today's date and the new stage
        # (2026-12-19, Claude) A reason only means something while it's Constrained: any other
        # stage clears it, so an old reason never shows up again by accident.
        if self.STAGES[value] != "Constrained":
            self.constraint = ""
        self.stage_changed()                  # ...then let the item react to it

    def constrain(self, reason):
        """(2026-12-19, Claude, at Joseph's request) Mark it Constrained and say why:
            door.constrain("No power")
            door.stage_name() -> "Constrained"      door.constraint -> "No power"
        The reason is set AFTER the stage: the stage setter clears it on other stages only,
        but setting it last keeps it simple. A blank reason is allowed (stored as "")."""
        self.set_stage("Constrained")
        self.constraint = reason.strip()

    def restore_stage(self, old_stage, old_reason=""):
        """(2026-12-19) Undo: put back a stage number AND the reason it had (if it was
        Constrained). Used by undo_many and the GUI's Undo button."""
        self.stage = old_stage
        if self.is_constrained():
            self.constraint = old_reason

    def blocked_by(self):
        """(2026-12-19) What to SHOW as the reason it's Constrained ("" when it isn't).
        Most items: their own reason. Door overrides it: a door made Constrained by one of
        its devices shows that device's reason."""
        return self.constraint if self.is_constrained() else ""

    def log_stage(self):
        """STEP 9a. Add today's date and the CURRENT stage name to the end of self.history.
        The stage setter above calls this after every real change, so you never call it yourself.

            door = Door("101")                 # door.history -> []
            door.advance()                     # on 13 Dec 2026...
            door.history  -> [["2026-12-13", "In progress"]]
            door.advance()                     # ...and on 15 Dec
            door.history  -> [["2026-12-13", "In progress"], ["2026-12-15", "Complete"]]

        Each entry is a 2-item LIST: [date as text, stage name].
        (2026-12-19) Plus a 3rd item, the name, when the app knows who made the change:
            ["2026-12-19", "Complete", "sam"]       (see changes_by at the top)

        NEW IDEA: dates (the datetime module)
            A date object holds a day:  date(2026, 12, 13)
            today()                     -> today's date (the function at the top of this file)
            d.isoformat()               -> "2026-12-13"   (text: year-month-day)
            date.fromisoformat("2026-12-13") -> date(2026, 12, 13)   (and back again)
            Dates compare like numbers: date(2026, 12, 1) < date(2026, 12, 13) is True.
        We store the TEXT form because json can't save date objects (see to_dict).

        Hint: one line. self.history.append([..., ...]), using today() (not date.today():
        the checks fake today()) and a method you wrote back in step 1.
        """
        entry = [today().isoformat(), self.stage_name()]
        who = CHANGED_BY.get()                # (2026-12-19) who made the change, if known
        if who:
            entry.append(who)
        self.history.append(entry)

    def completed_by(self):
        """(2026-12-19) Who made it Complete ("" if it isn't, or nobody was recorded)."""
        if not self.is_complete() or not self.history:
            return ""
        return entry_who(self.history[-1])

    def completed_on(self):
        """STEP 9c. The DATE this item was completed, or None.
            door.history  -> [["2026-12-13", "In progress"], ["2026-12-15", "Complete"]]
            door.completed_on()  -> date(2026, 12, 15)      (a date object, not text)

        None when:
            - it isn't complete right now (it may have been Complete once, then moved back), or
            - its history is empty (completed before step 9, when no dates were kept)
        If it IS complete, the LAST history entry is the change that made it Complete.

        Hints: self.history[-1] is the last entry, and entry[0] its date text.
        date.fromisoformat(text) turns the text back into a date.
        An empty list counts as False in an if, like an empty string.
        """
        if not self.is_complete() or not self.history:
            return None
        return date.fromisoformat(self.history[-1][0])

    def stage_changed(self):
        """Called after every stage change. Nothing to do for most items; Device overrides it.
        (A method can be just a docstring: it does nothing, but subclasses can replace it.
        That's the same overriding idea as Door.name replacing InstallItem.name.)"""

    def stage_name(self):
        """Return the name of the current stage."""
        return self.STAGES[self.stage]

    def next_stage_name(self):
        """(2026-12-13) The stage advance() moves to, or None once it's complete (see NEXT_STAGE)."""
        # dict.get(key) is like dict[key], but gives None for a missing key instead of a KeyError.
        return NEXT_STAGE.get(self.stage_name())

    def previous_stage_name(self):
        """(2026-12-13) The stage go_back() moves to, or None at "Not started" (see PREVIOUS_STAGE)."""
        return PREVIOUS_STAGE.get(self.stage_name())

    def advance(self):
        """Move to the next stage: Not started -> In progress -> Complete, and Constrained ->
        In progress (Constrained is skipped on the way: see NEXT_STAGE).
        If already complete, raise ValueError(f"{item_id} is already complete").
        """
        if self.is_complete():
            raise ValueError(f"{self.item_id} is already complete")
        self.set_stage(self.next_stage_name())

    def go_back(self):
        """(2026-12-13) Undo a mis-click: Complete or Constrained -> In progress -> Not started.
        Does nothing at "Not started"."""
        if self.previous_stage_name():        # None (at "Not started") counts as False: skip
            self.set_stage(self.previous_stage_name())

    def is_constrained(self):
        return self.stage_name() == "Constrained"

    def set_stage(self, stage_name):
        """Jump straight to a stage by name, e.g. set_stage("Tested").
        If the name isn't in self.STAGES, raise ValueError(f"unknown stage: {stage_name}").
        Hint: lists have an .index(value) method.
        """
        if stage_name not in self.STAGES:
            raise ValueError(f"unknown stage: {stage_name}")
        self.stage = self.STAGES.index(stage_name)

    def is_complete(self):
        """True if the item is at the LAST stage."""
        return self.stage == len(self.STAGES) - 1

    def add_note(self, text):
        self.notes.append(text)

    # (2026-12-19, Claude, at Joseph's request) Photos. The picture files live in
    # data/photos/<project>/ (proxgress/photos.py); the item keeps one small dict each:
    #     {"file": "20261219-221530-a1b2c3.jpg", "by": "joseph", "at": "2026-12-19 22:15",
    #      "caption": ""}
    def add_photo(self, file_name, by="", caption="", at=None):
        """Attach a saved photo (its file name) and return its entry. Newest first."""
        entry = {"file": file_name, "by": by, "caption": caption,
                 "at": at or today_time()}
        self.photos.insert(0, entry)
        return entry

    def remove_photo(self, file_name):
        """Detach a photo. Returns True if it was there. (Deleting the FILE is up to the
        caller: photos.delete_photo.)"""
        before = len(self.photos)
        self.photos = [p for p in self.photos if p["file"] != file_name]
        return len(self.photos) < before

    def set_caption(self, file_name, caption):
        for entry in self.photos:
            if entry["file"] == file_name:
                entry["caption"] = caption.strip()
                return True
        return False

    def matches(self, text):
        """True if `text` appears in the item_id or the location, ignoring case."""
        return text.lower() in self.item_id.lower() or text.lower() in self.location.lower()

    def __str__(self):
        return f"{self.item_id} ({self.location}): {self.stage_name()}"

    @property
    def name(self):
        """STEP 7. What to SHOW for this item. For most items that's just the ID:
            Camera("0140").name  -> "0140"
        Door overrides this (see Door.name).
        """
        return self.item_id

    # ---------- saving and loading (step 2) ----------

    def to_dict(self):
        """Return the data that EVERY item has, as a plain dict:
            {"item_id": "101", "location": "Level 1", "stage": "Tested", "notes": [...]}

        Save the stage by NAME (stage_name()), not by number. If you ever insert a new
        stage into one of the lists, every saved number would point at the wrong stage,
        but a name still means the same thing.
        Save a COPY of the notes: list(self.notes)
        """
        return {
            "item_id": self.item_id,
            "location": self.location,
            "stage": self.stage_name(),
            "notes": list(self.notes),
            "history": [list(entry) for entry in self.history],
            # (2026-12-19) "constraint" is only saved when there is one (see the end of
            # this method), so files without a reason look the same as before.
        } | ({"constraint": self.constraint} if self.constraint else {}) \
          | ({"photos": [dict(p) for p in self.photos]} if self.photos else {})
        # (2026-12-19) "photos" too: only saved when there are some.

    def restore_progress(self, data):
        """Put a saved stage and notes back onto this item. Every from_dict calls this.
            item.restore_progress({"stage": "Tested", "notes": ["a"], ...})
            item.stage_name()  -> "Tested"
            item.notes         -> ["a"]
        Hint: you already wrote the method that sets a stage by name.
        """
        stage = data["stage"]
        if stage in OLD_STAGES:               # saved before 2026-12-13: started, not complete
            stage = "In progress"
        self.set_stage(stage)
        self.notes = list(data["notes"])
        self.history = [list(entry) for entry in data.get("history", [])]
        if self.is_constrained():             # (2026-12-19) older files have no reason: ""
            self.constraint = data.get("constraint", "")
        self.photos = [dict(p) for p in data.get("photos", [])]   # (2026-12-19) older files: none
        # STEP 9b: put the saved history back, as a copy of each entry, like the notes.
        # - Files saved before step 9 have no "history" key: use data.get("history", [])
        #   so they load with an empty history (the same .get() trick as "devices" in
        #   Project.from_dict).
        # - It must come AFTER set_stage: set_stage just CHANGED the stage (from 0 to the
        #   saved one), so it logged today's date, and that entry has to be replaced.

    def details(self):
        """Return a list of lines describing this item, for the "view item" screen:
            ["ID: D101", "Type: Door", "Location: Main Lobby", "Stage: Rough-in (2 of 8)"]

        - Type: the class's name. Hint: type(self).__name__  (same as ui.item_kind)
        - Stage: the stage name, then which number it is out of how many, in brackets.
          self.stage counts from 0, but people count from 1 (the set_item_stage lesson!)
        Subclasses ADD their own lines on the end, using super(), like to_dict.
        """
        lines = [
            f"ID: {self.item_id}",
            f"Type: {type(self).__name__}",
            f"Location: {self.location}",
            f"Stage: {self.stage_name()} ({self.stage + 1} of {len(self.STAGES)})"
        ]
        if self.is_constrained():             # (2026-12-19) why it's blocked
            lines.append(f"Constrained by: {self.blocked_by() or 'no reason given'}")
        if self.photos:                       # (2026-12-19) the pictures are seen in the app
            lines.append(f"Photos: {len(self.photos)}")
        return lines


class Door(InstallItem):
    """A door. It has its own stages, and a list of the devices on it.
        door = Door("162.1.2", location="Level 1 - Sector A")
        door.devices            -> []
        door.add_device(Device("050", "CARD READER"))     # also links the device to this door
        len(door.devices)       -> 1
    Hint: Door needs its own __init__ for `devices`. Remember super().

    (Step 7 gave doors a CAD ID. Removed 2026-12-19 at Joseph's request: the reader label
    names a door instead. Old files that saved a "cad_id" still load; it's just ignored.)

    READER LABELS (added by Claude, 2026-12-13)
        In the riser schedule a card reader's row has the door type and device ID, e.g.
        CFS31X and 152; together they're the reader's label, "CFS31X-152" (Device.label).
        A door is named after its card reader's label when it has one:
            door 131.2 with a CARD READER labelled CFS31X-152   -> "131.2 - CFS31X-152"
        No card reader with a label -> any device's label (e.g. an iris-only door),
        else just the number.

    DOOR STAGE FOLLOWS ITS DEVICES (added by Claude, 2026-12-13, at Joseph's request)
        Whenever one of its devices changes stage (or one is added or removed: see
        remove_device), sync_with_devices() updates the door:
            any device Constrained          -> the door is Constrained
            every device Complete           -> the door is Complete
            otherwise                       -> In progress, if any device has started or the
                                               door was Complete/Constrained; else unchanged
        The door can still be set by hand; the next device change re-checks it.
        Loading a saved project doesn't run it (devices are linked with add_device).
    """

    STAGES = DOOR_STAGES

    def __init__(self, door_number, location=""):
        super().__init__(door_number)
        self.location = location
        self.devices = []

    @property
    def name(self):
        """f"{number} - {reader label}" if one of its devices has a label (see READER LABELS),
        otherwise just the number. Worked out every time, so it follows a renamed door or a
        label added later.
        """
        label = self.reader_label()
        if label:
            return f"{self.item_id} - {label}"
        return self.item_id

    def reader_label(self):
        """The label to name this door by: its CARD READER's, else the first device label, else ""."""
        # Only the devices that HAVE a label ("" counts as False, so unlabelled ones are left out).
        labelled = [device for device in self.devices if device.label]
        for device in labelled:
            if device.device_type.upper() == "CARD READER":   # the card reader's label wins
                return device.label
        # No card reader with a label: the first labelled device (e.g. an iris reader), or "".
        # "a if condition else b" is a one-line if/else that gives a value.
        return labelled[0].label if labelled else ""

    def blocked_by(self):
        """(2026-12-19) The door's own reason if it has one; otherwise, if a device made it
        Constrained, that device's reason with its ID, e.g. "RDR-2: No power"."""
        if not self.is_constrained():
            return ""
        if self.constraint:
            return self.constraint
        for device in self.devices:
            if device.is_constrained():
                return f"{device.item_id}: {device.constraint or 'no reason given'}"
        return ""

    def add_device(self, device):
        self.devices.append(device)
        device.door = self

    def remove_device(self, device):
        """(2026-12-13) Take a device off this door, then re-check the door's stage."""
        self.devices.remove(device)           # out of the door's list...
        device.door = None                    # ...and the device forgets its door
        self.sync_with_devices()              # e.g. the constrained device just went: maybe not any more

    def sync_with_devices(self):
        """(2026-12-13) Set the door's stage from its devices' stages (see the class docstring)."""
        if not self.devices:                  # no devices: nothing to go by, leave the door alone
            return
        # Every device's stage name, e.g. ["Complete", "In progress", "Complete"]
        stages = [device.stage_name() for device in self.devices]
        # The rules, checked in order. The FIRST one that's true decides (if / elif / elif).
        if "Constrained" in stages:           # one blocked device blocks the whole door
            new = "Constrained"
        # all(...) is True when EVERY value is True; any(...) when AT LEAST ONE is.
        # (stage == "Complete" for stage in stages) is like a list comprehension without
        # the [ ]: it makes the True/False values one at a time for all() to check.
        elif all(stage == "Complete" for stage in stages):
            new = "Complete"
        # Not every device is done. If the door was marked Complete or Constrained, that's
        # no longer true; and if any device has started, so has the door.
        elif self.stage_name() in ("Complete", "Constrained") or any(s != "Not started" for s in stages):
            new = "In progress"
        else:
            return                            # nothing has started: leave the door alone
        if new != self.stage_name():          # only change (and so only save) when it's different
            self.set_stage(new)

    def to_dict(self):
        """Everything InstallItem saves, PLUS "devices": a list of each device's to_dict().
        Hint: start from super().to_dict(), add the key, return it.
        """
        data = super().to_dict()
        data["devices"] = [device.to_dict() for device in self.devices]
        return data


    @classmethod
    def from_dict(cls, data):
        """Build a Door from a dict made by to_dict():
        make the door, restore its progress, rebuild each device with
        Device.from_dict(...) and add it, then return the door.
        """
        # (A "cad_id" saved by older versions is simply not read: CAD IDs were removed.)
        door = cls(data["item_id"], data["location"])
        door.restore_progress(data)
        # rebuild devices
        for device_data in data["devices"]:
            door.add_device(Device.from_dict(device_data))
        return door

    def details(self):
        """InstallItem's lines, plus one more:  "Devices: CR-101, DC-101"
        or "Devices: none" if the door has no devices.
        Hint: ", ".join(list_of_strings) glues strings together with ", " between them.
        """
        lines = super().details()
        ids = [device.item_id for device in self.devices]
        if ids:
            lines.append(f"Devices: {', '.join(ids)}")
        else:
            lines.append("Devices: none")
        return lines


class Device(InstallItem):
    """A device: card reader, lock, door contact, REX, sounder, duress button...
        reader = Device("050", "CARD READER")
        reader.device_type      -> "CARD READER"
        reader.door             -> None              (not on a door yet)
        door.add_device(reader)
        reader.door             -> door              (the Door OBJECT, linked by add_device)
        reader.location         -> door.location     (a @property: always the door's CURRENT location)
        reader.door_number      -> door.item_id      (a @property: always the door's CURRENT ID)
        Not on a door: reader.door_number is "", and reader.location is its OWN location
        reader.matches("reader")  -> True    (also searches device_type)

    STEP 6 (loose devices: ones that aren't on a door):
        duress = Device("DB-01", "DURESS BUTTON")
        duress.location                -> ""                 (nothing set yet)
        duress.location = "Security office"                  (the setter below stores it)
        duress.location                -> "Security office"
        reader.location = "x"          -> raises ValueError(
                                            "a door device's location is its door: edit door D101 instead")
                                          (reader is on door D101)

    For matches: reuse the parent's version with super().matches(text),
    then ALSO check device_type.
    """

    STAGES = DEVICE_STAGES

    def stage_changed(self):
        """(2026-12-13) A device on a door updates the door's stage (see Door.sync_with_devices).
        getattr: during __init__ the stage is set before self.door exists."""
        # getattr(obj, "name", default) is obj.name, but gives default instead of an error
        # when obj has no such attribute yet. Here's why it's needed: Device.__init__ calls
        # super().__init__, which sets self.stage = 0, which runs THIS method, and that
        # happens one line before Device.__init__ gets to "self.door = None".
        door = getattr(self, "door", None)
        if door is not None:
            door.sync_with_devices()

    def __init__(self, device_id, device_type, label=""):
        super().__init__(device_id)
        self.device_type = device_type
        self.label = label            # e.g. "CFS31X-152" for a card reader ("" if none; see Door)
        self.door = None
        self._location = "" # STEP 6: add  self._location = ""  here (a loose device's own location)

    @property
    def location(self):
        # STEP 6: not on a door -> return self._location instead of ""
        if self.door is None:
            return self._location
        return self.door.location

    @location.setter
    def location(self, value):
        """STEP 6. Runs for  device.location = value.
        - On a door: raise ValueError(f"a door device's location is its door: edit door {self.door_number} instead")
        - Otherwise: store value in self._location.
        """
        if self.door is not None:
            raise ValueError(f"a door device's location is its door: edit door {self.door_number} instead")
        self._location = value

    @property
    def door_number(self):
        if self.door is None:
            return ""
        return self.door.item_id

    def matches(self, text):
        return (super().matches(text) or text.lower() in self.device_type.lower()
                or text.lower() in self.label.lower())

    def to_dict(self):
        """Everything InstallItem saves, PLUS "device_type".
        STEP 6: only delete "location" when the device is ON a door. A loose device has
        its own location, so it must be saved.
        """
        data = super().to_dict()
        if self.door is not None:
            del data["location"]
        data["device_type"] = self.device_type
        if self.label:                # only saved when there is one, so older files look the same
            data["label"] = self.label
        return data

    @classmethod
    def from_dict(cls, data):
        device = cls(data["item_id"], data["device_type"], data.get("label", ""))
        device.location = data.get("location", "")
        device.restore_progress(data)
        return device

    def details(self):
        """InstallItem's lines, plus:  "Device type: Card reader"  and  "Door: D101".
        It shows the door's NAME: "Door: 131.2 - CFS31X-152".
        (2026-12-19, Claude) A loose device has no door, so no "Door:" line at all (it used to
        show "Door: " with nothing after it).
        """
        lines = super().details()
        lines.append(f"Device type: {self.device_type}")
        if self.label:
            lines.append(f"Label: {self.label}")
        if self.door is not None:
            lines.append(f"Door: {self.door.name}")
        return lines


class Camera(InstallItem):
    """A camera.
        cam = Camera("0140", camera_type="KBW", location="Data Hall 01",
                     switch="DH01.01.1.R1", mount_height="7' - 10\"")
        cam.camera_type         -> "KBW"
        cam.switch              -> "DH01.01.1.R1"
        cam.mount_height        -> "7' - 10\""
        cam.matches("kbw")      -> True    (also searches camera_type)
        cam.name                -> "KBW-0140"

    NAMES (added by Claude, 2026-12-13, at Joseph's request): a camera is shown with its
    type code in front, as on the drawings: "KBO-0001". The ID stays "0001" (the key).
    The codes (KBO, KBW, KER, KCW, KBH...) are explained on the drawing set's LEGEND sheet.
    """

    STAGES = CAMERA_STAGES

    @property
    def name(self):
        """ "<type>-<ID>", e.g. "KBO-0001"; just the ID when the type is blank."""
        # Same idea as Door.name (step 7): this replaces InstallItem's name, for cameras only.
        if self.camera_type:                  # "" counts as False
            return f"{self.camera_type}-{self.item_id}"
        return self.item_id

    def __init__(self, camera_id, camera_type="", location="", switch="", mount_height=""):
        super().__init__(camera_id)
        self.location = location
        self.camera_type = camera_type
        self.switch = switch
        self.mount_height = mount_height

    def matches(self, text):
        return (super().matches(text) or text.lower() in self.camera_type.lower()
                or text.lower() in self.name.lower()      # (2026-12-13) "kbo-0001" finds it too
                or text.lower() in self.switch.lower())   # (2026-12-19) a closet finds its cameras

    def to_dict(self):
        """Everything InstallItem saves, PLUS "camera_type", "switch" and "mount_height"."""
        data = super().to_dict()
        data["camera_type"] = self.camera_type
        data["switch"] = self.switch
        data["mount_height"] = self.mount_height
        return data

    @classmethod
    def from_dict(cls, data):
        camera = cls(data["item_id"], data["camera_type"], data["location"], data["switch"], data["mount_height"])
        camera.restore_progress(data)
        return camera

    def details(self):
        """InstallItem's lines, plus:  "Camera type: Dome", "Switch: SW-1", "Mount height: 12 ft"."""
        lines = super().details()
        lines.append(f"Camera type: {self.camera_type}")
        lines.append(f"Switch: {self.switch}")
        lines.append(f"Mount height: {self.mount_height}")
        return lines


class Project:
    """A job: a name, plus its doors, its loose devices (step 6) and its cameras.
    Doors and cameras are stored in DICTS keyed by their id, so you can find
    one instantly: project.doors["162.1.2"]

        job = Project("PHX53")
        job.add_door(Door("162.1.2"))
        job.add_door(Door("162.1.2"))   -> raises ValueError("door 162.1.2 already exists")
        job.delete_door("999")          -> raises ValueError("no door 999")
        job.add_camera(Camera("0140"))  # same rules for cameras:
                                        #   "camera 0140 already exists" / "no camera 0140"
        job.add_device(Device("DB-01", "DURESS BUTTON"))   # STEP 6: a loose device, same rules:
                                        #   "device DB-01 already exists" / "no device DB-01"
        job.all_items()     -> every door, every device on every door, every loose device
                               (step 6), and every camera
        job.search("reader") -> the items whose matches("reader") is True
        job.progress()      -> percent of all_items() that are complete, rounded to 1 decimal
                               (0.0 if the project has no items yet)
    """

    def __init__(self, name):
        self.name = name
        self.doors = {}
        self.cameras = {}
        self.devices = {}# STEP 6: add  self.devices = {}  for loose devices (keyed by item_id, like the others)
        # (2026-12-19, Claude, at Joseph's request) What was deleted or renamed away, so a
        # re-import of the drawing doesn't quietly bring it back. Keys like "door:101",
        # "device:AC-017", "camera:0017" (the kind in front: a door and a camera could
        # share a number). Adding the item again by hand takes it off (see remember/forget).
        self.removed = set()

    def remember_removed(self, kind, item_id):
        """(2026-12-19) Note that a "door", "device" or "camera" with this ID was deleted."""
        self.removed.add(f"{kind}:{item_id}")

    def was_removed(self, kind, item_id):
        """(2026-12-19) True if that item was deleted (or renamed away) and not added back."""
        return f"{kind}:{item_id}" in self.removed

    def add_door(self, door):
        if door.item_id in self.doors:
            raise ValueError(f"door {door.item_id} already exists")
        self.doors[door.item_id] = door
        self.removed.discard(f"door:{door.item_id}")     # added again: not "deleted" any more

    def delete_door(self, door_number):
        if door_number not in self.doors:
            raise ValueError(f"no door {door_number}")
        door = self.doors.pop(door_number)
        self.remember_removed("door", door_number)       # (2026-12-19) its devices went too
        for device in door.devices:
            self.remember_removed("device", device.item_id)

    def add_camera(self, camera):
        if camera.item_id in self.cameras:
            raise ValueError(f"camera {camera.item_id} already exists")
        self.cameras[camera.item_id] = camera
        self.removed.discard(f"camera:{camera.item_id}")

    def delete_camera(self, camera_id):
        if camera_id not in self.cameras:
            raise ValueError(f"no camera {camera_id}")
        del self.cameras[camera_id]
        self.remember_removed("camera", camera_id)

    # ---------- device IDs are unique across the WHOLE project ----------
    # (2026-12-19, Claude, at Joseph's request.) Before, add_device and rename_device only
    # looked in self.devices (the LOOSE devices), and Door.add_device checks nothing, so
    # the terminal app could give a device on door 101 the same ID as one on door 102.
    # Now every check asks device_ids(), which includes the devices on doors.
    # Door.add_device itself still doesn't check (it can't: a door doesn't know its
    # project). Loading and the importer use it directly; they check IDs their own way.

    def device_ids(self):
        """Every device ID in the project, loose AND on doors, as a set:
            {"DB-01", "CR-101", "DC-101"}
        A set (curly brackets, no colons) because the only question asked of it is
        "is this ID in it?", which a set answers instantly."""
        ids = set(self.devices)                       # the loose ones (a dict's keys)
        for door in self.doors.values():
            ids.update(device.item_id for device in door.devices)   # .update adds many at once
        return ids

    def find_device(self, device_id):
        """(Claude) The device with this ID, loose or on a door, or None."""
        if device_id in self.devices:
            return self.devices[device_id]
        for door in self.doors.values():
            for device in door.devices:
                if device.item_id == device_id:
                    return device
        return None

    def add_device(self, device):
        """STEP 6. Add a LOOSE device (not on a door) to self.devices.
        Taken ID -> raise ValueError(f"device {device.item_id} already exists").
        Hint: copy add_camera's pattern.
        (2026-12-19, Claude) "Taken" now includes devices on doors (device_ids).
        """
        if device.item_id in self.device_ids():
            raise ValueError(f"device {device.item_id} already exists")
        self.devices[device.item_id] = device
        self.removed.discard(f"device:{device.item_id}")

    def add_door_device(self, door_number, device):
        """(2026-12-19, Claude) Put a device on a door, the safe way: what main.py and gui.py
        use to add one. (Door.add_device alone doesn't check the ID.)
            - no such door  -> raise ValueError(f"no door {door_number}")
            - ID taken      -> raise ValueError(f"device {device.item_id} already exists")
        Then the door's stage follows its new device (sync_with_devices)."""
        if door_number not in self.doors:
            raise ValueError(f"no door {door_number}")
        if device.item_id in self.device_ids():
            raise ValueError(f"device {device.item_id} already exists")
        door = self.doors[door_number]
        door.add_device(device)
        door.sync_with_devices()
        self.removed.discard(f"device:{device.item_id}")

    def delete_device(self, device_id):
        """STEP 6. Remove a loose device. Missing -> raise ValueError(f"no device {device_id}").
        (2026-12-19, Claude) Now ANY device, loose or on a door (a door's device comes off
        its door, which re-checks its stage), and the ID is remembered (see self.removed)."""
        device = self.find_device(device_id)
        if device is None:
            raise ValueError(f"no device {device_id}")
        if device.door is not None:
            device.door.remove_device(device)
        else:
            del self.devices[device_id]
        self.remember_removed("device", device_id)

    def delete_item(self, item):
        """(2026-12-19, Claude) Delete any item: a door (with its devices), a device (loose or
        on a door) or a camera. What gui.py and main.py call."""
        if isinstance(item, Door):
            self.delete_door(item.item_id)
        elif isinstance(item, Camera):
            self.delete_camera(item.item_id)
        else:
            self.delete_device(item.item_id)

    def move_device(self, device_id, door_number):
        """(2026-12-19, Claude, at Joseph's request) Move a device to another door, or off its
        door (door_number "") to make it loose. Returns the device.
            - no such device         -> raise ValueError(f"no device {device_id}")
            - no such door           -> raise ValueError(f"no door {door_number}")
            - it's already there     -> raise ValueError(f"{device_id} is already on door {n}")
                                        (or "... is already loose")
        Its ID, stage, notes and history go with it. Both doors re-check their stages.
        A device made loose keeps the location it had: its old door's location.
        """
        device = self.find_device(device_id)
        if device is None:
            raise ValueError(f"no device {device_id}")
        if door_number and door_number not in self.doors:
            raise ValueError(f"no door {door_number}")
        if door_number == device.door_number:          # "" == "" for a loose device too
            where = f"on door {door_number}" if door_number else "loose"
            raise ValueError(f"{device_id} is already {where}")
        # 1. Take it out of wherever it is now. (Read the location FIRST: once it's off its
        #    door, device.location would give its own, empty, loose location instead.)
        old_location = device.location
        if device.door is not None:
            device.door.remove_device(device)          # also re-checks the old door's stage
        else:
            del self.devices[device_id]
        # 2. Put it in its new place.
        if door_number:
            self.doors[door_number].add_device(device)
            self.doors[door_number].sync_with_devices()
        else:
            device.location = old_location             # loose now: it keeps where it was
            self.devices[device_id] = device
        return device

    def rename_device(self, old_id, new_id):
        """STEP 6. Same as rename_camera, for loose devices.
        - No device old_id   -> raise ValueError(f"no device {old_id}")
        - new_id is taken    -> raise ValueError(f"device {new_id} already exists")
        (2026-12-19, Claude) Now for ANY device, loose or on a door, and "taken" means
        anywhere in the project. A door's devices are a list, not a dict keyed by ID, so a
        door device only needs its item_id changed.
        """
        device = self.find_device(old_id)
        if device is None:
            raise ValueError(f"no device {old_id}")
        if new_id in self.device_ids():
            raise ValueError(f"device {new_id} already exists")
        if old_id in self.devices:                    # loose: move it to its new key
            del self.devices[old_id]
            self.devices[new_id] = device
        device.item_id = new_id
        self.remember_removed("device", old_id)       # (2026-12-19) a re-import won't add the old ID back

    def rename_door(self, old_number, new_number):
        """Change a door's number. Its devices must follow it.

        - No door old_number   -> raise ValueError(f"no door {old_number}")
        - new_number is taken  -> raise ValueError(f"door {new_number} already exists")
        Otherwise:
        1. Take the door OUT of self.doors.  Hint: self.doors.pop(key) removes the key
           AND returns its value, in one step.
        2. Change its item_id.
        3. (Step 3d: no longer needed. Devices read door_number from their door, so delete
           your loop that updated it. It would now crash: door_number is read-only.)
        4. Put it back in self.doors under the NEW key.
        Why not just change door.item_id? The dict key would still be the old number, so
        project.doors["NEW"] wouldn't find it, and saving/loading would get out of step.
        """
        if old_number not in self.doors:
            raise ValueError(f"no door {old_number}")
        if new_number in self.doors:
            raise ValueError(f"door {new_number} already exists")
        door = self.doors.pop(old_number)
        door.item_id = new_number
        self.doors[door.item_id] = door
        self.remember_removed("door", old_number)     # (2026-12-19) see self.removed

    def rename_camera(self, old_id, new_id):
        """Same idea as rename_door, for cameras (no devices to update).
        - No camera old_id   -> raise ValueError(f"no camera {old_id}")
        - new_id is taken    -> raise ValueError(f"camera {new_id} already exists")
        """
        if old_id not in self.cameras:
            raise ValueError(f"no camera {old_id}")
        if new_id in self.cameras:
            raise ValueError(f"camera {new_id} already exists")
        camera = self.cameras.pop(old_id)
        camera.item_id = new_id
        self.cameras[camera.item_id] = camera
        self.remember_removed("camera", old_id)       # (2026-12-19) see self.removed

    def all_items(self):
        """Return all doors with their devices and all cameras
        STEP 6: add the loose devices AFTER the doors loop and BEFORE the cameras.
        """
        items = []
        for door in self.doors.values():
            items.append(door)
            items.extend(door.devices)
        items.extend(self.devices.values())
        items.extend(self.cameras.values())
        return items
    
    def search(self, text):
        """Return every door, device and cameras that match the search text"""
        return [item for item in self.all_items() if item.matches(text)]

    def progress(self):
        """Return the percent if items that are complete rounded 1 decimal place"""
        items = self.all_items()
        if not items:
            return 0.0

        done = sum(item.is_complete() for item in items)
        return round(done / len(items) * 100, 1)

    def to_dict(self):
        """{"name": "PHX53", "doors": [door dicts...], "cameras": [camera dicts...]}
        Use LISTS of dicts here: each dict already holds its own item_id.
        Hint: a comprehension over self.doors.values(), and the same for cameras.
        STEP 6: add a "devices" list (the loose devices), between "doors" and "cameras".
        """
        data = {
            "name": self.name,
            "doors": [door.to_dict() for door in self.doors.values()],
            "devices": [device.to_dict() for device in self.devices.values()],
            "cameras": [camera.to_dict() for camera in self.cameras.values()]
        }
        if self.removed:              # (2026-12-19) only saved when there is something
            data["removed"] = sorted(self.removed)
        return data

    @classmethod
    def from_dict(cls, data):
        """Build a Project back: make it, then add_door(Door.from_dict(...)) for each
        saved door, and add_camera(Camera.from_dict(...)) for each saved camera.
        STEP 6: and add_device(Device.from_dict(...)) for each saved loose device.
        Files saved before step 6 have no "devices" key: loop over  data.get("devices", [])
        """
        project = cls(data["name"])
        for door_data in data["doors"]:
            project.add_door(Door.from_dict(door_data))
        for device_data in data.get("devices", []):
            project.add_device(Device.from_dict(device_data))
        for camera_data in data["cameras"]:
            project.add_camera(Camera.from_dict(camera_data))
        project.removed = set(data.get("removed", []))   # (2026-12-19) AFTER the adds (they discard)
        return project
