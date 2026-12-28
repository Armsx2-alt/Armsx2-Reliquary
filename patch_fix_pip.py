import os
import glob, re

# 1. Restore clean AndroidManifest.xml and add supportsPictureInPicture="true" safely ONLY to MainActivity
manifest_path = "src/platforms/android/app/src/main/AndroidManifest.xml"
m = open(manifest_path, encoding="utf-8").read()
m = m.replace('<activity android:supportsPictureInPicture="true" ', '<activity ')
m = m.replace('<activity android:supportsPictureInPicture="true"', '<activity')
m = re.sub(
    r'(<activity(?![-\w])(?:(?!>).)*?"\.Main"(?:(?!>).)*?)(/?>)',
    lambda match: match.group(0) if "supportsPictureInPicture" in match.group(0) else match.group(1) + ' android:supportsPictureInPicture="true"' + match.group(2),
    m,
    flags=re.DOTALL
)
open(manifest_path, "w", encoding="utf-8").write(m)
print("Cleaned & patched AndroidManifest.xml safely")

# 2. Track PiP state via a companion flag on MainActivity so MainActivityRuntime.kt can read it cleanly
for fpath in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    if os.path.basename(fpath) == "Main.kt":
        # Add companion flag isPipActive and update it inside onPictureInPictureModeChanged
        if "companion object" not in code:
            code = code.replace(
                "    private var pipConsoleView: android.widget.TextView? = null",
                "    companion object { @JvmStatic var isPipActive: Boolean = false }\n    private var pipConsoleView: android.widget.TextView? = null",
                1
            )
            code = code.replace(
                "        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)",
                "        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)\n        isPipActive = isInPictureInPictureMode",
                1
            )
    elif fpath.endswith("MainActivityRuntime.kt"):
        # Replace broken isInPictureInPictureMode with com.armsx2.MainActivity.isPipActive (or MainActivity.isPipActive)
        pkg_match = re.search(r'^package\s+([\w.]+)', code, re.MULTILINE)
        act_files = glob.glob("src/platforms/android/app/src/main/java/**/Main.kt", recursive=True)
        act_pkg = ""
        if act_files:
            am = re.search(r'^package\s+([\w.]+)', open(act_files[0], encoding="utf-8").read(), re.MULTILINE)
            if am:
                act_pkg = am.group(1) + "."
        code = code.replace(
            "if (!isInPictureInPictureMode) { NativeApp.pause() }",
            f"if (!{act_pkg}Main.isPipActive) {{ NativeApp.pause() }}"
        )

    if code != orig:
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Updated PiP flag in {fpath}")

# 3. Separate log window (split-screen / pop-up view), like the PCSX2 console on Windows
base = "src/platforms/android/app/src/main/"
with open(base + "java/com/armsx2/LogActivity.kt", "w", encoding="utf-8") as f:
    f.write(r'''package com.armsx2

import android.app.Activity
import android.graphics.Typeface
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.io.RandomAccessFile

class LogActivity : Activity() {
    private lateinit var text: TextView
    private lateinit var scroll: ScrollView
    private val handler = Handler(Looper.getMainLooper())
    private var last = ""
    private val refresh = object : Runnable {
        override fun run() {
            val now = readTail()
            if (now != last) {
                // Only follow new lines if the reader is already at the bottom.
                val follow = !scroll.canScrollVertically(1)
                last = now
                text.text = now
                if (follow) scroll.post { scroll.scrollTo(0, text.height) }
            }
            handler.postDelayed(this, 500L)
        }
    }

    private fun readTail(): String = try {
        val file = listOfNotNull(
            File("/storage/emulated/0/Android/ArmReliquary/logs/emulog.txt"),
            getExternalFilesDir(null)?.let { File(it, "logs/emulog.txt") },
            File(filesDir, "logs/emulog.txt")
        ).filter { it.exists() && it.canRead() }.maxByOrNull { it.lastModified() }
        if (file == null) "Waiting for emulog.txt..."
        else RandomAccessFile(file, "r").use { raf ->
            val n = minOf(raf.length(), 32768L).toInt()
            raf.seek(raf.length() - n)
            val bytes = ByteArray(n)
            raf.readFully(bytes)
            String(bytes, Charsets.UTF_8)
        }
    } catch (e: Exception) { "Cannot read log: ${e.message}" }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        text = TextView(this).apply {
            typeface = Typeface.MONOSPACE
            textSize = 10f
            setTextColor(0xFFDDDDDD.toInt())
            setPadding(12, 12, 12, 12)
        }
        scroll = ScrollView(this).apply {
            setBackgroundColor(0xFF000000.toInt())
            fitsSystemWindows = true
            addView(text)
        }
        setContentView(scroll)
    }
    override fun onStart() { super.onStart(); handler.post(refresh) }
    override fun onStop() { handler.removeCallbacks(refresh); super.onStop() }
}
''')

m = open(base + "AndroidManifest.xml", encoding="utf-8").read()
assert "</application>" in m
m = m.replace("</application>", '''    <activity
            android:name="com.armsx2.LogActivity"
            android:label="ARMSX2 Log"
            android:exported="false"
            android:taskAffinity="com.armsx2.logwindow"
            android:launchMode="singleTask"
            android:resizeableActivity="true"
            android:configChanges="keyboardHidden|orientation|screenLayout|screenSize|smallestScreenSize|density" />
    </application>''', 1)
open(base + "AndroidManifest.xml", "w", encoding="utf-8").write(m)

main = base + "java/com/armsx2/Main.kt"
code = open(main, encoding="utf-8").read()
hook = "        usbToggleBtn = ubtn\n"
assert hook in code, "Main.kt button hook not found"
code = code.replace(hook, hook + '''        val logBtn = android.widget.TextView(this).apply {
            text = "LOG WINDOW"
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            setTextColor(0xFFFFFFFF.toInt())
            setBackgroundColor(0x990B0E14.toInt())
            setOnClickListener {
                // NO_USER_ACTION stops this from triggering picture-in-picture.
                startActivity(android.content.Intent(this@Main, LogActivity::class.java).addFlags(
                    android.content.Intent.FLAG_ACTIVITY_NEW_TASK or
                        android.content.Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT or
                        android.content.Intent.FLAG_ACTIVITY_NO_USER_ACTION))
            }
        }
        root.addView(logBtn, android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 144; rightMargin = 24
        })
        logWindowBtn = logBtn
''', 1)
code = code.replace("    private var usbToggleBtn: android.widget.TextView? = null\n",
    "    private var usbToggleBtn: android.widget.TextView? = null\n    private var logWindowBtn: android.widget.TextView? = null\n", 1)
vis = "        usbToggleBtn?.visibility = "
code = code.replace(vis, "        logWindowBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE\n" + vis, 1)
open(main, "w", encoding="utf-8").write(code)
print("Added log window")
