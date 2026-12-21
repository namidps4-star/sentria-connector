"""The setup wizard window: one question per screen, big buttons, plain French first. Only drawing; the steps are
in flow.py and the work in onboard.py."""
import locale
import math
import threading

from . import VERSION, onboard
from .flow import Flow

LIME, INK, PAPER, MUTED = "#d6ff3f", "#0b0c08", "#faf9f4", "#5b5e52"
SOFT, LINE, FAINT, DONE, GOOD, BAD = "#8e9184", "#d8d5c6", "#8a8c80", "#a7aa9d", "#1f7a3d", "#b3261e"
SIDE_W, WIN_W, WIN_H = 176, 560, 430
FONT = "Segoe UI"

TEXT = {
    "title": ("SentrIA", "SentrIA"),
    "welcome_h": ("Connectez votre logiciel de pharmacie", "Connect your pharmacy software"),
    "welcome_p": ("4 petites questions, environ 2 minutes. Ensuite votre stock est envoyé à SentrIA tout seul, chaque jour.", "4 short questions, about 2 minutes. After that your stock is sent to SentrIA by itself, every day."),
    "welcome_note": ("Le mot de passe de votre logiciel reste sur cet ordinateur. SentrIA ne le voit jamais.", "Your software password stays on this computer. SentrIA never sees it."),
    "tagline": ("Le stock de pharmacie,\nenvoyé tout seul.", "Pharmacy stock,\nsent by itself."),
    "code_l": ("Code de connexion", "Pairing code"),
    "code_hint": ("Il marche une fois, pendant 30 minutes.", "Works once, for 30 minutes."),
    "email_l": ("Email", "Email"),
    "password_l": ("Mot de passe", "Password"),
    "pin_l": ("Code PIN", "PIN code"),
    "step_code": ("Code", "Code"),
    "step_email": ("Email", "Email"),
    "step_password": ("Mot de passe", "Password"),
    "step_pin": ("PIN", "PIN"),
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


def rounded(canvas, x1, y1, x2, y2, r, **kw):
    """A flat rounded rectangle (Tk has none): a polygon with true quarter-circle corners."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = []

    for cx, cy, start in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for i in range(0, 91, 10):
            a = math.radians(start + i)
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]

    return canvas.create_polygon(pts, **kw)


def draw_mark(canvas, x, y, size, tile="#151515"):
    """The SentrIA mark (ink tile, lime dome, white bowl) at x, y, drawn with flat shapes."""
    k = size / 1024.0
    rounded(canvas, x, y, x + size, y + size, 230 * k, fill=tile, outline="")
    canvas.create_arc(x + 218 * k, y + 257 * k, x + 620 * k, y + 659 * k, start=0, extent=180, fill=LIME, outline=LIME)
    canvas.create_rectangle(x + 218 * k, y + 458 * k, x + 620 * k, y + 494 * k, fill=LIME, outline=LIME)
    rounded(canvas, x + 218 * k, y + 458 * k, x + 290 * k, y + 566 * k, 36 * k, fill=LIME, outline="")
    canvas.create_arc(x + 404 * k, y + 365 * k, x + 806 * k, y + 767 * k, start=180, extent=180, fill="#ffffff", outline="#ffffff")
    canvas.create_rectangle(x + 404 * k, y + 530 * k, x + 806 * k, y + 566 * k, fill="#ffffff", outline="#ffffff")
    rounded(canvas, x + 734 * k, y + 458 * k, x + 806 * k, y + 566 * k, 36 * k, fill="#ffffff", outline="")


def run():
    import tkinter as tk  # noqa: PLC0415

    fr = french()
    t = lambda key, **kw: TEXT[key][0 if fr else 1].format(**kw)
    flow = Flow(onboard.paired())
    root = tk.Tk()
    root.title(f"{t('title')} {VERSION}")
    root.configure(bg=PAPER)
    root.geometry(f"{WIN_W}x{WIN_H}")
    root.resizable(False, False)
    side = tk.Canvas(root, width=SIDE_W, height=WIN_H, bg=INK, highlightthickness=0)
    side.pack(side="left", fill="y")
    body = tk.Frame(root, bg=PAPER, padx=34, pady=30)
    body.pack(side="left", fill="both", expand=True)
    typed = {"code": tk.StringVar(), "email": tk.StringVar(), "password": tk.StringVar(), "pin": tk.StringVar()}
    state = {"entry": None, "next": None, "anim": None}

    def draw_side(current, total, questions):
        """Ink panel: the mark, the name, and the questions with the current one in lime."""
        side.delete("all")
        draw_mark(side, 24, 24, 34)
        side.create_text(24, 76, text=t("title"), font=(FONT, 13, "bold"), fill="#ffffff", anchor="w")
        side.create_text(24, 100, text=t("tagline"), font=(FONT, 9), fill=SOFT, anchor="nw")

        for i, q in enumerate(questions):
            y = WIN_H - 40 - 26 * (len(questions) - 1 - i)
            on, done = i + 1 == current, current and i + 1 < current

            if on:
                side.create_oval(24, y - 4, 32, y + 4, fill=LIME, outline=LIME)
            elif done:
                side.create_oval(24, y - 4, 32, y + 4, fill=DONE, outline=DONE)
            else:
                side.create_oval(24, y - 4, 32, y + 4, fill=INK, outline="#4a4d42", width=1)

            side.create_text(42, y, text=t(f"step_{q}"), anchor="w", font=(FONT, 10, "bold" if on else "normal"), fill="#ffffff" if on else (DONE if done else "#6b6e62"))

    def label(text, size=12, bold=False, color=INK, pad=(0, 12), wrap=310):
        tk.Label(body, text=text, font=(FONT, size, "bold" if bold else "normal"), fg=color, bg=PAPER, wraplength=wrap, justify="left", anchor="w").pack(fill="x", pady=pad)

    def pill(parent, text, command, main=True, enabled=True):
        """A rounded button on a canvas. Lime pill for the main action, plain text for Back."""
        font = (FONT, 10, "bold")
        w = max(88 if main else 70, len(text) * 8 + 40)
        c = tk.Canvas(parent, width=w + 8, height=40, bg=PAPER, highlightthickness=0, cursor="hand2" if enabled else "arrow")

        def paint(hover=False, on=enabled):
            c.delete("all")

            if main:
                rounded(c, 4, 2, w + 4, 38, 18, fill=("#e6ff7a" if hover and on else LIME) if on else "#e8e5d6", outline="")

            c.create_text((w + 8) / 2, 20, text=text, font=font, fill=INK if on and main else (MUTED if on else FAINT))

        paint()
        c.paint = paint
        c.enabled = enabled
        c.bind("<Enter>", lambda _e: c.enabled and paint(True))
        c.bind("<Leave>", lambda _e: paint(False, c.enabled))
        c.bind("<Button-1>", lambda _e: c.enabled and command())
        return c

    def set_enabled(c, on):
        c.enabled = on
        c.configure(cursor="hand2" if on else "arrow")
        c.paint(False, on)

    def field(step, show=""):
        """A rounded input: an Entry with no border on a canvas that draws the outline and the lime focus ring."""
        host = tk.Canvas(body, height=46, bg=PAPER, highlightthickness=0)
        host.pack(fill="x", pady=(7, 0))
        entry = tk.Entry(host, textvariable=typed[step], font=("Consolas" if step == "code" else FONT, 13 if step == "code" else 11), show=show, relief="flat", bd=0, highlightthickness=0, bg="#ffffff", fg=INK, insertbackground=INK)
        win = host.create_window(16, 23, window=entry, anchor="w")

        def paint(_e=None, focus=True):
            w = host.winfo_width()
            host.delete("shape")

            if focus:
                rounded(host, 1, 1, w - 1, 45, 12, fill="#eaffa0", outline="", tags="shape")

            rounded(host, 3, 3, w - 3, 43, 10, fill="#ffffff", outline=INK if focus else LINE, width=1, tags="shape")
            host.tag_lower("shape")
            host.itemconfigure(win, width=max(40, w - 90 if show else w - 34))

        host.bind("<Configure>", paint)
        entry.bind("<FocusIn>", lambda _e: paint(focus=True))
        entry.bind("<FocusOut>", lambda _e: paint(focus=False))
        return host, entry

    def draw():
        if state["anim"]:
            root.after_cancel(state["anim"])
            state["anim"] = None

        state["next"] = None

        for child in body.winfo_children():
            child.destroy()

        step = flow.step
        bar = flow.progress()
        questions = [q for q in ("code", "email", "password", "pin") if not (q == "code" and flow.paired)]
        draw_side(bar[0] if bar else (len(questions) if step in ("working", "result") else 0), len(questions), questions)

        if step == "welcome":
            label(t("welcome_h"), 22, True, pad=(26, 10))
            label(t("welcome_p"), 11, False, MUTED, (0, 14))
            label(t("welcome_note"), 9, False, FAINT, (0, 0))
            pill(body, t("start"), advance).pack(side="bottom", anchor="e")
        elif step in ("code", "email", "password", "pin"):
            label(t(f"{step}_h"), 20, True, pad=(0, 4))
            label(t(f"{step}_p"), 10, False, MUTED, (0, 14))
            label(t(f"{step}_l"), 9, True, pad=(0, 0))
            hidden = step in ("password", "pin")
            host, entry = field(step, "•" if hidden else "")
            entry.focus_set()
            entry.bind("<Return>", lambda _e: advance())
            state["entry"] = entry
            typed[step].trace_add("write", lambda *_: changed(step))

            if hidden:
                shown = {"on": False}
                toggle = tk.Label(host, text=t("show"), font=(FONT, 9), fg=MUTED, bg="#ffffff", cursor="hand2")
                host.create_window(0, 23, window=toggle, anchor="e", tags="toggle")
                host.bind("<Configure>", lambda e: (host.coords("toggle", e.width - 18, 23)), add="+")
                toggle.bind("<Button-1>", lambda _e: (shown.update(on=not shown["on"]), entry.configure(show="" if shown["on"] else "•")))

            if step == "code":
                label(t("code_hint"), 9, False, FAINT, (8, 0))

            row = tk.Frame(body, bg=PAPER)
            row.pack(side="bottom", fill="x")
            pill(row, t("back"), go_back, main=False).pack(side="left")
            state["next"] = pill(row, t("connect") if step == "pin" else t("next"), advance, True, flow.can_next())
            state["next"].pack(side="right")
        elif step == "working":
            label(t("working_h"), 20, True, pad=(26, 6))
            label(t("working_p"), 10, False, MUTED, (0, 18))
            track = tk.Canvas(body, height=6, bg=PAPER, highlightthickness=0)
            track.pack(fill="x")
            motion = {"x": 0}

            def tick():
                w = track.winfo_width()
                track.delete("all")
                rounded(track, 0, 1, w, 5, 2, fill="#e8e5d6", outline="")
                x = motion["x"] % (w + 90) - 90
                rounded(track, max(0, x), 1, min(w, x + 90), 5, 2, fill=INK, outline="") if x + 90 > 0 else None
                motion["x"] += 6
                state["anim"] = root.after(30, tick)

            tick()
        else:
            ok = flow.succeeded()
            label(t("ok_h" if ok else "bad_h"), 20, True, pad=(26, 6))
            line = tk.Frame(body, bg=PAPER)
            line.pack(fill="x", pady=(10, 0))
            mark = tk.Canvas(line, width=18, height=18, bg=PAPER, highlightthickness=0)
            mark.pack(side="left", anchor="n", pady=2)
            mark.create_oval(1, 1, 17, 17, fill=GOOD if ok else BAD, outline="")
            mark.create_line(5, 9, 8, 12, 13, 6, fill="#ffffff", width=2) if ok else (mark.create_line(9, 5, 9, 10, fill="#ffffff", width=2), mark.create_line(9, 13, 9, 13, fill="#ffffff", width=2))
            tk.Label(line, text=onboard.words(flow.result, fr), font=(FONT, 10), fg="#2b2d24", bg=PAPER, wraplength=270, justify="left", anchor="w").pack(side="left", padx=(10, 0))

            if not ok and flow.detail:
                label(flow.detail, 8, False, FAINT, (14, 0))

            pill(body, t("close") if ok else t("fix"), root.destroy if ok else fix).pack(side="bottom", anchor="e")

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
            set_enabled(state["next"], flow.can_next())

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
