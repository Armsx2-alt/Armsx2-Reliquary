#!/usr/bin/env python3
"""Don't crash on resume when All files access has not been granted yet."""
import re
from pathlib import Path

p = Path("src/platforms/android/app/src/main/java/com/armsx2/Main.kt")
code = p.read_text(encoding="utf-8")
code, n = re.subn(r"(?m)^([ \t]*)ensureDev9ToggleButton\(\)[ \t]*$",
                  r"\1runCatching { ensureDev9ToggleButton() }", code)
if n == 0:
    raise SystemExit("ensureDev9ToggleButton() call not found")
p.write_text(code, encoding="utf-8")
print(f"Guarded {n} call(s)")
