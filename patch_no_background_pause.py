#!/usr/bin/env python3
"""Keep the game running when another app covers or takes focus from the emulator."""
from pathlib import Path

p = Path("src/platforms/android/app/src/main/java/com/armsx2/runtime/MainActivityRuntime.kt")
code = p.read_text(encoding="utf-8")

def patch(old, new):
    global code
    if code.count(old) != 1:
        raise SystemExit(f"{p}: expected exactly one match for {old!r}, found {code.count(old)}")
    code = code.replace(old, new)

# onPause: don't open the pause overlay (which pauses the game)
patch("        if (eState.value == EmuState.RUNNING)\n            InGameOverlay.open()\n        // Persist",
      "        // Persist")
# onStop: don't tell the core to park the game
patch("        runCatching { NativeApp.setAppBackgrounded(true) }\n", "")

p.write_text(code, encoding="utf-8")
print("Patched: game keeps running in the background")

# Foreground service + wake lock + Wi-Fi lock, held only while a game runs in the background
patch("        cancelFastForwardHold()\n        // Take the second-display",
      "        cancelFastForwardHold()\n"
      "        if (eState.value == EmuState.RUNNING)\n"
      "            runCatching { startForegroundService(Intent(this, KeepAliveService::class.java)) }\n"
      "        // Take the second-display")
patch("        super.onResume()\n        runCatching { com.armsx2.SecondScreen",
      "        super.onResume()\n"
      "        stopService(Intent(this, KeepAliveService::class.java))\n"
      "        if (android.os.Build.VERSION.SDK_INT >= 33 && !askedForNotifications &&\n"
      "            checkSelfPermission(\"android.permission.POST_NOTIFICATIONS\") != android.content.pm.PackageManager.PERMISSION_GRANTED) {\n"
      "            askedForNotifications = true\n"
      "            requestPermissions(arrayOf(\"android.permission.POST_NOTIFICATIONS\"), 7301)\n"
      "        }\n"
      "        runCatching { com.armsx2.SecondScreen")
patch("        // Any underclock ends with the app.\n",
      "        stopService(Intent(this, KeepAliveService::class.java))\n"
      "        // Any underclock ends with the app.\n")
patch("    override fun onPause() {\n",
      "    private var askedForNotifications = false\n\n    override fun onPause() {\n")
p.write_text(code, encoding="utf-8")

p.with_name("KeepAliveService.kt").write_text("""package com.armsx2.runtime

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.net.wifi.WifiManager
import android.os.IBinder
import android.os.PowerManager

class KeepAliveService : Service() {
    private var wake: PowerManager.WakeLock? = null
    private var wifi: WifiManager.WifiLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel("keepalive", "Game running", NotificationManager.IMPORTANCE_LOW))
        val open = packageManager.getLaunchIntentForPackage(packageName)?.let {
            PendingIntent.getActivity(this, 0, it, PendingIntent.FLAG_IMMUTABLE)
        }
        startForeground(7301, Notification.Builder(this, "keepalive")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("Game still running")
            .setContentText("Tap to return")
            .setContentIntent(open)
            .setOngoing(true)
            .build())
        if (wake == null) {
            wake = getSystemService(PowerManager::class.java)
                .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "armsx2:keepalive").apply { acquire() }
            @Suppress("DEPRECATION")
            wifi = applicationContext.getSystemService(WifiManager::class.java)
                .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "armsx2:keepalive").apply { acquire() }
        }
        return START_NOT_STICKY
    }

    override fun onTaskRemoved(rootIntent: Intent?) = stopSelf()

    override fun onDestroy() {
        wake?.let { if (it.isHeld) it.release() }
        wifi?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }
}
""", encoding="utf-8")

p = Path("src/platforms/android/app/src/main/AndroidManifest.xml")
code = p.read_text(encoding="utf-8")
patch('<uses-permission android:name="android.permission.FOREGROUND_SERVICE" tools:node="remove" />',
      '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n'
      '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />\n'
      '    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />')
patch("    </application>",
      '        <service android:name="com.armsx2.runtime.KeepAliveService" android:exported="false"\n'
      '            android:foregroundServiceType="specialUse">\n'
      '            <property android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"\n'
      '                android:value="Keeps a running game and its network session alive" />\n'
      '        </service>\n'
      '    </application>')
p.write_text(code, encoding="utf-8")
print("Patched: foreground service, wake lock, Wi-Fi lock")
