"""The screens of "Show it once", drawn in the setup window with its own helpers. The person exports one time, the
Connector does it again alone, and the person decides whether it does so every day. The work is in show_once.py and
daily.py."""
import threading

from . import daily, onboard, show_once
from .flow import CODE_LENGTH, clean_code
from .gui_words import TEXT as WIZARD

TEXT = {
    "link": ("Un autre logiciel", "Other software"),
    "ask_h": ("Montrer une fois", "Show it once"),
    "ask_p": ("1. Votre logiciel s'ouvre : connectez-vous.\n2. Exportez votre liste de stock. Rien d'autre.\n3. Ne touchez plus à rien : le Connecteur le refait seul.", "1. Your software opens: sign in.\n2. Export your stock list. Nothing else.\n3. Then touch nothing: the Connector does it again alone."),
    "ask_l": ("Adresse de votre logiciel", "Your software's address"),
    "ask_note": ("Copiez-la en haut de la page de votre logiciel. Votre mot de passe reste sur cet ordinateur. SentrIA ne le voit jamais.", "Copy it from the top of your software's page. Your password stays on this computer. SentrIA never sees it."),
    "go": ("Ouvrir", "Open it"),
    "back": ("Retour", "Back"),
    "open_h": ("Un instant...", "One moment..."),
    "open_p": ("Votre logiciel s'ouvre dans une nouvelle fenêtre.", "Your software is opening in a new window."),
    "show_h": ("À vous", "Your turn"),
    "show_p": ("1. Connectez-vous comme d'habitude.\n2. Ouvrez votre stock.\n3. Exportez la liste.\n\nNe cherchez rien et ne changez rien d'autre. Vous avez 10 minutes.", "1. Sign in like normal.\n2. Open your stock.\n3. Export the list.\n\nDo not search and do not change anything else. You have 10 minutes."),
    "alone_h": ("Ne touchez à rien", "Do not touch anything"),
    "alone_p": ("Le Connecteur fait la même chose, tout seul. Regardez l'autre fenêtre.", "The Connector is doing the same thing, alone. Watch the other window."),
    "ok_h": ("Ça marche", "It works"),
    "bad_h": ("Pas cette fois", "Not this time"),
    "end_note": ("Rien n'a été gardé ni envoyé.", "Nothing was kept or sent."),
    "mine": ("Est-ce bien votre liste de stock ?", "Is this your stock list?"),
    "columns": ("Colonnes : {c}", "Columns: {c}"),
    "replaces": ("Elle remplacera la liste envoyée en ce moment.", "It will replace the list that is sent now."),
    "again": ("Recommencer", "Start again"),
    "yes": ("Oui, chaque jour", "Yes, every day"),
    "first_h": ("Premier envoi", "First list"),
    "first_p": ("Le Connecteur refait l'export sans fenêtre, comme il le fera chaque jour, puis l'envoie. Ne fermez pas cette fenêtre.", "The Connector does the export again with no window, as it will every day, then sends it. Do not close this window."),
    "daily_h": ("C'est fait, chaque jour", "Done, every day"),
    "done": ("Terminer", "Finish"),
}


def short(text, most=110):
    return text if len(text) <= most else text[:most].rsplit(",", 1)[0] + "..."


def attach(ui, flow, home):
    """Adds to `ui`: show() opens it, test_link(parent) is the small button to it, show_words(key) its texts.
    `ui` holds the window's own helpers; `home` draws the first screen again."""
    side = 0 if ui.french else 1
    t = lambda key, **kw: TEXT[key][side].format(**kw)
    lesson = {}

    def clear():
        for child in ui.body.winfo_children():
            child.destroy()

        ui.plain_side()

    def leave():
        lesson.clear()
        home()

    def opened():
        way = daily.source()
        ui.typed["address"].set(way["url"] or (show_once.MEDITECT if way["kind"] == "shipped" else ""))
        ask()

    def ask():
        lesson.clear()
        clear()
        ui.label(t("ask_h"), 20, True, pad=(0, 4))
        ui.label(t("ask_p"), 10, False, ui.muted, (0, 14))
        ui.label(t("ask_l"), 9, True, pad=(0, 0))
        _host, entry = ui.field("address")
        entry.focus_set()
        entry.bind("<Return>", lambda _e: start())
        ui.label(t("ask_note"), 9, False, ui.muted, (14, 0))
        row = ui.row()
        ui.pill(row, t("back"), leave, main=False).pack(side="left")
        ui.pill(row, t("go"), start).pack(side="right")

    def later(what, *values):
        ui.root.after(0, what, *values)

    def work(job, then):
        """Runs `job` off the window's thread; an error nobody expected is told by its kind only."""

        def run():
            try:
                found = job()
            except Exception as error:
                found = ("broke", type(error).__name__, 0)
            later(then, found)

        threading.Thread(target=run, daemon=True).start()

    def start():
        url = show_once.address(ui.typed["address"].get())

        if not url:
            return failed(show_once.words(("site_unreachable", "", 0), ui.french))

        stage("open")
        work(lambda: show_once.run(url, lambda name: later(stage, name), keep=lesson), shown)

    def stage(name):
        clear()
        ui.label(t(f"{name}_h"), 20, True, pad=(26, 6))
        ui.label(t(f"{name}_p"), 11, False, ui.muted, (0, 0))

    def front():
        """The software's window was on top: bring the answer to the front, then let other windows cover it again."""
        ui.root.deiconify()
        ui.root.attributes("-topmost", True)
        ui.root.after(1500, lambda: ui.root.attributes("-topmost", False))

    def failed(text, detail=""):
        clear()
        ui.label(t("bad_h"), 20, True, ui.bad, (26, 6))
        ui.label(text, 11, False, pad=(0, 10))

        if detail:
            ui.label(detail, 8, False, ui.muted, (0, 10))

        ui.label(t("end_note"), 9, False, ui.muted, (4, 0))
        row = ui.row()
        ui.pill(row, t("again"), ask, main=False).pack(side="left")
        ui.pill(row, t("done"), leave).pack(side="right")

    def shown(result):
        front()

        if result[0] != "works":
            return failed(show_once.words(result, ui.french), result[1])

        found = lesson["about"]
        clear()
        ui.label(t("ok_h"), 20, True, ui.good, (12, 6))
        ui.label(show_once.words(result, ui.french), 11, False, pad=(0, 14))
        ui.label(t("mine"), 11, True, pad=(0, 4))
        ui.label(short(found["name"], 60), 9, False, ui.muted, (0, 2))

        if found["columns"]:
            ui.label(t("columns", c=short(", ".join(found["columns"]))), 9, False, ui.muted, (0, 2))

        if daily.source()["kind"] != "none":
            ui.label(t("replaces"), 9, False, ui.muted, (10, 0))

        row = ui.row()
        ui.pill(row, t("again"), ask, main=False).pack(side="left")
        ui.pill(row, t("yes"), lambda: first() if onboard.paired() else code()).pack(side="right")

    def code(problem=""):
        """A computer that was never connected: the SentrIA code comes last, so it cannot run out meanwhile."""
        w = lambda key: WIZARD[key][side]
        clear()
        ui.typed["code"].set("")
        ui.label(w("code_h"), 20, True, pad=(0, 4))
        ui.label(w("code_p"), 10, False, ui.muted, (0, 14))
        ui.label(w("code_l"), 9, True, pad=(0, 0))
        _host, entry = ui.field("code")
        entry.focus_set()
        ui.label(problem or w("code_hint"), 9, False, ui.bad if problem else ui.muted, (8, 0))

        def send(_event=None):
            typed = clean_code(ui.typed["code"].get())

            if len(typed) != CODE_LENGTH + 1:
                return code(onboard.words("need_code", ui.french))

            stage("first")
            work(lambda: onboard.pair(typed), paired)

        entry.bind("<Return>", send)
        row = ui.row()
        ui.pill(row, w("back"), lambda: shown(("works", "", lesson["about"]["rows"])), main=False).pack(side="left")
        ui.pill(row, w("connect"), send).pack(side="right")

    def paired(result):
        if result != "paired":
            return code(onboard.words(result if isinstance(result, str) else "server_unreachable", ui.french))

        flow.paired = True
        first()

    def first():
        stage("first")
        work(lambda: daily.start(lesson), kept)

    def kept(result):
        if result == "key_removed":
            return code(onboard.words("key_removed", ui.french))

        if not isinstance(result, str):
            return failed(show_once.words(result, ui.french), result[1])

        if result not in daily.KEPT:
            pair = daily.WORDS.get(result) or onboard.WORDS[result]
            return failed(pair[side], onboard.last_detail() if result == "not_alone" else "")

        lesson.clear()
        clear()
        ui.label(t("daily_h"), 20, True, ui.good, (26, 6))
        ui.label(daily.WORDS[result][side], 11, False, pad=(0, 0))
        ui.pill(ui.row(), t("done"), leave).pack(side="right")
        ui.where()

    ui.show, ui.show_words = opened, t
    ui.test_link = lambda parent: ui.pill(parent, t("link"), opened, main=False).pack(side="right")
