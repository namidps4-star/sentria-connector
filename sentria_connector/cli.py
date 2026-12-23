"""The commands: pair, choose where the list comes from, run."""
import argparse
import getpass
import os
import sys
import time

from . import VERSION, onboard, runner, store

WORDS = {
    "sent": "Sent. SentrIA has the new stock list.",
    "nothing_new": "Nothing new to send.",
    "wait": "A file is still being saved. Trying again soon.",
    "not_set_up": "Not set up yet. Run: pair CODE",
    "key_removed": "SentrIA no longer accepts this computer. Make a new connection in SentrIA and pair again.",
    "server_unreachable": "Could not reach SentrIA. Will try again.",
    "login_failed": "Could not sign in to the pharmacy software. The password may have changed: run set-login.",
    "export_failed": "Signed in, but could not save the stock list.",
    "show_again": "The software's screens changed. Open the Connector window and show the export again.",
    "site_unreachable": "The pharmacy software's website did not open. Will try again.",
    "folder_missing": "The watched folder was not found.",
    "browser_missing": "The browser part is not installed on this computer.",
}


def say(text):
    print(text)


def cmd_pair(args):
    server = args.server or runner.settings().get("server") or os.environ.get("SENTRIA_API", "")
    result = onboard.pair(args.code, server)

    if result != "paired":
        say(onboard.words(result, french=False))
        return 1

    say("Paired. Next: set-folder PATH  (or set-login, for the automatic download).")
    return 0


def cmd_set_folder(args):
    config = runner.settings()
    config.update({"mode": "folder", "folder": os.path.abspath(args.path)})
    store.write_json("config.json", config)
    say(f"Watching {config['folder']}. Save the stock list there from your pharmacy software.")
    return 0


def cmd_set_login(args):
    config = runner.settings()
    config.update({"mode": "recipe", "recipe": args.recipe})
    store.write_json("config.json", config)
    store.put_secret(runner.USER_SECRET, input("Pharmacy software user name: ").strip())
    store.put_secret(runner.LOGIN_SECRET, getpass.getpass("Pharmacy software password (stays on this computer): "))
    say("Saved on this computer only, protected for this Windows user. SentrIA never receives it.")
    return 0


def cmd_once(args):
    status = runner.run_once()
    say(WORDS.get(status, f"Result: {status}"))
    return 0 if status in ("sent", "nothing_new") else 1


def cmd_run(args):
    say(f"SentrIA Connector {VERSION} running. Close this window to stop.")

    while True:
        status = runner.tick()

        if status not in ("not_due", "nothing_new", "sent"):
            say(WORDS.get(status, f"Result: {status}"))

        if status == "key_removed":
            return 1

        time.sleep(args.every)


def cmd_status(args):
    config, state = runner.settings(), runner.progress()
    say(f"Mode: {config.get('mode') or 'not chosen'}")
    say(f"Last sent day: {state.get('last_run_day') or 'never'}")
    say(f"Last problem: {state.get('last_problem') or 'none'}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sentria-connector")
    sub = parser.add_subparsers(dest="command", required=True)
    pair = sub.add_parser("pair", help="connect this computer with the code shown in SentrIA")
    pair.add_argument("code")
    pair.add_argument("--server", help="the SentrIA address, https://...")
    pair.set_defaults(go=cmd_pair)
    folder = sub.add_parser("set-folder", help="watch a folder your software saves its stock list into")
    folder.add_argument("path")
    folder.set_defaults(go=cmd_set_folder)
    login = sub.add_parser("set-login", help="let the Connector download the list itself")
    login.add_argument("--recipe", default="meditect")
    login.set_defaults(go=cmd_set_login)
    sub.add_parser("once", help="send the latest list now").set_defaults(go=cmd_once)
    loop = sub.add_parser("run", help="keep running")
    loop.add_argument("--every", type=int, default=60)
    loop.set_defaults(go=cmd_run)
    sub.add_parser("status").set_defaults(go=cmd_status)
    args = parser.parse_args(argv)
    return args.go(args)


if __name__ == "__main__":
    sys.exit(main())
