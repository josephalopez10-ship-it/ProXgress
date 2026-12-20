"""Backups: a dated copy of every project file, made automatically once a day.

THE BIG PICTURE (step 10, set up 2026-12-19 by Claude at Joseph's request)
    storage.py already keeps ONE .bak copy of a project, the version before the last save.
    That protects against one bad save, but not against a mistake you notice a week later,
    a deleted project, or a dead SD card. So once a day, the first time the app starts,
    every project file is copied into a folder named after the date and time:

        data/backups/
            2026-12-17_0712/    joe.json  TEST01.json
            2026-12-18_0655/    joe.json  TEST01.json
            2026-12-19_0702/    joe.json  TEST01.json     <- today's

    Only the newest KEEP (14) backups are kept; older ones are deleted, so the folder
    doesn't grow forever.

    TO RESTORE a project: close the app, then copy the file back by hand, e.g.
        cp data/backups/2026-12-18_0655/joe.json data/joe.json

    A BACKUP ON THE SAME CARD IS NOT ENOUGH if the card dies. To back up to a USB stick
    instead, start the app with PROXGRESS_BACKUP_DIR set to a folder on the stick:
        PROXGRESS_BACKUP_DIR=/media/senpai/USBSTICK/proxgress .venv/bin/python gui.py
    The stick holds client data: keep it somewhere safe, like the drawings.

WHO WROTE WHAT
    Claude wrote everything in this file, 10a-10d included (at Joseph's request,
    2026-12-19: backup_name, make_backup, backup_due, old_backups), plus now(),
    backup_root_for, prune_backups (it DELETES folders, so it has extra safety checks),
    auto_backup (the glue the apps call), and check_backup.py.

NEW IDEA: datetime (a date AND a time)
    from datetime import datetime
    datetime(2026, 12, 19, 7, 2)            -> 19 Dec 2026, 07:02
    when.date()                             -> date(2026, 12, 19)   (just the day)
    when.strftime("%Y-%m-%d_%H%M")          -> "2026-12-19_0702"
        strftime ("string from time") fills in codes: %Y year, %m month, %d day,
        %H hour (00-23), %M minute. Everything else (the - and _) is copied as it is.

NEW IDEA: names that SORT by date
    "2026-12-19_0702" puts the biggest unit first and pads with zeros (07, not 7), so
    sorting the names as plain text also sorts them by date and time:
        sorted(["2026-12-19_0702", "2026-12-03_1500", "2026-12-18_2359"])
        -> ["2026-12-03_1500", "2026-12-18_2359", "2026-12-19_0702"]    oldest first
    "19-12-2026" would sort wrongly ("03-01-2027" would come before it). That's why
    programmers write dates year-month-day in file names.

Run the checks from the ProXgress folder:  python check_backup.py
PHOTOS (2026-12-19): each backup also holds data/photos/ as hard links (no extra space;
a photo deleted in the app can still be copied back from a backup). To restore one:
    cp data/backups/2026-12-18_0655/photos/PHX53/NAME.jpg data/photos/PHX53/
(and NAME.thumb.jpg). Its entry on the item comes back with the project's .json.
CONFIDENTIAL: backups are real job data. They live in data/, which git ignores.
"""

import os
import shutil
from datetime import datetime
from pathlib import Path

from proxgress.storage import DATA_DIR

KEEP = 14                  # how many backups to keep (two weeks of daily backups)


def now():
    """(Claude) The current date and time. Like models.today(), always get the time through
    this function: the checks swap it for a fake one."""
    return datetime.now()


def backup_root_for(folder):
    """(Claude) Where the backups of a data folder go.
        the real data/ folder   -> $PROXGRESS_BACKUP_DIR if it's set (e.g. a USB stick),
                                   else data/backups
        any other folder        -> <that folder>/backups   (the checks use a temp folder,
                                   so they can never write to the USB stick or real data/)
    os.environ is a dict of the "environment variables" the app was started with;
    .get() gives None when one isn't set, as with any dict."""
    if folder == DATA_DIR and os.environ.get("PROXGRESS_BACKUP_DIR"):
        return Path(os.environ["PROXGRESS_BACKUP_DIR"])
    return folder / "backups"


def backup_name(when):
    """STEP 10a. The folder name for a backup made at `when` (a datetime):
        backup_name(datetime(2026, 12, 19, 7, 2))    -> "2026-12-19_0702"
        backup_name(datetime(2027, 1, 5, 14, 30))    -> "2027-01-05_1430"
    Hint: one line. See NEW IDEA: datetime above.
    """
    # (Written by Claude at Joseph's request, 2026-12-19.) strftime fills in the codes.
    return when.strftime("%Y-%m-%d_%H%M")


def make_backup(data_folder, backup_root, when):
    """STEP 10b. Copy every project file (*.json) in data_folder into a NEW folder,
    backup_root / backup_name(when), and return (that folder's Path, how many files).

        make_backup(Path("data"), Path("data/backups"), datetime(2026, 12, 19, 7, 2))
            -> (Path("data/backups/2026-12-19_0702"), 2)      (joe.json and TEST01.json)

    - Only the .json files: not the .bak copies, and not the backups or exports folders.
    - Make the folder first, parents included (backup_root may not exist yet).
    - You've used every piece before, in storage.py:
        folder.glob("*.json")                 every .json file in a folder
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy(file, target)             copy a file INTO a folder (same name)
    - Count as you copy (or count the list), and return BOTH values: return path, count
    """
    # (Written by Claude at Joseph's request, 2026-12-19.)
    target = backup_root / backup_name(when)          # e.g. data/backups/2026-12-19_0702
    target.mkdir(parents=True, exist_ok=True)         # parents=True: make backup_root too
    count = 0
    for file in data_folder.glob("*.json"):           # *.json skips the .bak copies and folders
        shutil.copy(file, target)                     # copy INTO the folder, same file name
        count += 1
    copy_photos(data_folder / "photos", target / "photos")   # (2026-12-19) photos too
    return target, count                              # two values: a tuple


def link_or_copy(source, destination):
    """(2026-12-19, Claude) Back up one photo as a HARD LINK: a second name for the same
    file, so it takes no extra space, and deleting the photo in the app still leaves this
    name (the file only goes when every name is gone). Photos are never changed after
    they're saved, so a link is as good as a copy. A link can't cross to another drive
    (PROXGRESS_BACKUP_DIR on a USB stick): then it makes a real copy."""
    try:
        os.link(source, destination)
    except OSError:
        shutil.copy2(source, destination)


def copy_photos(photos_folder, target):
    """(2026-12-19, Claude) Back up data/photos/ (every project's) into target."""
    if photos_folder.is_dir():
        shutil.copytree(photos_folder, target, copy_function=link_or_copy, dirs_exist_ok=True)


def backup_due(backup_root, day):
    """STEP 10c. True if there's NO backup from `day` (a date) yet, so one should be made.

        backups 2026-12-18_0655 and 2026-12-19_0702:
        backup_due(root, date(2026, 12, 19))    -> False     (already one today)
        backup_due(root, date(2026, 12, 20))    -> True      (none yet today)
        backup_due(Path("nowhere"), any_day)    -> True      (no backup folder at all)

    - If backup_root doesn't exist, there are no backups: return True. (Check that first:
      looping over a folder that isn't there crashes.)
    - backup_root.iterdir() gives every item inside a folder; .name is its name as text.
    - day.isoformat() is "2026-12-19", and a name from today STARTS with that:
      "2026-12-19_0702".startswith("2026-12-19") -> True
    Hint: any(...) from Door.sync_with_devices fits well here, with not.
    """
    # (Written by Claude at Joseph's request, 2026-12-19.)
    if not backup_root.exists():                      # no folder yet: no backups at all
        return True
    today_text = day.isoformat()                      # "2026-12-19"
    # any(...) is True if AT LEAST ONE backup's name starts with today's date. We want the
    # opposite (due = there ISN'T one), so: not any(...)
    return not any(folder.name.startswith(today_text) for folder in backup_root.iterdir())


def old_backups(backup_root, keep=KEEP):
    """STEP 10d. The backup folders to DELETE: every one except the newest `keep`,
    oldest first. Only folders count (a stray file in backup_root is never listed).

        backups (oldest to newest): A B C D E
        old_backups(root, keep=2)   -> [A, B, C]        (Paths; D and E are kept)
        old_backups(root, keep=10)  -> []                (fewer than 10: delete nothing)
        no backup_root folder       -> []

    - path.is_dir() is True for a folder.
    - sorted() on Paths sorts by name, so oldest first (see NEW IDEA: names that SORT).
    - Slicing: a_list[:-2] is everything except the last 2. (keep is always 1 or more.)
      Before relying on it, try in the Python prompt what [1, 2, 3][:-10] gives.
    """
    # (Written by Claude at Joseph's request, 2026-12-19.)
    if not backup_root.exists():
        return []
    # Only folders (a stray file is never deleted), oldest first: the names sort by date.
    folders = sorted(path for path in backup_root.iterdir() if path.is_dir())
    # [:-keep] = everything except the last (newest) `keep`. With fewer folders than keep,
    # it gives [] (e.g. [1, 2, 3][:-10] -> []), so nothing is deleted.
    return folders[:-keep]


def prune_backups(backup_root, keep=KEEP):
    """(Claude) Delete the folders old_backups lists, and return how many were deleted.
    shutil.rmtree deletes a folder AND everything in it, with no undo, so two safety
    checks first: never below 1 kept, and only folders INSIDE backup_root whose name looks
    like a backup (made by backup_name), so a mistake can't delete anything else."""
    keep = max(keep, 1)
    deleted = 0
    for folder in old_backups(backup_root, keep):
        name = folder.name
        looks_right = len(name) == 15 and name[4] == "-" and name[10] == "_" and name[:4].isdigit()
        if folder.parent == backup_root and folder.is_dir() and looks_right:
            shutil.rmtree(folder)
            deleted += 1
    return deleted


def auto_backup(data_folder=DATA_DIR):
    """(Claude) What the apps call when they start: if there's no backup today, make one
    and remove the oldest. Returns a short message for the screen, or None if nothing was
    done. A backup must never stop the app from opening, so any error becomes a message."""
    root = backup_root_for(data_folder)
    when = now()
    try:
        if not backup_due(root, when.date()):
            return None
        if not any(data_folder.glob("*.json")):
            return None                     # no projects yet: nothing to back up
        path, count = make_backup(data_folder, root, when)
        prune_backups(root)
        return f"Backed up {count} project(s) to {path}"
    except OSError as e:                    # e.g. the USB stick isn't plugged in
        return f"Backup failed: {e}"
