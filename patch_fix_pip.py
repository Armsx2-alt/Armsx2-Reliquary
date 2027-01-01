#!/usr/bin/env python3
"""
Writes native Android Kotlin components (LogActivity & ReliquaryKeepAliveService),
registers them in AndroidManifest.xml, and defines isPipActive / isInPictureInPictureMode
referenced by patch_armsx2.py.
"""
import re
from pathlib import Path

BASE = Path("src/platforms/android/app/src/main")
PKG_DIR = BASE / "java/com/armsx2"
PKG_DIR.mkdir(parents=True, exist_ok=True)

# 1. Define isPipActive (Main.kt) and isInPictureInPictureMode (MainActivityRuntime.kt)
for kt in (BASE / "java").rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code

    if kt.name == "Main.kt" and "isPipActive" in code and "var isPipActive" not in code:
        code = re.sub(
            r'((?:class|object)\s+Main\b[^{]*\{)',
            r'\1\n    private var isPipActive: Boolean = false\n',
            code,
            count=1,
        )

    if kt.name == "MainActivityRuntime.kt" and "isInPictureInPictureMode" in code and "var isInPictureInPictureMode" not in code:
        code = code.rstrip() + "\n\nvar isInPictureInPictureMode: Boolean = false\n"

    if code != orig:
        kt.write_text(code, encoding="utf-8")
        print(f"[NativeAndroid] Defined PiP flag in {kt}")

# 2. Native Android Foreground Keep-Alive Service (Kotlin)
(PKG_DIR / "ReliquaryKeepAlive.kt").write_text(r'''package com.armsx2

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat

class ReliquaryKeepAliveService : Service() {
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val channelId = "reliquary_vm_keepalive"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val mgr = getSystemService(NotificationManager::class.java)
            if (mgr?.getNotificationChannel(channelId) == null) {
                mgr?.createNotificationChannel(
                    NotificationChannel(
                        channelId,
                        "PS2 Emulation Session",
                        NotificationManager.IMPORTANCE_LOW
                    )
                )
            }
        }
        val notification = NotificationCompat.Builder(this, channelId)
            .setContentTitle("Armsx2-Reliquary")
            .setContentText("PS2 core active in background / PiP")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true)
            .build()
        startForeground(53001, notification)
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        fun setActive(context: Context, active: Boolean) {
            val intent = Intent(context, ReliquaryKeepAliveService::class.java)
            if (active) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    context.startForegroundService(intent)
                } else {
                    context.startService(intent)
                }
            } else {
                context.stopService(intent)
            }
        }
    }
}
''', encoding="utf-8")

# 3. Native Android Split-Screen / Pop-Up Log Viewer Activity (Kotlin)
(PKG_DIR / "LogActivity.kt").write_text(r'''package com.armsx2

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
    } catch (e: Exception) {
        "Cannot read log: ${e.message}"
    }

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

    override fun onStart() {
        super.onStart()
        handler.post(refresh)
    }

    override fun onStop() {
        handler.removeCallbacks(refresh)
        super.onStop()
    }
}
''', encoding="utf-8")

# 4. Register native Android components in AndroidManifest.xml
manifest_path = BASE / "AndroidManifest.xml"
manifest = manifest_path.read_text(encoding="utf-8")
orig_manifest = manifest

if "android.permission.FOREGROUND_SERVICE" not in manifest and "<application" in manifest:
    manifest = manifest.replace(
        "<application",
        '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n'
        '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />\n'
        '    <application',
        1,
    )

if "com.armsx2.LogActivity" not in manifest and "</application>" in manifest:
    manifest = manifest.replace(
        "</application>",
        '''        <activity
            android:name="com.armsx2.LogActivity"
            android:label="ARMSX2 Log"
            android:exported="false"
            android:taskAffinity="com.armsx2.logwindow"
            android:launchMode="singleTask"
            android:resizeableActivity="true"
            android:configChanges="keyboardHidden|orientation|screenLayout|screenSize|smallestScreenSize|density" />
        <service
            android:name="com.armsx2.ReliquaryKeepAliveService"
            android:exported="false"
            android:foregroundServiceType="specialUse" />
    </application>''',
        1,
    )

if manifest != orig_manifest:
    manifest_path.write_text(manifest, encoding="utf-8")
    print("[NativeAndroid] Registered LogActivity & ReliquaryKeepAliveService in AndroidManifest.xml")
