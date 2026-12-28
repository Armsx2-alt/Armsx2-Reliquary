import glob, re, shutil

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
s = s.replace('\tprintf("===== KEYSTORE =====\\n\\n");', '\tINFO_LOG("[MagicGate] Keystore decrypted (mode={})", static_cast<int>(keyStoreMode)); std::fflush(nullptr);\n\tprintf("===== KEYSTORE =====\\n\\n");', 1)
s = s.replace("\t\tcdvd.mecha_hle = false;", '\t\tcdvd.mecha_hle = false;\n\t\tINFO_LOG("[MagicGate] Full keyset active."); std::fflush(nullptr);', 1)
s = s.replace("\t\tcdvd.mecha_hle = true;", '\t\tcdvd.mecha_hle = true;\n\t\tWARNING_LOG("[MagicGate] Keyfiles missing; using HLE mode."); std::fflush(nullptr);', 1)
s = s.replace("\t\tcdvd.SCMDParamPos = 0;", '\t\tif (rt >= 0x80 && rt <= 0x98) { INFO_LOG("[MagicGate] SCMD 0x{:02X} hle={} st={} res=0x{:03X} err=0x{:02X} ret=0x{:02X}", rt, cdvd.mecha_hle, (int)cdvd.mecha_state, (int)cdvd.mecha_result, cdvd.mecha_errorcode, cdvd.SCMDResultBuff[0]); std::fflush(nullptr); }\n\t\tcdvd.SCMDParamPos = 0;', 1)
open(p, "w", encoding="utf-8").write(s)
manifest_path = "src/platforms/android/app/src/main/AndroidManifest.xml"
m = open(manifest_path, encoding="utf-8").read()
if "supportsPictureInPicture" not in m:
    m = re.sub(r'(<activity[^>]*MainActivity[^>]*)(>)', r'\1 android:supportsPictureInPicture="true" android:resizeableActivity="true"\2', m, count=1)
    open(manifest_path, "w", encoding="utf-8").write(m)

kt_files = glob.glob("src/platforms/android/app/src/main/java/**/MainActivity.kt", recursive=True)
if kt_files:
    act_path = kt_files[0]
    code = open(act_path, encoding="utf-8").read()
    if "enterPictureInPictureMode" not in code:
        pip_kt = r"""
    private var pipConsoleView: android.widget.TextView? = null
    private val pipLogHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private val pipLogRunnable = object : Runnable {
        override fun run() {
            if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O && isInPictureInPictureMode) {
                val tv = pipConsoleView
                if (tv != null) {
                    val files = listOfNotNull(getExternalFilesDir(null)?.let { java.io.File(it, "logs/emulog.txt") }, java.io.File(filesDir, "logs/emulog.txt"), java.io.File(android.os.Environment.getExternalStorageDirectory(), "Android/Arms2nightly/logs/emulog.txt"))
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
    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            try { enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().build()) } catch (_: Exception) {}
        }
    }
    override fun onPictureInPictureModeChanged(isInPictureInPictureMode: Boolean, newConfig: android.content.res.Configuration) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return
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
        code = re.sub(r'(\bNativeApp\.pause\(\))', r'if (!isInPictureInPictureMode) { \1 }', code)
        idx = code.rfind("}")
        if idx != -1: code = code[:idx] + pip_kt + "\n}\n"
        open(act_path, "w", encoding="utf-8").write(code)
