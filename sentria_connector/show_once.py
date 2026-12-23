""""Show it once": a person exports the stock list one time in a browser window, then the Connector repeats it alone.

Nothing is sent or saved here, and both files are removed when it ends. What was learned is handed to the window in
`keep`, in memory only: the person decides whether it becomes the daily list (daily.py). No window code here, so it is tested (tests/check_teach.py)."""
import re
import tempfile

from . import daily
from . import recipe as recipes
from . import teach

WAIT_SECONDS = 600
MEDITECT = "https://pharmacie.meditect.com"

# What the person reads, French first, then English.
WORDS = {
    "works": ("Le Connecteur a fait votre export tout seul.", "The Connector did your export alone."),
    "works_rows": ("Le Connecteur a fait votre export tout seul. Lignes lues : {n}.", "The Connector did your export alone. Rows read: {n}."),
    "no_file": ("Aucune liste n'a été enregistrée. Recommencez et exportez votre liste de stock.", "No list was saved. Start again and export your stock list."),
    "closed": ("La fenêtre du logiciel a été fermée avant la fin.", "The software's window was closed before the end."),
    "no_login": ("Le Connecteur n'a pas vu de mot de passe. Recommencez depuis la page de connexion.", "The Connector saw no password. Start again from the sign-in page."),
    "changes_data": ("Vous avez cliqué sur un bouton qui change quelque chose. Le Connecteur refuse de le répéter.", "You pressed a button that changes something. The Connector refuses to repeat it."),
    "other_address": ("Votre logiciel passe par un autre site. Le Connecteur ne sait pas encore le faire.", "Your software goes through another website. The Connector cannot do that yet."),
    "new_window": ("Votre logiciel ouvre une deuxième fenêtre. Le Connecteur ne sait pas encore le faire.", "Your software opens a second window. The Connector cannot do that yet."),
    "inside_frame": ("Votre logiciel est construit d'une façon que le Connecteur ne sait pas encore lire.", "Your software is built in a way the Connector cannot read yet."),
    "typed_text": ("Vous avez écrit un mot après la connexion. Recommencez sans rien chercher.", "You typed a word after signing in. Start again without searching for anything."),
    "patients": ("Cette liste contient des patients. SentrIA ne veut que le stock. Exportez votre liste de stock.", "This list has patients in it. SentrIA only wants the stock. Export your stock list."),
    "does_not_repeat": ("Vous avez montré, mais le Connecteur n'a pas réussi à le refaire seul.", "You showed it, but the Connector could not do it again alone."),
    "site_unreachable": ("Ce site ne s'ouvre pas. Vérifiez l'adresse et internet.", "This website does not open. Check the address and the internet."),
    "browser_missing": ("Microsoft Edge est introuvable sur cet ordinateur.", "Microsoft Edge was not found on this computer."),
    "broke": ("Le test s'est arrêté. Rien n'a été envoyé.", "The test stopped. Nothing was sent."),
}


def words(result, french=True):
    code, _detail, rows = result
    pair = WORDS["works_rows" if code == "works" and rows else code]
    return pair[0 if french else 1].format(n=rows)


def address(text):
    """What the person typed, as an https address, or "" when it cannot be one."""
    text = re.sub(r"^http://", "https://", str(text).strip(), flags=re.I)
    text = text if re.match(r"^https://", text, re.I) else "https://" + text

    return text if re.match(r"^https://([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?(/\S*)?$", text, re.I) else ""


def _close(browser):
    try:
        browser.close()
    except Exception:  # nosec B110  the person may have closed the window already
        pass


def run(url, say=lambda stage: None, make_browser=None, seconds=WAIT_SECONDS, keep=None):
    """(code, detail, rows). `say` is told "show" when the person's part begins and "alone" when the Connector's does.
    `keep`, a dict, receives {"recipe", "login", "about"} when it works."""
    make_browser = make_browser or (lambda: recipes.PlaywrightBrowser(window=True))
    browser, login = None, {}

    with tempfile.TemporaryDirectory(prefix="sentria-test-", ignore_cleanup_errors=True) as folder:
        try:
            browser = make_browser()

            try:
                lesson = teach.Lesson(browser, url)
            except Exception as error:
                return "site_unreachable", str(error).split("\n")[0][:200], 0

            say("show")

            try:
                shown = lesson.wait(folder, seconds)
            except Exception:
                return "closed", "", 0

            if not shown:
                return "no_file", "", 0

            if daily.about(shown)["patients"]:
                return "patients", "", 0

            recipe, login = teach.build(lesson.url, lesson.events)
            _close(browser)
            say("alone")
            browser = make_browser()
            found = daily.about(teach.prove(recipe, login, shown, browser, folder))

            if keep is not None:
                keep.update(recipe=recipe, login=dict(login), about=found)

            return "works", "", found["rows"]
        except teach.Refused as error:
            return error.code, error.detail, 0
        except recipes.RecipeError as error:
            return ("browser_missing" if error.code == "browser_missing" else "broke"), error.detail, 0
        except Exception as error:
            # Only the kind of error: its text could hold something that was typed.
            return "broke", type(error).__name__, 0
        finally:
            login.clear()

            if browser is not None:
                _close(browser)
