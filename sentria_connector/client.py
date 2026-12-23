"""Talks to SentrIA. Only this file touches the network."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

from . import VERSION

TIMEOUT = 60
# A stock list is read and checked on SentrIA before it answers, which can take minutes for a whole pharmacy.
FEED_TIMEOUT = 600


class Reply:
    def __init__(self, status, body):
        self.status = status
        self.body = body if isinstance(body, dict) else {}

    @property
    def ok(self):
        return 200 <= self.status < 300 and self.body.get("success", True) is not False

    @property
    def code(self):
        return str(self.body.get("error_code") or "")

    @property
    def message(self):
        return str(self.body.get("message") or "")


def urllib_transport(method, url, headers, body):
    request = urllib.request.Request(url, data=body, headers=headers, method=method)

    try:
        with urllib.request.urlopen(request, timeout=FEED_TIMEOUT if url.rstrip('/').endswith('/feed') else TIMEOUT) as response:  # nosec B310  https checked in Client
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        why = getattr(error, "reason", None) or error
        return 0, json.dumps({"message": f"{type(error).__name__}: {why}"[:150]}).encode()


def multipart(path):
    boundary = uuid.uuid4().hex
    name = os.path.basename(path).replace('"', "").replace("\r", "").replace("\n", "")

    with open(path, "rb") as handle:
        data = handle.read()

    head = f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
    return boundary, head.encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode()


class Client:
    def __init__(self, server, key="", transport=None):
        parts = urllib.parse.urlparse(server)
        local = parts.hostname in ("127.0.0.1", "localhost")

        if not (parts.scheme == "https" or (parts.scheme == "http" and local)) or not parts.hostname:
            raise ValueError("the SentrIA address must start with https://")

        self.server = server.rstrip("/")
        self.key = key
        self.transport = transport or urllib_transport

    def _call(self, method, path, body=None, content_type="application/json", auth=True):
        headers = {"User-Agent": f"sentria-connector/{VERSION}", "Content-Type": content_type}

        if auth and self.key:
            headers["Authorization"] = f"Bearer {self.key}"

        status, raw = self.transport(method, self.server + path, headers, body)

        try:
            return Reply(status, json.loads(raw.decode("utf-8")) if raw else {})
        except ValueError:
            return Reply(status, {})

    def pair(self, code, computer_name=""):
        reply = self._call("POST", "/connections/pair", json.dumps({"code": code, "computer_name": computer_name}).encode(), auth=False)

        if reply.ok:
            self.key = str(reply.body.get("key") or "")

        return reply

    def me(self, who=False):
        return self._call("GET", "/connections/me" + ("?who=true" if who else ""))

    def leave(self):
        """Tell SentrIA this computer no longer sends with this key."""
        return self._call("POST", "/connections/leave", b"{}")

    def report(self, problem, computer_name="", asked=""):
        """`asked`: the request ("Get new list") this answers, so the person waiting sees why nothing came."""
        body = {"problem": problem, "computer_name": computer_name, **({"asked": asked} if asked else {})}
        return self._call("POST", "/connections/report", json.dumps(body).encode())

    def send(self, path):
        boundary, body = multipart(path)
        return self._call("POST", "/feed", body, content_type=f"multipart/form-data; boundary={boundary}")
