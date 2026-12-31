#!/usr/bin/env python3
"""
1. Prevents VMManager::SetPaused(true) and NativeApp.pause() from halting emulation when opening settings/menus.
2. Hides the top-right pause button and adds a MENU pill to DEV9 TOOLS.
"""
import os
import re
from pathlib import Path

# --- PART 1: Disable pause in C++ core (VMManager::SetPaused) ---
cpp_patched = 0
for root, _, files in os.walk("src/pcsx2"):
    for fname in files:
        if not fname.endswith(".cpp"):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        # Prevent VMManager::SetPaused(true) from ever pausing the VM
        if "void VMManager::SetPaused(bool paused)" in code and "[NoPause]" not in code:
            code = code.replace(
                "void VMManager::SetPaused(bool paused)\n{",
                "void VMManager::SetPaused(bool paused)\n{\n\tif (paused) return; // [NoPause] keep emulation running in menus/settings",
                1,
            )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[NoPause] Patched C++ core in {path}")
            cpp_patched += 1

# --- PART 2: Guard NativeApp.pause() across Android Kotlin/Java sources ---
JAVA = Path("src/platforms/android/app/src/main")
kt_patched = 0
for kt in JAVA.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code
    if "NativeApp.pause()" in code and "/* no-pause */" not in code:
        code = code.replace("NativeApp.pause()", "/* no-pause */ Unit")
    if code != orig:
        kt.write_text(code, encoding="utf-8")
        print(f"[NoPause] Guarded NativeApp.pause() in {kt}")
        kt_patched += 1

# --- PART 3: Hide top-right pause button & add MENU pill in Main.kt ---
main = next((JAVA / "java").rglob("Main.kt"))
mcode = main.read_text(encoding="utf-8")
orig_m = mcode

# 1. Intercept the pause button click handler so we can invoke it from the MENU pill, then hide the pause button
pause_id_match = re.search(r'(R\.id\.\w*pause\w*)', mcode, re.IGNORECASE)
if pause_id_match and "menuPillBtn" not in mcode:
    pause_id = pause_id_match.group(1)
    # Hide the pause button view on screen while keeping it available to trigger the menu
    mcode = re.sub(
        rf'(findViewById<[^>]+>\({re.escape(pause_id)}\))',
        r'\1?.apply { visibility = android.view.View.GONE }',
        mcode,
        count=1,
    )

    # Add MENU pill inside DEV9 TOOLS (itemsBox)
    anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
    if anchor in mcode:
        menu_pill = f'''        itemsBox.addView(hudBtn, itemLp)

        val menuPillBtn = makePill().apply {{
            text = "MENU"
            setTextColor(0xFF38BDF8.toInt())
            setOnClickListener {{
                // Collapse DEV9 TOOLS and open the in-app settings/menu overlay without pausing
                findViewById<android.view.View>({pause_id})?.performClick()
            }}
        }}
        itemsBox.addView(menuPillBtn, itemLp)
'''
        mcode = mcode.replace(anchor, menu_pill, 1)
        print(f"[NoPause] Replaced {pause_id} with MENU pill in DEV9 TOOLS")
else:
    print("[NoPause] Note: Could not auto-detect pause button ID in Main.kt; check layout XML id name.")

if mcode != orig_m:
    main.write_text(mcode, encoding="utf-8")

print(f"[NoPause] Done (C++ files: {cpp_patched}, Kotlin files: {kt_patched})")
