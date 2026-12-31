#!/usr/bin/env python3
"""Fixes LOG WINDOW toggle-off behavior and adds CLEAR LOG pill to DEV9 TOOLS."""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")

# 1. Fix LOG WINDOW pill so clicking it toggles visibility ON <-> OFF cleanly
log_block_pattern = re.compile(
    r'(val\s+logBtn\s*=\s*makePill\(\)\.apply\s*\{)(.*?)(\n\s*\})',
    re.DOTALL,
)

def fix_log_btn(match):
    head, body, tail = match.group(1), match.group(2), match.group(3)
    if "reliquary_log_overlay" in body:
        return match.group(0)
    orig_click = re.search(r'setOnClickListener\s*\{(.*?)\n\s*\}', body, re.DOTALL)
    fallback = orig_click.group(1).strip() if orig_click else ""
    new_body = re.sub(
        r'setOnClickListener\s*\{.*?\n\s*\}',
        '''setOnClickListener {
                val root = window.decorView as android.view.ViewGroup
                var target: android.view.View? = root.findViewWithTag("reliquary_log_overlay")
                if (target == null) {
                    for (i in 0 until root.childCount) {
                        val v = root.getChildAt(i)
                        if (v is android.widget.ScrollView || (v is android.widget.TextView && v.text.toString().contains("@@"))) {
                            v.tag = "reliquary_log_overlay"
                            target = v
                            break
                        }
                    }
                }
                if (target != null) {
                    val show = target.visibility != android.view.View.VISIBLE
                    target.visibility = if (show) android.view.View.VISIBLE else android.view.View.GONE
                    text = if (show) "LOG WINDOW: ON" else "LOG WINDOW: OFF"
                } else {
                    ''' + fallback + '''
                    text = "LOG WINDOW: ON"
                }
            }''',
        body,
        count=1,
        flags=re.DOTALL,
    )
    return head + new_body + tail

code = log_block_pattern.sub(fix_log_btn, code, count=1)

# 2. Inject CLEAR LOG pill right after hudBtn in itemsBox
anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
if anchor in code and "clearLogBtn" not in code:
    extra_pills = '''        itemsBox.addView(hudBtn, itemLp)

        val clearLogBtn = makePill().apply {
            text = "CLEAR LOG"
            setTextColor(0xFFFBBF24.toInt())
            setOnClickListener {
                val logFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/emulog.txt")
                if (logFile.exists()) java.io.FileOutputStream(logFile, false).close()
                android.widget.Toast.makeText(this@Main, "emulog.txt cleared", android.widget.Toast.LENGTH_SHORT).show()
            }
        }
        itemsBox.addView(clearLogBtn, itemLp)
'''
    code = code.replace(anchor, extra_pills, 1)

main.write_text(code, encoding="utf-8")
print("Fixed LOG WINDOW toggle and added CLEAR LOG pill")
