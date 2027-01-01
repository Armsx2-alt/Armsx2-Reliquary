#!/usr/bin/env python3
"""
Adds an interactive HDD Setup Wizard (and CREATE HDD pill in DEV9 TOOLS) letting users choose:
- Format: .raw, .img, or .vhd (with valid 512-byte VHD footer)
- Size: 20 GB or 40 GB sparse allocation in /storage/emulated/0/Android/ArmReliquary/hostfs/
"""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")

SETUP_HDD_HELPER = '''
private fun buildFixedVhdFooter(sizeBytes: Long): ByteArray {
    val footer = ByteArray(512)
    val buf = java.nio.ByteBuffer.wrap(footer).order(java.nio.ByteOrder.BIG_ENDIAN)
    // Cookie "conectix"
    "conectix".toByteArray(Charsets.US_ASCII).copyInto(footer, 0)
    buf.putInt(8, 0x00000002)      // Features: Reserved
    buf.putInt(12, 0x00010000)     // File Format Version: 1.0
    buf.putLong(16, -1L)           // Data Offset: 0xFFFFFFFFFFFFFFFF (Fixed VHD)
    buf.putInt(24, (System.currentTimeMillis() / 1000L - 946684800L).toInt())
    "vpc ".toByteArray(Charsets.US_ASCII).copyInto(footer, 28)
    buf.putInt(32, 0x00050003)     // Creator Version
    "Wi2k".toByteArray(Charsets.US_ASCII).copyInto(footer, 36)
    buf.putLong(40, sizeBytes)     // Original Size
    buf.putLong(48, sizeBytes)     // Current Size

    // Standard ATA CHS calculation for VHD geometry
    val totalSectors = (sizeBytes / 512L).coerceAtMost(65535L * 16L * 255L).toInt()
    var sectorsPerTrack: Int
    var heads: Int
    var cylinderTimesHeads: Int
    if (totalSectors > 65535 * 16 * 63) {
        sectorsPerTrack = 255
        heads = 16
        cylinderTimesHeads = totalSectors / sectorsPerTrack
    } else {
        sectorsPerTrack = 17
        cylinderTimesHeads = totalSectors / sectorsPerTrack
        heads = ((cylinderTimesHeads + 1023) / 1024).coerceAtLeast(4)
        if (cylinderTimesHeads >= heads * 1024 || heads > 16) {
            sectorsPerTrack = 31
            heads = 16
            cylinderTimesHeads = totalSectors / sectorsPerTrack
        }
        if (cylinderTimesHeads >= heads * 1024) {
            sectorsPerTrack = 63
            heads = 16
            cylinderTimesHeads = totalSectors / sectorsPerTrack
        }
    }
    val cylinders = (cylinderTimesHeads / heads).coerceAtMost(65535)
    buf.putShort(56, cylinders.toShort())
    footer[58] = heads.toByte()
    footer[59] = sectorsPerTrack.toByte()

    buf.putInt(60, 2)              // Disk Type: Fixed hard disk (2)
    java.util.UUID.randomUUID().let { uuid ->
        buf.putLong(68, uuid.mostSignificantBits)
        buf.putLong(76, uuid.leastSignificantBits)
    }

    // One's complement checksum over the 512-byte footer (with checksum field zeroed)
    var sum = 0
    for (i in 0 until 512) {
        sum += (footer[i].toInt() and 0xFF)
    }
    buf.putInt(64, sum.inv())
    return footer
}

private fun createSparseHddInHostfs(sizeGb: Int, ext: String) {
    try {
        val hostfsDir = java.io.File("/storage/emulated/0/Android/ArmReliquary/hostfs")
        hostfsDir.mkdirs()
        val fileName = "hdd.$ext"
        val hddFile = java.io.File(hostfsDir, fileName)
        if (hddFile.exists() && hddFile.length() > 0L) {
            android.widget.Toast.makeText(
                this,
                "$fileName already exists in hostfs (${hddFile.length() / (1024L * 1024L * 1024L)} GB)",
                android.widget.Toast.LENGTH_SHORT
            ).show()
            return
        }
        val bytes = sizeGb.toLong() * 1024L * 1024L * 1024L
        java.io.RandomAccessFile(hddFile, "rw").use { raf ->
            if (ext.equals("vhd", ignoreCase = true)) {
                raf.setLength(bytes + 512L)
                raf.seek(bytes)
                raf.write(buildFixedVhdFooter(bytes))
            } else {
                raf.setLength(bytes)
            }
        }
        android.widget.Toast.makeText(
            this,
            "Created ${sizeGb} GB sparse $fileName in hostfs (near-0 MB physical until formatted)",
            android.widget.Toast.LENGTH_LONG
        ).show()
    } catch (e: Exception) {
        android.widget.Toast.makeText(
            this,
            "Failed to create hdd.$ext: ${e.message}",
            android.widget.Toast.LENGTH_LONG
        ).show()
    }
}

private fun promptSetupHddWizardIfNeeded(forceShow: Boolean = false) {
    val prefs = getSharedPreferences("reliquary_setup_prefs", android.content.Context.MODE_PRIVATE)
    val hostfsDir = java.io.File("/storage/emulated/0/Android/ArmReliquary/hostfs")
    val hasExistingHdd = hostfsDir.listFiles()?.any { f ->
        val n = f.name.lowercase()
        (n.endsWith(".raw") || n.endsWith(".img") || n.endsWith(".vhd")) && f.length() > 0L
    } == true

    if (!forceShow && (prefs.getBoolean("hdd_wizard_done", false) || hasExistingHdd)) {
        return
    }

    val options = arrayOf(
        "Create 20 GB .raw (Sparse, Recommended)",
        "Create 40 GB .raw (Sparse, Standard SCPH-20401)",
        "Create 20 GB .img (Sparse Flat Image)",
        "Create 40 GB .img (Sparse Flat Image)",
        "Create 20 GB .vhd (Fixed VHD w/ Footer)",
        "Create 40 GB .vhd (Fixed VHD w/ Footer)",
        "Skip (No HDD / Configure Later)"
    )

    android.app.AlertDialog.Builder(this)
        .setTitle("PS2 Hard Disk Drive Setup (DEV9)")
        .setItems(options) { _, which ->
            prefs.edit().putBoolean("hdd_wizard_done", true).apply()
            when (which) {
                0 -> createSparseHddInHostfs(20, "raw")
                1 -> createSparseHddInHostfs(40, "raw")
                2 -> createSparseHddInHostfs(20, "img")
                3 -> createSparseHddInHostfs(40, "img")
                4 -> createSparseHddInHostfs(20, "vhd")
                5 -> createSparseHddInHostfs(40, "vhd")
                else -> {}
            }
        }
        .setCancelable(true)
        .setOnCancelListener {
            prefs.edit().putBoolean("hdd_wizard_done", true).apply()
        }
        .show()
}
'''

if "promptSetupHddWizardIfNeeded" not in code:
    last_brace = code.rfind("}")
    if last_brace != -1:
        code = code[:last_brace] + SETUP_HDD_HELPER + "\n}\n"

    on_create_pat = re.compile(r'(super\.onCreate\([^)]*\))')
    if on_create_pat.search(code):
        code = on_create_pat.sub(
            r'\1\n        window.decorView.postDelayed({ promptSetupHddWizardIfNeeded(false) }, 2400L)',
            code,
            count=1,
        )

    anchor = "        itemsBox.addView(hudBtn, itemLp)\n"
    if anchor in code and "createHddPillBtn" not in code:
        pill = '''        itemsBox.addView(hudBtn, itemLp)

        val createHddPillBtn = makePill().apply {
            text = "CREATE HDD"
            setTextColor(0xFF4ADE80.toInt())
            setOnClickListener { promptSetupHddWizardIfNeeded(true) }
        }
        itemsBox.addView(createHddPillBtn, itemLp)
'''
        code = code.replace(anchor, pill, 1)

    main.write_text(code, encoding="utf-8")
    print("[SetupHDD] Added .raw/.img/.vhd sparse HDD setup dialog and CREATE HDD pill to Main.kt")

# --- Hook "Create / Format Custom HDD Image" button into Settings -> App -> Virtual hard disk ---
from pathlib import Path
import re

UI_DIR = Path("src/platforms/android/app/src/main/java/com/armsx2/ui")

SETTINGS_BUTTON_CODE = '''
                    androidx.compose.material3.OutlinedButton(
                        onClick = {
                            com.armsx2.ReliquaryHddWizard.launch(context)
                        },
                        modifier = androidx.compose.ui.Modifier
                            .fillMaxWidth()
                            .padding(vertical = 6.dp)
                    ) {
                        androidx.compose.material3.Text("Create / Format Custom HDD Image (Wizard)")
                    }
'''

for kt in UI_DIR.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    if "Enable DEV9 Virtual HDD" in code and "ReliquaryHddWizard" not in code:
        # Insert right after the "Reset" button / description block in Virtual hard disk
        updated, count = re.subn(
            r'(Saved here, so it won\'t reset on reboot\.[^\n]*\n\s*\))',
            r'\1\n' + SETTINGS_BUTTON_CODE,
            code,
            count=1,
        )
        if count == 0:
            # Fallback: insert right after "Enable DEV9 Virtual HDD" switch block
            updated, count = re.subn(
                r'("Enable DEV9 Virtual HDD"[^\n]*\n)',
                r'\1' + SETTINGS_BUTTON_CODE,
                code,
                count=1,
            )
        if count > 0:
            kt.write_text(updated, encoding="utf-8")
            print(f"[HddWizard] Added wizard button to Virtual hard disk panel in {kt}")

