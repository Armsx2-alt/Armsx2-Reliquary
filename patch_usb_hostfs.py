#!/usr/bin/env python3
"""
Builds native Android Kotlin ReliquaryUsbBuilder.kt (MBR + FAT32 Usb.fat32 generator)
and ReliquaryStorageMenu.kt (unified HDD & USB Storage Manager dialog), and hooks them
into the OPTIONS navigation drawer, DEV9 TOOLS [+] pill bar, and Main.onCreate.
"""
import re
from pathlib import Path

BASE = Path("src/platforms/android/app/src/main")
PKG_DIR = BASE / "java/com/armsx2"
UI_DIR = BASE / "java/com/armsx2/ui"
PKG_DIR.mkdir(parents=True, exist_ok=True)

USB_KT = '''package com.armsx2

import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

object ReliquaryUsbBuilder {
    const val DEFAULT_USB_PATH = "/storage/emulated/0/Android/ArmReliquary/hostfs/Usb.fat32"

    fun ensureDefaultUsbImage(sizeMb: Int = 512) {
        Thread {
            try {
                val usbFile = File(DEFAULT_USB_PATH)
                if (!usbFile.exists() || usbFile.length() == 0L) {
                    createPs2UsbImage(usbFile, sizeMb)
                }
            } catch (_: Exception) {
            }
        }.start()
    }

    fun createPs2UsbImage(outFile: File, sizeMb: Int = 512) {
        val sectorSize = 512
        val totalSectors = (sizeMb.toLong() * 1024L * 1024L) / sectorSize
        val partStart = 2048
        val partSectors = (totalSectors - partStart).toInt()
        if (partSectors < 65536) {
            throw IllegalArgumentException("Image size must be at least 64 MB for valid FAT32.")
        }

        val sectorsPerCluster = if (sizeMb <= 2048) 8 else 16
        val reservedSectors = 32
        val numFats = 2

        val tmp1 = partSectors - reservedSectors
        val tmp2 = (256 * sectorsPerCluster) + numFats
        val fatSize = (tmp1 + (tmp2 - 1)) / tmp2

        val mbr = ByteArray(512)
        val mbrBuf = ByteBuffer.wrap(mbr).order(ByteOrder.LITTLE_ENDIAN)
        mbr[446] = 0x00
        mbr[447] = 0xFE.toByte(); mbr[448] = 0xFF.toByte(); mbr[449] = 0xFF.toByte()
        mbr[450] = 0x0B
        mbr[451] = 0xFE.toByte(); mbr[452] = 0xFF.toByte(); mbr[453] = 0xFF.toByte()
        mbrBuf.putInt(454, partStart)
        mbrBuf.putInt(458, partSectors)
        mbr[510] = 0x55; mbr[511] = 0xAA.toByte()

        val vbr = ByteArray(512)
        val vbrBuf = ByteBuffer.wrap(vbr).order(ByteOrder.LITTLE_ENDIAN)
        vbr[0] = 0xEB.toByte(); vbr[1] = 0x58; vbr[2] = 0x90.toByte()
        "MSDOS5.0".toByteArray(Charsets.US_ASCII).copyInto(vbr, 3)
        vbrBuf.putShort(11, sectorSize.toShort())
        vbr[13] = sectorsPerCluster.toByte()
        vbrBuf.putShort(14, reservedSectors.toShort())
        vbr[16] = numFats.toByte()
        vbr[21] = 0xF8.toByte()
        vbrBuf.putShort(24, 63)
        vbrBuf.putShort(26, 255)
        vbrBuf.putInt(28, partStart)
        vbrBuf.putInt(32, partSectors)
        vbrBuf.putInt(36, fatSize)
        vbrBuf.putInt(44, 2)
        vbrBuf.putShort(48, 1)
        vbrBuf.putShort(50, 6)
        vbr[64] = 0x80.toByte()
        vbr[66] = 0x29
        vbrBuf.putInt(67, 0x12345678)
        "PS2_USB    ".toByteArray(Charsets.US_ASCII).copyInto(vbr, 71)
        "FAT32   ".toByteArray(Charsets.US_ASCII).copyInto(vbr, 82)
        vbr[510] = 0x55; vbr[511] = 0xAA.toByte()

        val fsinfo = ByteArray(512)
        val fsBuf = ByteBuffer.wrap(fsinfo).order(ByteOrder.LITTLE_ENDIAN)
        fsBuf.putInt(0, 0x41615252)
        fsBuf.putInt(484, 0x61417272)
        val freeClusters = ((partSectors - reservedSectors - (numFats * fatSize)) / sectorsPerCluster) - 1
        fsBuf.putInt(488, freeClusters)
        fsBuf.putInt(492, 3)
        fsinfo[510] = 0x55; fsinfo[511] = 0xAA.toByte()

        val fatSector0 = ByteArray(512)
        val fatBuf = ByteBuffer.wrap(fatSector0).order(ByteOrder.LITTLE_ENDIAN)
        fatBuf.putInt(0, 0x0FFFFFF8)
        fatBuf.putInt(4, -1)
        fatBuf.putInt(8, 0x0FFFFFFF)

        outFile.parentFile?.mkdirs()
        RandomAccessFile(outFile, "rw").use { raf ->
            raf.setLength(totalSectors * sectorSize)
            raf.seek(0L)
            raf.write(mbr)

            val partOffset = partStart.toLong() * sectorSize
            raf.seek(partOffset)
            raf.write(vbr)
            raf.seek(partOffset + sectorSize)
            raf.write(fsinfo)

            raf.seek(partOffset + (6L * sectorSize))
            raf.write(vbr)
            raf.seek(partOffset + (7L * sectorSize))
            raf.write(fsinfo)

            val fat1Offset = partOffset + (reservedSectors.toLong() * sectorSize)
            val fat2Offset = fat1Offset + (fatSize.toLong() * sectorSize)
            raf.seek(fat1Offset)
            raf.write(fatSector0)
            raf.seek(fat2Offset)
            raf.write(fatSector0)
        }
    }
}
'''

(PKG_DIR / "ReliquaryUsbBuilder.kt").write_text(USB_KT, encoding="utf-8")

STORAGE_MENU_KT = '''package com.armsx2

import android.app.AlertDialog
import android.content.Context
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import java.io.File

object ReliquaryStorageMenu {
    private val USB_LABELS = arrayOf(
        "512 MB (Standard PS2 USB Stick)",
        "2048 MB / 2 GB (Expanded Saves & ELFs)",
        "4096 MB / 4 GB (Large Homebrew / Media)",
        "8192 MB / 8 GB (Max Sparse FAT32)"
    )
    private val USB_SIZES_MB = intArrayOf(512, 2048, 4096, 8192)

    fun show(context: Context) {
        val density = context.resources.displayMetrics.density
        val pad = (16 * density).toInt()

        val root = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }

        val usbFile = File(ReliquaryUsbBuilder.DEFAULT_USB_PATH)
        val usbStatus = if (usbFile.exists() && usbFile.length() > 0L) {
            "Active (${usbFile.length() / (1024L * 1024L)} MB logical)"
        } else {
            "Not created yet"
        }

        val statusView = TextView(context).apply {
            text = "Virtual USB (mass:): $usbStatus\\nPath: ${usbFile.absolutePath}"
            textSize = 12f
            typeface = Typeface.MONOSPACE
            setPadding(0, 0, 0, (12 * density).toInt())
        }

        val hddBtn = Button(context).apply {
            text = "Open Custom PS2 HDD Setup Wizard (.raw / .img / .vhd)"
            setOnClickListener {
                ReliquaryHddWizard.launch(context)
            }
        }

        val usbHeader = TextView(context).apply {
            text = "Virtual USB Mass Storage (Usb.fat32)"
            textSize = 14f
            setTypeface(null, Typeface.BOLD)
            setPadding(0, (16 * density).toInt(), 0, (6 * density).toInt())
        }

        val usbSpinner = Spinner(context).apply {
            adapter = ArrayAdapter(
                context,
                android.R.layout.simple_spinner_dropdown_item,
                USB_LABELS
            )
            setSelection(0)
        }

        val overwriteUsb = CheckBox(context).apply {
            text = "Overwrite existing Usb.fat32 (reformats mass:)"
            isChecked = false
            textSize = 12f
        }

        val buildUsbBtn = Button(context).apply {
            text = "Create / Format Usb.fat32 Image"
            setOnClickListener {
                val mb = USB_SIZES_MB[usbSpinner.selectedItemPosition]
                if (usbFile.exists() && usbFile.length() > 0L && !overwriteUsb.isChecked) {
                    Toast.makeText(
                        context,
                        "Usb.fat32 already exists (check Overwrite to reformat)",
                        Toast.LENGTH_LONG
                    ).show()
                    return@setOnClickListener
                }
                Toast.makeText(context, "Building ${mb} MB Usb.fat32...", Toast.LENGTH_SHORT).show()
                Thread {
                    val res = runCatching {
                        if (usbFile.exists()) usbFile.delete()
                        ReliquaryUsbBuilder.createPs2UsbImage(usbFile, mb)
                    }
                    Handler(Looper.getMainLooper()).post {
                        res.onSuccess {
                            statusView.text = "Virtual USB (mass:): Active (${mb} MB logical)\\nPath: ${usbFile.absolutePath}"
                            Toast.makeText(context, "Usb.fat32 ready for uLaunchELF (mass:)", Toast.LENGTH_LONG).show()
                        }.onFailure { err ->
                            Toast.makeText(context, "USB format error: ${err.message}", Toast.LENGTH_LONG).show()
                        }
                    }
                }.start()
            }
        }

        root.addView(statusView)
        root.addView(hddBtn)
        root.addView(usbHeader)
        root.addView(usbSpinner)
        root.addView(overwriteUsb)
        root.addView(buildUsbBtn)

        val scroll = ScrollView(context).apply { addView(root) }

        AlertDialog.Builder(context)
            .setTitle("Reliquary HDD & USB Storage Manager")
            .setView(scroll)
            .setPositiveButton("Close", null)
            .show()
    }
}
'''

(PKG_DIR / "ReliquaryStorageMenu.kt").write_text(STORAGE_MENU_KT, encoding="utf-8")

# Hook auto-creation into Main.kt and add "STORAGE" pill into DEV9 TOOLS [+]
main_kt = PKG_DIR / "Main.kt"
if main_kt.exists():
    code = main_kt.read_text(encoding="utf-8")
    if "ReliquaryUsbBuilder" not in code:
        code = re.sub(
            r'(super\.onCreate\([^)]*\))',
            r'\1\n        ReliquaryUsbBuilder.ensureDefaultUsbImage(512)',
            code,
            count=1,
        )
    anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
    if anchor in code and "ReliquaryStorageMenu" not in code:
        pill = '''        itemsBox.addView(hudBtn, itemLp)

        val storagePillBtn = makePill().apply {
            text = "STORAGE"
            setTextColor(0xFF38BDF8.toInt())
            setOnClickListener { ReliquaryStorageMenu.show(this@Main) }
        }
        itemsBox.addView(storagePillBtn, itemLp)
'''
        code = code.replace(anchor, pill, 1)
    main_kt.write_text(code, encoding="utf-8")
    print("[UsbHostfs] Wired ReliquaryUsbBuilder + STORAGE pill into Main.kt")

# Also hook "HDD & USB Storage" into the OPTIONS drawer (right under Memory Cards)
DRAWER_ITEM_CODE = '''
                    NavigationDrawerItem(
                        label = { Text("HDD & USB Storage") },
                        selected = false,
                        onClick = {
                            com.armsx2.ReliquaryStorageMenu.show(context)
                        },
                        icon = {
                            Icon(
                                imageVector = Icons.Default.Storage,
                                contentDescription = "HDD & USB Storage"
                            )
                        },
                        modifier = Modifier.padding(NavigationDrawerItemDefaults.ItemPadding)
                    )
'''

for kt in UI_DIR.rglob("*.kt"):
    u_code = kt.read_text(encoding="utf-8")
    if ("Memory Cards" in u_code or "memory_cards" in u_code) and "ReliquaryStorageMenu" not in u_code:
        updated, count = re.subn(
            r'((?:"Memory Cards"|memory_cards)[\s\S]*?\n\s*\))',
            r'\1\n' + DRAWER_ITEM_CODE,
            u_code,
            count=1,
        )
        if count > 0:
            kt.write_text(updated, encoding="utf-8")
            print(f"[UsbHostfs] Added HDD & USB Storage drawer item to {kt}")

