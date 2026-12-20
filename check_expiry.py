"""Checks for sign-in expiry (2026-12-20, written by Claude at Joseph's request): a phone's
sign-in ends after gui.SIGN_IN_HOURS, or as soon as its account is removed or its password
changed, and the sign-in screen says why. See ProXgressApp.sign_in_problem and watch_sign_in.
Run from the ProXgress folder:   python check_expiry.py

No browser or network: a FakePage stands in for a phone, and the background check
(watch_sign_in) is run by hand with a short CHECK_SECONDS.
Made-up accounts and projects only, in a temporary folder that's deleted at the end.
"""

import asyncio
import shutil
import tempfile
import time
from pathlib import Path

import gui
from proxgress import storage, users
from proxgress.models import Door, Project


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


class FakePubSub:
    def subscribe(self, handler):
        pass

    def unsubscribe_all(self):
        pass


class FakeTask:
    """What page.run_task gives back: remembers the coroutine function and if it was cancelled."""
    def __init__(self, handler):
        self.handler, self.cancelled = handler, False

    def cancel(self):
        self.cancelled = True


class FakePage:
    """Enough of a Flet page for the app (like check_web's), plus on_close and run_task's task."""
    def __init__(self):
        self.title = ""
        self.theme = self.dark_theme = self.theme_mode = self.padding = None
        self.controls, self.dialogs, self.tasks = [], [], []
        self.updates, self.width, self.web = 0, None, True
        self.navigation_bar = self.appbar = self.on_resize = self.on_close = None
        self.pubsub = FakePubSub()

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
        task = FakeTask(handler)
        self.tasks.append(task)
        return task


TEMP = Path(tempfile.mkdtemp())


def fresh():
    """Clean folder: accounts joseph (admin) and sam (crew), project SITE (door 1)."""
    for old in TEMP.glob("*"):
        old.unlink()
    gui.SHARED_PROJECTS.clear()
    users.add_user("joseph", "long-password-1", True, TEMP)
    users.add_user("sam", "crew-password-2", False, TEMP)
    project = Project("SITE")
    project.add_door(Door("1"))
    storage.save_project(project, TEMP)


def phone(name="sam"):
    page = FakePage()
    return page, gui.ProXgressApp(page, TEMP, user=name, shared=True)


def on_sign_in_screen(page):
    """(is the sign-in screen showing, the red message under the boxes)"""
    try:
        column = page.controls[-1].content.controls
        return (isinstance(column[4], gui.ft.FilledButton), column[3].value)
    except (IndexError, AttributeError):
        return (False, None)


def run_watch(app):
    """Run watch_sign_in by hand with a tiny CHECK_SECONDS; stop it after 3 rounds at most."""
    rounds = []
    real_sleep, real_check = asyncio.sleep, gui.CHECK_SECONDS

    async def short_sleep(seconds):
        rounds.append(seconds)
        if len(rounds) > 3:
            app.signed_out = True          # would otherwise run forever: that's the point of it
        await real_sleep(0)
    gui.asyncio.sleep, gui.CHECK_SECONDS = short_sleep, 7
    try:
        asyncio.run(app.watch_sign_in())
    finally:
        gui.asyncio.sleep, gui.CHECK_SECONDS = real_sleep, real_check
    return rounds


try:
    print("--- starting ---")
    fresh()
    page, app = phone()
    check("signing in starts the background check, and on_close is set", lambda: (
        len(page.tasks), page.tasks[0].handler == app.watch_sign_in, page.on_close == app.on_page_close),
        (1, True, True))
    check("a fresh sign-in has no problem", app.sign_in_problem, "")
    check("SIGN_IN_HOURS is 12, checked every 60 seconds", lambda: (gui.SIGN_IN_HOURS, gui.CHECK_SECONDS),
          (12, 60))

    def desktop():
        page = FakePage()
        page.web = False
        app = gui.ProXgressApp(page, TEMP)
        return len(page.tasks), page.on_close, app.sign_in_problem is not None
    check("the desktop window: no background check (nobody signs in)", desktop, (0, None, True))

    print("--- sign_in_problem ---")
    check("11 hours 59 minutes later: still fine",
          lambda: app.sign_in_problem(app.signed_in_at + 12 * 3600 - 60), "")
    check("12 hours later: signed out after 12 hours",
          lambda: app.sign_in_problem(app.signed_in_at + 12 * 3600),
          "Signed out after 12 hours. Sign in again.")

    def password_changed():
        users.add_user("sam", "a-new-password-3", False, TEMP)
        return app.sign_in_problem()
    check("password changed -> asks for the new one", password_changed,
          "Your password was changed. Sign in with the new one.")

    def other_password_changed():
        fresh()
        page, app = phone("sam")
        users.add_user("joseph", "another-password-4", True, TEMP)
        return app.sign_in_problem()
    check("someone ELSE's password changed -> no problem", other_password_changed, "")

    def removed():
        fresh()
        page, app = phone("sam")
        users.remove_user("sam", TEMP)
        return app.sign_in_problem()
    check("account removed -> says so", removed, "Your account was removed.")

    print("--- the background check ---")
    fresh()
    page, app = phone()
    rounds = run_watch(app)
    check("nothing wrong: keeps checking, every CHECK_SECONDS", lambda: (rounds[:3], app.user), ([7, 7, 7], "sam"))
    check("... and the app is still showing", lambda: on_sign_in_screen(page)[0], False)

    def kicked_when_removed():
        fresh()
        page, app = phone()
        app.page.show_dialog("an open pop-up")
        users.remove_user("sam", TEMP)
        rounds = run_watch(app)
        return len(rounds), on_sign_in_screen(page), app.signed_out, page.dialogs, page.on_close
    check("account removed: after one check, back to sign-in with the reason, pop-up closed",
          kicked_when_removed, (1, (True, "Your account was removed."), True, [], None))

    def kicked_when_old():
        fresh()
        page, app = phone()
        app.signed_in_at = time.time() - 12 * 3600 - 1
        run_watch(app)
        return on_sign_in_screen(page)
    check("12 hours old: back to sign-in, says why", kicked_when_old,
          (True, "Signed out after 12 hours. Sign in again."))

    def sign_in_again():
        fresh()
        page, app = phone()
        users.add_user("sam", "a-new-password-3", False, TEMP)
        run_watch(app)
        name_box, password_box, message, button = page.controls[-1].content.controls[1:5]
        name_box.value, password_box.value = "sam", "a-new-password-3"
        button.on_click(None)
        new_app = page.tasks[-1].handler.__self__
        return new_app is not app, new_app.user, new_app.sign_in_problem(), len(page.tasks)
    check("after a password change: signing in with the new one works, new check starts",
          sign_in_again, (True, "sam", "", 2))

    print("--- signing out and closing ---")

    def sign_out_button():
        fresh()
        page, app = phone()
        task = app.watcher
        app.sign_out(None)
        return task.cancelled, app.watcher, app.signed_out, on_sign_in_screen(page)
    check("the Sign out button stops the check, no message on the sign-in screen",
          sign_out_button, (True, None, True, (True, "")))

    def page_closed():
        fresh()
        page, app = phone()
        task = app.watcher
        page.on_close(None)
        return task.cancelled, app.watcher, app.signed_out
    check("Flet closing the session (phone gone) stops the check", page_closed, (True, None, True))

    def gone_phone():
        fresh()
        page, app = phone()
        users.remove_user("sam", TEMP)

        def broken_update(*controls):
            raise RuntimeError("session closed")
        page.update = broken_update
        run_watch(app)
        return app.signed_out
    check("a phone that went away meanwhile: no crash, the check just stops", gone_phone, True)

    def note_shown():
        page = FakePage()
        gui.show_sign_in(page, TEMP, "Your account was removed.")
        plain = FakePage()
        gui.show_sign_in(plain, TEMP)
        return on_sign_in_screen(page), on_sign_in_screen(plain)
    check("show_sign_in(note): the note under the boxes; none by default", note_shown,
          ((True, "Your account was removed."), (True, "")))
finally:
    gui.SHARED_PROJECTS.clear()
    shutil.rmtree(TEMP)

# (2026-12-20) users.json lives in data/ beside the projects: it must never show up as a project,
# and a project called "users" must never be made (its save would overwrite the accounts).
TEMP2 = Path(tempfile.mkdtemp())
try:
    print("--- users.json is not a project ---")
    users.add_user("joseph", "long-password-1", True, TEMP2)
    storage.save_project(Project("SITE"), TEMP2)
    check("list_projects leaves users.json out", lambda: storage.list_projects(TEMP2), ["SITE"])

    def save_users_project():
        try:
            storage.save_project(Project("users"), TEMP2)
            return "saved!"
        except ValueError as e:
            return str(e), sorted(users.load_users(TEMP2))
    check("saving a project called users is refused, accounts untouched", save_users_project,
          ("users is a name the app uses itself: pick another", ["joseph"]))

    def new_project_users():
        page = FakePage()
        app = gui.ProXgressApp(page, TEMP2)
        app.new_project_dialog(None)
        dialog = page.dialogs[-1]
        dialog.content.value = "users"
        dialog.actions[1].on_click(None)
        return dialog.content.error, storage.list_projects(TEMP2), sorted(users.load_users(TEMP2))
    check("New project 'users' in the app: refused with a message", new_project_users,
          ("users is a name the app uses itself: pick another", ["SITE"], ["joseph"]))
finally:
    shutil.rmtree(TEMP2)
