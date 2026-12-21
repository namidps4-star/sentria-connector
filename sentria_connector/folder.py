"""Watch a folder the pharmacy software saves its stock list into."""
import hashlib
import os

EXTENSIONS = (".csv", ".xlsx", ".pdf", ".png", ".jpg", ".jpeg")
SETTLE_SECONDS = 5


def digest(path):
    sha = hashlib.sha256()

    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)

    return sha.hexdigest()


def newest_unsent(folder, sent, now):
    """(path, "ready") for the newest list not sent yet, (None, "wait") while it is still being written,
    (None, "none") when there is nothing new, (None, "missing") when the folder is not there."""
    if not os.path.isdir(folder):
        return None, "missing"

    files = []

    for name in os.listdir(folder):
        path = os.path.join(folder, name)

        if name.startswith(("~", ".")) or not name.lower().endswith(EXTENSIONS) or not os.path.isfile(path):
            continue

        files.append((os.path.getmtime(path), path))

    for mtime, path in sorted(files, reverse=True):
        if digest(path) in sent:
            return None, "none"

        if now - mtime < SETTLE_SECONDS:
            return None, "wait"

        return path, "ready"

    return None, "none"
