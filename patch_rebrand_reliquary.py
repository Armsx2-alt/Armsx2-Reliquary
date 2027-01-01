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

# --- Redirect Website, Reports (GitHub Issues), and Discord links to Armsx2-Reliquary ---
from pathlib import Path
import re

SRC_ANDROID = Path("src/platforms/android/app/src/main")

REPO_URL = "https://github.com"
RELEASES_URL = "https://github.com"
ISSUES_URL = "https://github.com"

url_hits = 0
for ext in ("*.kt", "*.java", "*.xml", "*.cpp", "*.h"):
    for f in SRC_ANDROID.rglob(ext):
        try:
            text = f.read_text(encoding="utf-8")
        except Exception:
            continue
        orig = text

        # 1. Redirect upstream bug-report / telemetry API endpoints to GitHub Issues
        text = re.sub(
            r'https?://(?:[a-z0-9-]+\.)?armsx2\.net/(?:api|report|bug|crash|upload)[^\s"\'<>]*',
            ISSUES_URL,
            text,
        )

        # 2. Redirect upstream changelog / updates URLs to Reliquary Releases
        text = re.sub(
            r'https?://(?:[a-z0-9-]+\.)?armsx2\.net/(?:updates|changelog|releases)[^\s"\'<>]*',
            RELEASES_URL,
            text,
        )

        # 3. Redirect upstream Discord invite links & main website URLs to Reliquary GitHub
        text = re.sub(
            r'https?://(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[A-Za-z0-9_-]+',
            REPO_URL,
            text,
        )
        text = re.sub(
            r'https?://(?:www\.)?armsx2\.net/?',
            REPO_URL,
            text,
        )

        # 4. Ensure any remaining ARMSX2 GitHub URLs point to Armsx2-alt/Armsx2-Reliquary
        text = re.sub(
            r'https?://github\.com/ARMSX2/ARMSX2(?:/issues)?[^\s"\'<>]*',
            lambda m: ISSUES_URL if "/issues" in m.group(0).lower() else REPO_URL,
            text,
            flags=re.IGNORECASE,
        )

        if text != orig:
            f.write_text(text, encoding="utf-8")
            print(f"[RebrandURLs] Updated URLs in {f}")
            url_hits += 1

print(f"[RebrandURLs] Total files updated: {url_hits}")

