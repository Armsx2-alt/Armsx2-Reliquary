#!/usr/bin/env python3
"""Keep the game running when another app covers or takes focus from the emulator."""
from pathlib import Path

p = Path("src/platforms/android/app/src/main/java/com/armsx2/runtime/MainActivityRuntime.kt")
code = p.read_text(encoding="utf-8")

def patch(old, new):
    global code
    if code.count(old) != 1:
        raise SystemExit(f"{p}: expected exactly one match for {old!r}, found {code.count(old)}")
    code = code.replace(old, new)

# onPause: don't open the pause overlay (which pauses the game)
patch("        if (eState.value == EmuState.RUNNING)\n            InGameOverlay.open()\n        // Persist",
      "        // Persist")
# onStop: don't tell the core to park the game
patch("        runCatching { NativeApp.setAppBackgrounded(true) }\n", "")

p.write_text(code, encoding="utf-8")
print("Patched: game keeps running in the background")
