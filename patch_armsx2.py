import glob, os, re, shutil

shutil.copy("src/3rdparty/des/des.h", "src/pcsx2/CDVD/des.h")
shutil.copy("src/3rdparty/des/des.cpp", "src/pcsx2/CDVD/des.cpp")

cm_path = "src/pcsx2/CMakeLists.txt"
cm = open(cm_path, encoding="utf-8").read()
cm = cm.replace("target_link_libraries(PCSX2_FLAGS INTERFACE des)\n", "")
cm = cm.replace("\tCDVD/CDVD.cpp\n", "\tCDVD/CDVD.cpp\n\tCDVD/des.cpp\n", 1)
open(cm_path, "w", encoding="utf-8").write(cm)

p = "src/pcsx2/CDVD/CDVD.cpp"
s = open(p, encoding="utf-8").read()
s = s.replace("\t\t\tcase CDVD_TYPE_DVDV:\n", "")

helpers = """static int mg_BIToffset(const u8* buf)
{
    const u16 bancount = GetBufferU16(buf, 0x1A);
    int ofs = 0x20 + bancount * 16;
    if (buf[0x18] & 1) ofs += buf[ofs] + 1;
    return ofs + 8 + 32;
}

static bool cdvdWrite16MechaHle"""
s = s.replace("static bool cdvdWrite16MechaHle", helpers, 1)
s = s.replace("\t\t\tdefault:\n\t\t\t\tSetSCMDResultSize(1); //in:0", "\t\t\t\tbreak;\n\n\t\t\tdefault:\n\t\t\t\tSetSCMDResultSize(1); //in:0", 1)

# Always check /storage/emulated/0/Android/ArmReliquary/bios if keyfiles aren't in EmuFolders::Bios
s = s.replace(
    'const std::string path = Path::Combine(EmuFolders::Bios, filename);',
    'std::string path = Path::Combine(EmuFolders::Bios, filename);\n\tif (!FileSystem::FileExists(path.c_str())) path = Path::Combine("/storage/emulated/0/Android/ArmReliquary/bios", filename);',
    1
)

s = s.replace('\tprintf("===== KEYSTORE =====\\n\\n");', '\tINFO_LOG("[MagicGate] Keystore decrypted (mode={})", static_cast<int>(keyStoreMode)); std::fflush(nullptr);\n\tprintf("===== KEYSTORE =====\\n\\n");', 1)
s = s.replace("\t\tcdvd.mecha_hle = false;", '\t\tcdvd.mecha_hle = false;\n\t\tINFO_LOG("[MagicGate] Full keyset active."); std::fflush(nullptr);', 1)
s = s.replace("\t\tcdvd.mecha_hle = true;", '\t\tcdvd.mecha_hle = true;\n\t\tWARNING_LOG("[MagicGate] Keyfiles missing; using HLE mode."); std::fflush(nullptr);', 1)
s = s.replace("\t\tcdvd.SCMDParamPos = 0;", '\t\tif (rt >= 0x80 && rt <= 0x98) { INFO_LOG("[MagicGate] SCMD 0x{:02X} hle={} st={} res=0x{:03X} err=0x{:02X} ret=0x{:02X}", rt, cdvd.mecha_hle, (int)cdvd.mecha_state, (int)cdvd.mecha_result, cdvd.mecha_errorcode, cdvd.SCMDResultBuff[0]); std::fflush(nullptr); }\n\t\tcdvd.SCMDParamPos = 0;', 1)
open(p, "w", encoding="utf-8").write(s)

# Prevent Android UI bridge from resetting DEV9 Ethernet off at launch; honor toggle file
dev9_path = "src/pcsx2/DEV9/DEV9.cpp"
if os.path.exists(dev9_path):
    d9 = open(dev9_path, encoding="utf-8").read()
    hook = """\tif (config.EthEnable)
\t{"""
    replacement = """\t{
\t\tFILE* f_off = std::fopen("/storage/emulated/0/Android/ArmReliquary/dev9_eth_disabled.flag", "rb");
\t\tif (f_off) { std::fclose(f_off); config.EthEnable = false; INFO_LOG("[DEV9-Override] Ethernet disabled via toggle flag."); }
\t\telse if (!config.EthEnable) { config.EthEnable = true; config.EthApi = Pcsx2Config::DEV9Options::NetApi::Sockets; std::strncpy(config.EthDevice, "wlan0", sizeof(config.EthDevice) - 1); INFO_LOG("[DEV9-Override] Forced EthEnable=true (sockets / wlan0)."); }
\t\tstd::fflush(nullptr);
\t}
\tif (config.EthEnable)
\t{"""
    if hook in d9:
        d9 = d9.replace(hook, replacement, 1)
        open(dev9_path, "w", encoding="utf-8").write(d9)
        print("Patched DEV9.cpp to keep Ethernet enabled unless toggled off")
 manifest_path = "src/platforms/android/app/src/main/AndroidManifest.xml"
m = open(manifest_path, encoding="utf-8").read()
m = re.sub(
    r'<activity\b(?![^>]*supportsPictureInPicture)',
    r'<activity android:supportsPictureInPicture="true"',
    m
)
open(manifest_path, "w", encoding="utf-8").write(m)

all_kt = glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True)
for fpath in all_kt:
    txt = open(fpath, encoding="utf-8").read()
    orig = txt
    if "NativeApp.pause()" in txt and "isInPictureInPictureMode" not in txt:
        if "activity." in txt:
            txt = txt.replace("NativeApp.pause()", "if (!activity.isInPictureInPictureMode) { NativeApp.pause() }")
        else:
            txt = txt.replace("NativeApp.pause()", "if (!isInPictureInPictureMode) { NativeApp.pause() }")
    if txt != orig:
        open(fpath, "w", encoding="utf-8").write(txt)
        print(f"Guarded NativeApp.pause() in {fpath}")

for fpath in all_kt:
    if not (fpath.endswith("MainActivity.kt") or fpath.endswith("EmulationActivity.kt")):
        continue
    code = open(fpath, encoding="utf-8").read()
    if "enterPictureInPictureMode" in code:
        continue

    has_on_resume = "fun onResume(" in code
    if has_on_resume:
        code = re.sub(
            r'(override\s+fun\s+onResume\s*\(\s*\)\s*\{)',
            r'\1\n        ensureDev9ToggleButton()',
            code,
            count=1
        )
        resume_block = ""
    else:
        resume_block = """
    override fun onResume() {
        super.onResume()
        ensureDev9ToggleButton()
    }"""

    pip_kt = r"""
    private var pipConsoleView: android.widget.TextView? = null
    private var dev9ToggleBtn: android.widget.TextView? = null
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
                    if (logFile == null) tv.text = "[ARMSX2] Waiting for emulog.txt..."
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
        if (dev9ToggleBtn != null) return
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return
        val flagFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_eth_disabled.flag")
        val btn = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            fun refresh() {
                val enabled = !flagFile.exists()
                text = if (enabled) "ETH: ON" else "ETH: OFF"
                setTextColor(if (enabled) 0xFF4AF626.toInt() else 0xFFFF5555.toInt())
                setBackgroundColor(0x990B0E14.toInt())
            }
            refresh()
            setOnClickListener {
                try {
                    flagFile.parentFile?.mkdirs()
                    if (flagFile.exists()) flagFile.delete() else flagFile.writeText("0")
                    refresh()
                    android.widget.Toast.makeText(context, "DEV9 " + text + " (applies on next boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }
        val lp = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 24; rightMargin = 24
        }
        root.addView(btn, lp)
        dev9ToggleBtn = btn
    }""" + resume_block + r"""
    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            try { enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().build()) } catch (_: Exception) {}
        }
    }
    override fun onPictureInPictureModeChanged(isInPictureInPictureMode: Boolean, newConfig: android.content.res.Configuration) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return
        dev9ToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE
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
"""
    idx = code.rfind("}")
    if idx != -1:
        code = code[:idx] + pip_kt + "\n}\n"
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Patched {fpath} with PiP, Live Console, and ETH Toggle")

