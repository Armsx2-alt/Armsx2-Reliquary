#!/usr/bin/env python3
"""
1. Prevents pause calls in C++ and Kotlin from halting emulation when opening settings/menus.
2. Hides the top-right pause button and adds a MENU pill to DEV9 TOOLS.
"""
import os
import re
from pathlib import Path

# 1. Disable pause in all C++ files (pcsx2 + android JNI)
cpp_patched = 0
for root, _, files in os.walk("src"):
    for fname in files:
        if not fname.endswith(".cpp"):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        code = re.sub(
            r'(void\s+(?:VMManager|AndroidHostInterface)::SetPaused\s*\(\s*bool\s+(\w+)\s*\)\s*\{)',
            r'\1\n\tif (\2) return; // [NoPause] keep emulation running in menus/settings',
            code,
        )
        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[NoPause] Patched C++ in {path}")
            cpp_patched += 1

# 2. Guard NativeApp.pause() & locate pause button across all Kotlin files
JAVA = Path("src/platforms/android/app/src/main")
kt_patched = 0
pause_id = None

for kt in JAVA.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code

    if "NativeApp.pause()" in code and "/* no-pause */" not in code:
        code = code.replace("NativeApp.pause()", "/* no-pause */ Unit")

    m = re.search(r'(R\.id\.\w*pause\w*)', code, re.IGNORECASE)
    if m and not pause_id:
        pause_id = m.group(1)
        code = re.sub(
            rf'(findViewById<[^>]+>\({re.escape(pause_id)}\))',
            r'\1?.apply { visibility = android.view.View.GONE }',
            code,
            count=1,
        )

    if code != orig:
        kt.write_text(code, encoding="utf-8")
        print(f"[NoPause] Patched Kotlin in {kt}")
        kt_patched += 1

# 3. Add MENU pill to Main.kt inside DEV9 TOOLS
main = next((JAVA / "java").rglob("Main.kt"))
mcode = main.read_text(encoding="utf-8")
anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
if anchor in mcode and "menuPillBtn" not in mcode:
    target_id = pause_id if pause_id else "R.id.btn_pause"
    menu_pill = f'''        itemsBox.addView(hudBtn, itemLp)

        val menuPillBtn = makePill().apply {{
            text = "MENU"
            setTextColor(0xFF38BDF8.toInt())
            setOnClickListener {{
                findViewById<android.view.View>({target_id})?.performClick()
            }}
        }}
        itemsBox.addView(menuPillBtn, itemLp)
'''
    mcode = mcode.replace(anchor, menu_pill, 1)
    main.write_text(mcode, encoding="utf-8")
    print(f"[NoPause] Added MENU pill targeting {target_id}")

print(f"[NoPause] Done (C++ files: {cpp_patched}, Kotlin files: {kt_patched})")
