"""The first screen on a computer that is already connected: which pharmacy and which account get the list, and the
"Change account" button. Drawn with the setup window's own helpers; the work is in onboard.py."""
import threading
from datetime import datetime

from . import daily, onboard

TEXT = {
    "wait": ("Un instant...", "One moment..."),
    "ok_h": ("Cet ordinateur est connecté", "This computer is connected"),
    "ok_p": ("Votre stock va ici, chaque jour :", "Your stock goes here, every day:"),
    "offline_p": ("SentrIA ne répond pas pour l'instant. Vérifiez internet.", "SentrIA does not answer right now. Check the internet."),
    "account": ("Compte : {a}", "Account: {a}"),
    "from": ("Vient de : {h}", "Comes from: {h}"),
    "last": ("Dernière liste envoyée : {d}", "Last list sent: {d}"),
    "none_p": ("Aucune liste ne part encore. Montrez votre logiciel une fois.", "No list goes yet. Show your software once."),
    "stuck_h": ("Montrez-moi encore", "Show me again"),
    "stuck_p": ("Votre logiciel ou son mot de passe a changé. La liste ne part plus. Refaites l'export une fois, 2 minutes.", "Your software or its password changed. The list no longer goes. Do the export once more, 2 minutes."),
    "again": ("Montrer encore", "Show it again"),
    "change": ("Changer de compte", "Change account"),
    "retype": ("Retaper le mot de passe", "Retype the password"),
    "code_h": ("Changer de compte", "Change account"),
    "code_p": ("Ouvrez SentrIA avec le nouveau compte : « Connecter mon logiciel », « Connecteur », « Créer un code ». Tapez le code ici.", "Open SentrIA with the new account: “Connect my software”, “Connector”, “Make a pairing code”. Type the code here."),
    "code_note": ("Les alertes déjà créées restent dans l'ancien compte.", "Alerts already made stay in the old account."),
}


def attach(ui, flow, redraw):
    """Returns (home, where): `home` draws the screen, `where` adds "goes to ..." under a good result."""
    t = lambda key, **kw: TEXT[key][0 if ui.french else 1].format(**kw)
    turn = {"n": 0}

    def ask(then):
        """Asks SentrIA whose list this is, and draws the answer only if the person is still on the same screen."""
        turn["n"] += 1
        mine = turn["n"]

        def work():
            try:
                found = onboard.who()
            except Exception:
                found = ("offline", "", "")
            ui.root.after(0, lambda: then(found) if mine == turn["n"] else None)

        threading.Thread(target=work, daemon=True).start()

    def leave(step):
        turn["n"] += 1
        step()
        redraw()

    def names(site, account, pad):
        ui.label(site, 14, True, pad=pad)

        if account:
            ui.label(t("account", a=account), 10, False, ui.muted, (0, 0))

    def home():
        way = daily.source()
        ask_again = way["stuck"] or way["kind"] == "none"
        ui.label(t("stuck_h" if way["stuck"] else "ok_h"), 20, True, ui.bad if way["stuck"] else ui.ink, pad=(26, 10))
        spot = ui.label(t("wait"), 11, False, ui.muted, (0, 10))
        change = lambda parent, main: ui.pill(parent, t("change"), lambda: leave(flow.change), main=main).pack(side="right")

        if ask_again:
            ui.pill(ui.row(), t("again") if way["stuck"] else ui.show_words("ask_h"), ui.show, main=True).pack(side="right")
            change(ui.row(), False)
        else:
            change(ui.row(), True)

            if way["kind"] == "taught":
                ui.pill(ui.row(), t("again"), ui.show, main=False).pack(side="right")
            else:
                ui.test_link(ui.row())
                ui.pill(ui.row(), t("retype"), lambda: leave(flow.next), main=False).pack(side="right")

        def show(found):
            state, site, account = found

            if state == "removed":
                # SentrIA no longer knows this computer: the usual questions, starting with a new code.
                flow.paired = False
                redraw()
                return

            spot.configure(text=t("stuck_p" if way["stuck"] else "offline_p" if state != "ok" else "none_p" if way["kind"] == "none" else "ok_p"))

            if site:
                names(site, account, (0, 2))

            if way["host"]:
                ui.label(t("from", h=way["host"]), 9, False, ui.muted, (8, 0))

            if way["last"]:
                ui.label(t("last", d=datetime.fromisoformat(way["last"]).strftime("%d/%m, %H:%M")), 9, False, ui.muted, (0, 0))

        ask(show)

    def where():
        ask(lambda found: names(found[1], found[2], (18, 2)) if found[1] else None)

    return home, where, lambda key: t(key)
