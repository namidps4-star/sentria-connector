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


def selftest_after_close(path, second=False):
    """For the build machine: a copy started by this one must still hold its parts once this one has closed.
    The second copy waits, tests itself and writes the result to `path`."""
    if not second:
        autostart.start([autostart.command()[0], "--selftest-second", path])
        time.sleep(3)
        return 0

    time.sleep(10)

    with open(path, "w", encoding="utf-8") as out:
        out.write(str(selftest()))

    return 0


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

    for flag in ("--selftest-close", "--selftest-second"):
        if flag in argv:
            return selftest_after_close(argv[argv.index(flag) + 1], flag == "--selftest-second")

    if "--background" in argv:
        return background()

    from . import gui  # noqa: PLC0415  tkinter is only needed for the window

    return gui.run()
