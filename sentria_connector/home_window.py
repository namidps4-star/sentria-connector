"""The first screen on a computer that is already connected: which pharmacy and which account get the list, and the
"Change account" button. Drawn with the setup window's own helpers; the work is in onboard.py."""
import threading

from . import onboard

TEXT = {
    "wait": ("Un instant...", "One moment..."),
    "ok_h": ("Cet ordinateur est connecté", "This computer is connected"),
    "ok_p": ("Votre stock va ici, chaque jour :", "Your stock goes here, every day:"),
    "offline_p": ("SentrIA ne répond pas pour l'instant. Vérifiez internet.", "SentrIA does not answer right now. Check the internet."),
    "account": ("Compte : {a}", "Account: {a}"),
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
        ui.label(t("ok_h"), 20, True, pad=(26, 10))
        spot = ui.label(t("wait"), 11, False, ui.muted, (0, 10))
        ui.pill(ui.row(), t("change"), lambda: leave(flow.change)).pack(side="right")
        extra = ui.row()
        ui.test_link(extra)
        ui.pill(ui.row(), t("retype"), lambda: leave(flow.next), main=False).pack(side="right")

        def show(found):
            state, site, account = found

            if state == "removed":
                # SentrIA no longer knows this computer: the usual questions, starting with a new code.
                flow.paired = False
                redraw()
                return

            spot.configure(text=t("ok_p" if state == "ok" else "offline_p"))

            if site:
                names(site, account, (0, 2))

        ask(show)

    def where():
        ask(lambda found: names(found[1], found[2], (18, 2)) if found[1] else None)

    return home, where, lambda key: t(key)
