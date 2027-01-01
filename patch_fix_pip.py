Skip to content
Armsx2-alt
Armsx2-Reliquary
Repository navigation
Code
Issues
Pull requests
Agents
Actions
Projects
Wiki
Security and quality
Commit 8661d38
Armsx2-alt
Armsx2-alt
authored
4 days ago
Verified
Add log window feature to Android application
This commit adds a log window feature to the Android application. It includes a new LogActivity class for displaying logs and updates the AndroidManifest.xml and Main.kt to integrate the log window functionality.
main
·
build-73
1.1.83
1 parent 
620d70e
 commit 
8661d38
1 file changed

+115
Lines changed: 115 additions & 0 deletions
File tree
Filter files…
patch_fix_pip.py
Search within code
 
‎patch_fix_pip.py‎
+115
Lines changed: 115 additions & 0 deletions
Original file line number	Diff line number	Diff line change
@@ -50,3 +50,118 @@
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
0 commit comments
Comments
0
 (0)
Comment
You're not receiving notifications from this thread.

