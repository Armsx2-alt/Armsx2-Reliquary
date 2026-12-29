#!/usr/bin/env python3
"""Tools menu: log analyzer, file checker, bug report zip. Run after patch_log_and_trace.py."""
from pathlib import Path

J = Path("src/platforms/android/app/src/main/java/com/armsx2")

KOTLIN = r'''package com.armsx2

import android.app.Activity
import android.app.AlertDialog
import android.content.ContentValues
import android.content.Intent
import android.os.Build
import android.provider.MediaStore
import com.armsx2.bugreport.Scrubber
import com.armsx2.runtime.MainActivityRuntime
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlin.concurrent.thread

object ReliquaryTools {
    private fun log() = MainActivityRuntime.dataRootOrNull()?.let { File(it, "logs/emulog.txt") }?.takeIf { it.isFile }

    private fun show(a: Activity, title: String, text: String) = a.runOnUiThread {
        if (!a.isFinishing) AlertDialog.Builder(a).setTitle(title).setMessage(text).setPositiveButton("OK", null).show()
    }

    private fun background(a: Activity, title: String, work: () -> Unit) {
        thread { runCatching(work).onFailure { show(a, title, "Failed: ${it.message}") } }
    }

    fun analyze(a: Activity) = background(a, "Log analyzer") {
        val f = log() ?: return@background show(a, "Log analyzer", "No emulog.txt yet.")
        val bad = Regex("(Send|Recv|Connect) error|Bad TCP numbers|unexpected acknowledgement|RX queue full|Discarding \\d+ bytes")
        val trace = Regex("\\[TCP-TRACE] port=(\\d+) unacked=(\\d+)")
        var resends = 0
        var closed = 0
        var errors = 0
        var last = ""
        var same = 0
        var paused = false
        var pausedResends = 0
        var pausedErrors = 0
        val pausedStalls = sortedSetOf<String>()
        val found = ArrayDeque<String>()
        fun note(s: String) { found.addLast(s.take(160)); if (found.size > 15) found.removeFirst() }
        f.useLines { lines ->
            for (line in lines) {
                // A paused game cannot acknowledge anything, so count what happens then separately.
                if ("(VMManager) Pausing..." in line) { paused = true; same = 0 }
                if ("(VMManager) Resuming..." in line) { paused = false; same = 0 }
                val t = trace.find(line)
                if (t != null) {
                    val key = t.value
                    same = if (key == last) same + 1 else 1
                    last = key
                    if (same == 3 && t.groupValues[2] != "0") {
                        if (paused) pausedStalls.add(t.groupValues[1])
                        else note("STALL port ${t.groupValues[1]}, ${t.groupValues[2]} bytes unacked")
                    }
                }
                if ("[TCP-RETX]" in line) { if (paused) pausedResends++ else resends++ }
                if ("Closed Dead TCP Connection" in line) closed++
                if (bad.containsMatchIn(line)) {
                    if (paused) pausedErrors++ else { errors++; note(line) }
                }
            }
        }
        val duringPause = if (pausedResends == 0 && pausedErrors == 0 && pausedStalls.isEmpty()) "" else
            "While paused (expected, not counted above):\nResends: $pausedResends\nErrors: $pausedErrors" +
            (if (pausedStalls.isEmpty()) "" else "\nStalled ports: ${pausedStalls.joinToString()}") + "\n\n"
        show(a, "Log analyzer", "Resends: $resends\nClosed connections: $closed\nErrors: $errors\n\n" + duringPause +
            found.joinToString("\n\n").ifEmpty { "No stalls or errors found." })
    }

    fun checkFiles(a: Activity) = background(a, "File checker") {
        val bios = MainActivityRuntime.internalBiosDir(a).listFiles().orEmpty().filter { it.isFile }
        val keys = listOf("civ.bin", "eks.bin", "cks.bin", "kek.bin").joinToString("\n") {
            val k = File("/storage/emulated/0/Android/ArmReliquary/bios", it)
            "$it: " + if (k.canRead() && k.length() > 0) "found" else "MISSING or unreadable"
        }
        val list = bios.joinToString("\n") { "${it.name} (${it.length() / 1024} KB)" }.ifEmpty { "nothing found" }
        show(a, "File checker", "BIOS folder:\n$list\n\nMagicGate keys:\n$keys\n\nLog: " + if (log() != null) "found" else "not yet created")
    }

    fun confirmReport(a: Activity) {
        AlertDialog.Builder(a).setTitle("Bug report zip")
            .setMessage("Includes the log and device info. No BIOS or key files. Some personal details may remain in the log, so check it before sharing.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Create") { _, _ -> report(a) }
            .show()
    }

    private fun report(a: Activity) = background(a, "Bug report") {
        if (Build.VERSION.SDK_INT < 29) return@background show(a, "Bug report", "Needs Android 10 or newer.")
        val f = log() ?: return@background show(a, "Bug report", "No emulog.txt yet.")
        val scrub = Scrubber(listOfNotNull(MainActivityRuntime.dataRootOrNull()))
        val address = Regex("\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b|\\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\\b")
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, "reliquary-report-${System.currentTimeMillis()}.zip")
            put(MediaStore.MediaColumns.MIME_TYPE, "application/zip")
        }
        val uri = a.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: error("could not create file")
        ZipOutputStream(a.contentResolver.openOutputStream(uri) ?: error("could not open file")).use { zip ->
            val app = a.packageManager.getPackageInfo(a.packageName, 0)
            zip.putNextEntry(ZipEntry("info.txt"))
            zip.write("${Build.MANUFACTURER} ${Build.MODEL}\nAndroid ${Build.VERSION.RELEASE}\nApp ${app.versionName} (${app.longVersionCode})\n".toByteArray())
            zip.putNextEntry(ZipEntry("emulog.txt"))
            f.useLines { lines ->
                for (line in lines) zip.write((address.replace(scrub.text(line), "[address]") + "\n").toByteArray())
            }
        }
        val send = Intent(Intent.ACTION_SEND).setType("application/zip")
            .putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        a.runOnUiThread { a.startActivity(Intent.createChooser(send, "Share bug report")) }
    }
}
'''

main = J / "Main.kt"
code = main.read_text(encoding="utf-8")
anchor = "        itemsBox.addView(logBtn, itemLp)\n"
if code.count(anchor) != 1:
    raise SystemExit(f"Main.kt: expected one LOG WINDOW button, found {code.count(anchor)}")
buttons = "".join(
    f'''        itemsBox.addView(makePill().apply {{
            text = "{label}"
            setTextColor(0xFFFFFFFF.toInt())
            setOnClickListener {{ com.armsx2.ReliquaryTools.{fn}(this@Main) }}
        }}, itemLp)
''' for label, fn in (("ANALYZE LOG", "analyze"), ("CHECK FILES", "checkFiles"), ("BUG REPORT ZIP", "confirmReport")))
(J / "ReliquaryTools.kt").write_text(KOTLIN, encoding="utf-8")
main.write_text(code.replace(anchor, anchor + buttons), encoding="utf-8")
print("Added Reliquary tools")
