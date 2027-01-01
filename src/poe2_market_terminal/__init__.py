"""PoE 2 Market Terminal application package."""

from __future__ import annotations

import json
import sys
from pathlib import Path

__version__ = "0.1.0"

# The Windows release bundle carries its exact version beside the executable.
if getattr(sys, "frozen", False):
    version_file = Path(sys.executable).resolve().parent / "version.json"
    try:
        __version__ = str(json.loads(version_file.read_text(encoding="utf-8"))["version"])
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        pass
