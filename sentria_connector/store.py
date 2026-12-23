"""Where the Connector keeps its settings, its progress and its secrets, on this computer only.

Secrets (SentrIA's key, the pharmacy software's login) go to the Windows data
protection API (DPAPI: readable only by this Windows user on this computer).
On other systems they go to a file only the current user can read; that is
weaker, so a Windows PC is the supported place for the software login.
"""
import base64
import json
import os
import sys
import tempfile

DIR_ENV = "SENTRIA_CONNECTOR_DIR"


def state_dir():
    base = os.environ.get(DIR_ENV)

    if not base:
        root = os.environ.get("APPDATA") if sys.platform == "win32" else os.path.expanduser("~/.config")
        base = os.path.join(root or os.path.expanduser("~"), "SentriaConnector")

    os.makedirs(base, exist_ok=True)

    try:
        os.chmod(base, 0o700)
    except OSError:
        pass

    return base


def _path(name):
    return os.path.join(state_dir(), name)


def read_json(name, default):
    try:
        with open(_path(name), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def write_json(name, data, private=False):
    """Written whole or not at all, so a power cut never leaves half a file."""
    handle, temp = tempfile.mkstemp(dir=state_dir(), suffix=".tmp")

    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2, sort_keys=True)

    if private:
        try:
            os.chmod(temp, 0o600)
        except OSError:
            pass

    os.replace(temp, _path(name))


def remove(name):
    try:
        os.remove(_path(name))
    except FileNotFoundError:
        pass


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    source = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    target = Blob()
    call = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData

    if not call(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise OSError("the secret could not be protected or read")

    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(target.pbData)


def put_secret(name, value):
    secrets = read_json("secrets.json", {})
    raw = str(value).encode("utf-8")
    secrets[name] = base64.b64encode(_dpapi(raw, True) if sys.platform == "win32" else raw).decode()
    write_json("secrets.json", secrets, private=True)


def get_secret(name):
    stored = read_json("secrets.json", {}).get(name)

    if not stored:
        return ""

    raw = base64.b64decode(stored)
    return (_dpapi(raw, False) if sys.platform == "win32" else raw).decode("utf-8")


def forget_secret(name):
    secrets = read_json("secrets.json", {})
    secrets.pop(name, None)
    write_json("secrets.json", secrets, private=True)
