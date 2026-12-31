#!/usr/bin/env python3
"""
Adds a PS1-inspired, futuristic Android 'Droid' startup animation sequence for Armsx2-Reliquary:
1. Updates Android 12+ system splash icon to a glowing Droid-green & cyan geometric relic emblem.
2. Injects a skippable ~2.2s Droid-themed geometric boot animation overlay (with optional synthesized PS1-style chime) into Main.kt.
"""
import re
from pathlib import Path

RES = Path("src/platforms/android/app/src/main/res")
JAVA = Path("src/platforms/android/app/src/main/java")

# 1. Create Droid Relic VectorDrawable for Android 12+ system splash & adaptive icon foreground
drawable_dir = RES / "drawable"
drawable_dir.mkdir(parents=True, exist_ok=True)
vector_xml = '''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://android.com"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <!-- Outer Robotic Hex-Circuit Ring -->
    <path
        android:fillColor="#070B14"
        android:strokeColor="#38BDF8"
        android:strokeWidth="2.5"
        android:pathData="M54,14 L88,34 L88,74 L54,94 L20,74 L20,34 Z" />
    <!-- PS1-Inspired Upper & Lower Interlocking Droid Prisms -->
    <path
        android:fillColor="#3DDC84"
        android:pathData="M54,22 L78,52 L54,46 L30,52 Z" />
    <path
        android:fillColor="#0EA5E9"
        android:pathData="M54,86 L78,56 L54,62 L30,56 Z" />
    <!-- Central Robotic Visor Core -->
    <path
        android:fillColor="#E0F2FE"
        android:pathData="M36,52 L72,52 L68,56 L40,56 Z" />
</vector>
'''
(drawable_dir / "reliquary_droid_logo.xml").write_text(vector_xml, encoding="utf-8")

for xml in RES.rglob("*.xml"):
    if xml.name == "reliquary_droid_logo.xml":
        continue
    try:
        code = xml.read_text(encoding="utf-8")
    except Exception:
        continue
    orig = code
    if "ic_launcher_foreground" in code or "windowSplashScreenAnimatedIcon" in code:
        code = code.replace("@drawable/ic_launcher_foreground", "@drawable/reliquary_droid_logo")
        code = code.replace("@mipmap/ic_launcher_foreground", "@drawable/reliquary_droid_logo")
    if code != orig:
        xml.write_text(code, encoding="utf-8")

# 2. Inject animated Droid PS1-style boot sequence overlay into Main.kt on startup
main = next(JAVA.rglob("Main.kt"))
mcode = main.read_text(encoding="utf-8")

DROID_SPLASH_HELPER = '''
private fun playDroidPs1StartupChime() {
    Thread {
        try {
            val sampleRate = 22050
            val durationSec = 1.6
            val numSamples = (sampleRate * durationSec).toInt()
            val buffer = ShortArray(numSamples)
            // Warm PS1-inspired polyphonic fifths/octaves (D3, A3, D4, F#4, A4)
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
            Thread.sleep(1700)
            audioTrack.release()
        } catch (_: Exception) {
        }
    }.start()
}

private fun showDroidStartupSequence() {
    val root = window.decorView as? android.view.ViewGroup ?: return
    if (root.findViewWithTag<android.view.View>("droid_startup_overlay") != null) return

    val overlay = android.widget.FrameLayout(this).apply {
        tag = "droid_startup_overlay"
        setBackgroundColor(0xFF05080F.toInt())
        elevation = 999f
        isClickable = true
    }

    val centerBox = android.widget.LinearLayout(this).apply {
        orientation = android.widget.LinearLayout.VERTICAL
        gravity = android.view.Gravity.CENTER
    }

    val logoView = android.widget.ImageView(this).apply {
        setImageResource(R.drawable.reliquary_droid_logo)
        scaleX = 0.35f
        scaleY = 0.35f
        alpha = 0f
        rotation = -45f
    }

    val titleView = android.widget.TextView(this).apply {
        text = "ARMSX2-RELIQUARY"
        setTextColor(0xFF3DDC84.toInt())
        textSize = 22f
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.18f
        gravity = android.view.Gravity.CENTER
        alpha = 0f
        setPadding(0, 36, 0, 8)
    }

    val subView = android.widget.TextView(this).apply {
        text = "DROID CORE // INITIALIZED"
        setTextColor(0xFF38BDF8.toInt())
        textSize = 11f
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.25f
        gravity = android.view.Gravity.CENTER
        alpha = 0f
    }

    val density = resources.displayMetrics.density
    val logoSize = (148 * density).toInt()
    centerBox.addView(logoView, android.widget.LinearLayout.LayoutParams(logoSize, logoSize))
    centerBox.addView(titleView)
    centerBox.addView(subView)

    val centerLp = android.widget.FrameLayout.LayoutParams(
        android.widget.FrameLayout.LayoutParams.WRAP_CONTENT,
        android.widget.FrameLayout.LayoutParams.WRAP_CONTENT,
        android.view.Gravity.CENTER
    )
    overlay.addView(centerBox, centerLp)
    root.addView(overlay, android.widget.FrameLayout.LayoutParams(
        android.widget.FrameLayout.LayoutParams.MATCH_PARENT,
        android.widget.FrameLayout.LayoutParams.MATCH_PARENT
    ))

    playDroidPs1StartupChime()

    // Stage 1: PS1-style geometric rotation & scale morph into Droid Relic Prism
    logoView.animate()
        .alpha(1f)
        .scaleX(1f)
        .scaleY(1f)
        .rotation(0f)
        .setDuration(750L)
        .setInterpolator(android.view.animation.OvershootInterpolator(1.2f))
        .start()

    // Stage 2: Futuristic Droid typography reveal
    titleView.animate()
        .alpha(1f)
        .setStartDelay(650L)
        .setDuration(550L)
        .start()

    subView.animate()
        .alpha(0.9f)
        .setStartDelay(900L)
        .setDuration(450L)
        .start()

    fun dismiss() {
        overlay.animate()
            .alpha(0f)
            .setDuration(350L)
            .withEndAction { root.removeView(overlay) }
            .start()
    }

    overlay.setOnClickListener { dismiss() }
    overlay.postDelayed({ if (overlay.parent != null) dismiss() }, 2300L)
}
'''

if "showDroidStartupSequence" not in mcode:
    # Inject helper methods right before the closing brace of Main.kt
    last_brace = mcode.rfind("}")
    if last_brace != -1:
        mcode = mcode[:last_brace] + DROID_SPLASH_HELPER + "\n}\n"

    # Trigger showDroidStartupSequence() inside onCreate right after super.onCreate(...)
    on_create_pat = re.compile(r'(super\.onCreate\([^)]*\))')
    if on_create_pat.search(mcode):
        mcode = on_create_pat.sub(
            r'\1\n        window.decorView.post { showDroidStartupSequence() }',
            mcode,
            count=1,
        )
        print("[DroidStartup] Injected Droid PS1 startup sequence into Main.kt")

main.write_text(mcode, encoding="utf-8")
