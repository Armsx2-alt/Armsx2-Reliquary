#!/usr/bin/env python3
"""Redirects the built-in Android app updater from ARMSX2/ARMSX2 to Armsx2-alt/Armsx2-Reliquary."""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main")
patched_files = 0

for src_file in list(JAVA.rglob("*.kt")) + list(JAVA.rglob("*.java")):
    code = src_file.read_text(encoding="utf-8")
    orig = code

    # Target files that query GitHub releases or check for app updates
    if "releases" in code.lower() or "update" in src_file.name.lower() or "https://github.com" in code:
        code = code.replace(
            "https://github.com",
            "https://github.com",
        )
        code = code.replace(
            "https://github.com",
            "https://github.com",
        )
        # Handle split owner/repo constants if defined separately in an updater class
        code = re.sub(
            r'(\b(?:OWNER|REPO_OWNER|GITHUB_OWNER)\s*=\s*)"ARMSX2"',
            r'\g<1>"Armsx2-alt"',
            code,
        )
        code = re.sub(
            r'(\b(?:REPO|REPO_NAME|GITHUB_REPO)\s*=\s*)"ARMSX2"',
            r'\g<1>"Armsx2-Reliquary"',
            code,
        )

    if code != orig:
        src_file.write_text(code, encoding="utf-8")
        print(f"[SelfUpdater] Redirected updater in {src_file}")
        patched_files += 1

print(f"[SelfUpdater] Total files updated: {patched_files}")
if patched_files == 0:
    print("[SelfUpdater] Note: No ARMSX2/ARMSX2 updater URLs matched; check updater class filename in src/platforms/android.")
