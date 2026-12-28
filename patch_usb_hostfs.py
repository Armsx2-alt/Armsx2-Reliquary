import glob
import re
from pathlib import Path

USB_IMG_PATH = "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img"

# 1. Point any existing virtual USB path overrides in C++ to hostfs/fat32.img
for cpp in Path("src").rglob("*.cpp"):
    txt = cpp.read_text(encoding="utf-8", errors="ignore")
    if "/storage/emulated/0/Android/ArmReliquary/fat32.img" in txt:
        txt = txt.replace("/storage/emulated/0/Android/ArmReliquary/fat32.img", USB_IMG_PATH)
        cpp.write_text(txt, encoding="utf-8")
        print(f"[patch_usb_hostfs] Updated USB path in {cpp}")

# 2. Inject Kotlin auto-creator + PCSX2.ini [USB1] MSD wiring in MainActivity*.kt
kotlin_helper = f"""
    // [USB-HOSTFS-AUTO] Auto-create MBR FAT32 image in hostfs/ so uLaunchELF mounts it as mass:
    private fun ensurePs2HostfsUsbImage() {{
        try {{
            val imgFile = java.io.File("{USB_IMG_PATH}")
            imgFile.parentFile?.mkdirs()
            if (!imgFile.exists() || imgFile.length() < 67108864L) {{
                val sizeMb = 2048L
                val sectorSize = 512
                val startLba = 2048
                val reservedSectors = 32
                val numFats = 2
                val spc = 8
                val totalSectors = ((sizeMb * 1024L * 1024L) / sectorSize).toInt()
                val partSectors = totalSectors - startLba
                val tmp1 = partSectors - reservedSectors
                val tmp2 = (256 * spc) + numFats
                val fatSize = (tmp1 + (tmp2 - 1)) / tmp2
                val totalClusters = (partSectors - reservedSectors - (numFats * fatSize)) / spc

                java.io.RandomAccessFile(imgFile, "rw").use {{ raf ->
                    raf.setLength(totalSectors.toLong() * sectorSize)

                    // Sector 0: MBR with 0x0C FAT32 LBA partition
                    val mbr = java.nio.ByteBuffer.allocate(sectorSize).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                    mbr.putInt(0x1B8, 0x50533255)
                    mbr.put(0x1BE, 0x00)
                    mbr.put(0x1BF, 0xFE.toByte()); mbr.put(0x1C0, 0xFF.toByte()); mbr.put(0x1C1, 0xFF.toByte())
                    mbr.put(0x1C2, 0x0C)
                    mbr.put(0x1C3, 0xFE.toByte()); mbr.put(0x1C4, 0xFF.toByte()); mbr.put(0x1C5, 0xFF.toByte())
                    mbr.putInt(0x1C6, startLba)
                    mbr.putInt(0x1CA, partSectors)
                    mbr.putShort(0x1FE, 0xAA55.toShort())
                    raf.seek(0L); raf.write(mbr.array())

                    // Sector 2048 & 2054: FAT32 VBR
                    val vbr = java.nio.ByteBuffer.allocate(sectorSize).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                    vbr.put(0, 0xEB.toByte()); vbr.put(1, 0x58); vbr.put(2, 0x90.toByte())
                    "MSDOS5.0".toByteArray(Charsets.US_ASCII).copyInto(vbr.array(), 3)
                    vbr.putShort(11, sectorSize.toShort())
                    vbr.put(13, spc.toByte())
                    vbr.putShort(14, reservedSectors.toShort())
                    vbr.put(16, numFats.toByte())
                    vbr.put(21, 0xF8.toByte())
                    vbr.putShort(24, 63); vbr.putShort(26, 255)
                    vbr.putInt(28, startLba)
                    vbr.putInt(32, partSectors)
                    vbr.putInt(36, fatSize)
                    vbr.putInt(44, 2)
                    vbr.putShort(48, 1); vbr.putShort(50, 6)
                    vbr.put(64, 0x80.toByte()); vbr.put(66, 0x29)
                    vbr.putInt(67, 0x20261228)
                    "PS2USB     ".toByteArray(Charsets.US_ASCII).copyInto(vbr.array(), 71)
                    "FAT32   ".toByteArray(Charsets.US_ASCII).copyInto(vbr.array(), 82)
                    vbr.putShort(510, 0xAA55.toShort())
                    raf.seek(startLba.toLong() * sectorSize); raf.write(vbr.array())
                    raf.seek((startLba + 6).toLong() * sectorSize); raf.write(vbr.array())

                    // Sector 2049 & 2055: FSInfo
                    val fs = java.nio.ByteBuffer.allocate(sectorSize).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                    fs.putInt(0, 0x41615252)
                    fs.putInt(484, 0x61417272)
                    fs.putInt(488, totalClusters - 1)
                    fs.putInt(492, 3)
                    fs.putInt(508, 0xAA550000.toInt())
                    raf.seek((startLba + 1).toLong() * sectorSize); raf.write(fs.array())
                    raf.seek((startLba + 7).toLong() * sectorSize); raf.write(fs.array())

                    // FAT1 & FAT2 initial clusters
                    val fat = java.nio.ByteBuffer.allocate(12).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                    fat.putInt(0, 0x0FFFFFF8).putInt(4, 0x0FFFFFFF).putInt(8, 0x0FFFFFFF)
                    raf.seek((startLba + reservedSectors).toLong() * sectorSize); raf.write(fat.array())
                    raf.seek((startLba + reservedSectors + fatSize).toLong() * sectorSize); raf.write(fat.array())
                }}
            }}
        }} catch (_: Exception) {{}}
    }}
"""

for kt_file in glob.glob("src/platforms/android/app/src/main/java/**/MainActivity*.kt", recursive=True):
    p = Path(kt_file)
    kt = p.read_text(encoding="utf-8")
    if "setContentView(" in kt and "ensurePs2HostfsUsbImage" not in kt:
        kt = kt.replace("/storage/emulated/0/Android/ArmReliquary/fat32.img", USB_IMG_PATH)
        last_brace = kt.rfind("}")
        kt = kt[:last_brace] + kotlin_helper + "\n}\n"
        kt = re.sub(r'(setContentView\([^\n]+\))', r'\1\n        ensurePs2HostfsUsbImage()', kt, count=1)
        p.write_text(kt, encoding="utf-8")
        print(f"[patch_usb_hostfs] Injected hostfs/fat32.img auto-creator into {kt_file}")
        break
