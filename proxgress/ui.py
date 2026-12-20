"""Helpers for the terminal menu: turning menu input and ProXgress data into things to show.

WHY A SEPARATE FILE?
    Anything that calls input() needs a person typing, so a check script can't test it.
    So we split the work:
        ui.py    -> small functions that take values and RETURN results (no input(), no print())
        main.py  -> the menu loop: asks questions with input(), calls these helpers, prints results
    The helpers can then be checked automatically (check_ui.py), and main.py stays short.

RICH TABLES (the last function)
    rich draws tables in the terminal for you:

        from rich.table import Table
        table = Table(title="Doors")       # make an empty table
        table.add_column("ID")             # add columns, left to right
        table.add_column("Stage")
        table.add_row("D101", "Rough-in")  # one row per item (every value must be a str)
        console.print(table)               # main.py does the printing, not ui.py

Run the checks from the ProXgress folder:  python check_ui.py
"""

from rich.table import Table


def parse_menu_choice(text, options):
    """Clean up what the user typed and check it's one of the menu options.

    Strip spaces and lowercase it first, so " Q " counts as "q".
    Return the cleaned choice if it's in options, otherwise return None.
        parse_menu_choice(" 2 ", ["1", "2", "q"])  -> "2"
        parse_menu_choice("Q", ["1", "2", "q"])    -> "q"
        parse_menu_choice("7", ["1", "2", "q"])    -> None
    """
    choice = text.lower().strip()
    if choice not in options:
        return None
    return choice


def item_kind(item):
    """Return the name of the item's class as a str: "Door", "Device" or "Camera".

    Hint: type(item) gives you the class, and every class has a __name__ attribute
    (the same __name__ idea as  if __name__ == "__main__"  in Lesson 5).
    """
    return type(item).__name__

def find_item(project, item_id):
    """Return the door, device or camera in the project whose item_id matches.

    Ignore upper/lower case, so "d101" finds "D101".
    If nothing matches, raise ValueError(f"nothing called {item_id}").
    Hint: Project.all_items() already gives you every door, device and camera.
    """
    # STEP 7: also accept the item's NAME, so "260.3 - PHX53-CFS11X-303" finds door 260.3.
    #         (Typing just "260.3" must still work.)
    for item in project.all_items():
        if item_id.lower() == item.item_id.lower() or item_id.lower() == item.name.lower():
            return item
    raise ValueError(f"nothing called {item_id}")


def progress_bar(percent, width=20):
    """Return a bar made of width characters: filled ones for the done part, empty ones for the rest.

    Use "█" for filled and "░" for empty. Round the filled count to the nearest whole number.
        progress_bar(50)            -> "██████████░░░░░░░░░░"     (10 filled + 10 empty)
        progress_bar(100, width=5)  -> "█████"
        progress_bar(33.3)          -> 7 filled + 13 empty        (33.3% of 20 = 6.66, rounds to 7)
    Hint: "ab" * 3 == "ababab"
    """
    filled = round((percent / 100) * width)
    return "█" * filled + "░" * (width - filled)


def project_summary(project):
    """Return a one-line summary of the project, like:
        "PHX-TEST: 2 of 5 complete (40.0%)"
    Use project.progress() for the percent.
    Hint: count the complete items with sum() over a generator, like you did in Lesson 1.
    """
    items = project.all_items()
    done = sum(1 for item in items if item.is_complete())
    return f"{project.name}: {done} of {len(items)} complete ({project.progress()}%)"


def items_table(items, title="Items"):
    """Return a rich Table with one row per item. Don't print it, return it.

    Columns, in order: "ID", "Type", "Location", "Stage"
    Each row:  the item's item_id, item_kind(item), location, stage_name()
    The table's title is the title parameter.
    """
    table = Table(title=title)

    for header in ["ID", "Type", "Location", "Stage"]:
        table.add_column(header)

    for item in items:
        # STEP 7: show item.name in the ID column, so doors show their reader label
        table.add_row(item.name, item_kind(item), item.location, item.stage_name())

    return table