"""Checks for accounts and the shared web version (2026-12-19, written by Claude at Joseph's request):
proxgress/users.py (hashing, add/remove, check_password, the command line) and gui.py's
sign-in screen, shared projects, saves telling the other phones, crew limits and note authors.
Run from the ProXgress folder:   python check_web.py

No browser or network: FakePages connected by a FakeHub stand in for several phones.
Made-up accounts and projects only, in a temporary folder that's deleted at the end.
"""

import io
import shutil
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import gui
from proxgress import storage, users
from proxgress.models import Camera, Door, Project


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


class FakeHub:
    """Flet's pubsub across sessions: send_others reaches every OTHER page's handlers."""
    def __init__(self):
        self.handlers = {}                 # page -> [handler, ...]


class FakePubSub:
    def __init__(self, hub, page):
        self.hub, self.page = hub, page

    def subscribe(self, handler):
        self.hub.handlers.setdefault(self.page, []).append(handler)

    def unsubscribe_all(self):
        self.hub.handlers.pop(self.page, None)

    def send_others(self, message):
        for page, handlers in list(self.hub.handlers.items()):
            if page is not self.page:
                for handler in handlers:
                    handler(message)


class FakePage:
    """Enough of a Flet page for the app (like check_gui's), plus web and pubsub."""
    def __init__(self, hub):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs = [], []
        self.updates, self.width, self.web = 0, None, True
        self.navigation_bar = self.appbar = self.on_resize = None
        self.pubsub = FakePubSub(hub, self)

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self, *controls):
        self.updates += 1

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        if self.dialogs:
            self.dialogs.pop()

    def run_task(self, handler, *args, **kwargs):
        pass


TEMP = Path(tempfile.mkdtemp())


def fresh():
    """Clean folder: accounts joseph (admin) and sam (crew), project SITE (door 1, camera C-1)."""
    for old in TEMP.glob("*"):
        old.unlink()
    gui.SHARED_PROJECTS.clear()
    gui.FAILED_SIGN_INS.clear()
    users.add_user("Joseph", "long-password-1", True, TEMP)
    users.add_user("sam", "crew-password-2", False, TEMP)
    project = Project("SITE")
    project.add_door(Door("1"))
    project.add_camera(Camera("C-1"))
    storage.save_project(project, TEMP)


def sign_in_form(page):
    """The sign-in screen's (name box, password box, message, button)."""
    return page.controls[-1].content.controls[1:5]


def signed_in(hub, name, password):
    """A new phone: open the sign-in screen, type, click Sign in. Returns (page, app or None)."""
    page = FakePage(hub)
    gui.show_sign_in(page, TEMP)
    name_box, password_box, message, button = sign_in_form(page)
    name_box.value, password_box.value = name, password
    created = []
    real = gui.ProXgressApp

    def remember(*args, **kwargs):          # keep hold of the app sign_in makes
        app = real(*args, **kwargs)
        created.append(app)
        return app
    gui.ProXgressApp = remember
    try:
        button.on_click(None)
    finally:
        gui.ProXgressApp = real
    return page, (created[0] if created else None), message.value


try:
    print("--- users.py ---")
    fresh()
    check("the file holds no password, only salt + hash", lambda: (
        "long-password-1" in users.users_path(TEMP).read_text(), sorted(users.load_users(TEMP)["joseph"])),
        (False, ["admin", "hash", "salt"]))
    check("only the Pi's user can read the file", lambda: oct(users.users_path(TEMP).stat().st_mode & 0o777), "0o600")
    check("right password (name in any case) -> the name", lambda: users.check_password(" JOSEPH ", "long-password-1", TEMP),
          "joseph")
    check("wrong password -> None", lambda: users.check_password("joseph", "nope-nope-nope", TEMP), None)
    check("unknown name -> None", lambda: users.check_password("eve", "long-password-1", TEMP), None)
    check("admin / crew", lambda: (users.is_admin("joseph", TEMP), users.is_admin("sam", TEMP)), (True, False))
    check("same password, different salt -> different hash", lambda: (
        users.add_user("twin", "crew-password-2", False, TEMP),
        users.load_users(TEMP)["twin"]["hash"] != users.load_users(TEMP)["sam"]["hash"])[1], True)

    def refused(name, password):
        try:
            users.add_user(name, password, True, TEMP)
        except ValueError as e:
            return str(e)
    check("short password refused", lambda: refused("kim", "short"), "the password needs at least 8 characters")
    check("blank name refused", lambda: refused("  ", "long-enough-1"), "the name can't be blank")

    def removed():
        users.remove_user("twin", TEMP)
        return "twin" in users.load_users(TEMP)
    check("remove_user", removed, False)

    def listed():
        out = io.StringIO()
        with redirect_stdout(out):
            code = users.command_line(["list"], TEMP)
        return code, out.getvalue().splitlines()
    check("command line: list", listed, (0, ["joseph  (admin)", "sam  (crew)"]))

    def add_by_command():
        users.getpass.getpass = lambda prompt="": "typed-password-3"
        with redirect_stdout(io.StringIO()):
            code = users.command_line(["add", "Kim", "--crew"], TEMP)
        return code, users.check_password("kim", "typed-password-3", TEMP), users.is_admin("kim", TEMP)
    check("command line: add NAME --crew (asks the password twice)", add_by_command, (0, "kim", False))

    def mismatch():
        answers = iter(["first-password", "other-password"])
        users.getpass.getpass = lambda prompt="": next(answers)
        out = io.StringIO()
        with redirect_stdout(out):
            code = users.command_line(["add", "lee"], TEMP)
        return code, out.getvalue().strip(), "lee" in users.load_users(TEMP)
    check("command line: different passwords -> not added", mismatch,
          (1, "Not done: the two passwords are different", False))

    print("\n--- the sign-in screen ---")
    fresh()

    def good_sign_in():
        page, app, message = signed_in(FakeHub(), "joseph", "long-password-1")
        return app is not None, app.user, app.shared, app.can_manage, message
    check("right name + password -> the app, shared, signed in as joseph (admin)", good_sign_in,
          (True, "joseph", True, True, ""))

    def bad_sign_in():
        page, app, message = signed_in(FakeHub(), "joseph", "wrong-password")
        return app, message, sign_in_form(page)[1].value
    check("wrong password -> stays on the screen, says so, password box emptied", bad_sign_in,
          (None, "Wrong name or password.", ""))

    def locked_out():
        hub = FakeHub()
        for _ in range(gui.MAX_TRIES):
            signed_in(hub, "joseph", "wrong-password")
        page, app, message = signed_in(hub, "joseph", "long-password-1")   # even the right one
        return app, message
    check("5 wrong tries -> locked for a while, even with the right password", locked_out,
          (None, "Too many wrong tries. Wait a few minutes and try again."))

    def no_accounts():
        users.users_path(TEMP).unlink()
        page = FakePage(FakeHub())
        gui.show_sign_in(page, TEMP)
        texts = [c.value for c in page.controls[-1].content.controls[1:] if hasattr(c, "value")]
        fresh()
        return texts[0], texts[1]
    check("no accounts yet -> says how to add one", no_accounts,
          ("No accounts yet. On the Pi, in the ProXgress folder, run:",
           ".venv/bin/python -m proxgress.users add YOUR-NAME"))

    def signed_out():
        page, app, message = signed_in(FakeHub(), "joseph", "long-password-1")
        app.sign_out(None)
        return sign_in_form(page)[3].content, page.navigation_bar, page.pubsub.hub.handlers.get(page)
    check("Sign out -> back to the sign-in screen, no longer told about changes", signed_out,
          ("Sign in", None, None))

    print("\n--- two phones, one project ---")
    fresh()

    def two_phones():
        hub = FakeHub()
        page_a, a, _ = signed_in(hub, "joseph", "long-password-1")
        page_b, b, _ = signed_in(hub, "sam", "crew-password-2")
        a.open_project("SITE")
        b.open_project("SITE")
        return a.project is b.project
    check("both phones work on the SAME project object", two_phones, True)

    def both_changes_kept():
        hub = FakeHub()
        page_a, a, _ = signed_in(hub, "joseph", "long-password-1")
        page_b, b, _ = signed_in(hub, "sam", "crew-password-2")
        a.open_project("SITE")
        b.open_project("SITE")
        a.project.doors["1"].set_stage("Complete")
        a.save()
        b.project.cameras["C-1"].set_stage("In progress")
        b.save()
        on_disk = storage.load_project("SITE", TEMP)
        return on_disk.doors["1"].stage_name(), on_disk.cameras["C-1"].stage_name()
    check("A's change and B's change are BOTH saved (no overwriting)", both_changes_kept,
          ("Complete", "In progress"))

    def other_redrawn():
        hub = FakeHub()
        page_a, a, _ = signed_in(hub, "joseph", "long-password-1")
        page_b, b, _ = signed_in(hub, "sam", "crew-password-2")
        a.open_project("SITE")
        b.open_project("SITE")
        b.go_to(2)
        before = page_b.updates
        a.project.doors["1"].set_stage("Complete")
        a.save()
        row = next(t for t in b.item_list.controls if t.title.value == "1")
        return page_b.updates > before, row.trailing.value
    check("B's screen is redrawn when A saves", other_redrawn, (True, "Complete"))

    def deleted_elsewhere():
        hub = FakeHub()
        page_a, a, _ = signed_in(hub, "joseph", "long-password-1")
        page_b, b, _ = signed_in(hub, "sam", "crew-password-2")
        b.open_project("SITE")
        b.go_to(2)
        b.select_item(b.project.cameras["C-1"])
        a.open_project("SITE")
        a.project.delete_item(a.project.cameras["C-1"])
        a.save()
        return b.selected
    check("an item open on B that A deleted is closed", deleted_elsewhere, None)

    def project_deleted_elsewhere():
        hub = FakeHub()
        page_a, a, _ = signed_in(hub, "joseph", "long-password-1")
        page_b, b, _ = signed_in(hub, "sam", "crew-password-2")
        b.open_project("SITE")
        a.remove_project("SITE")
        return b.project, page_b.dialogs[-1].content.value, ("SITE" in str(gui.SHARED_PROJECTS))
    check("a project deleted on A is closed on B", project_deleted_elsewhere,
          (None, "Project SITE was deleted on another device.", False))

    print("\n--- crew and note authors ---")
    fresh()

    def crew_buttons():
        page, app, _ = signed_in(FakeHub(), "sam", "crew-password-2")
        header = page.controls[-1].controls[-1].content.controls[0]
        new_button = header.controls[1].controls[1]
        tile = app.project_tile("SITE")
        return app.can_manage, new_button.visible, tile.content.trailing.visible
    check("crew: no New project or Delete project buttons", crew_buttons, (False, False, False))

    def note_author():
        page, app, _ = signed_in(FakeHub(), "sam", "crew-password-2")
        app.open_project("SITE")
        app.go_to(2)
        app.select_item(app.project.doors["1"])
        app.note_field.value = "frame is bent"
        app.add_note(None)
        return storage.load_project("SITE", TEMP).doors["1"].notes
    check("a note says who wrote it", note_author, ["sam: frame is bent"])

    def desktop_unchanged():
        page = FakePage(FakeHub())
        page.web = False
        # (gui.main isn't called: it would make a real backup of data/)
        app = gui.ProXgressApp(page, folder=TEMP)
        return app.user, app.shared, app.can_manage, app.rail.trailing is app.theme_button
    check("the desktop window: no sign-in, not shared, can do everything", desktop_unchanged,
          (None, False, True, True))
finally:
    gui.SHARED_PROJECTS.clear()
    shutil.rmtree(TEMP)
