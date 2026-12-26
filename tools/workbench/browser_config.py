"""Use Playwright's pinned Chromium on Linux and installed Edge on Windows."""

import os
import sys


def launch(playwright):
    channel = "msedge" if sys.platform == "win32" else None
    return playwright.chromium.launch(
        channel=os.getenv("OEAL_BROWSER_CHANNEL", channel), headless=True
    )
