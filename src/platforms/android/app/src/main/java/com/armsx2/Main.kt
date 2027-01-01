package com.armsx2

import com.armsx2.runtime.MainActivityRuntime

class Main : MainActivityRuntime() {
    private var isPipActive: Boolean = false


    private var pipConsoleView: android.widget.TextView? = null
    private var dev9ToolsContainer: android.widget.LinearLayout? = null
    private var dev9ToggleBtn: android.widget.TextView? = null
    private var usbToggleBtn: android.widget.TextView? = null
    private val pipLogHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val pipLogRunnable = object : Runnable {
        override fun run() {
            if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O && isInPictureInPictureMode) {
                val tv = pipConsoleView
                if (tv != null) {
                    val files = listOfNotNull(
                        java.io.File("/storage/emulated/0/Android/ArmReliquary/logs/emulog.txt"),
                        getExternalFilesDir(null)?.let { java.io.File(it, "logs/emulog.txt") },
                        java.io.File(filesDir, "logs/emulog.txt")
                    )
                    val logFile = files.filter { it.exists() && it.canRead() }.maxByOrNull { it.lastModified() }
                    if (logFile == null) tv.text = "[Armsx2-Reliquary] Waiting for emulog.txt..."
                    else java.io.RandomAccessFile(logFile, "r").use { raf ->
                        val n = minOf(raf.length(), 4096L).toInt(); raf.seek(raf.length() - n)
                        val b = ByteArray(n); raf.readFully(b)
                        tv.text = String(b, Charsets.UTF_8).lines().filter { it.isNotBlank() }.takeLast(18).joinToString("\n")
                    }
                }
                pipLogHandler.postDelayed(this, 500L)
            }
        }
    }
    private fun ensureDev9ToggleButton() {
        if (dev9ToolsContainer != null) return
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return

        val drawer = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
        }
        val itemsBox = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            visibility = android.view.View.GONE
        }

        fun makePill(): android.widget.TextView = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 10, 16, 10)
            setBackgroundColor(0xCC0B0E14.toInt())
        }

        val headerBtn = makePill().apply {
            text = "DEV9 TOOLS [+]"
            setTextColor(0xFFFFFFFF.toInt())
            setOnClickListener {
                val expanding = itemsBox.visibility != android.view.View.VISIBLE
                itemsBox.visibility = if (expanding) android.view.View.VISIBLE else android.view.View.GONE
                text = if (expanding) "DEV9 TOOLS [-]" else "DEV9 TOOLS [+]"
            }
        }

        val itemLp = android.widget.LinearLayout.LayoutParams(-2, -2).apply { topMargin = 6 }

        // 1. ETH: ON / OFF
        val ethFlag = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_eth_disabled.flag")
        val ethBtn = makePill().apply {
            fun refresh() {
                val on = !ethFlag.exists()
                text = if (on) "ETH: ON" else "ETH: OFF"
                setTextColor(if (on) 0xFF4AF626.toInt() else 0xFFFF5555.toInt())
            }
            refresh()
            setOnClickListener {
                try {
                    ethFlag.parentFile?.mkdirs()
                    if (ethFlag.exists()) ethFlag.delete() else ethFlag.writeText("0")
                    refresh()
                    android.widget.Toast.makeText(context, "DEV9 $text (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }

        // 2. USB: OTG / fat32.img (with file validator)
        val usbFlag = java.io.File("/storage/emulated/0/Android/ArmReliquary/usb_msd_enabled.flag")
        val usbPathCfg = java.io.File("/storage/emulated/0/Android/ArmReliquary/usb_msd_path.txt")
        fun resolveUsbImg(): java.io.File {
            val p = if (usbPathCfg.exists()) usbPathCfg.readText().trim() else ""
            return java.io.File(if (p.isNotEmpty()) p else "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img")
        }
        val usbBtn = makePill().apply {
            fun refresh() {
                val active = usbFlag.exists()
                val target = resolveUsbImg()
                val valid = target.exists() && target.isFile && target.length() > 0L
                text = when {
                    !active -> "USB: OTG"
                    valid -> "USB: ${target.name}"
                    else -> "USB: MISSING!"
                }
                setTextColor(when {
                    !active -> 0xFF66D9EF.toInt()
                    valid -> 0xFF4AF626.toInt()
                    else -> 0xFFFF5555.toInt()
                })
            }
            refresh()
            setOnClickListener {
                try {
                    usbFlag.parentFile?.mkdirs()
                    if (usbFlag.exists()) {
                        usbFlag.delete()
                        refresh()
                        android.widget.Toast.makeText(context, "Switched to Physical USB OTG", android.widget.Toast.LENGTH_SHORT).show()
                    } else {
                        usbFlag.writeText("1")
                        refresh()
                        val f = resolveUsbImg()
                        val msg = if (f.exists() && f.isFile) "Virtual USB ON -> ${f.name} (${f.length() / (1024 * 1024)} MB)"
                                  else "WARNING: Invalid path or missing file at ${f.absolutePath}"
                        android.widget.Toast.makeText(context, msg, android.widget.Toast.LENGTH_LONG).show()
                    }
                } catch (_: Exception) {}
            }
        }

        // 3. MAC: Custom / Unique PS2 MAC
        val macFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_mac.txt")
        fun ensureMac(): String {
            macFile.parentFile?.mkdirs()
            if (macFile.exists()) {
                val cur = macFile.readText().trim()
                if (cur.matches(Regex("^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$"))) return cur.uppercase()
            }
            val bytes = ByteArray(6).also { java.util.Random().nextBytes(it) }
            bytes[0] = ((bytes[0].toInt() and 0xFE) or 0x02).toByte()
            val gen = bytes.joinToString(":") { "%02X".format(it) }
            macFile.writeText(gen + "\n")
            return gen
        }
        val macBtn = makePill().apply {
            fun refresh() {
                text = "MAC: " + ensureMac()
                setTextColor(0xFFFFD866.toInt())
            }
            refresh()
            setOnClickListener {
                try {
                    if (macFile.exists()) macFile.delete()
                    val nextMac = ensureMac()
                    refresh()
                    android.widget.Toast.makeText(context, "New MAC: $nextMac (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }

        // 4. MTU: 1500 / 1400 / 1360 / 1280 / 1100 / 1000
        val mtuFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_mtu.txt")
        val mtuPresets = listOf(1500, 1400, 1360, 1280)
        fun readMtu(): Int {
            mtuFile.parentFile?.mkdirs()
            val v = if (mtuFile.exists()) mtuFile.readText().trim().toIntOrNull() else null
            return if (v != null && v in 576..1500) v else 1500
        }
        val mtuBtn = makePill().apply {
            fun refresh() {
                text = "MTU: " + readMtu()
                setTextColor(0xFFAE81FF.toInt())
            }
            refresh()
            setOnClickListener {
                try {
                    val cur = readMtu()
                    val next = mtuPresets[(mtuPresets.indexOf(cur) + 1) % mtuPresets.size]
                    mtuFile.writeText("$next\n")
                    refresh()
                    android.widget.Toast.makeText(context, "DEV9 MTU set to $next (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }

        itemsBox.addView(ethBtn, itemLp)
        itemsBox.addView(usbBtn, itemLp)
        itemsBox.addView(macBtn, itemLp)
        itemsBox.addView(mtuBtn, itemLp)
        drawer.addView(headerBtn)
        drawer.addView(itemsBox)

        val lp = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.START
            topMargin = 24; leftMargin = 24
        }
        root.addView(drawer, lp)
        dev9ToolsContainer = drawer
        dev9ToggleBtn = ethBtn
    }
    override fun onResume() {
        super.onResume()
        runCatching { ensureDev9ToggleButton() }
    }
    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            try { isPipActive = enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().build()) } catch (_: Exception) {}
        }
    }
    override fun onPictureInPictureModeChanged(isInPictureInPictureMode: Boolean, newConfig: android.content.res.Configuration) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return
        dev9ToolsContainer?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE
        usbToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE
        if (isInPictureInPictureMode) {
            if (pipConsoleView == null) {
                pipConsoleView = android.widget.TextView(this).apply {
                    setBackgroundColor(0xD90B0E14.toInt()); setTextColor(0xFF4AF626.toInt()); textSize = 7.5f
                    typeface = android.graphics.Typeface.MONOSPACE; setPadding(10, 6, 10, 6)
                    gravity = android.view.Gravity.BOTTOM or android.view.Gravity.START
                }
                root.addView(pipConsoleView, android.widget.FrameLayout.LayoutParams(-1, -1))
            }
            pipConsoleView?.visibility = android.view.View.VISIBLE; pipLogHandler.post(pipLogRunnable)
        } else {
            pipLogHandler.removeCallbacks(pipLogRunnable); pipConsoleView?.visibility = android.view.View.GONE
        }
    }


private var ps2UsbKeyboardEnabled = false

private fun setPs2UsbKeyboardState(enabled: Boolean) {
    ps2UsbKeyboardEnabled = enabled
    try {
        val iniFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/inis/PCSX2.ini")
        if (iniFile.exists()) {
            val text = iniFile.readText(Charsets.UTF_8)
            val targetLine = if (enabled) "Type = hidkbd" else "Type = None"
            val updated = if (!text.contains("[USB1]")) {
                text + "\n[USB1]\n$targetLine\n"
            } else {
                text.replace(
                    Regex("(\\[USB1\\][\\s\\S]*?)(?=\\n\\[|$)"),
                    "[USB1]\n$targetLine\n"
                )
            }
            iniFile.writeText(updated, Charsets.UTF_8)
        }
    } catch (_: Exception) {
    }

    try {
        val imm = getSystemService(android.content.Context.INPUT_METHOD_SERVICE) as? android.view.inputmethod.InputMethodManager
        window.decorView.requestFocus()
        if (enabled) {
            @Suppress("DEPRECATION")
            imm?.toggleSoftInput(android.view.inputmethod.InputMethodManager.SHOW_FORCED, 0)
        } else {
            imm?.hideSoftInputFromWindow(window.decorView.windowToken, 0)
        }
    } catch (_: Exception) {
    }
}

}
