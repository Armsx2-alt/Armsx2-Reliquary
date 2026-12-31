#!/usr/bin/env python3
"""
Adds a 'USB KEYBOARD' toggle pill inside DEV9 TOOLS that switches PS2 USB Port 1 between
HID Keyboard ('hidkbd') and 'None' in PCSX2.ini, and shows/hides Android's soft keyboard.
"""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")

USB_KBD_HELPER = '''
private var ps2UsbKeyboardEnabled = false

private fun setPs2UsbKeyboardState(enabled: Boolean) {
    ps2UsbKeyboardEnabled = enabled
    try {
        val iniFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/inis/PCSX2.ini")
        if (iniFile.exists()) {
            val text = iniFile.readText(Charsets.UTF_8)
            val targetLine = if (enabled) "Type = hidkbd" else "Type = None"
            val updated = if (!text.contains("[USB1]")) {
                text + "\\n[USB1]\\n$targetLine\\n"
            } else {
                text.replace(
                    Regex("(\\\\[USB1\\\\][\\\\s\\\\S]*?)(?=\\\\n\\\\[|$)"),
                    "[USB1]\\n$targetLine\\n"
                )
            }
            iniFile.writeText(updated, Charsets.UTF_8)
        }
    } catch (_: Exception) {
    }

    try {
        val imm = getSystemService(android.content.Context.INPUT_METHOD_SERVICE) as? android.view.inputmethod.InputMethodManager
        window.decorView.requestFocus()
        if (enabled) {
            @Suppress("DEPRECATION")
            imm?.toggleSoftInput(android.view.inputmethod.InputMethodManager.SHOW_FORCED, 0)
        } else {
            imm?.hideSoftInputFromWindow(window.decorView.windowToken, 0)
        }
    } catch (_: Exception) {
    }
}
'''

if "setPs2UsbKeyboardState" not in code:
    last_brace = code.rfind("}")
    if last_brace != -1:
        code = code[:last_brace] + USB_KBD_HELPER + "\n}\n"

    anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
    if anchor in code and "usbKbdPillBtn" not in code:
        pill = '''        itemsBox.addView(hudBtn, itemLp)

        val usbKbdPillBtn = makePill().apply {
            text = "USB KEYBOARD: OFF"
            setTextColor(0xFFC084FC.toInt())
            setOnClickListener {
                val next = !ps2UsbKeyboardEnabled
                setPs2UsbKeyboardState(next)
                text = if (next) "USB KEYBOARD: ON" else "USB KEYBOARD: OFF"
                setTextColor(if (next) 0xFF4ADE80.toInt() else 0xFFC084FC.toInt())
            }
        }
        itemsBox.addView(usbKbdPillBtn, itemLp)
'''
        code = code.replace(anchor, pill, 1)

    main.write_text(code, encoding="utf-8")
    print("[USB-KEYBOARD] Added USB KEYBOARD toggle pill to Main.kt")
