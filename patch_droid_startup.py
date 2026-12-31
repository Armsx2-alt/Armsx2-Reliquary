#!/usr/bin/env python3
"""
Replaces BootSplashActivity's cold-boot monolith screen with a PS1-inspired,
futuristic Android 'Droid' startup sequence for Armsx2-Reliquary.
"""
import re
from pathlib import Path

RES = Path("src/platforms/android/app/src/main/res")
JAVA = Path("src/platforms/android/app/src/main/java")

# 1. Create Droid Relic VectorDrawable for Android 12+ system splash & adaptive icon foreground
drawable_dir = RES / "drawable"
drawable_dir.mkdir(parents=True, exist_ok=True)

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

# 2. Find BootSplashActivity.kt (and/or Monolith composable) and replace its cold-boot intro
DROID_VIEW_BUILDER = '''
private fun buildDroidStartupView(ctx: android.content.Context, onDone: () -> Unit): android.view.View {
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

    val density = ctx.resources.displayMetrics.density
    val root = android.widget.FrameLayout(ctx).apply {
        setBackgroundColor(0xFF05080F.toInt())
        setOnClickListener { onDone() }
    }
    val box = android.widget.LinearLayout(ctx).apply {
        orientation = android.widget.LinearLayout.VERTICAL
        gravity = android.view.Gravity.CENTER
    }
    val logo = android.widget.ImageView(ctx).apply {
        setImageResource(com.armsx2.R.drawable.reliquary_droid_logo)
        scaleX = 0.35f
        scaleY = 0.35f
        alpha = 0f
        rotation = -45f
    }
    val title = android.widget.TextView(ctx).apply {
        text = "ARMSX2-RELIQUARY"
        setTextColor(0xFF3DDC84.toInt())
        textSize = 22f
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.18f
        gravity = android.view.Gravity.CENTER
        alpha = 0f
        setPadding(0, (24 * density).toInt(), 0, (6 * density).toInt())
    }
    val sub = android.widget.TextView(ctx).apply {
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
    logo.animate().alpha(1f).scaleX(1f).scaleY(1f).rotation(0f)
        .setDuration(750L)
        .setInterpolator(android.view.animation.OvershootInterpolator(1.2f))
        .start()
    title.animate().alpha(1f).setStartDelay(650L).setDuration(550L).start()
    sub.animate().alpha(0.9f).setStartDelay(900L).setDuration(450L).start()
    root.postDelayed({ onDone() }, 2300L)
    return root
}
'''

patched_splash = False
for kt in JAVA.rglob("*BootSplash*.kt"):
    code = kt.read_text(encoding="utf-8")
    print(f"[DroidStartup] Inspecting {kt}:")
    for idx, line in enumerate(code.splitlines()):
        print(f"  {idx+1}: {line}")

    if "setContent" in code and "buildDroidStartupView" not in code:
        # Replace setContent { ... } in BootSplashActivity with setContentView(buildDroidStartupView(this) { finish()/launch })
        sc_idx = code.find("setContent")
        brace_start = code.find("{", sc_idx)
        depth = 0
        end_idx = -1
        for pos in range(brace_start, len(code)):
            if code[pos] == "{":
                depth += 1
            elif code[pos] == "}":
                depth -= 1
                if depth == 0:
                    end_idx = pos
                    break
        if end_idx != -1:
            inner = code[brace_start + 1:end_idx]
            # Extract the completion callback inside BootSplashActivity (e.g., proceed() / launchMain() / finish())
            cb_match = re.search(r'\b(proceed|launchMain|navigateToMain|goToMain|finishAndLaunch|onFinished|done)\s*\(\s*\)', inner)
            cb_call = f"{cb_match.group(1)}()" if cb_match else "startActivity(android.content.Intent(this, Main::class.java)); finish()"
            replacement = f"setContentView(buildDroidStartupView(this) {{ {cb_call} }})"
            last_brace = code.rfind("}")
            code = code[:sc_idx] + replacement + code[end_idx + 1:last_brace] + DROID_VIEW_BUILDER + "\n}\n"
            kt.write_text(code, encoding="utf-8")
            print(f"[DroidStartup] Replaced BootSplashActivity setContent in {kt} (callback: {cb_call})")
            patched_splash = True

if not patched_splash:
    print("[DroidStartup] WARNING: BootSplashActivity setContent not matched; check printed lines above.")
