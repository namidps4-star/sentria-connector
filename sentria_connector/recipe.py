"""A recipe: the clicks that sign in to a pharmacy program and save its stock list.

A recipe is a small JSON file shipped with the Connector, never fetched from a
server, so nobody can change what it does with the pharmacy's password. The
password is only ever typed into a page on the recipe's own host.

    {"name": "...", "url": "https://...", "steps": [
        {"do": "goto", "url": "{url}/login", "stage": "login"},
        {"do": "fill", "selector": "#user", "value": "{username}", "stage": "login"},
        {"do": "fill", "selector": "#pass", "value": "{password}", "stage": "login"},
        {"do": "click", "selector": "button[type=submit]", "stage": "login"},
        {"do": "wait_for", "selector": ".dashboard", "stage": "login"},
        {"do": "goto", "url": "{url}/stock", "stage": "export"},
        {"do": "download", "selector": "#export", "stage": "export"}]}

A failed step in stage "login" is reported as login_failed, in "export" as export_failed.
A page that does not open at all is site_unreachable: nothing was typed, so it is safe to try again.
"""
import json
import os
import re
import sys
import urllib.parse
from datetime import date

VERBS = ("goto", "fill", "click", "type", "wait_for", "download", "press", "select", "keypad")
STAGES = ("login", "export")
RECIPES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "recipes")


def _where(number, step, error, hidden, browser=None):
    """Which step failed and why, plus where the browser was, in one short line, with the login hidden.
    It is shown to the person and kept on this computer."""
    text = (str(error).strip().splitlines() or [type(error).__name__])[0]

    try:
        seen = browser.describe() if hasattr(browser, "describe") else ""
    except Exception:
        seen = ""

    text = f"step {number} ({step['do']}): {text}" + (f" | {seen}" if seen else "")

    for value in hidden:
        if value:
            text = text.replace(value, "***")

    return text[:320]


class RecipeError(Exception):
    """`code` is what is reported to SentrIA: login_failed, export_failed, site_unreachable, browser_missing, recipe_invalid."""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def load(name_or_path):
    path = name_or_path if os.path.isfile(name_or_path) else os.path.join(RECIPES_DIR, f"{os.path.basename(name_or_path)}.json")

    try:
        with open(path, "r", encoding="utf-8") as handle:
            recipe = json.load(handle)
    except (OSError, ValueError):
        raise RecipeError("recipe_invalid", "the recipe file cannot be read")

    check(recipe)
    return recipe


def host_of(url):
    return urllib.parse.urlparse(str(url)).hostname or ""


def check(recipe):
    """Refuses a recipe that is not plain https steps from the allowed verbs."""
    if not isinstance(recipe, dict) or not isinstance(recipe.get("steps"), list) or not recipe["steps"]:
        raise RecipeError("recipe_invalid", "no steps")

    if urllib.parse.urlparse(str(recipe.get("url"))).scheme != "https" or not host_of(recipe.get("url")):
        raise RecipeError("recipe_invalid", "the address must be https")

    for step in recipe["steps"]:
        if not isinstance(step, dict) or step.get("do") not in VERBS or step.get("stage") not in STAGES:
            raise RecipeError("recipe_invalid", "unknown step")

        if step["do"] != "goto" and not step.get("selector"):
            raise RecipeError("recipe_invalid", "a step has no selector")

        if step["do"] in ("type", "select", "keypad") and not step.get("value"):
            raise RecipeError("recipe_invalid", f"a {step['do']} step needs a value")

        if step.get("state") not in (None, "visible", "hidden"):
            raise RecipeError("recipe_invalid", "a wait has an unknown state")

        if any(token in str(step.get("value")) for token in ("{password}", "{pin}")) and step["stage"] != "login":
            raise RecipeError("recipe_invalid", "the password and the PIN may only be typed in the login stage")


def _fill_in(text, values):
    out = str(text)

    for key, value in values.items():
        out = out.replace("{" + key + "}", value)

    return out


def _dated(text):
    """{today:%d/%m/%Y} is the date of the day the recipe runs."""
    return re.sub(r"\{today:([^}]+)\}", lambda m: date.today().strftime(m.group(1)), str(text))


def run(recipe, browser, username, password, download_dir, pin=""):
    """Runs the steps. Returns the saved file's path. Raises RecipeError; its detail never holds the password."""
    check(recipe)
    values = {"url": recipe["url"].rstrip("/"), "username": username, "password": password, "pin": pin}
    allowed = host_of(recipe["url"])
    saved = None

    for number, step in enumerate(recipe["steps"], 1):
        stage = step["stage"]

        try:
            if step["do"] == "goto":
                target = _fill_in(step["url"], values)

                if host_of(target) != allowed:
                    raise RecipeError("recipe_invalid", "a step leaves the program's own address")

                browser.goto(target)
            elif step["do"] == "fill":
                if "{password}" in str(step.get("value")) and host_of(browser.url()) != allowed:
                    raise RecipeError("recipe_invalid", "the password would go to another address")

                browser.fill(step["selector"], _fill_in(_dated(step.get("value", "")), values))
            elif step["do"] in ("type", "keypad"):
                value = _fill_in(step["value"], values)

                if any(token in str(step["value"]) for token in ("{password}", "{pin}")) and host_of(browser.url()) != allowed:
                    raise RecipeError("recipe_invalid", "the login would go to another address")

                if "{pin}" in str(step["value"]) and not pin:
                    raise RecipeError("login_failed", "this software asks for a PIN code and none is saved")

                if step["do"] == "type":
                    browser.type(step["selector"], value)
                else:
                    # A keypad on the screen, whose digits may move at each login: found by the digit, not by the place.
                    for digit in value:
                        browser.click(step["selector"].replace("{digit}", digit))
            elif step["do"] == "press":
                browser.press_enter(step["selector"])
            elif step["do"] == "select":
                browser.select(step["selector"], step["value"])
            elif step["do"] == "click":
                if step.get("optional"):
                    try:
                        browser.click(step["selector"], 3000)
                    except Exception:
                        pass
                else:
                    browser.click(step["selector"])
            elif step["do"] == "wait_for":
                browser.wait_for(step["selector"], step["state"]) if step.get("state") else browser.wait_for(step["selector"])
            else:
                saved = browser.download(step["selector"], download_dir)
        except RecipeError:
            raise
        except Exception as error:
            raise RecipeError("site_unreachable" if step["do"] == "goto" else f"{stage}_failed", _where(number, step, error, (password, username, pin), browser))

    if not saved:
        raise RecipeError("export_failed", "the recipe saved no file")

    return saved


class PlaywrightBrowser:
    """The real browser. Needs `pip install playwright` and `playwright install chromium` on the pharmacy computer."""

    def __init__(self, headless=True, window=False):
        """`window`: a real, maximised window a person can use, as "Show it once" needs."""
        headless = headless and not window
        size = {"args": ["--start-maximized"]} if window else {}

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise RecipeError("browser_missing", "playwright is not installed")

        self._play = sync_playwright().start()
        # Microsoft Edge is on every Windows PC, so nothing extra is downloaded; elsewhere the bundled Chromium.
        try:
            self._browser = self._play.chromium.launch(channel="msedge", headless=headless, **size) if sys.platform == "win32" else self._play.chromium.launch(headless=headless, **size)
        except Exception:
            try:
                self._browser = self._play.chromium.launch(headless=headless, **size)
            except Exception as error:
                self._play.stop()
                raise RecipeError("browser_missing", str(error).splitlines()[0][:200] if str(error) else "no browser could be started")

        # A desktop-sized window: many sites fold their menu away on the default 1280 by 720 page.
        self._page = self._browser.new_context(accept_downloads=True, **({"no_viewport": True} if window else {"viewport": {"width": 1920, "height": 1080}})).new_page()
        self._page.set_default_timeout(30000)

    def url(self):
        return self._page.url

    def page(self):
        return self._page

    def press_enter(self, selector):
        self._page.press(selector, "Enter")

    def select(self, selector, label):
        self._page.select_option(selector, label=label)

    def goto(self, target):
        self._page.goto(target)

    def fill(self, selector, value):
        self._page.fill(selector, value)

    def click(self, selector, timeout=None):
        self._page.click(selector, **({"timeout": timeout} if timeout else {}))

    def type(self, selector, value):
        """Click the field, then press the keys one by one, as a person would (a PIN made of boxes moves on by itself)."""
        self._page.click(selector)
        self._page.keyboard.type(value, delay=120)

    def wait_for(self, selector, state="visible"):
        self._page.wait_for_selector(selector, state=state)

    def describe(self):
        """The page's path (no query) and the names of its buttons and links, to find a step that no longer fits."""
        path = urllib.parse.urlparse(self._page.url).path or "/"
        names = []

        for item in self._page.locator("a, button").all()[:40]:
            text = " ".join(item.inner_text(timeout=500).split())[:24]

            if text and text not in names:
                names.append(text)

        return f"page {path}, sees: " + ", ".join(names[:14])

    def download(self, selector, directory):
        with self._page.expect_download() as info:
            self._page.click(selector)

        path = os.path.join(directory, os.path.basename(info.value.suggested_filename or "stock.csv"))
        info.value.save_as(path)
        return path

    def close(self):
        try:
            self._browser.close()
        finally:
            self._play.stop()
