"""
Saving and loading projects to JSON files: one file per project, in the data/ folder.

    save_project(job)            # writes data/PHX53.json  (and backs up the old copy)
    load_project("PHX53")        # -> a Project, exactly as it was saved
    list_projects()              # -> ["PHX53", "TEST01", ...]
    delete_project("TEST01")     # removes data/TEST01.json

Every function takes an optional `folder`. The app uses the default (DATA_DIR);
the checks pass a temporary folder so they never touch your real jobs.

NEW IDEA: pathlib paths
    Path objects make file paths easy, and work the same on Linux, Mac and Windows:

        folder = Path("data")
        folder / "PHX53.json"        # Path("data/PHX53.json")   the / JOINS paths
        path.exists()                # True if the file is there
        path.stem                    # "PHX53"   (the name without .json)
        folder.mkdir(exist_ok=True)  # create the folder (no error if it already exists)
        folder.glob("*.json")        # every .json file in the folder
        path.unlink()                # delete the file

    open() accepts a Path just like a string.
"""

import json
import shutil
from pathlib import Path

from proxgress.models import Project

# The data/ folder next to the proxgress/ package, wherever the app is installed.
# __file__ is this file's own path; .parent goes up one folder.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
# (2026-12-20, Claude) Other .json files the app keeps in data/ that are NOT projects:
# users.json (the web sign-in accounts, proxgress/users.py). list_projects leaves them out,
# and project_path refuses these names, so a project called "users" can never be created
# and overwrite the accounts file.
NOT_PROJECTS = {"users"}


def project_path(name, folder=DATA_DIR):
    """Return the Path of a project's file.
    project_path("PHX53", Path("data"))  -> Path("data/PHX53.json")
    (2026-12-20) A name in NOT_PROJECTS -> ValueError (that file is the app's, not a job's).
    Hint: one line, with / and an f-string.
    """
    if name in NOT_PROJECTS:
        raise ValueError(f"{name} is a name the app uses itself: pick another")
    return folder / f"{name}.json"


def save_project(project, folder=DATA_DIR):
    """Save a project to <folder>/<name>.json and return that path.

    1. Make sure the folder exists.
    2. If the file already exists, copy it to <name>.json.bak FIRST, so one bad save
       can never wipe out a job:   shutil.copy(path, backup_path)
       Hint: path.with_suffix(".json.bak") gives the backup's path.
    3. Write project.to_dict() with json.dump(..., indent=2), so the file is readable.
    """
    
    folder.mkdir(parents=True, exist_ok=True)               # check if the folder exists
    path = project_path(project.name, folder)               # get project path
    if path.exists():                                       # back up project before writing it
        shutil.copy(path, path.with_suffix(".json.bak"))
    with open(path, "w") as f:
        json.dump(project.to_dict(), f, indent=2)           # write new version
    return path


def load_project(name, folder=DATA_DIR):
    """Load a saved project and return it as a Project.
    If there's no file for that name, raise ValueError(f"no saved project: {name}").
    Hint: read the dict with json.load, then Project.from_dict(...).
    """
    path = project_path(name, folder)
    if not path.exists():
        raise ValueError(f"no saved project: {name}")
    with open(path) as f:
        data = json.load(f)
    return Project.from_dict(data)

def list_projects(folder=DATA_DIR):
    """Return the names of all saved projects, sorted A-Z.  [] if the folder doesn't exist.
    Only count .json files (not the .bak backups).
    """
    if not folder.exists():
        return []
    return sorted(p.stem for p in folder.glob("*.json")
                  if p.stem not in NOT_PROJECTS)   # (2026-12-20) not users.json  # .stem returns the name of the file without the suffix


# (2026-12-19, Claude, at Joseph's request) FREE SPACE. Photos slowly fill the Pi's drive;
# a full card would make saving fail. The dashboard shows what's left and warns below
# LOW_SPACE; new photos are refused below PHOTO_RESERVE, so project saves keep working.
GB = 1024 ** 3
LOW_SPACE = 2 * GB
PHOTO_RESERVE = GB // 2


def space_left(folder=DATA_DIR):
    """Free bytes on the drive that holds folder (the folder may not exist yet: then its
    nearest existing parent is used)."""
    folder = Path(folder)
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    return shutil.disk_usage(folder).free


def space_text(free):
    """12.3 GB / 850 MB, for the screen."""
    return f"{free / GB:.1f} GB" if free >= GB else f"{free / 1024 ** 2:.0f} MB"


def delete_project(name, folder=DATA_DIR):
    """Delete a project's file. The .bak backup is kept, just in case.
    If there's no file for that name, raise ValueError(f"no saved project: {name}").
    """
    path = project_path(name, folder)
    if not path.exists():
        raise ValueError(f"no saved project: {name}")
    path.unlink() # unlink deletes a file
