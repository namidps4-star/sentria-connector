"""The setup a pharmacist does once, as one function: pair, save the software login, try it, keep it running.

The window (gui.py) is only buttons over this, so everything here is tested without a screen.
The software's password is stored on this computer only (store.put_secret) and is never sent anywhere.
"""
import json
import os

from . import autostart, runner, store
from . import recipe as recipes
from .client import Client

# The SentrIA address this build talks to. A release build sets SENTRIA_API at build time or this is edited.
DEFAULT_SERVER = os.environ.get("SENTRIA_API") or "https://retail-nqu5.onrender.com"

# What the person reads, French first (the pharmacies), then English. Plain words, no codes.
WORDS = {
    "done": ("C'est connecté. Votre stock sera envoyé tout seul chaque jour. Vous pouvez fermer cette fenêtre.", "Connected. Your stock will be sent by itself every day. You can close this window."),
    "nothing_new": ("C'est connecté. Rien de nouveau à envoyer pour l'instant.", "Connected. Nothing new to send for now."),
    "bad_code": ("Ce code n'est pas valable. Il marche une seule fois pendant 30 minutes. Faites-en un nouveau dans SentrIA.", "That code is not valid. It works once for 30 minutes. Make a new one in SentrIA."),
    "need_code": ("Tapez le code affiché dans SentrIA.", "Type the code shown in SentrIA."),
    "need_login": ("Tapez l'email, le mot de passe et le code PIN de votre logiciel.", "Type your software's email, password and PIN code."),
    "login_failed": ("Connexion au logiciel impossible. Vérifiez l'email, le mot de passe et le code PIN, puis réessayez.", "Could not sign in to the software. Check the email, password and PIN code, then try again."),
    "export_failed": ("Connecté, mais la liste n'a pas pu être téléchargée. Nous réessayons plus tard et SentrIA vous écrira si cela continue.", "Connected, but the list could not be downloaded. We will try again later and SentrIA will write to you if it keeps failing."),
    "site_unreachable": ("Le site de votre logiciel ne s'ouvre pas. Vérifiez internet et réessayez.", "Your software's website does not open. Check the internet and try again."),
    "browser_missing": ("Microsoft Edge est introuvable sur cet ordinateur.", "Microsoft Edge was not found on this computer."),
    "server_unreachable": ("Pas de connexion à SentrIA. Vérifiez internet et réessayez.", "Could not reach SentrIA. Check the internet and try again."),
    "key_removed": ("SentrIA n'accepte plus cet ordinateur. Faites une nouvelle connexion dans SentrIA.", "SentrIA no longer accepts this computer. Make a new connection in SentrIA."),
}


def words(key, french=True):
    pair = WORDS.get(key) or WORDS["export_failed"]
    return pair[0] if french else pair[1]


def paired():
    config = runner.settings()
    return bool(store.get_secret(runner.KEY_SECRET) and config.get("connection_id") and config.get("server"))


def pair(code, server=None, transport=None):
    """True when the code was accepted and this computer now holds its key. Never raises on a wrong code."""
    server = server or runner.settings().get("server") or DEFAULT_SERVER
    client = Client(server, "", transport)
    reply = client.pair(code.strip().upper(), runner.computer_name())

    if not reply.ok:
        return "server_unreachable" if reply.status == 0 else "bad_code"

    store.put_secret(runner.KEY_SECRET, client.key)
    config = runner.settings()
    body = reply.body.get("config", {})
    config.update({"server": server, "connection_id": body.get("id"), "schedule": body.get("schedule") or {}})
    store.write_json("config.json", config)
    return "paired"


def last_detail():
    """The step that failed last time and why (no login in it), for a person to read out. Empty if nothing failed."""
    return str(store.read_json("last_error.json", {}).get("detail", ""))


def needs_pin(recipe_name="meditect"):
    """True when the recipe types a PIN code (Meditect shows a keypad after the password)."""
    return "{pin}" in json.dumps(recipes.load(recipe_name))


def save_login(user, password, recipe_name="meditect", pin=""):
    config = runner.settings()
    config.update({"mode": "recipe", "recipe": recipe_name})
    store.write_json("config.json", config)
    store.put_secret(runner.USER_SECRET, user.strip())
    store.put_secret(runner.LOGIN_SECRET, password)

    if pin:
        store.put_secret(runner.PIN_SECRET, pin)
    else:
        store.forget_secret(runner.PIN_SECRET)


def connect(code, user, password, server=None, transport=None, browser_factory=None, keep_running=True, pin=""):
    """Pair (once), save the login, try one download, and keep the Connector running at every start-up.

    Returns a key of WORDS. A wrong password does not undo the pairing, because the code works only once:
    the person corrects the password and presses again with no code."""
    if not user.strip() or not password or (needs_pin() and not pin):
        return "need_login"

    if not paired():
        if not code.strip():
            return "need_code"

        result = pair(code, server, transport)

        if result != "paired":
            return result

    save_login(user, password, pin=pin)
    status = runner.run_once(transport=transport, browser_factory=browser_factory)

    if status in ("login_failed", "site_unreachable", "browser_missing", "server_unreachable", "key_removed"):
        return status

    if keep_running:
        autostart.register()
        autostart.launch_background()

    return "done" if status == "sent" else "nothing_new" if status == "nothing_new" else "export_failed"
