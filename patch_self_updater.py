#!/usr/bin/env python3
"""Redirects the built-in Android app updater and repository links from ARMSX2/ARMSX2 to Armsx2-alt/Armsx2-Reliquary."""
import re
from pathlib import Path

ANDROID_DIR = Path("src/platforms/android")
patched_files = 0

for ext in ("*.kt", "*.java", "*.xml", "*.gradle", "*.kts"):
    for src_file in ANDROID_DIR.rglob(ext):
        try:
            code = src_file.read_text(encoding="utf-8")
        except Exception:
            continue

        orig = code

        if "ARMSX2/ARMSX2" in code or "releases" in code.lower() or "update" in src_file.name.lower():
            code = code.replace(
                "https://github.com",
                "https://github.com",
            )
            code = code.replace(
                "https://github.com",
                "https://github.com",
            )
            code = code.replace(
                '"ARMSX2/ARMSX2"',
                '"Armsx2-alt/Armsx2-Reliquary"',
            )
            code = re.sub(
                r'(\b(?:OWNER|REPO_OWNER|GITHUB_OWNER|UPSTREAM_OWNER)\s*=\s*)"ARMSX2"',
                r'\g<1>"Armsx2-alt"',
            )
            code = re.sub(
                r'(\b(?:REPO|REPO_NAME|GITHUB_REPO|UPSTREAM_REPO)\s*=\s*)"ARMSX2"',
                r'\g<1>"Armsx2-Reliquary"',
            )

        if code != orig:
            src_file.write_text(code, encoding="utf-8")
            print(f"[SelfUpdater] Redirected {src_file}")
            patched_files += 1

print(f"[SelfUpdater] Total files updated: {patched_files}")
