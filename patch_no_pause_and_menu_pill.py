#!/usr/bin/env python3
"""
1. Prevents pause calls in C++ and Kotlin from halting emulation when opening settings/menus.
2. Hides the top-right pause button and adds a MENU pill to DEV9 TOOLS without referencing unknown R.id names.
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

# 2. Guard NativeApp.pause() across all Kotlin files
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

# 3. Hide top-right pause button at runtime & wire MENU pill in Main.kt safely
main = next((JAVA / "java").rglob("Main.kt"))
mcode = main.read_text(encoding="utf-8")
anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
if anchor in mcode and "menuPillBtn" not in mcode:
    menu_pill = '''        itemsBox.addView(hudBtn, itemLp)

        fun findTopPauseButton(): android.view.View? {
            val root = window.decorView as? android.view.ViewGroup ?: return null
            val stack = java.util.ArrayDeque<android.view.View>()
            stack.add(root)
            while (stack.isNotEmpty()) {
                val v = stack.removeFirst()
                val desc = v.contentDescription?.toString()?.lowercase() ?: ""
                val idName = try {
                    if (v.id != android.view.View.NO_ID) resources.getResourceEntryName(v.id).lowercase() else ""
                } catch (_: Exception) { "" }
                if (desc.contains("pause") || desc.contains("menu") || idName.contains("pause")) {
                    return v
                }
                if (v is android.view.ViewGroup) {
                    for (i in 0 until v.childCount) stack.add(v.getChildAt(i))
                }
            }
            return null
        }

        window.decorView.post {
            findTopPauseButton()?.visibility = android.view.View.GONE
        }

        val menuPillBtn = makePill().apply {
            text = "MENU"
            setTextColor(0xFF38BDF8.toInt())
            setOnClickListener {
                val btn = findTopPauseButton()
                if (btn != null) {
                    btn.performClick()
                } else {
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        }
        itemsBox.addView(menuPillBtn, itemLp)
'''
    mcode = mcode.replace(anchor, menu_pill, 1)
    main.write_text(mcode, encoding="utf-8")
    print("[NoPause] Added safe runtime MENU pill and pause-button hider to Main.kt")

print(f"[NoPause] Done (C++ files: {cpp_patched}, Kotlin files: {kt_patched})")
