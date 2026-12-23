"""Show it once (a test in the window, see show_once.py): a person exports the stock list one time in a browser, the
Connector turns that into a recipe, then repeats it alone in a clean browser before anything is saved.

What was typed as the login never enters the recipe: it holds {username}, {password} and {pin}, like the shipped ones.
A lesson is refused, with a reason, rather than saved when it cannot be repeated safely."""
import os
import re
from datetime import date

from . import recipe as recipes
from .teach_page import SCRIPT

# Words of a button that changes something. Repeating it every morning would do harm.
CHANGES = re.compile(r"\b(supprimer|effacer|payer|encaisser|commander|rembourser|annuler la|delete|remove|erase|pay|refund|place order|send order)\b", re.I)
CLOSES = re.compile(r"^(fermer|plus tard|j'ai compris|tout accepter|accepter|accept( all)?|close|later|got it|not now|×|x)$", re.I)
DATES = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y")


class Refused(Exception):
    """`code`: no_file, no_login, changes_data, other_address, new_window, inside_frame, typed_text, does_not_repeat."""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _merge(events):
    """One event per field (its last value) and one per PIN, in the order the person did them."""
    out = []

    for e in events:
        last = out[-1] if out else {}

        if e["kind"] == "typed" and e["box"] and last.get("kind") == "pin" and not last.get("keys"):
            if last["seen"].get(e["selector"]) != e["value"]:
                last["seen"][e["selector"]] = e["value"]
        elif e["kind"] == "typed" and e["box"]:
            out.append({**e, "kind": "pin", "seen": {e["selector"]: e["value"]}})
        elif e["kind"] == "typed" and last.get("kind") == "typed" and last["selector"] == e["selector"]:
            out[-1] = e
        elif e["kind"] == "click" and e["digit"] and last.get("keys"):
            last["keys"] += e["digit"]
        elif e["kind"] == "click" and e["digit"]:
            out.append({**e, "kind": "pin", "keys": e["digit"]})
        elif e["kind"] == "click" and e.get("keyed") and last.get("kind") == "enter":
            continue  # Enter in a form makes the browser press its button too: repeating both would sign in twice
        else:
            out.append(e)

    for e in out:
        if e["kind"] == "pin":
            e["value"] = e.get("keys") or "".join(e["seen"].values())

    return out


def _today(value, today):
    """A typed date that is today's must be the date of the day it is repeated."""
    return next(("{today:" + f + "}" for f in DATES if value == today.strftime(f)), None)


def build(url, events, today=None):
    """(recipe, login). Raises Refused. `events` end with {"kind": "download"} when a file came."""
    today = today or date.today()
    host = recipes.host_of(url)

    if not any(e["kind"] == "download" for e in events):
        raise Refused("no_file")

    events = _merge(events[: next(i for i, e in enumerate(events) if e["kind"] == "download")])

    for e in events:
        if not e["top"]:
            raise Refused("inside_frame")
        if e.get("page"):
            raise Refused("new_window")
        if e["host"] != host:
            raise Refused("other_address", e["host"])
        if e["kind"] == "click" and CHANGES.search(e.get("text", "")):
            raise Refused("changes_data", e["text"])

    first = next((i for i, e in enumerate(events) if e["kind"] == "typed" and e["secret"]), None)

    if first is None:
        raise Refused("no_login")

    login = {"username": "", "password": events[first]["value"], "pin": ""}
    user = next((i for i in range(first - 1, -1, -1) if events[i]["kind"] == "typed"), None)
    # The login ends with the last thing done while the page still asked for a password or a PIN.
    end = max(i for i, e in enumerate(events) if i <= first or e["asking"] or e["kind"] == "pin" or (e["kind"] == "typed" and e["secret"]))
    code = next((i for i in range(first + 1, min(first + 4, len(events))) if events[i]["kind"] == "typed" and events[i]["number"] and re.fullmatch(r"\d{4,8}", events[i]["value"])), None)

    if code is not None:  # a code typed in one box right after the password, then its button
        end = max(end, code + 1 if code + 1 < len(events) and events[code + 1]["kind"] in ("click", "enter") else code)

    steps = [{"do": "goto", "url": "{url}" + url.split(host, 1)[1].split("?")[0].lstrip(":0123456789"), "stage": "login"}]

    for i, e in enumerate(events):
        stage, spot = ("login" if i <= end else "export"), {"selector": e["selector"]}

        if i == end + 1:
            steps.append({"do": "wait_for", **spot, "stage": "login"})

        if e["kind"] == "typed":
            value = e["value"]

            if i == first:
                value = "{password}"
            elif i == user:
                login["username"], value = value, "{username}"
            elif stage == "login" and i > first and (e["secret"] or e["number"]):
                if e["secret"] and value == login["password"]:
                    value = "{password}"
                else:
                    login["pin"], value = value, "{pin}"
            elif stage == "export":
                value = _today(value, today)

                if value is None:
                    # A search box or a comment: the words could name a patient, and the list would not be whole.
                    raise Refused("typed_text")

            steps.append({"do": "fill", **spot, "value": value, "stage": stage})
        elif e["kind"] == "pin":
            login["pin"] = e["value"]
            steps.append({"do": "keypad", "selector": 'text="{digit}"', "value": "{pin}", "stage": "login"} if e.get("keys") else {"do": "type", **spot, "value": "{pin}", "stage": "login"})
        elif e["kind"] == "enter":
            steps.append({"do": "press", **spot, "stage": stage})
        elif e["kind"] == "select":
            steps.append({"do": "select", **spot, "value": e["value"], "stage": stage})
        else:
            steps.append({"do": "click", **spot, "stage": stage, **({"optional": True} if CLOSES.match(e.get("text", "")) else {})})

    if steps[-1]["do"] != "click" or steps[-1]["stage"] != "export":
        raise Refused("no_file", "the file did not come from a click")

    steps[-1] = {"do": "download", "selector": steps[-1]["selector"], "stage": "export"}
    recipe = {"name": "taught", "url": url.split(host, 1)[0] + host + (re.match(r":\d+", url.split(host, 1)[1]) or [""])[0], "steps": steps}
    recipes.check(recipe)
    return recipe, login


class Lesson:
    """Watches one page until a file is saved."""

    def __init__(self, browser, url):
        self.events, self.file, self._pages = [], None, []
        self._context = browser.page().context
        self._context.expose_binding("sentriaSeen", lambda source, e: self._add(source["page"], e))
        self._context.add_init_script(SCRIPT)
        self._context.on("page", self._follow)
        self._follow(browser.page())
        self.browser, self.url = browser, url
        browser.goto(url)

        if recipes.host_of(browser.url()) != recipes.host_of(url):
            self.url = browser.url()  # the address typed leads to another one: that is where the login is

    def _follow(self, page):
        self._pages.append(page)
        page.on("download", self._got)

    def _add(self, page, event):
        if self.file is None:
            self.events.append({**event, "page": self._pages.index(page) if page in self._pages else 1})

    def _got(self, download):
        if self.file is None:
            self.file = download
            self.events.append({"kind": "download"})

    def wait(self, directory, seconds=600):
        """The saved file's path once the person has exported, or None."""
        for _ in range(int(seconds * 5)):
            if self.file is not None:
                path = os.path.join(directory, "shown-" + os.path.basename(self.file.suggested_filename or "stock.csv"))
                self.file.save_as(path)
                return path
            self.browser.page().wait_for_timeout(200)

        return None


def _first_line(path):
    with open(path, "rb") as handle:
        head = handle.read(4096)

    return head[:4] if head[:2] in (b"PK", b"%P") else head.split(b"\n")[0].strip()


def prove(recipe, login, shown, browser, directory):
    """Repeats the export alone, once, in a clean browser. The file must be the same kind of list as the one shown."""
    try:
        path = recipes.run(recipe, browser, login["username"], login["password"], directory, pin=login["pin"])
    except recipes.RecipeError as error:
        raise Refused("does_not_repeat", f"{error.code}: {error.detail}")

    small = os.path.getsize(path) < os.path.getsize(shown) / 2

    if small or _first_line(path) != _first_line(shown):
        raise Refused("does_not_repeat", "another file came")

    return path
