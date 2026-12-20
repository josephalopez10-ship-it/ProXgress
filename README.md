# ProXgress

A terminal app for tracking installation progress of access control doors, devices
and security cameras, project by project.

## Folder layout

```
ProXgress/
├── proxgress/          the app's code (a package)
│   ├── __init__.py
│   ├── models.py       Door, Device, Camera, Project classes
│   ├── storage.py      save / load / list / delete projects (JSON files in data/)
│   ├── ui.py           helpers for the menu: tables, progress bars, summaries
│   ├── importer.py     reads riser schedules from a drawing PDF (pdfplumber)
│   ├── reports.py      progress reports and the Excel report export (exports go in data/exports/)
│   ├── theme.py        GUI colours from the ProXecurity logo, light and dark themes (starts dark)
│   ├── backup.py       daily dated backups of every project (data/backups/)
│   ├── users.py        sign-in accounts for the web version (data/users.json)
│   └── photos.py       photos on items: shrink, save, delete (data/photos/)
├── main.py             the terminal app: run  python main.py
├── gui.py              the desktop app (Flet): run  python gui.py
├── check_models.py     checks for models.py
├── check_storage.py    checks for storage.py
├── check_ui.py         checks for ui.py
├── check_menu.py       checks for the menu actions in main.py
├── check_import.py     checks for importer.py (uses a made-up test PDF)
├── check_reports.py    checks for reports.py and the report/export menu actions
├── check_loose.py      checks for loose devices (step 6)
├── check_names.py      checks for item names and search (step 7)
├── check_history.py    checks for stage-change dates (step 9)
├── check_backup.py     checks for backups (step 10)
├── check_bulk.py       checks for setting many stages at once
├── check_reasons.py    checks for reasons on Constrained items
├── check_weekly.py     checks for the weekly report
├── check_reimport.py   checks for re-importing a revised drawing
├── check_web.py        checks for sign-in and several phones at once
├── check_photos.py     checks for photos on items
├── check_who.py        checks for who changed what
├── check_areas.py      checks for cameras by switch closet and free space
├── check_expiry.py     checks for sign-in expiry and users.json not being a project
├── check_gui.py        checks for gui.py (no window opens)
├── assets/             icons for the web version (browser tab, home screen)
├── requirements.txt    packages the app needs (added as we go)
├── data/               your job data — NOT copied with the code (see below)
└── README.md
```

## Setting it up on another laptop

1. Copy the `ProXgress` folder (or clone it from your private repo).
2. In a terminal, inside the folder:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   python -m pip install -r requirements.txt
   ```
3. Copy your `data/` folder across separately, if you want your existing jobs.
4. Start the app: `python gui.py` (desktop) or `python main.py` (terminal).
   The first GUI launch downloads Flet's desktop viewer (about 100 MB, once).

## Confidentiality

Drawings and job data describe client security systems. They stay in `data/` and are
listed in `.gitignore`, so git never uploads them. Don't put them in public repos or
online converters.
