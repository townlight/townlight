# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The stop on the city website connection after a restore.

A restored backup does not know what people took back after it was made. So the
desktop app writes this file at the end of each restore. While the file is there,
nothing goes to the website and nothing comes from it. Only a person removes it.
"""
import os
from pathlib import Path

NAME = "website-paused.json"
PAUSED = ("The website connection is off because a backup was restored on this PC. "
          "A person must check the restored answers and files first. "
          "Then turn the connection on in Records, Settings, Town website.")


class WebsitePausedError(ValueError):
    """The connection is set up, but it waits for a person."""

    def __init__(self):
        super().__init__(PAUSED)


def pause_file():
    """The place of the file, or ``None`` when this program runs without a desktop profile."""
    root = os.environ.get("TOWNLIGHT_PROFILE_ROOT")
    if not root and os.environ.get("TOWNLIGHT_DATA_DIR"):
        root = Path(os.environ["TOWNLIGHT_DATA_DIR"]).parent
    return Path(root) / "config" / NAME if root else None


def refuse_while_paused():
    path = pause_file()
    # An unreadable folder raises OSError: each sender then waits too.
    if path is not None and path.exists():
        raise WebsitePausedError


def resume():
    """Remove the stop. Returns False when there was none."""
    path = pause_file()
    if path is None or not path.exists():
        return False
    path.unlink()
    return True
