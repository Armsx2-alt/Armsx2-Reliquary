package com.armsx2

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
