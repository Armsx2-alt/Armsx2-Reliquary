#!/usr/bin/env python3
"""
Replaces upstream ARMSX2's Discord Application ID with 1588339412306239580
and ensures Gradle + CMake locate DISCORD_SDK_DIR and link discord_partner_sdk.
"""
import os
from pathlib import Path

OLD_APP_ID = "1531447040435814411"
NEW_APP_ID = "1588339412306239580"

ANDROID_DIR = Path("src/platforms/android")
SDK_DIR = Path("discord-sdk").resolve()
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

# Also write DISCORD_SDK_DIR into local.properties & gradle.properties so Gradle + CMake always find it
if SDK_DIR.exists():
    for prop_name in ("local.properties", "gradle.properties"):
        prop_file = ANDROID_DIR / prop_name
        existing = prop_file.read_text(encoding="utf-8") if prop_file.exists() else ""
        if "DISCORD_SDK_DIR" not in existing:
            prop_file.write_text(
                existing.rstrip() + f"\nDISCORD_SDK_DIR={SDK_DIR}\narmsx2.discordSdkDir={SDK_DIR}\n",
                encoding="utf-8",
            )
            print(f"[DiscordSDK] Wrote DISCORD_SDK_DIR={SDK_DIR} to {prop_file}")

    # Log any DISCORD references in build.gradle.kts & CMakeLists.txt for exact verification
    for cfg in (ANDROID_DIR / "app/build.gradle.kts", ANDROID_DIR / "app/src/main/cpp/CMakeLists.txt"):
        if cfg.exists():
            lines = [l for l in cfg.read_text(encoding="utf-8").splitlines() if "DISCORD" in l.upper()]
            print(f"[DiscordSDK] {cfg.name} Discord rules: {lines}")

print(f"[DiscordAppID] Total files updated: {patched}")
