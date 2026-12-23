# SentrIA Connector

This public repository holds only the Connector program and its Windows download. It contains no keys or passwords: the pharmacy software's login is typed on the pharmacy computer and never leaves it.

A small program for the pharmacy computer. It sends the pharmacy software's stock list to SentrIA by itself, so nobody uploads a file by hand. Standard library only.

## Three ways to get the list
- **Watch a folder.** The pharmacy software saves or prints its stock list (CSV, Excel, PDF or photo) into one folder, by its own scheduler or by a person. The Connector sends each new file once.
- **Download it for me.** A recipe signs in to the software's web page and saves the stock list. The password stays on this computer, stored with Windows data protection, and is only ever typed into the recipe's own address.
- **Show it once.** For any other software that opens in a browser: a person signs in and exports the stock list one time, the Connector repeats the same clicks alone, then every day. The clicks and the login stay on this computer. When the software changes its screens or its password, the Connector asks to be shown again. It cannot help with programs installed on Windows, or with software that sends a new SMS code at each login.

## One-click program (for pharmacists)
**Download:** [SentriaConnector.exe](https://github.com/namidps4-star/sentria-connector/releases/latest/download/SentriaConnector.exe), built on a Windows machine by `.github/workflows/connector-windows.yml` and published to the latest release. Double-click: one window asks for the code from SentrIA and the software's email and password, tries one download, then keeps itself running at every Windows log-in. It uses the Microsoft Edge that Windows already has. A wrong password keeps the pairing, so the person corrects it and presses again with no new code.

Built from `run_gui.py`. The SentrIA address it uses is `DEFAULT_SERVER` in `sentria_connector/onboard.py` (or `SENTRIA_API` when building): set it to the production API before a release. Not yet signed, so Windows may show an "unknown publisher" warning.

## Set up by hand (on the pharmacy computer, for developers)
1. In SentrIA, Sites, Connect, Connector: "Add a connector". It shows a code like `K7F2-9QXM`, good for one use and 30 minutes.
2. `python -m sentria_connector pair K7F2-9QXM --server https://<your SentrIA API address>`
3. Either `python -m sentria_connector set-folder C:\Stock` or `python -m sentria_connector set-login --recipe meditect`
4. `python -m sentria_connector once` to test, then `python -m sentria_connector run` to keep it going (a Windows scheduled task at log-in, or the packaged program's startup entry).

Run `python -m sentria_connector status` to see the last result.

## What SentrIA sees
The stock list, and a sign of life with the computer name. Never the software's password or user name. If sign-in fails, the Connector tells SentrIA only "login_failed", tries once that day, and SentrIA mails the pharmacy.

## Placeholders, not finished
- `recipes/meditect.json`: built from real Meditect screens (login: Email, Mot de passe, Me connecter; stock: Stock, Exporter, Exporter en CSV). The sequence works on a mock page with the same labels. It has never run on a real account or a real pharmacy computer.
- The download mode needs `pip install playwright` and `playwright install chromium` on the pharmacy computer. Folder mode needs nothing.
- The Windows package is built by GitHub Actions and only started once there (`--selftest`). It was developed on Linux: the window (`gui.py`), Windows data protection, the start-up entry and Edge have never run on a real Windows PC. The tests run the whole flow against SentrIA's own API with a fake browser.
- Windows DPAPI storage is written but could not run on Linux. On other systems the secrets sit in a file only the current user can read.
