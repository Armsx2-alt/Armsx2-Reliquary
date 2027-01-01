#!/usr/bin/env python3
"""
Writes native Android Kotlin ReliquaryUsbBuilder.kt to auto-create an MBR-partitioned
FAT32 USB image (/storage/emulated/0/Android/ArmReliquary/hostfs/Usb.fat32) on launch
if it does not already exist, and hooks it into Main.kt.
"""
import re
from pathlib import Path

BASE = Path("src/platforms/android/app/src/main")
PKG_DIR = BASE / "java/com/armsx2"
PKG_DIR.mkdir(parents=True, exist_ok=True)

USB_KT = '''package com.armsx2

import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

object ReliquaryUsbBuilder {
    fun ensureDefaultUsbImage(sizeMb: Int = 512) {
        Thread {
            try {
                val hostfs = File("/storage/emulated/0/Android/ArmReliquary/hostfs")
                if (!hostfs.exists()) hostfs.mkdirs()

                val usbFile = File(hostfs, "Usb.fat32")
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
        if (partSectors < 65536) return

        val sectorsPerCluster = if (sizeMb <= 2048) 8 else 16
        val reservedSectors = 32
        val numFats = 2

        val tmp1 = partSectors - reservedSectors
        val tmp2 = (256 * sectorsPerCluster) + numFats
        val fatSize = (tmp1 + (tmp2 - 1)) / tmp2

        // 1. MBR (Sector 0) - Type 0x0B for broad PS2 usbhdfsd.irx compatibility
        val mbr = ByteArray(512)
        val mbrBuf = ByteBuffer.wrap(mbr).order(ByteOrder.LITTLE_ENDIAN)
        mbr[446] = 0x00
        mbr[447] = 0xFE.toByte(); mbr[448] = 0xFF.toByte(); mbr[449] = 0xFF.toByte()
        mbr[450] = 0x0B
        mbr[451] = 0xFE.toByte(); mbr[452] = 0xFF.toByte(); mbr[453] = 0xFF.toByte()
        mbrBuf.putInt(454, partStart)
        mbrBuf.putInt(458, partSectors)
        mbr[510] = 0x55; mbr[511] = 0xAA.toByte()

        // 2. FAT32 Volume Boot Record (VBR)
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

        // 3. FSInfo Sector
        val fsinfo = ByteArray(512)
        val fsBuf = ByteBuffer.wrap(fsinfo).order(ByteOrder.LITTLE_ENDIAN)
        fsBuf.putInt(0, 0x41615252)
        fsBuf.putInt(484, 0x61417272)
        val freeClusters = ((partSectors - reservedSectors - (numFats * fatSize)) / sectorsPerCluster) - 1
        fsBuf.putInt(488, freeClusters)
        fsBuf.putInt(492, 3)
        fsinfo[510] = 0x55; fsinfo[511] = 0xAA.toByte()

        // 4. FAT Sector 0 (Clusters 0, 1, and Root Dir Cluster 2)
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
        main_kt.write_text(code, encoding="utf-8")
        print("[UsbHostfs] Hooked ReliquaryUsbBuilder.ensureDefaultUsbImage(512) into Main.kt")
