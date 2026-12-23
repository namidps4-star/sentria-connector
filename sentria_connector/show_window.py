"""The screens of the "Show it once" test, drawn in the setup window with its own helpers. The work is in show_once.py."""
import threading

from . import show_once

TEXT = {
    "link": ("Test : montrer une fois", "Test: show it once"),
    "ask_h": ("Montrer une fois", "Show it once"),
    "ask_p": ("1. Votre logiciel s'ouvre : connectez-vous.\n2. Exportez votre liste de stock. Rien d'autre.\n3. Ne touchez plus à rien : le Connecteur le refait seul.", "1. Your software opens: sign in.\n2. Export your stock list. Nothing else.\n3. Then touch nothing: the Connector does it again alone."),
    "ask_l": ("Adresse de votre logiciel", "Your software's address"),
    "ask_note": ("C'est un test. Rien n'est envoyé à SentrIA, et votre mot de passe est oublié à la fin.", "This is a test. Nothing is sent to SentrIA, and your password is forgotten at the end."),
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
    "end_note": ("Le test est fini. Rien n'a été gardé ni envoyé.", "The test is over. Nothing was kept or sent."),
    "again": ("Refaire le test", "Test again"),
    "done": ("Terminer", "Finish"),
}


def attach(ui, home):
    """Returns ask(), which opens the test. `ui` holds the window's own helpers; `home` draws the welcome screen again."""
    t = lambda key: TEXT[key][0 if ui.french else 1]

    def clear():
        for child in ui.body.winfo_children():
            child.destroy()

    def ask():
        clear()
        ui.label(t("ask_h"), 20, True, pad=(0, 4))
        ui.label(t("ask_p"), 10, False, ui.muted, (0, 14))
        ui.label(t("ask_l"), 9, True, pad=(0, 0))
        _host, entry = ui.field("address")
        entry.focus_set()
        entry.bind("<Return>", lambda _e: start())
        ui.label(t("ask_note"), 9, False, ui.muted, (14, 0))
        row = ui.row()
        ui.pill(row, t("back"), home, main=False).pack(side="left")
        ui.pill(row, t("go"), start).pack(side="right")

    def start():
        url = show_once.address(ui.typed["address"].get())

        if not url:
            return finish(("site_unreachable", "", 0))

        stage("open")
        threading.Thread(target=lambda: later(finish, _run(url)), daemon=True).start()

    def _run(url):
        try:
            return show_once.run(url, lambda name: later(stage, name))
        except Exception as error:
            return "broke", type(error).__name__, 0

    def later(what, value):
        ui.root.after(0, what, value)

    def stage(name):
        clear()
        ui.label(t(f"{name}_h"), 20, True, pad=(26, 6))
        ui.label(t(f"{name}_p"), 11, False, ui.muted, (0, 0))

    def finish(result):
        ok = result[0] == "works"
        # The software's window was on top: bring the answer to the front, then let other windows cover it again.
        ui.root.deiconify()
        ui.root.attributes("-topmost", True)
        ui.root.after(1500, lambda: ui.root.attributes("-topmost", False))
        clear()
        ui.label(t("ok_h" if ok else "bad_h"), 20, True, ui.good if ok else ui.bad, (26, 6))
        ui.label(show_once.words(result, ui.french), 11, False, pad=(0, 10))

        if not ok and result[1]:
            ui.label(result[1], 8, False, ui.muted, (0, 10))

        ui.label(t("end_note"), 9, False, ui.muted, (4, 0))
        row = ui.row()
        ui.pill(row, t("again"), ask, main=False).pack(side="left")
        ui.pill(row, t("done"), home).pack(side="right")

    return ask
