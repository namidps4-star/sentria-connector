"""The setup wizard's steps, with no window code, so they are tested.

welcome -> code -> email -> password -> pin -> working -> result. One question per screen. A computer that is
already paired (a wrong password earlier) skips the code, because a code works only once.
"""
import re

ORDER = ("welcome", "code", "email", "password", "pin", "working", "result")
QUESTIONS = ("code", "email", "password", "pin")
CODE_LENGTH = 8


def clean_code(text):
    """What the person typed, as XXXX-XXXX: capitals, no spaces or dashes, at most 8 characters."""
    letters = re.sub(r"[^A-Z0-9]", "", str(text).upper())[:CODE_LENGTH]

    return letters if len(letters) <= 4 else letters[:4] + "-" + letters[4:]


class Flow:
    def __init__(self, paired=False):
        self.paired = paired
        self.step = "welcome"
        self.code = ""
        self.user = ""
        self.password = ""
        self.pin = ""
        self.result = None
        self.detail = ""
        self.changing = False

    def steps(self):
        return [s for s in ORDER if not (s == "code" and self.paired)]

    def questions(self):
        """Another account needs only its code: the software login is already on this computer."""
        return ["code"] if self.changing else [q for q in QUESTIONS if not (q == "code" and self.paired)]

    def change(self):
        """The "Change account" button."""
        self.changing, self.code, self.step = True, "", "code"
        return self.step

    def progress(self):
        """(this question, how many questions) for the 'Step 2 of 3' line, or None off the question screens."""
        questions = self.questions()

        return (questions.index(self.step) + 1, len(questions)) if self.step in questions else None

    def can_next(self):
        if self.step == "code":
            return len(self.code) == CODE_LENGTH + 1
        if self.step == "email":
            return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", self.user.strip()))
        if self.step == "password":
            return bool(self.password)
        if self.step == "pin":
            return self.pin.isdigit() and 3 <= len(self.pin) <= 12

        return self.step == "welcome"

    def next(self):
        if not self.can_next():
            return self.step

        if self.changing:
            self.step = "working"
            return self.step

        order = self.steps()
        self.step = "working" if self.step == "pin" else order[order.index(self.step) + 1]
        return self.step

    def back(self):
        if self.changing:
            self.changing, self.step = False, "welcome"
            return self.step

        order = self.steps()

        if self.step in ("code", "email", "password", "pin"):
            self.step = order[order.index(self.step) - 1]

        return self.step

    def set_code(self, text):
        self.code = clean_code(text)
        return self.code

    def finish(self, key, detail=""):
        """The result of onboard.connect. A wrong password keeps the pairing, so the code step is skipped next time."""
        self.result = key
        self.detail = detail
        self.step = "result"

        if self.changing and key in ("bad_code", "need_code", "not_changed"):
            return  # the computer is still connected as before

        if self.changing or key not in ("bad_code", "need_code", "need_login", "server_unreachable", "key_removed"):
            self.paired, self.code = True, ""  # a code works once
        elif key == "key_removed":
            self.paired, self.code = False, ""

        self.changing = False

    def succeeded(self):
        return self.result in ("done", "nothing_new")

    def fix(self):
        """Where the 'Correct it' button goes after a problem."""
        if self.changing:
            self.step, self.result = "code", None
            return self.step

        self.step = {"bad_code": "code", "need_code": "code", "key_removed": "code", "login_failed": "email", "need_login": "email"}.get(self.result, "password")
        self.result = None
        return self.step
