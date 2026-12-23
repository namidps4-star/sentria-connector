"""What was shown once, kept and repeated every day: saving it, the first quiet run, and going back when that run fails.

The clicks are in taught.json. The login is one protected secret of its own, tied to the software's address, so it can
never be typed into another program. Both stay on this computer. No window code here (tests/check_teach_daily.py)."""
import csv
import json
import os
import re
import zipfile

from . import autostart, runner, store
from . import recipe as recipes

PATIENT = re.compile(r"\bpatient|\bassur[ée]e?s?\b|bénéficiaire|beneficiary|date de naissance|birth ?date|date of birth", re.I)

# What the person reads after pressing "every day", French first, then English. Other codes use onboard's words.
WORDS = {
    "done": ("Votre liste est arrivée dans SentrIA. Elle partira toute seule chaque jour, quand cet ordinateur est allumé.", "Your list reached SentrIA. It will go by itself every day, when this computer is on."),
    "held": ("Votre liste est arrivée, mais SentrIA n'est pas sûr de certaines colonnes. Ouvrez SentrIA, « Connecter mon logiciel », et confirmez-les.", "Your list arrived, but SentrIA is not sure about some columns. Open SentrIA, “Connect my software”, and confirm them."),
    "kept_offline": ("C'est retenu. SentrIA ne répond pas pour l'instant : la liste partira dès que possible.", "It is remembered. SentrIA does not answer right now: the list will go as soon as it can."),
    "not_alone": ("Le Connecteur n'a pas réussi sans fenêtre, comme il le fera chaque jour. Rien n'a été gardé.", "The Connector could not do it without a window, as it will every day. Nothing was kept."),
    "refused_list": ("SentrIA n'a pas pu lire cette liste. Rien n'a été gardé. Montrez l'export en CSV ou en Excel.", "SentrIA could not read this list. Nothing was kept. Show the export as CSV or Excel."),
}
KEPT = ("done", "held", "kept_offline")


def _text(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _sheet_words(path):
    """The first words of an Excel file, where its column names are."""
    try:
        with zipfile.ZipFile(path) as book, book.open("xl/sharedStrings.xml") as part:
            return re.findall(r"<t[^>]*>([^<]+)</t>", part.read(20000).decode("utf-8", "replace"))[:40]
    except (KeyError, OSError, zipfile.BadZipFile):
        return []


def about(path):
    """What to show the person about the file: {"kind", "name", "rows", "columns", "patients"}. Never leaves this computer."""
    with open(path, "rb") as handle:
        data = handle.read()

    kind = runner.file_kind(path)
    name = re.sub(r"^shown-", "", os.path.basename(path))
    out = {"kind": kind, "name": name, "rows": 0, "columns": _sheet_words(path) if kind == "zip" else []}

    if kind == "text":
        lines = [line for line in _text(data).splitlines() if line.strip()]
        mark = max(";,\t|", key=lines[0].count) if lines else ";"
        out["rows"] = max(0, len(lines) - 1)
        out["columns"] = [c.strip() for c in next(csv.reader(lines[:1], delimiter=mark), []) if c.strip()]

    out["patients"] = any(PATIENT.search(c) for c in out["columns"])
    return out


def source():
    """Where today's list comes from: {"kind": none, taught, shipped or folder, "host", "url", "last", "stuck"}."""
    config, state = runner.settings(), runner.progress()
    kind = config.get("mode") or "none"

    if kind == "recipe":
        kind = "taught" if config.get("recipe") == runner.TAUGHT else "shipped"

    url = str(store.read_json(runner.TAUGHT_FILE, {}).get("url") or "") if kind == "taught" else ""
    return {"kind": kind, "url": url, "host": recipes.host_of(url), "last": state.get("last_ok") or "", "stuck": kind == "taught" and state.get("stuck") in ("show_again", "login_failed")}


def _save(lesson):
    recipe = {**lesson["recipe"], "shown": lesson["about"]["kind"]}
    recipes.check(recipe)
    store.put_secret(runner.TAUGHT_SECRET, json.dumps({**lesson["login"], "host": recipes.host_of(recipe["url"])}))
    store.write_json(runner.TAUGHT_FILE, recipe, private=True)
    store.write_json("config.json", {**runner.settings(), "mode": "recipe", "recipe": runner.TAUGHT})
    # What was tried and reported belonged to the way before.
    store.write_json("state.json", {k: v for k, v in runner.progress().items() if k in ("sent", "last_ok", "done_run_now")})


def _keep_a_copy():
    """Returns undo(): this computer sends its list exactly as it did before."""
    config, state = runner.settings(), runner.progress()
    recipe, login = store.read_json(runner.TAUGHT_FILE, {}), store.get_secret(runner.TAUGHT_SECRET)

    def undo():
        now = runner.settings()
        old = {k: v for k, v in now.items() if k not in ("mode", "recipe")}
        store.write_json("config.json", {**old, **{k: config[k] for k in ("mode", "recipe") if k in config}})
        store.write_json("state.json", state)
        store.put_secret(runner.TAUGHT_SECRET, login) if login else store.forget_secret(runner.TAUGHT_SECRET)
        store.write_json(runner.TAUGHT_FILE, recipe, private=True) if recipe else store.remove(runner.TAUGHT_FILE)

    return undo


def start(lesson, transport=None, browser_factory=None, keep_running=True):
    """Keeps `lesson` ({"recipe", "login", "about"}) and sends the first list the way every day will: with no window.

    This computer must already be paired. Returns a key of WORDS or of onboard.WORDS. When the quiet run fails,
    what this computer did before is put back, so a working connection is never lost to a lesson that does not hold."""
    undo = _keep_a_copy()

    try:
        _save(lesson)
        status = runner.run_once(transport=transport, browser_factory=browser_factory, quiet=True)
    except Exception:
        undo()
        raise

    result = {"sent": "done", "feed_columns_held": "held", "feed_columns_changed": "held", "server_unreachable": "kept_offline"}.get(status)

    if result is None:
        undo()

        if status in ("site_unreachable", "browser_missing", "key_removed"):
            return status

        return "not_alone" if status in ("login_failed", "show_again", "recipe_invalid") else "refused_list"

    if keep_running:
        autostart.register()
        autostart.launch_background()

    return result
