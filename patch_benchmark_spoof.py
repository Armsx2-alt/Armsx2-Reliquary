#!/usr/bin/env python3
"""
patch_benchmark_spoof.py
Spoofs the Android APK applicationId to 3DMark (com.futuremark.dmandroid.application)
so Android/OEM power governors (e.g. Samsung GOS / Snapdragon HAL) unlock sustained
maximum CPU and GPU clocks—the same benchmark trick used in Winlator Ludashi.
"""

import re
import sys
from pathlib import Path

# Common benchmark package IDs recognized by OEM performance governors:
# - 3DMark:   "com.futuremark.dmandroid.application"
# - AnTuTu:   "com.antutu.ABenchMark"
# - Geekbench:"com.primatelabs.geekbench6"
BENCHMARK_PKG = "com.futuremark.dmandroid.application"


def find_app_gradle() -> Path:
    candidates = [
        Path("src/platforms/android/app/build.gradle"),
        Path("src/platforms/android/app/build.gradle.kts"),
        Path("platforms/android/app/build.gradle"),
        Path("platforms/android/app/build.gradle.kts"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("Could not find Android app/build.gradle(.kts)")


def patch_gradle(gradle_path: Path) -> None:
    txt = gradle_path.read_text(encoding="utf-8")

    # Replace only a direct applicationId assignment. Anchoring to the line start
    # avoids matching property keys such as providers.gradleProperty("...applicationId").
    pattern = re.compile(
        r'^(\s*applicationId(?:\s*=\s*|\s+)["\'])([^"\']+)(["\'])',
        flags=re.MULTILINE,
    )
    match = pattern.search(txt)
    if not match:
        print(
            f"[INFO] {gradle_path} uses an indirect or CLI-provided applicationId; "
            "no Gradle source rewrite needed"
        )
        return

    current_pkg = match.group(2)
    if current_pkg == BENCHMARK_PKG:
        print(f"[OK] {gradle_path} already spoofed to {BENCHMARK_PKG}")
        return

    new_txt = pattern.sub(rf"\g<1>{BENCHMARK_PKG}\g<3>", txt, count=1)

    # Also strip any applicationIdSuffix ".mgtest" / ".debug" so the final package name matches cleanly
    new_txt = re.sub(
        r'^\s*applicationIdSuffix\s*=?\s*["\'][^"\']*["\'].*$',
        "// applicationIdSuffix removed for benchmark spoofing",
        new_txt,
        flags=re.MULTILINE,
    )

    gradle_path.write_text(new_txt, encoding="utf-8")
    print(f"[PATCHED] {gradle_path}: {current_pkg} -> {BENCHMARK_PKG}")


def patch_strings_label(gradle_path: Path) -> None:
    # Keep the launcher icon name distinct so you can tell it apart from stock ARMSX2
    res_dir = gradle_path.parent / "src/main/res/values"
    strings_xml = res_dir / "strings.xml"
    if not strings_xml.is_file():
        return

    txt = strings_xml.read_text(encoding="utf-8")
    new_txt, count = re.subn(
        r'(<string\s+name="app_name">)([^<]+)(</string>)',
        r"\g<1>\g<2> [Bench]\g<3>",
        txt,
        count=1,
    )
    if count and "[Bench]" not in txt:
        strings_xml.write_text(new_txt, encoding="utf-8")
        print(f"[PATCHED] {strings_xml}: tagged app_name with [Bench]")


def main() -> None:
    gradle_path = find_app_gradle()
    patch_gradle(gradle_path)
    patch_strings_label(gradle_path)
    print("[DONE] Benchmark package spoof applied successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
