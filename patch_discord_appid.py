#!/usr/bin/env python3
"""Replaces upstream ARMSX2's Discord Application ID with Armsx2-Reliquary's Application ID (1588339412306239580)."""
from pathlib import Path

OLD_APP_ID = "1531447040435814411"
NEW_APP_ID = "1588339412306239580"

ANDROID_DIR = Path("src/platforms/android")
patched = 0

for ext in ("*.kts", "*.kt", "*.cpp", "*.h", "*.xml"):
    for f in ANDROID_DIR.rglob(ext):
        try:
            code = f.read_text(encoding="utf-8")
        except Exception:
            continue
        if OLD_APP_ID in code:
            f.write_text(code.replace(OLD_APP_ID, NEW_APP_ID), encoding="utf-8")
            print(f"[DiscordAppID] Updated {f} -> {NEW_APP_ID}")
            patched += 1

print(f"[DiscordAppID] Total files updated: {patched}")
