"""The setup wizard window: one question per screen, big buttons, plain French first. Only drawing; the steps are
in flow.py and the work in onboard.py."""
import locale
import threading

from . import VERSION, onboard
from .flow import Flow

LIME, INK, PAPER, MUTED = "#d6ff3f", "#0b0c08", "#ffffff", "#5b5e52"
FONT = "Segoe UI"

TEXT = {
    "title": ("SentrIA", "SentrIA"),
    "welcome_h": ("Bienvenue", "Welcome"),
    "welcome_p": ("On relie votre logiciel de pharmacie à SentrIA. 4 petites questions, 2 minutes. Ensuite tout est automatique.", "We link your pharmacy software to SentrIA. 4 small questions, 2 minutes. After that everything is automatic."),
    "start": ("Commencer", "Start"),
    "step": ("Étape {n} sur {t}", "Step {n} of {t}"),
    "code_h": ("Le code SentrIA", "The SentrIA code"),
    "code_p": ("Dans SentrIA : « Connecter mon logiciel », puis « Connecteur », puis « Créer un code ». Tapez le code ici.", "In SentrIA: “Connect my software”, then “Connector”, then “Make a pairing code”. Type the code here."),
    "email_h": ("Votre logiciel", "Your software"),
    "email_p": ("L'email que vous tapez pour ouvrir Meditect.", "The email you type to open Meditect."),
    "password_h": ("Votre mot de passe", "Your password"),
    "password_p": ("Celui de Meditect. Il reste sur cet ordinateur. SentrIA ne le voit jamais.", "Your Meditect one. It stays on this computer. SentrIA never sees it."),
    "pin_h": ("Votre code PIN", "Your PIN code"),
    "pin_p": ("Le code que Meditect demande après la connexion. Il reste sur cet ordinateur. SentrIA ne le voit jamais.", "The code Meditect asks for after you sign in. It stays on this computer. SentrIA never sees it."),
    "show": ("Afficher", "Show"),
    "next": ("Suivant", "Next"),
    "back": ("Retour", "Back"),
    "connect": ("Connecter", "Connect"),
    "working_h": ("Un instant...", "One moment..."),
    "working_p": ("On se connecte et on lit votre stock. Ne fermez pas cette fenêtre.", "Connecting and reading your stock. Do not close this window."),
    "ok_h": ("C'est connecté", "You are connected"),
    "bad_h": ("Ça n'a pas marché", "That did not work"),
    "close": ("Fermer", "Close"),
    "fix": ("Corriger", "Correct it"),
}


def french():
    try:
        return (locale.getlocale()[0] or locale.getdefaultlocale()[0] or "fr").lower().startswith("fr")
    except Exception:
        return True


def run():
    import tkinter as tk  # noqa: PLC0415
    from tkinter import ttk  # noqa: PLC0415

    fr = french()
    t = lambda key, **kw: TEXT[key][0 if fr else 1].format(**kw)
    flow = Flow(onboard.paired())
    root = tk.Tk()
    root.title(f"{t('title')} {VERSION}")
    root.configure(bg=PAPER)
    root.geometry("560x430")
    root.resizable(False, False)
    body = tk.Frame(root, bg=PAPER, padx=36, pady=28)
    body.pack(fill="both", expand=True)
    typed = {"code": tk.StringVar(), "email": tk.StringVar(), "password": tk.StringVar(), "pin": tk.StringVar()}
    state = {"entry": None}

    def label(text, size=12, bold=False, color=INK, pad=(0, 12)):
        tk.Label(body, text=text, font=(FONT, size, "bold" if bold else "normal"), fg=color, bg=PAPER, wraplength=480, justify="left", anchor="w").pack(fill="x", pady=pad)

    def button(text, command, main=True, enabled=True):
        b = tk.Button(body, text=text, command=command, font=(FONT, 13, "bold"), bg=LIME if main else "#eeeeea", fg=INK, activebackground="#e6ff7a", relief="flat", padx=24, pady=10, cursor="hand2", state="normal" if enabled else "disabled")
        return b

    def draw():
        state["next"] = None

        for child in body.winfo_children():
            child.destroy()

        step = flow.step
        bar = flow.progress()

        if bar:
            label(t("step", n=bar[0], t=bar[1]), 11, False, MUTED, (0, 4))
            ttk.Progressbar(body, maximum=bar[1], value=bar[0], length=480).pack(fill="x", pady=(0, 18))

        if step == "welcome":
            label(t("welcome_h"), 26, True, pad=(30, 10))
            label(t("welcome_p"), 14, pad=(0, 30))
            button(t("start"), advance).pack(anchor="w")
        elif step in ("code", "email", "password", "pin"):
            label(t(f"{step}_h"), 22, True, pad=(0, 6))
            label(t(f"{step}_p"), 12, False, MUTED, (0, 16))
            entry = tk.Entry(body, textvariable=typed[step], font=(FONT, 20 if step == "code" else 15), show="•" if step in ("password", "pin") else "", relief="solid", bd=1, justify="center" if step == "code" else "left")
            entry.pack(fill="x", ipady=8)
            entry.focus_set()
            entry.bind("<Return>", lambda _e: advance())
            state["entry"] = entry
            typed[step].trace_add("write", lambda *_: changed(step))

            if step in ("password", "pin"):
                shown = tk.BooleanVar()
                tk.Checkbutton(body, text=t("show"), variable=shown, bg=PAPER, font=(FONT, 11), command=lambda: entry.configure(show="" if shown.get() else "•")).pack(anchor="w", pady=(8, 0))

            row = tk.Frame(body, bg=PAPER)
            row.pack(side="bottom", fill="x", pady=(18, 0))
            tk.Button(row, text=t("back"), command=go_back, font=(FONT, 12), bg="#eeeeea", relief="flat", padx=18, pady=8, cursor="hand2").pack(side="left")
            state["next"] = button(t("connect") if step == "pin" else t("next"), advance, True, flow.can_next())
            state["next"].pack(in_=row, side="right")
        elif step == "working":
            label(t("working_h"), 22, True, pad=(40, 6))
            label(t("working_p"), 13, False, MUTED, (0, 20))
            bar = ttk.Progressbar(body, mode="indeterminate", length=480)
            bar.pack(fill="x")
            bar.start(12)
        else:
            ok = flow.succeeded()
            label(("✓  " if ok else "") + t("ok_h" if ok else "bad_h"), 24, True, "#2d6a00" if ok else "#b3261e", (30, 10))
            label(onboard.words(flow.result, fr), 14, pad=(0, 26 if ok or not flow.detail else 8))

            if not ok and flow.detail:
                label(flow.detail, 10, False, MUTED, (0, 22))

            if ok:
                button(t("close"), root.destroy).pack(anchor="w")
            else:
                button(t("fix"), fix).pack(anchor="w")

    def changed(step):
        if step != flow.step:
            return

        if step == "code":
            clean = flow.set_code(typed["code"].get())

            if clean != typed["code"].get():
                typed["code"].set(clean)
                state["entry"].icursor("end")
        elif step == "email":
            flow.user = typed["email"].get()
        elif step == "pin":
            flow.pin = "".join(c for c in typed["pin"].get() if c.isdigit())[:12]

            if flow.pin != typed["pin"].get():
                typed["pin"].set(flow.pin)
                state["entry"].icursor("end")
        else:
            flow.password = typed["password"].get()

        if state.get("next"):
            state["next"].configure(state="normal" if flow.can_next() else "disabled")

    def advance():
        if not flow.can_next():
            return

        flow.next()
        draw()

        if flow.step == "working":
            threading.Thread(target=work, daemon=True).start()

    def work():
        try:
            key = onboard.connect(flow.code, flow.user, flow.password, pin=flow.pin)
        except Exception:
            key = "export_failed"

        root.after(0, finished, key)

    def finished(key):
        flow.finish(key, "" if key in ("done", "nothing_new") else onboard.last_detail())
        flow.password = ""
        flow.pin = ""
        typed["password"].set("")
        typed["pin"].set("")
        draw()

    def go_back():
        flow.back()
        draw()

    def fix():
        flow.fix()
        draw()

    draw()
    root.mainloop()
    return 0
