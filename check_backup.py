"""Checks for step 10: backups (proxgress/backup.py).
Run from the ProXgress folder:   python check_backup.py

Made-up data only. Everything happens in a temporary folder that is deleted at the
end: your real data/ folder and any USB stick are never touched.
"""

import shutil
import tempfile
from datetime import date, datetime
from pathlib import Path

from proxgress import backup, storage
from proxgress.models import Door, Project

REAL_NOW = backup.now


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


TEMP = Path(tempfile.mkdtemp())


def fresh(name):
    """An empty folder inside TEMP, made new for each check."""
    folder = TEMP / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return folder


def data_with_projects(name):
    """A data folder with two saved projects (each saved twice, so each has a .bak), an
    exports folder and a stray file: only the two .json files should be backed up."""
    data = fresh(name)
    for project_name in ("ALPHA", "BETA"):
        project = Project(project_name)
        project.add_door(Door("1", "Hall"))
        storage.save_project(project, data)
        storage.save_project(project, data)              # 2nd save makes ALPHA.json.bak
    (data / "exports").mkdir()
    (data / "exports" / "ALPHA.csv").write_text("ID\n")
    (data / "notes.txt").write_text("not a project")
    return data


def backups_in(root, *names):
    """Make empty backup folders with these names in root, and return root."""
    for name in names:
        (root / name).mkdir(parents=True)
    return root


try:
    print("--- 10a: backup_name ---")
    check("morning", lambda: backup.backup_name(datetime(2026, 12, 19, 7, 2)), "2026-12-19_0702")
    check("afternoon, January (zeros kept: 01, 05)",
          lambda: backup.backup_name(datetime(2027, 1, 5, 14, 30)), "2027-01-05_1430")
    check("midnight", lambda: backup.backup_name(datetime(2026, 12, 31, 0, 0)), "2026-12-31_0000")

    print("\n--- 10b: make_backup ---")
    WHEN = datetime(2026, 12, 19, 7, 2)

    def made():
        data = data_with_projects("b1")
        path, count = backup.make_backup(data, data / "backups", WHEN)
        return path == data / "backups" / "2026-12-19_0702", count
    check("returns (the new folder's Path, how many files)", made, (True, 2))

    def contents():
        data = data_with_projects("b2")
        path, count = backup.make_backup(data, data / "backups", WHEN)
        return sorted(p.name for p in path.iterdir())
    check("only the project .json files (no .bak, exports or stray files)", contents,
          ["ALPHA.json", "BETA.json"])

    def same_data():
        data = data_with_projects("b3")
        path, count = backup.make_backup(data, data / "backups", WHEN)
        return storage.load_project("ALPHA", path).doors["1"].location
    check("a backed-up project loads like the original", same_data, "Hall")

    def deep_root():
        data = data_with_projects("b4")
        root = TEMP / "usb" / "stick" / "proxgress"                 # none of these exist yet
        shutil.rmtree(TEMP / "usb", ignore_errors=True)
        path, count = backup.make_backup(data, root, WHEN)
        return path.exists(), count
    check("makes the backup folder's parents too (e.g. a new folder on a USB stick)", deep_root, (True, 2))

    def originals_untouched():
        data = data_with_projects("b5")
        backup.make_backup(data, data / "backups", WHEN)
        return sorted(p.name for p in data.glob("*.json"))
    check("the originals are still there (copied, not moved)", originals_untouched,
          ["ALPHA.json", "BETA.json"])

    def empty_data():
        data = fresh("b6")
        path, count = backup.make_backup(data, data / "backups", WHEN)
        return count
    check("no projects -> 0 files, no crash", empty_data, 0)

    print("\n--- 10c: backup_due ---")

    def due(day):
        root = backups_in(fresh("c1"), "2026-12-18_0655", "2026-12-19_0702")
        return backup.backup_due(root, day)
    check("already a backup today -> False", lambda: due(date(2026, 12, 19)), False)
    check("none yet today -> True", lambda: due(date(2026, 12, 20)), True)
    check("no backup folder at all -> True", lambda: backup.backup_due(TEMP / "nowhere", date(2026, 12, 19)), True)
    check("an empty backup folder -> True", lambda: backup.backup_due(fresh("c2"), date(2026, 12, 19)), True)
    check("a different month with the same day number doesn't count",
          lambda: backup.backup_due(backups_in(fresh("c3"), "2026-11-19_0800"), date(2026, 12, 19)), True)

    print("\n--- 10d: old_backups ---")
    NAMES = ["2026-12-15_0700", "2026-12-16_0700", "2026-12-17_0700", "2026-12-18_0700", "2026-12-19_0700"]

    def old(keep, names=NAMES, stray=False):
        root = backups_in(fresh("d1"), *reversed(names))         # made newest first, on purpose
        if stray:
            (root / "README.txt").write_text("a stray file, not a backup")
        return [p.name for p in backup.old_backups(root, keep)]
    check("keep 2 of 5 -> the 3 oldest, oldest first", lambda: old(2), NAMES[:3])
    check("keep 4 of 5 -> just the oldest", lambda: old(4), NAMES[:1])
    check("keep 5 of 5 -> nothing", lambda: old(5), [])
    check("keep 10 of 5 -> nothing", lambda: old(10), [])
    check("a stray FILE is never listed", lambda: old(2, stray=True), NAMES[:3])
    check("they are Paths (so prune_backups can delete them)",
          lambda: type(backup.old_backups(backups_in(fresh("d2"), *NAMES), 1)[0]).__name__ in ("PosixPath", "WindowsPath"),
          True)
    check("no backup folder -> []", lambda: backup.old_backups(TEMP / "nowhere", 2), [])
    check("by date, across a year end",
          lambda: old(1, names=["2027-01-02_0900", "2026-12-31_2300", "2027-01-01_0000"]),
          ["2026-12-31_2300", "2027-01-01_0000"])

    print("\n--- written for you: prune_backups and auto_backup (need 10a-10d) ---")

    def pruned():
        root = backups_in(fresh("p1"), *NAMES)
        (root / "README.txt").write_text("stray")
        deleted = backup.prune_backups(root, keep=2)
        return deleted, sorted(p.name for p in root.iterdir())
    check("prune_backups deletes the oldest folders and nothing else", pruned,
          (3, [NAMES[3], NAMES[4], "README.txt"]))

    def auto(times):
        """Run auto_backup at each of these times (fake now) and return its messages and
        the backup folders it leaves."""
        data = data_with_projects("a1")
        messages = []
        for when in times:
            backup.now = lambda when=when: when
            messages.append(backup.auto_backup(data))
        backup.now = REAL_NOW
        return messages, sorted(p.name for p in (data / "backups").iterdir())
    first, second = datetime(2026, 12, 19, 7, 2), datetime(2026, 12, 19, 18, 30)
    check("auto_backup: once a day (the 2nd start that day does nothing)",
          lambda: auto([first, second])[1], ["2026-12-19_0702"])
    check("auto_backup: its message says how many and where",
          lambda: auto([first])[0][0].startswith("Backed up 2 project(s) to "), True)
    check("auto_backup: keeps only the newest KEEP",
          lambda: len(auto([datetime(2026, 12, day, 7, 0) for day in range(1, 21)])[1]), backup.KEEP)
    check("auto_backup: no projects -> no backup, no message",
          lambda: backup.auto_backup(fresh("a2")), None)

finally:
    backup.now = REAL_NOW
    shutil.rmtree(TEMP, ignore_errors=True)
