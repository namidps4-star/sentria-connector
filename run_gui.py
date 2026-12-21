"""The file the Windows build starts from (PyInstaller)."""
import sys

from sentria_connector.app import main

sys.exit(main())
