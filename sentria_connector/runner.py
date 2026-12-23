"""One run: get the stock list (from a folder or by a recipe), send it, remember it, report trouble once a day."""
import json
import os
import socket
import tempfile
from datetime import datetime

from . import folder as watcher
from . import recipe as recipes
from . import schedule, store
from .client import Client

MODES = ("folder", "recipe")
LOGIN_SECRET, USER_SECRET, KEY_SECRET, PIN_SECRET = "software_password", "software_user", "sentria_key", "software_pin"

# What a person showed once (daily.py): its clicks in a file, its login in one secret that names its own address.
TAUGHT, TAUGHT_FILE, TAUGHT_SECRET = "taught", "taught.json", "taught_login"


def computer_name():
    return socket.gethostname()[:80]


def settings():
    return store.read_json("config.json", {})


def progress():
    return store.read_json("state.json", {})


def make_client(config, transport=None):
    return Client(config.get("server", ""), store.get_secret(KEY_SECRET), transport)


def _tell(client, state, code):
    """Report a problem to SentrIA once a day per code; SentrIA mails the pharmacy. Unheard means not told."""
    today = datetime.now().strftime("%Y-%m-%d")
    told = state.setdefault("reported", {})

    if told.get(code) != today:
        if client.report(code, computer_name()).ok:
            told[code] = today


def file_kind(path):
    """zip (xlsx, ods), xls, pdf, html or text, told from the first bytes."""
    with open(path, "rb") as handle:
        head = handle.read(200)

    for mark, kind in ((b"PK", "zip"), (b"\xd0\xcf\x11\xe0", "xls"), (b"%PDF", "pdf")):
        if head.startswith(mark):
            return kind

    return "html" if head.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"<") else "text"


def _way_in(config):
    """(recipe, user, password, pin). A login that was shown is only ever used with the software it was shown on."""
    if config.get("recipe") != TAUGHT:
        return recipes.load(config.get("recipe", "")), store.get_secret(USER_SECRET), store.get_secret(LOGIN_SECRET), store.get_secret(PIN_SECRET) or ""

    recipe = recipes.load(os.path.join(store.state_dir(), TAUGHT_FILE))
    login = json.loads(store.get_secret(TAUGHT_SECRET) or "{}")

    if login.get("host") != recipes.host_of(recipe["url"]):
        raise recipes.RecipeError("recipe_invalid", "the login belongs to another address")

    return recipe, login["username"], login["password"], login["pin"]


def fetch_file(config, state, now, browser_factory=None):
    """(path, None) or (None, status). Status: folder_missing, nothing_new, wait, or a RecipeError code."""
    if config.get("mode") == "folder":
        path, found = watcher.newest_unsent(config.get("folder", ""), state.get("sent", {}), now.timestamp())
        return (path, None) if path else (None, {"missing": "folder_missing", "wait": "wait", "none": "nothing_new"}[found])

    taught = config.get("recipe") == TAUGHT
    recipe, user, password, pin = _way_in(config)
    store.write_json("last_error.json", {})
    browser = (browser_factory or recipes.PlaywrightBrowser)()

    try:
        directory = tempfile.mkdtemp(prefix="sentria-")
        path = recipes.run(recipe, browser, user, password, directory, pin=pin)

        if taught and file_kind(path) != recipe.get("shown"):
            os.remove(path)
            raise recipes.RecipeError("export_failed", "another kind of file came")

        return path, None
    except recipes.RecipeError as error:
        store.write_json("last_error.json", {"code": error.code, "detail": error.detail})
        # Clicks that were shown no longer fit the screens: only a person can show them again.
        return None, "show_again" if taught and error.code == "export_failed" else error.code
    finally:
        browser.close()


# What the person who asked for a list hears. SentrIA already knows about a list it received, good or not.
ANSWERED = (
    "nothing_new", "wait", "folder_missing", "site_unreachable", "login_failed", "export_failed", "browser_missing", "recipe_invalid", "server_unreachable", "show_again",
)
RETRY_MINUTES = 30
MAX_ATTEMPTS = 3


def _said(config, status):
    """How a problem is told. After a lesson, a refused login and a renamed first menu look the same, and one answer
    mends both: show it again. Here it stays login_failed, which is tried once a day only."""
    return "show_again" if status == "login_failed" and config.get("recipe") == TAUGHT else status


def _note_attempt(state, now, status):
    """Count today's failed tries. A wrong login is tried once only: a second try could lock the account.
    A page that did not open is tried all day: nothing was typed."""
    today = now.strftime("%Y-%m-%d")
    tries = state.get("tries") if state.get("tries", {}).get("day") == today else {"day": today, "n": 0}
    tries["n"] = MAX_ATTEMPTS if status == "login_failed" else tries["n"] + 1
    tries["at"] = now.isoformat()
    tries["why"] = status
    state["tries"] = tries


def may_try(state, now):
    tries = state.get("tries") or {}

    if tries.get("day") != now.strftime("%Y-%m-%d"):
        return True

    if tries.get("n", 0) >= MAX_ATTEMPTS and tries.get("why") != "site_unreachable":
        return False

    return (now - datetime.fromisoformat(tries["at"])).total_seconds() >= RETRY_MINUTES * 60


def run_once(now=None, transport=None, browser_factory=None, quiet=False):
    """`quiet`: the person is at the screen, so a problem is not mailed to them.
    Returns a short status word: sent, nothing_new, wait, or a problem code."""
    now = now or datetime.now()
    config, state = settings(), progress()

    if config.get("mode") not in MODES or not store.get_secret(KEY_SECRET):
        return "not_set_up"

    client = make_client(config, transport)

    try:
        path, status = fetch_file(config, state, now, browser_factory)
    except recipes.RecipeError as error:
        path, status = None, error.code

    if status:
        if status not in ("nothing_new", "wait"):
            _note_attempt(state, now, status)

            # A short cut in the internet or one slow page is not worth an email; the third failed try is.
            if status not in ("site_unreachable", "show_again") or state["tries"]["n"] >= MAX_ATTEMPTS:
                state["stuck"] = status

                if not quiet:
                    _tell(client, state, _said(config, status))
        store.write_json("state.json", state)
        return status

    reply = client.send(path)

    if reply.status == 401:
        store.write_json("state.json", state)
        return "key_removed"

    if reply.status == 0 or reply.status >= 500 or reply.status == 429:
        store.write_json("last_error.json", {"code": "server_unreachable", "detail": f"sending the list: HTTP {reply.status}" + (f", {reply.message}" if reply.message else "")[:160]})
        _note_attempt(state, now, "server_unreachable")
        store.write_json("state.json", state)
        return "server_unreachable"

    state.setdefault("sent", {})[watcher.digest(path)] = now.isoformat()
    state["last_run_day"] = now.strftime("%Y-%m-%d")

    if not reply.ok:
        state["last_problem"] = reply.code or "rejected"
        store.write_json("state.json", state)
        return reply.code or "rejected"

    state.pop("last_problem", None)
    state.pop("stuck", None)
    state["last_ok"] = now.isoformat()
    store.write_json("state.json", state)

    if config.get("mode") == "recipe":
        try:
            os.remove(path)
        except OSError:
            pass

    return "sent"


def _run_asked(client, asked, state, now, transport, browser_factory):
    """Someone pressed "Get new list" and is waiting: every outcome is told, not only the first of the day."""
    state["done_run_now"] = asked
    store.write_json("state.json", state)

    try:
        result = run_once(now, transport, browser_factory)
    except Exception:
        client.report("crashed", computer_name(), asked)
        raise

    if result in ANSWERED:
        client.report(_said(settings(), result), computer_name(), asked)

    return result


def tick(now=None, transport=None, browser_factory=None):
    """One look at the clock, used by the loop: run when the schedule says so, and keep SentrIA's schedule fresh."""
    now = now or datetime.now()
    config, state = settings(), progress()

    if not config.get("server") or not store.get_secret(KEY_SECRET):
        return "not_set_up"

    client = make_client(config, transport)
    reply = client.me()

    if reply.status == 401:
        return "key_removed"

    if reply.status == 0 or reply.status >= 500:
        # No internet, or SentrIA is down: the list could not be sent anyway. The day's tries are kept for later.
        return "server_unreachable"

    if reply.ok:
        config["schedule"] = reply.body.get("schedule") or config.get("schedule") or {}

        if store.get_secret(KEY_SECRET) != client.key:
            # The window changed the account while SentrIA was answering: this answer is the old account's.
            return "not_due"

        # The window may also have saved another way to get the list meanwhile: only the schedule is SentrIA's.
        config = {**settings(), "schedule": config["schedule"]}
        store.write_json("config.json", config)

    asked = str((config.get("schedule") or {}).get("run_now") or "")

    if asked and asked != state.get("done_run_now"):
        return _run_asked(client, asked, state, now, transport, browser_factory)

    if config.get("mode") == "folder":
        # A folder is watched all day: a new list goes out as soon as it has settled.
        return run_once(now, transport, browser_factory)

    if schedule.due(config.get("schedule") or {}, now, state.get("last_run_day")) and may_try(state, now):
        return run_once(now, transport, browser_factory)

    return "not_due"


def crashed(error, transport=None):
    """An error nobody expected. Kept on this computer with its kind only, and told to SentrIA once a day."""
    store.write_json("last_error.json", {"code": "crashed", "detail": type(error).__name__})
    state = progress()
    _tell(make_client(settings(), transport), state, "crashed")
    store.write_json("state.json", state)
