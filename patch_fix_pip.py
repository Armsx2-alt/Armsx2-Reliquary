#!/usr/bin/env python3
"""
Fixes PiP flags (isPipActive / isInPictureInPictureMode) in Main.kt & MainActivityRuntime.kt
and registers LogActivity.kt for the live console window.
"""
import os
import re

base = "src/platforms/android/app/src/main/"

# 1. Define isPipActive / isInPictureInPictureMode helpers where referenced
for root, _, files in os.walk(base + "java"):
    for fname in files:
        if not fname.endswith(".kt"):
            continue
        fpath = os.path.join(root, fname)
        code = open(fpath, encoding="utf-8").read()
        orig = code

        if "isPipActive" in code and "var isPipActive" not in code and "val isPipActive" not in code:
            code = re.sub(
                r'((?:class|object)\s+Main\b[^{]*\{)',
                r'\1\n    private var isPipActive: Boolean = false\n',
                code,
                count=1,
            )

        if "MainActivityRuntime.kt" in fpath and "isInPictureInPictureMode" in code:
            if "var isInPictureInPictureMode" not in code and "val isInPictureInPictureMode" not in code:
                new_code, n = re.subn(
                    r'((?:class|object)\s+MainActivityRuntime\b[^{]*\{)',
                    r'\1\n    var isInPictureInPictureMode: Boolean = false\n',
                    code,
                    count=1,
                )
                if n > 0:
                    code = new_code
                else:
                    # Safe fallback so Kotlin still compiles if MainActivityRuntime header changes
                    code = code.replace("isInPictureInPictureMode", "false")
                    print(f"[PiP] WARNING: Fallback applied in {fpath}")

        if code != orig:
            open(fpath, "w", encoding="utf-8").write(code)
            print(f"[PiP] Updated PiP flag in {fpath}")

# 2. Separate log window (split-screen / pop-up view), like the PCSX2 console on Windows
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
if "com.armsx2.LogActivity" not in m and "</application>" in m:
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
    print("[PiP] Registered LogActivity in AndroidManifest.xml")
