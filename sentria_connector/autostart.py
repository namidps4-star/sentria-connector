"""Keeps the Connector running: starts it at every Windows log-in and once now, in the background.

Only one copy runs at a time (a local port is the lock). On other systems register() does nothing and returns False.
"""
import os
import socket
import subprocess
import sys
import time

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "SentriaConnector"
LOCK_PORT = 47653


def command():
    """How to start the background copy: the packaged program itself, or Python running this package."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--background"]

    return [sys.executable, "-m", "sentria_connector", "run"]


def register():
    if sys.platform != "win32":
        return False

    import winreg  # noqa: PLC0415  only exists on Windows

    line = " ".join(f'"{part}"' if " " in part else part for part in command())

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, line)

    return True


def unregister():
    if sys.platform != "win32":
        return False

    import winreg  # noqa: PLC0415

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, NAME)
    except OSError:
        return False

    return True


def start(line):
    """Starts a copy with no window, that lives on after this one closes.

    The packaged program unpacks itself into a temporary folder and deletes it when it closes. A copy it starts
    borrows that folder unless told to unpack its own, so closing the setup window took the recipe away."""
    flags = 0

    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW

    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen(line, creationflags=flags, close_fds=True, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # nosec B603


def launch_background():
    """Starts the background copy. False when one is already running."""
    if running():
        return False

    start(command())
    return True


def stop_others():
    """Closes the other copies of the packaged program (a second download is named "SentriaConnector (1).exe")."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return

    # The packaged program is two processes, a small starter and this one: spare both.
    spare = [part for pid in (os.getpid(), os.getppid()) for part in ("/FI", f"PID ne {pid}")]
    subprocess.run(["taskkill", "/F", *spare, "/IM", "SentriaConnector*"], creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, check=False)  # nosec B603 B607


def take_over():
    """This copy becomes the one that runs, now and at every log-in. True when a background copy was started."""
    stop_others()
    register()

    for _ in range(20):
        if launch_background():
            return True
        time.sleep(0.5)

    return False


def running():
    probe = socket.socket()

    try:
        probe.bind(("127.0.0.1", LOCK_PORT))
        return False
    except OSError:
        return True
    finally:
        probe.close()


def take_lock():
    """The open socket that marks this copy as the one running, or None when another copy holds it. Keep it alive."""
    held = socket.socket()

    try:
        held.bind(("127.0.0.1", LOCK_PORT))
        held.listen(1)
        return held
    except OSError:
        held.close()
        return None
