"""The packaged program: double-click opens the setup window; the copy started at log-in runs quietly in the background."""
import sys
import time

from . import VERSION, autostart, recipe, runner

LOOP_SECONDS = 60


def selftest():
    """For the build machine: the parts a packaged copy needs are all inside it. 0 when they are."""
    try:
        recipe.load("meditect")
        import playwright.sync_api  # noqa: F401, PLC0415
        import tkinter  # noqa: F401, PLC0415

        return 0
    except Exception:
        return 1


def background():
    held = autostart.take_lock()

    if held is None:
        return 0

    while True:
        try:
            status = runner.tick()
        except Exception:
            status = "error"

        if status == "key_removed":
            return 1

        time.sleep(LOOP_SECONDS)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv

    if "--version" in argv:
        sys.stdout.write(VERSION + "\n")
        return 0

    if "--selftest" in argv:
        return selftest()

    if "--background" in argv:
        return background()

    from . import gui  # noqa: PLC0415  tkinter is only needed for the window

    return gui.run()
