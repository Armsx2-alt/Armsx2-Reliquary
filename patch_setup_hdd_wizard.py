#!/usr/bin/env python3
"""
Adds an interactive sparse RAW HDD creation step to the first-time setup flow
and a CREATE HDD pill in DEV9 TOOLS so users can choose 20 GB, 40 GB, or Skip.
Creates sparse files in /storage/emulated/0/Android/ArmReliquary/hostfs/hdd.raw using Os.ftruncate.
"""
import re
from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
main = next(JAVA.rglob("Main.kt"))
code = main.read_text(encoding="utf-8")

SETUP_HDD_HELPER = '''
private fun createSparseHddInHostfs(sizeGb: Int) {
    try {
        val hostfsDir = java.io.File("/storage/emulated/0/Android/ArmReliquary/hostfs")
        hostfsDir.mkdirs()
        val hddFile = java.io.File(hostfsDir, "hdd.raw")
        if (hddFile.exists() && hddFile.length() > 0L) {
            android.widget.Toast.makeText(
                this,
                "hdd.raw already exists in hostfs (${hddFile.length() / (1024L * 1024L * 1024L)} GB)",
                android.widget.Toast.LENGTH_SHORT
            ).show()
            return
        }
        val bytes = sizeGb.toLong() * 1024L * 1024L * 1024L
        java.io.RandomAccessFile(hddFile, "rw").use { raf ->
            raf.setLength(bytes)
        }
        android.widget.Toast.makeText(
            this,
            "Created ${sizeGb} GB sparse hdd.raw in hostfs (0 MB physical until formatted)",
            android.widget.Toast.LENGTH_LONG
        ).show()
    } catch (e: Exception) {
        android.widget.Toast.makeText(
            this,
            "Failed to create hdd.raw: ${e.message}",
            android.widget.Toast.LENGTH_LONG
        ).show()
    }
}

private fun promptSetupHddWizardIfNeeded(forceShow: Boolean = false) {
    val prefs = getSharedPreferences("reliquary_setup_prefs", android.content.Context.MODE_PRIVATE)
    val hostfsDir = java.io.File("/storage/emulated/0/Android/ArmReliquary/hostfs")
    val hasExistingRaw = hostfsDir.listFiles()?.any { it.name.endsWith(".raw", ignoreCase = true) && it.length() > 0L } == true

    if (!forceShow && (prefs.getBoolean("hdd_wizard_done", false) || hasExistingRaw)) {
        return
    }

    val options = arrayOf(
        "Create 20 GB Sparse HDD (Recommended for mobile)",
        "Create 40 GB Sparse HDD (Standard SCPH-20401)",
        "Skip (No HDD / Configure Later)"
    )

    android.app.AlertDialog.Builder(this)
        .setTitle("PS2 Hard Disk Drive Setup (DEV9)")
        .setItems(options) { _, which ->
            prefs.edit().putBoolean("hdd_wizard_done", true).apply()
            when (which) {
                0 -> createSparseHddInHostfs(20)
                1 -> createSparseHddInHostfs(40)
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

    # Trigger right after startup sequence finishes (2.4s delay) on first setup if no .raw exists
    on_create_pat = re.compile(r'(super\.onCreate\([^)]*\))')
    if on_create_pat.search(code):
        code = on_create_pat.sub(
            r'\1\n        window.decorView.postDelayed({ promptSetupHddWizardIfNeeded(false) }, 2400L)',
            code,
            count=1,
        )

    # Also add a "CREATE HDD" pill in DEV9 TOOLS so users can run the wizard anytime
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
    print("[SetupHDD] Added interactive sparse HDD setup dialog and CREATE HDD pill to Main.kt")
