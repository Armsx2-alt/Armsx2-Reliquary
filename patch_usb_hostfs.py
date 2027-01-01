#!/usr/bin/env python3
"""
Creates self-contained ReliquaryStorageMenu.kt (Custom PS2 HDD Wizard + Usb.fat32
MBR/FAT32 builder), auto-creates Usb.fat32 on startup, and mounts a guaranteed-visible
'HDD / USB' pill button onto Main's DecorView right beside DEV9 TOOLS [+].
"""
import re
from pathlib import Path

BASE = Path("src/platforms/android/app/src/main")
PKG_DIR = BASE / "java/com/armsx2"
PKG_DIR.mkdir(parents=True, exist_ok=True)

STORAGE_KT = '''package com.armsx2

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.Gravity
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

object ReliquaryStorageMenu {
    const val DEFAULT_USB_PATH = "/storage/emulated/0/Android/ArmReliquary/hostfs/Usb.fat32"
    private val HDD_LABELS = arrayOf("8 GiB Sparse", "20 GiB Sparse (FFXI/PSBBN)", "40 GiB Sparse (Official)", "120 GiB Sparse")
    private val HDD_GIB = longArrayOf(8L, 20L, 40L, 120L)
    private val USB_LABELS = arrayOf("512 MB (PS2 USB)", "2048 MB (2 GB)", "4096 MB (4 GB)", "8192 MB (8 GB)")
    private val USB_MB = intArrayOf(512, 2048, 4096, 8192)

    fun initOnMain(activity: Activity) {
        Thread {
            try {
                val usbFile = File(DEFAULT_USB_PATH)
                if (!usbFile.exists() || usbFile.length() == 0L) {
                    createPs2UsbImage(usbFile, 512)
                }
            } catch (_: Exception) {
            }
        }.start()

        activity.window?.decorView?.post {
            val decor = activity.window?.decorView as? ViewGroup ?: return@post
            if (decor.findViewWithTag<TextView>("reliquary_storage_pill") != null) return@post
            val d = activity.resources.displayMetrics.density
            val pill = TextView(activity).apply {
                tag = "reliquary_storage_pill"
                text = "HDD / USB"
                textSize = 11f
                typeface = Typeface.MONOSPACE
                setTextColor(0xFF38BDF8.toInt())
                setPadding((10 * d).toInt(), (5 * d).toInt(), (10 * d).toInt(), (5 * d).toInt())
                background = GradientDrawable().apply {
                    setColor(0xCC0B1220.toInt())
                    cornerRadius = 14 * d
                    setStroke((1 * d).toInt(), 0xFF38BDF8.toInt())
                }
                setOnClickListener { show(activity) }
            }
            val lp = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.TOP or Gravity.END
            ).apply {
                topMargin = (38 * d).toInt()
                rightMargin = (12 * d).toInt()
            }
            decor.addView(pill, lp)
        }
    }

    fun show(context: Context) {
        val d = context.resources.displayMetrics.density
        val pad = (16 * d).toInt()
        val root = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }

        val usbFile = File(DEFAULT_USB_PATH)
        val iniHdd = readIniHdd() ?: "/storage/emulated/0/Android/ArmReliquary/hdd/DEV9hdd.raw"

        val status = TextView(context).apply {
            text = "HDD: $iniHdd\\nUSB: ${if (usbFile.exists()) "${usbFile.length() / (1024L * 1024L)} MB (${usbFile.name})" else "Not created"}"
            textSize = 11f
            typeface = Typeface.MONOSPACE
            setPadding(0, 0, 0, (12 * d).toInt())
        }

        val hddHeader = TextView(context).apply {
            text = "1. Custom PS2 Hard Disk Wizard (.raw / .img / .vhd)"
            textSize = 14f
            setTypeface(null, Typeface.BOLD)
        }
        val hddDirInput = EditText(context).apply {
            setText(File(iniHdd).parent ?: "/storage/emulated/0/Android/ArmReliquary/hdd")
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            textSize = 12f
        }
        val hddNameInput = EditText(context).apply {
            setText(File(iniHdd).name.ifEmpty { "DEV9hdd.raw" })
            inputType = InputType.TYPE_CLASS_TEXT
            textSize = 12f
        }
        val hddSpinner = Spinner(context).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, HDD_LABELS)
            setSelection(1)
        }
        val apaCheck = CheckBox(context).apply {
            text = "Format PS2 APA + __mbr / __net / __system / __sysconf / __common"
            isChecked = true
            textSize = 12f
        }
        val overwriteHdd = CheckBox(context).apply {
            text = "Overwrite existing HDD file"
            isChecked = false
            textSize = 12f
        }
        val createHddBtn = Button(context).apply {
            text = "Create & Link PS2 HDD Image"
            setOnClickListener {
                val dir = hddDirInput.text.toString().trim()
                val name = hddNameInput.text.toString().trim().ifEmpty { "DEV9hdd.raw" }
                val gib = HDD_GIB[hddSpinner.selectedItemPosition]
                Toast.makeText(context, "Creating ${gib} GiB $name...", Toast.LENGTH_SHORT).show()
                Thread {
                    val res = createSparseHdd(dir, name, gib, apaCheck.isChecked, overwriteHdd.isChecked)
                    Handler(Looper.getMainLooper()).post {
                        res.onSuccess { path ->
                            writeIniHdd(path)
                            status.text = "HDD: $path\\nUSB: ${if (usbFile.exists()) "${usbFile.length() / (1024L * 1024L)} MB (${usbFile.name})" else "Not created"}"
                            Toast.makeText(context, "Linked $path to PCSX2.ini", Toast.LENGTH_LONG).show()
                        }.onFailure { e ->
                            Toast.makeText(context, "HDD Error: ${e.message}", Toast.LENGTH_LONG).show()
                        }
                    }
                }.start()
            }
        }
        val usbHeader = TextView(context).apply {
            text = "2. Virtual USB Mass Storage (Usb.fat32)"
            textSize = 14f
            setTypeface(null, Typeface.BOLD)
            setPadding(0, (16 * d).toInt(), 0, (4 * d).toInt())
        }
        val usbSpinner = Spinner(context).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, USB_LABELS)
            setSelection(0)
        }
        val overwriteUsb = CheckBox(context).apply {
            text = "Overwrite existing Usb.fat32"
            isChecked = false
            textSize = 12f
        }
        val createUsbBtn = Button(context).apply {
            text = "Create / Format Usb.fat32"
            setOnClickListener {
                val mb = USB_MB[usbSpinner.selectedItemPosition]
                if (usbFile.exists() && usbFile.length() > 0L && !overwriteUsb.isChecked) {
                    Toast.makeText(context, "Check Overwrite to reformat Usb.fat32", Toast.LENGTH_SHORT).show()
                    return@setOnClickListener
                }
                Thread {
                    val res = runCatching {
                        if (usbFile.exists()) usbFile.delete()
                        createPs2UsbImage(usbFile, mb)
                    }
                    Handler(Looper.getMainLooper()).post {
                        res.onSuccess {
                            status.text = "HDD: ${readIniHdd() ?: iniHdd}\\nUSB: ${mb} MB (Usb.fat32)"
                            Toast.makeText(context, "Usb.fat32 (${mb} MB) ready!", Toast.LENGTH_LONG).show()
                        }.onFailure { e ->
                            Toast.makeText(context, "USB Error: ${e.message}", Toast.LENGTH_LONG).show()
                        }
                    }
                }.start()
            }
        }

        root.addView(status)
        root.addView(hddHeader)
        root.addView(hddDirInput)
        root.addView(hddNameInput)
        root.addView(hddSpinner)
        root.addView(apaCheck)
        root.addView(overwriteHdd)
        root.addView(createHddBtn)
        root.addView(usbHeader)
        root.addView(usbSpinner)
        root.addView(overwriteUsb)
        root.addView(createUsbBtn)

        AlertDialog.Builder(context)
            .setTitle("Reliquary HDD & USB Storage")
            .setView(ScrollView(context).apply { addView(root) })
            .setPositiveButton("Close", null)
            .show()
    }

    private fun createSparseHdd(dirPath: String, name: String, gib: Long, apa: Boolean, overwrite: Boolean): Result<String> = runCatching {
        val dir = File(dirPath).apply { mkdirs() }
        val out = File(dir, name)
        if (out.exists() && !overwrite) throw IllegalStateException("File exists (check Overwrite)")
        if (out.exists()) out.delete()
        val bytes = gib * 1024L * 1024L * 1024L
        RandomAccessFile(out, "rw").use { raf ->
            raf.setLength(bytes)
            raf.seek(bytes - 512L)
            raf.write(ByteArray(512))
            if (apa) {
                val totalSectors = (bytes / 512L).toInt()
                val specs = listOf(
                    Triple("__mbr", 0, 262144),
                    Triple("__net", 262144, 262144),
                    Triple("__system", 524288, 524288),
                    Triple("__sysconf", 1048576, 524288),
                    Triple("__common", 1572864, 1048576)
                ).filter { it.second + it.third <= totalSectors }
                for (i in specs.indices) {
                    val (partName, sec, len) = specs[i]
                    val next = if (i + 1 < specs.size) specs[i + 1].second else 0
                    val prev = if (i > 0) specs[i - 1].second else specs.last().second
                    val hdr = ByteBuffer.allocate(1024).order(ByteOrder.LITTLE_ENDIAN)
                    hdr.putInt(4, 0x00415041)
                    hdr.putInt(8, next)
                    hdr.putInt(12, prev)
                    partName.toByteArray(Charsets.US_ASCII).forEachIndexed { idx, b -> if (idx < 32) hdr.put(16 + idx, b) }
                    hdr.putInt(0x50, sec)
                    hdr.putInt(0x54, len)
                    hdr.putShort(0x58, if (i == 0) 0x0001 else 0x0100)
                    var sum = 0
                    for (off in 4 until 1024 step 4) sum += hdr.getInt(off)
                    hdr.putInt(0, sum)
                    raf.seek(sec.toLong() * 512L)
                    raf.write(hdr.array())
                }
            }
        }
        out.absolutePath
    }

    fun createPs2UsbImage(outFile: File, sizeMb: Int = 512) {
        val sectorSize = 512
        val totalSectors = (sizeMb.toLong() * 1024L * 1024L) / sectorSize
        val partStart = 2048
        val partSectors = (totalSectors - partStart).toInt()
        val spc = if (sizeMb <= 2048) 8 else 16
        val rsvd = 32
        val fatSize = ((partSectors - rsvd) + ((256 * spc) + 1)) / ((256 * spc) + 2)

        val mbr = ByteArray(512)
        val mbrBuf = ByteBuffer.wrap(mbr).order(ByteOrder.LITTLE_ENDIAN)
        mbr[446] = 0x00
        mbr[447] = 0xFE.toByte(); mbr[448] = 0xFF.toByte(); mbr[449] = 0xFF.toByte()
        mbr[450] = 0x0B
        mbr[451] = 0xFE.toByte(); mbr[452] = 0xFF.toByte(); mbr[453] = 0xFF.toByte()
        mbrBuf.putInt(454, partStart); mbrBuf.putInt(458, partSectors)
        mbr[510] = 0x55; mbr[511] = 0xAA.toByte()

        val vbr = ByteArray(512)
        val vbrBuf = ByteBuffer.wrap(vbr).order(ByteOrder.LITTLE_ENDIAN)
        vbr[0] = 0xEB.toByte(); vbr[1] = 0x58; vbr[2] = 0x90.toByte()
        "MSDOS5.0".toByteArray(Charsets.US_ASCII).copyInto(vbr, 3)
        vbrBuf.putShort(11, 512); vbr[13] = spc.toByte(); vbrBuf.putShort(14, rsvd.toShort()); vbr[16] = 2
        vbr[21] = 0xF8.toByte(); vbrBuf.putShort(24, 63); vbrBuf.putShort(26, 255)
        vbrBuf.putInt(28, partStart); vbrBuf.putInt(32, partSectors); vbrBuf.putInt(36, fatSize)
        vbrBuf.putInt(44, 2); vbrBuf.putShort(48, 1); vbrBuf.putShort(50, 6)
        vbr[64] = 0x80.toByte(); vbr[66] = 0x29; vbrBuf.putInt(67, 0x12345678)
        "PS2_USB    ".toByteArray(Charsets.US_ASCII).copyInto(vbr, 71)
        "FAT32   ".toByteArray(Charsets.US_ASCII).copyInto(vbr, 82)
        vbr[510] = 0x55; vbr[511] = 0xAA.toByte()

        val fsinfo = ByteArray(512)
        val fsBuf = ByteBuffer.wrap(fsinfo).order(ByteOrder.LITTLE_ENDIAN)
        fsBuf.putInt(0, 0x41615252); fsBuf.putInt(484, 0x61417272)
        fsBuf.putInt(488, ((partSectors - rsvd - (2 * fatSize)) / spc) - 1); fsBuf.putInt(492, 3)
        fsinfo[510] = 0x55; fsinfo[511] = 0xAA.toByte()

        val fat0 = ByteArray(512)
        ByteBuffer.wrap(fat0).order(ByteOrder.LITTLE_ENDIAN).apply {
            putInt(0, 0x0FFFFFF8); putInt(4, -1); putInt(8, 0x0FFFFFFF)
        }

        outFile.parentFile?.mkdirs()
        RandomAccessFile(outFile, "rw").use { raf ->
            raf.setLength(totalSectors * sectorSize)
            raf.seek(0L); raf.write(mbr)
            val pOff = partStart.toLong() * sectorSize
            raf.seek(pOff); raf.write(vbr); raf.seek(pOff + 512L); raf.write(fsinfo)
            raf.seek(pOff + 6L * 512L); raf.write(vbr); raf.seek(pOff + 7L * 512L); raf.write(fsinfo)
            val f1 = pOff + rsvd.toLong() * 512L
            raf.seek(f1); raf.write(fat0)
            raf.seek(f1 + fatSize.toLong() * 512L); raf.write(fat0)
        }
    }

    private fun readIniHdd(): String? {
        val ini = File("/storage/emulated/0/Android/ArmReliquary/inis/PCSX2.ini")
        if (!ini.exists()) return null
        return ini.readLines().firstOrNull { it.trim().startsWith("HddFile") }?.substringAfter("=", "")?.trim()?.takeIf { it.isNotEmpty() }
    }

    private fun writeIniHdd(path: String) {
        val ini = File("/storage/emulated/0/Android/ArmReliquary/inis/PCSX2.ini")
        if (!ini.exists()) return
        val lines = ini.readLines().toMutableList()
        var inDev9 = false; var hitE = false; var hitF = false
        for (i in lines.indices) {
            val t = lines[i].trim()
            if (t.startsWith("[")) inDev9 = t.equals("[DEV9/Hdd]", ignoreCase = true)
            else if (inDev9 && t.startsWith("HddEnable")) { lines[i] = "HddEnable = true"; hitE = true }
            else if (inDev9 && t.startsWith("HddFile")) { lines[i] = "HddFile = $path"; hitF = true }
        }
        if (!hitE || !hitF) {
            lines.add("\\n[DEV9/Hdd]")
            if (!hitE) lines.add("HddEnable = true")
            if (!hitF) lines.add("HddFile = $path")
        }
        ini.writeText(lines.joinToString("\\n") + "\\n")
      }
      }
       '''

(PKG_DIR / "ReliquaryStorageMenu.kt").write_text(STORAGE_KT, encoding="utf-8")

main_kt = PKG_DIR / "Main.kt"
if main_kt.exists():
    code = main_kt.read_text(encoding="utf-8")
    if "ReliquaryStorageMenu" not in code:
        code = re.sub(
            r'(super\.onCreate\([^)]*\))',
            r'\1\n        ReliquaryStorageMenu.initOnMain(this)',
            code,
            count=1,
        )
        main_kt.write_text(code, encoding="utf-8")
        print("[StorageMenu] Attached floating HDD / USB button & auto-USB builder to Main.kt")

for target_name in ("MainActivity.kt", "Main.kt"):
    target_kt = PKG_DIR / target_name
    if target_kt.exists():
        code = target_kt.read_text(encoding="utf-8")
        if "ReliquaryStorageMenu" not in code:
            code = re.sub(
                r'(super\.onCreate\([^)]*\))',
                r'\1\n        ReliquaryStorageMenu.initOnMain(this)',
                code,
                count=1,
            )
            target_kt.write_text(code, encoding="utf-8")
            print(f"[StorageMenu] Attached HDD / USB button & auto-USB builder to {target_kt}")

