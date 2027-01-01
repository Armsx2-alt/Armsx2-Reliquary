#!/usr/bin/env python3
"""
Replaces the Android 12+ splash/launcher foreground vector with the Droid Relic emblem
and mounts a PS1-inspired 'ARMSX2-RELIQUARY' ('DROID CORE // INITIALIZED') startup
overlay + synthesized chime directly inside Main.kt on cold launch.
"""
import re
from pathlib import Path

RES = Path("src/platforms/android/app/src/main/res")
JAVA = Path("src/platforms/android/app/src/main/java")

dot = chr(46)
android_ns = f"http://schemas{dot}android{dot}com/apk/res/android"

vector_xml = f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="{android_ns}"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#070B14"
        android:strokeColor="#38BDF8"
        android:strokeWidth="2.5"
        android:pathData="M54,14 L88,34 L88,74 L54,94 L20,74 L20,34 Z" />
    <path
        android:fillColor="#3DDC84"
        android:pathData="M54,22 L78,52 L54,46 L30,52 Z" />
    <path
        android:fillColor="#0EA5E9"
        android:pathData="M54,86 L78,56 L54,62 L30,56 Z" />
    <path
        android:fillColor="#E0F2FE"
        android:pathData="M36,52 L72,52 L68,56 L40,56 Z" />
</vector>
'''

# 1. Write reliquary_droid_logo.xml and overwrite ic_launcher_foreground.xml for Android 12+ splash
for sub in ("drawable", "drawable-v24", "drawable-anydpi-v24"):
    d = RES / sub
    if d.exists() or sub == "drawable":
        d.mkdir(parents=True, exist_ok=True)
        (d / "reliquary_droid_logo.xml").write_text(vector_xml, encoding="utf-8")
        fg = d / "ic_launcher_foreground.xml"
        if fg.exists() or sub == "drawable":
            fg.write_text(vector_xml, encoding="utf-8")
            print(f"[DroidStartup] Replaced {fg}")

for xml in RES.rglob("*.xml"):
    if xml.name in ("reliquary_droid_logo.xml", "ic_launcher_foreground.xml"):
        continue
    try:
        code = xml.read_text(encoding="utf-8")
    except Exception:
        continue
    if "windowSplashScreenAnimatedIcon" in code:
        new_code = re.sub(
            r'(<item\s+name="android:windowSplashScreenAnimatedIcon">)[^<]+(</item>)',
            r'\1@drawable/reliquary_droid_logo\2',
            code,
        )
        if new_code != code:
            xml.write_text(new_code, encoding="utf-8")
            print(f"[DroidStartup] Updated splash icon in {xml}")

# 2. Mount Droid startup overlay inside Main.kt on cold launch (savedInstanceState == null)
DROID_MAIN_HELPER = '''
private var reliquaryStartupPlayed = false

private fun attachDroidStartupOverlay() {
    if (reliquaryStartupPlayed) return
    reliquaryStartupPlayed = true

    Thread {
        try {
            val sampleRate = 22050
            val durationSec = 1.6
            val numSamples = (sampleRate * durationSec).toInt()
            val buffer = ShortArray(numSamples)
            val freqs = doubleArrayOf(146.83, 220.00, 293.66, 369.99, 440.00)
            for (i in 0 until numSamples) {
                val t = i.toDouble() / sampleRate
                val attack = (t / 0.18).coerceIn(0.0, 1.0)
                val decay = kotlin.math.exp(-1.6 * (t - 0.18).coerceAtLeast(0.0))
                val env = attack * decay
                var sample = 0.0
                for ((idx, f) in freqs.withIndex()) {
                    val phaseDelay = idx * 0.05
                    if (t >= phaseDelay) {
                        sample += kotlin.math.sin(2.0 * kotlin.math.PI * f * (t - phaseDelay)) * (1.0 / (idx + 1.4))
                    }
                }
                buffer[i] = (sample * env * 9000.0).toInt().coerceIn(-32767, 32767).toShort()
            }
            val audioTrack = android.media.AudioTrack.Builder()
                .setAudioAttributes(
                    android.media.AudioAttributes.Builder()
                        .setUsage(android.media.AudioAttributes.USAGE_GAME)
                        .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                .setAudioFormat(
                    android.media.AudioFormat.Builder()
                        .setEncoding(android.media.AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(sampleRate)
                        .setChannelMask(android.media.AudioFormat.CHANNEL_OUT_MONO)
                        .build()
                )
                .setBufferSizeInBytes(buffer.size * 2)
                .setTransferMode(android.media.AudioTrack.MODE_STATIC)
                .build()
            audioTrack.write(buffer, 0, buffer.size)
            audioTrack.play()
            Thread.sleep(1650L)
            audioTrack.release()
        } catch (_: Exception) {
        }
    }.start()

    val density = resources.displayMetrics.density
    val root = android.widget.FrameLayout(this).apply {
        setBackgroundColor(0xFF05080F.toInt())
        elevation = 999f
        isClickable = true
        isFocusable = true
    }
    val box = android.widget.LinearLayout(this).apply {
        orientation = android.widget.LinearLayout.VERTICAL
        gravity = android.view.Gravity.CENTER
    }
    val logo = android.widget.ImageView(this).apply {
        setImageResource(com.armsx2.R.drawable.reliquary_droid_logo)
        scaleX = 0.35f
        scaleY = 0.35f
        alpha = 0f
        rotation = -45f
    }
    val title = android.widget.TextView(this).apply {
        text = "ARMSX2-RELIQUARY"
        setTextColor(0xFF3DDC84.toInt())
        textSize = 22f
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.18f
        gravity = android.view.Gravity.CENTER
        alpha = 0f
        setPadding(0, (24 * density).toInt(), 0, (6 * density).toInt())
    }
    val sub = android.widget.TextView(this).apply {
        text = "DROID CORE // INITIALIZED"
        setTextColor(0xFF38BDF8.toInt())
        textSize = 11f
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.25f
        gravity = android.view.Gravity.CENTER
        alpha = 0f
    }
    val size = (148 * density).toInt()
    box.addView(logo, android.widget.LinearLayout.LayoutParams(size, size))
    box.addView(title)
    box.addView(sub)
    root.addView(
        box,
        android.widget.FrameLayout.LayoutParams(
            android.widget.FrameLayout.LayoutParams.WRAP_CONTENT,
            android.widget.FrameLayout.LayoutParams.WRAP_CONTENT,
            android.view.Gravity.CENTER
        )
    )
    val decor = window?.decorView as? android.view.ViewGroup
    if (decor != null) {
        decor.addView(
            root,
            android.view.ViewGroup.LayoutParams(
                android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                android.view.ViewGroup.LayoutParams.MATCH_PARENT
            )
        )
    } else {
        addContentView(
            root,
            android.view.ViewGroup.LayoutParams(
                android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                android.view.ViewGroup.LayoutParams.MATCH_PARENT
            )
        )
    }
    val dismiss = Runnable {
        root.animate().alpha(0f).setDuration(250L).withEndAction {
            (root.parent as? android.view.ViewGroup)?.removeView(root)
        }.start()
    }
    root.setOnClickListener { dismiss.run() }
    logo.animate().alpha(1f).scaleX(1f).scaleY(1f).rotation(0f)
        .setDuration(750L)
        .setInterpolator(android.view.animation.OvershootInterpolator(1.2f))
        .start()
    title.animate().alpha(1f).setStartDelay(650L).setDuration(550L).start()
    sub.animate().alpha(0.9f).setStartDelay(900L).setDuration(450L).start()
    root.postDelayed(dismiss, 2300L)
}
'''

main_kt = JAVA / "com/armsx2/Main.kt"
if main_kt.exists():
    code = main_kt.read_text(encoding="utf-8")
    if "attachDroidStartupOverlay" not in code:
        last_brace = code.rfind("}")
        if last_brace != -1:
            code = code[:last_brace] + DROID_MAIN_HELPER + "\n}\n"
            code = re.sub(
                r'(super\.onCreate\([^)]*\))',
                r'\1\n        window?.decorView?.post { attachDroidStartupOverlay() }',
                code,
                count=1,
            )
            main_kt.write_text(code, encoding="utf-8")
            print(f"[DroidStartup] Mounted Droid startup overlay in {main_kt}")
