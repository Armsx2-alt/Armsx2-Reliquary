#!/usr/bin/env python3
"""Fixes LOG WINDOW toggle-off behavior via deep recursive view search and adds CLEAR LOG pill."""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")

# Remove previous shallow toggle wrapper if present so we replace cleanly
log_block_pattern = re.compile(
    r'(val\s+logBtn\s*=\s*makePill\(\)\.apply\s*\{)(.*?)(\n\s*\})',
    re.DOTALL,
)

def fix_log_btn(match):
    head, body, tail = match.group(1), match.group(2), match.group(3)
    # Extract the original show logic (either inside `else { ... }` from our prior patch or raw `setOnClickListener`)
    else_match = re.search(r'\}\s*else\s*\{\s*(.*?)\s*text\s*=\s*"LOG WINDOW: ON"', body, re.DOTALL)
    if else_match:
        fallback = else_match.group(1).strip()
    else:
        orig_click = re.search(r'setOnClickListener\s*\{(.*?)\n\s*\}', body, re.DOTALL)
        fallback = orig_click.group(1).strip() if orig_click else ""

    new_body = re.sub(
        r'setOnClickListener\s*\{.*?\n\s*\}',
        '''setOnClickListener {
                fun findLogContainer(): android.view.View? {
                    val root = window.decorView as? android.view.ViewGroup ?: return null
                    root.findViewWithTag<android.view.View>("reliquary_log_overlay")?.let { return it }
                    val stack = java.util.ArrayDeque<android.view.View>()
                    stack.add(root)
                    while (stack.isNotEmpty()) {
                        val v = stack.removeFirst()
                        if (v is android.widget.TextView && v !is android.widget.Button) {
                            val txt = v.text?.toString() ?: ""
                            if (txt.contains("DEV9:") || txt.contains("[MC-TRACE]") || txt.contains("PerfLog:") || txt.contains("RegisterLibraryEntries") || txt.contains("PCSX2 ")) {
                                var container: android.view.View = v
                                var p = v.parent
                                while (p is android.view.ViewGroup && p.id != android.R.id.content && p !== root) {
                                    // Stop at the floating log card/ScrollView wrapper (not the full-screen root)
                                    if (p.childCount <= 3 && p.width < root.width) {
                                        container = p
                                    }
                                    p = p.parent
                                }
                                container.tag = "reliquary_log_overlay"
                                return container
                            }
                        }
                        if (v is android.view.ViewGroup) {
                            for (i in 0 until v.childCount) stack.add(v.getChildAt(i))
                        }
                    }
                    return null
                }

                val target = findLogContainer()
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

# Keep CLEAR LOG pill right after hudBtn if not already added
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
print("Updated LOG WINDOW toggle with deep recursive view search")
