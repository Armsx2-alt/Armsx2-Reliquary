#!/usr/bin/env python3
"""Rebrands user-facing ARMSX2 names to Armsx2-Reliquary while preserving [Bench], package IDs, and paths."""
import re
from pathlib import Path

ANDROID_DIR = Path("src/platforms/android")
NEW_NAME = "Armsx2-Reliquary"
patched_files = 0

# 1. Update XML string resources (turns "ARMSX2 [Bench]" into "Armsx2-Reliquary [Bench]")
for xml in ANDROID_DIR.rglob("*.xml"):
    try:
        code = xml.read_text(encoding="utf-8")
    except Exception:
        continue

    orig = code
    code = re.sub(
        r'(>[^<]*?)\bARMSX2\b([^<]*?<)',
        rf'\g<1>{NEW_NAME}\g<2>',
        code,
    )

    if code != orig:
        xml.write_text(code, encoding="utf-8")
        print(f"[Rebrand] Updated XML {xml}")
        patched_files += 1

# 2. Update Kotlin UI strings (skipping imports, package declarations, paths, URLs, and driver names)
for kt in ANDROID_DIR.rglob("*.kt"):
    try:
        lines = kt.read_text(encoding="utf-8").splitlines()
    except Exception:
        continue

    changed = False
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if (
            stripped.startswith(("package ", "import "))
            or "com.armsx2" in line
            or "/storage/" in line
            or "turnip" in line.lower()
            or "github.com" in line.lower()
            or "Copyright" in line
        ):

            new_lines.append(line)
            continue

        updated = re.sub(r'("[^"]*?)\bARMSX2\b([^"]*?")', rf'\g<1>{NEW_NAME}\g<2>', line)
        if updated != line:
            changed = True
        new_lines.append(updated)

    if changed:
        kt.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        print(f"[Rebrand] Updated Kotlin {kt}")
        patched_files += 1

print(f"[Rebrand] Total files updated: {patched_files}")
