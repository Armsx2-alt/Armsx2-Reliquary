#!/usr/bin/env python3
"""Steam Deck style performance HUD, toggled by a HUD pill in the DEV9 tools list."""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")
package = re.search(r"^package\s+([\w.]+)", code, re.M).group(1)

anchor = "        itemsBox.addView(logBtn, itemLp)\n"
if code.count(anchor) != 1:
    raise SystemExit(f"{main}: expected one LOG WINDOW pill")
code = code.replace(anchor, anchor + '''        val hudBtn = makePill().apply {
            text = "PERF HUD"
            setTextColor(0xFFFFFFFF.toInt())
            setOnClickListener { ReliquaryHud.toggle(this@Main) }
        }
        itemsBox.addView(hudBtn, itemLp)
        hudBtn.post { ReliquaryHud.restore(this@Main) }
''')
main.write_text(code, encoding="utf-8")

HUD = r'''package __PACKAGE__

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Canvas
import android.graphics.Paint
import android.os.BatteryManager
import android.os.Debug
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.ForegroundColorSpan
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import kr.co.iefriends.pcsx2.NativeApp
import java.util.Locale
import kotlin.math.abs

object ReliquaryHud {
    private const val TAG = "reliquary_hud"

    private fun prefs(a: Activity) = a.getSharedPreferences(TAG, Context.MODE_PRIVATE)

    fun toggle(a: Activity) {
        val on = a.window.decorView.findViewWithTag<View>(TAG) == null
        prefs(a).edit().putBoolean("on", on).apply()
        if (on) show(a) else a.window.decorView.findViewWithTag<View>(TAG)?.let {
            (it.parent as ViewGroup).removeView(it)
        }
    }

    fun restore(a: Activity) {
        if (prefs(a).getBoolean("on", false)) show(a)
    }

    private class Graph(c: Context) : View(c) {
        private val values = FloatArray(60)
        private val paint = Paint().apply { color = 0xFF4ADE80.toInt(); strokeWidth = 3f }
        fun push(v: Float) {
            System.arraycopy(values, 1, values, 0, values.size - 1)
            values[values.size - 1] = v
            invalidate()
        }
        override fun onDraw(canvas: Canvas) {
            val step = width / (values.size - 1f)
            fun y(v: Float) = height - 2f - (v / 60f).coerceIn(0f, 1f) * (height - 4f)
            for (i in 1 until values.size)
                canvas.drawLine((i - 1) * step, y(values[i - 1]), i * step, y(values[i]), paint)
        }
    }

    private fun show(a: Activity) {
        if (a.window.decorView.findViewWithTag<View>(TAG) != null) return
        val dp = a.resources.displayMetrics.density
        fun label() = TextView(a).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setTextColor(0xFFFFFFFF.toInt())
        }
        val fps = label()
        val graph = Graph(a)
        val rest = label()
        val bar = LinearLayout(a).apply {
            tag = TAG
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(0xB3000000.toInt())
            setPadding((6 * dp).toInt(), (2 * dp).toInt(), (6 * dp).toInt(), (2 * dp).toInt())
            addView(fps)
            addView(graph, LinearLayout.LayoutParams((60 * dp).toInt(), (12 * dp).toInt()).apply {
                marginStart = (4 * dp).toInt(); marginEnd = (4 * dp).toInt()
            })
            addView(rest)
        }
        a.addContentView(bar, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply { topMargin = (44 * dp).toInt() })

        val thread = HandlerThread(TAG).apply { start() }
        val worker = Handler(thread.looper)
        val cores = Runtime.getRuntime().availableProcessors()
        var lastCpu = android.os.Process.getElapsedCpuTime()
        var lastWall = SystemClock.elapsedRealtime()
        var ram = 0f
        var tick = 0
        worker.post(object : Runnable {
            override fun run() {
                if (tick > 2 && !bar.isAttachedToWindow) { thread.quitSafely(); return }
                val cpuNow = android.os.Process.getElapsedCpuTime()
                val wallNow = SystemClock.elapsedRealtime()
                val cpu = 100f * (cpuNow - lastCpu) / ((wallNow - lastWall).coerceAtLeast(1) * cores)
                lastCpu = cpuNow; lastWall = wallNow
                // Reading memory use is slow, so only every 5 seconds
                if (tick++ % 5 == 0) {
                    val info = Debug.MemoryInfo()
                    Debug.getMemoryInfo(info)
                    ram = info.totalPss / 1048576f
                }
                val battery = a.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val percent = battery?.getIntExtra(BatteryManager.EXTRA_LEVEL, 0) ?: 0
                val temp = (battery?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0) ?: 0) / 10f
                val volts = (battery?.getIntExtra(BatteryManager.EXTRA_VOLTAGE, 0) ?: 0) / 1000f
                val charging = (battery?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0
                val raw = a.getSystemService(BatteryManager::class.java)
                    .getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW)
                // Some phones report mA, others microamps
                val amps = if (abs(raw.toLong()) < 20000) abs(raw) / 1000f else abs(raw.toLong()) / 1000000f
                val frames = NativeApp.getFPS()
                val text = SpannableStringBuilder()
                fun add(name: String, color: Long, value: String) {
                    val start = text.length
                    text.append(name)
                    text.setSpan(ForegroundColorSpan(color.toInt()), start, text.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    text.append(' ').append(value).append("  ")
                }
                fun f(format: String, vararg args: Any) = String.format(Locale.US, format, *args)
                add("CPU", 0xFF38BDF8, f("%.0f%%", cpu))
                add("EE", 0xFF38BDF8, f("%.0f%%", NativeApp.getCpuThreadUsage()))
                add("GS", 0xFF38BDF8, f("%.0f%%", NativeApp.getGsThreadUsage()))
                add("GPU", 0xFF4ADE80, f("%.0f%%", NativeApp.getGpuUsage()))
                add("RAM", 0xFFF472B6, f("%.1fG", ram))
                add("BATT", 0xFFF87171, f("%d%% %.1fW%s %.0f\u00B0C", percent, amps * volts, if (charging) " CHG" else "", temp))
                text.append(java.text.SimpleDateFormat("HH:mm", Locale.US).format(java.util.Date()))
                a.runOnUiThread {
                    val head = SpannableStringBuilder(f("FPS %.0f", frames))
                    head.setSpan(ForegroundColorSpan(0xFFF87171.toInt()), 0, 3, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    fps.text = head
                    graph.push(frames)
                    rest.text = text
                }
                worker.postDelayed(this, 1000)
            }
        })
    }
}
'''
(main.parent / "ReliquaryHud.kt").write_text(HUD.replace("__PACKAGE__", package), encoding="utf-8")
print("Added performance HUD")
