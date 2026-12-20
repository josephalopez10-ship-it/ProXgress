"""Sign-in accounts for the web version (2026-12-19, written by Claude at Joseph's request).

WHY
    The web version (gui.py through a phone's browser) lets anyone on the network open the
    app. With accounts, the web version asks for a name and password first. The desktop
    window on the Pi itself doesn't ask: whoever sits at the Pi can read the files anyway.

WHERE
    data/users.json (inside data/, so git never uploads it). It never holds a password,
    only a "hash" of it:

        {"joseph": {"salt": "9f2c...", "hash": "41ab...", "admin": true}}

    A hash is a one-way scramble: the same password + salt always gives the same hash,
    but the hash can't be turned back into the password. To check a password, scramble
    what was typed the same way and compare. The salt (random, different per user) stops
    two people with the same password from having the same hash. PBKDF2 scrambles 200,000
    times over, so guessing passwords one by one is slow. All of it is Python's own
    hashlib and secrets modules: nothing to install.

MANAGING ACCOUNTS (on the Pi, from the ProXgress folder)
    .venv/bin/python -m proxgress.users add joseph          asks for the password twice
    .venv/bin/python -m proxgress.users add sam --crew      not an admin
    .venv/bin/python -m proxgress.users password joseph     change a password
    .venv/bin/python -m proxgress.users remove sam
    .venv/bin/python -m proxgress.users list

    Admins can create and delete projects in the web version; crew can't (they can do
    everything else: stages, notes, imports, reports).

    The web version sends what's typed over the home network without encryption (plain
    http), so use it on your own network only, as before: never forward the port.

Checks: python check_users.py   (temporary folders only)
"""

import getpass
import hashlib
import hmac
import json
import secrets
import sys

from proxgress.storage import DATA_DIR

ROUNDS = 200_000                  # how many times PBKDF2 scrambles (slower = harder to guess)
MIN_LENGTH = 8


def users_path(folder=DATA_DIR):
    return folder / "users.json"


def load_users(folder=DATA_DIR):
    """{name: {"salt": ..., "hash": ..., "admin": bool}}, or {} if there's no file yet."""
    path = users_path(folder)
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def save_users(users, folder=DATA_DIR):
    folder.mkdir(parents=True, exist_ok=True)
    path = users_path(folder)
    path.write_text(json.dumps(users, indent=2))
    path.chmod(0o600)             # only the Pi's own user can read it


def hash_password(password, salt):
    """The PBKDF2 hash of password with salt (both text), as hex text."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ROUNDS).hex()


def clean_name(name):
    """Names are case-insensitive and trimmed: " Joseph " -> "joseph"."""
    return name.strip().lower()


def add_user(name, password, admin=True, folder=DATA_DIR):
    """Add an account (or replace its password, keeping admin as given).
    Blank name, or a password shorter than MIN_LENGTH -> ValueError."""
    name = clean_name(name)
    if not name:
        raise ValueError("the name can't be blank")
    if len(password) < MIN_LENGTH:
        raise ValueError(f"the password needs at least {MIN_LENGTH} characters")
    users = load_users(folder)
    salt = secrets.token_hex(16)  # 16 random bytes, as 32 hex characters
    users[name] = {"salt": salt, "hash": hash_password(password, salt), "admin": admin}
    save_users(users, folder)


def remove_user(name, folder=DATA_DIR):
    users = load_users(folder)
    name = clean_name(name)
    if name not in users:
        raise ValueError(f"no user {name}")
    del users[name]
    save_users(users, folder)


def check_password(name, password, folder=DATA_DIR):
    """The account's name if the password is right, else None.
    hmac.compare_digest compares in the same time whatever the text, so how long the check
    takes gives nothing away. A wrong NAME still does the slow hash, for the same reason."""
    users = load_users(folder)
    name = clean_name(name)
    user = users.get(name)
    salt = user["salt"] if user else "00" * 16
    typed = hash_password(password, salt)
    if user and hmac.compare_digest(typed, user["hash"]):
        return name
    return None


def is_admin(name, folder=DATA_DIR):
    return bool(load_users(folder).get(clean_name(name), {}).get("admin"))


def ask_new_password():
    """Ask for a password twice, without showing it (getpass)."""
    first = getpass.getpass("Password: ")
    if first != getpass.getpass("Same password again: "):
        raise ValueError("the two passwords are different")
    return first


def command_line(args, folder=DATA_DIR):
    """python -m proxgress.users add NAME [--crew] | password NAME | remove NAME | list"""
    if not args or args[0] not in ("add", "password", "remove", "list"):
        print(command_line.__doc__)
        return 1
    try:
        if args[0] == "list":
            users = load_users(folder)
            for name, user in sorted(users.items()):
                print(f"{name}{'  (admin)' if user.get('admin') else '  (crew)'}")
            if not users:
                print("No users yet. Add one with:  python -m proxgress.users add NAME")
        elif len(args) < 2:
            print(command_line.__doc__)
            return 1
        elif args[0] == "remove":
            remove_user(args[1], folder)
            print(f"Removed {clean_name(args[1])}.")
        elif args[0] == "password":
            if clean_name(args[1]) not in load_users(folder):
                raise ValueError(f"no user {clean_name(args[1])}")
            add_user(args[1], ask_new_password(), is_admin(args[1], folder), folder)
            print(f"Password changed for {clean_name(args[1])}.")
        else:
            add_user(args[1], ask_new_password(), "--crew" not in args, folder)
            print(f"Added {clean_name(args[1])}{'' if '--crew' in args else ' (admin)'}.")
    except ValueError as e:
        print(f"Not done: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(command_line(sys.argv[1:]))
