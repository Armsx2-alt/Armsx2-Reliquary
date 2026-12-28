import glob, re

# 1. Patch DEV9 C++ to read /storage/emulated/0/Android/ArmReliquary/dev9_mtu.txt and clamp/advertise MTU
mtu_helper = r"""
static int LoadAndroidDev9Mtu()
{
    int mtu = 1500;
    if (FILE* f = std::fopen("/storage/emulated/0/Android/ArmReliquary/dev9_mtu.txt", "rb"))
    {
        int val = 0;
        if (std::fscanf(f, "%d", &val) == 1 && val >= 576 && val <= 1500)
            mtu = val;
        std::fclose(f);
    }
    return mtu;
}
"""

for fpath in glob.glob("src/pcsx2/DEV9/**/*.cpp", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    # Log active MTU on DEV9init and clamp oversized TX frames to (MTU + 14)
    if "DEV9init()" in code and "LoadAndroidDev9Mtu" not in code:
        code = mtu_helper + "\n" + code
        code = re.sub(
            r'(s32\s+DEV9init\s*\(\s*\)\s*\{)',
            r'\1\n\tINFO_LOG("[DEV9-MTU] Active interface MTU = {} bytes (max frame = {} bytes)", LoadAndroidDev9Mtu(), LoadAndroidDev9Mtu() + 14);\n\tstd::fflush(nullptr);',
            code,
            count=1
        )

    # Clamp frame size in DEV9send / packet TX if larger than MTU + 14
    if "Sending Packet from base" in code and "LoadAndroidDev9Mtu" not in code:
        code = mtu_helper + "\n" + code
        old = '''\t\t\tDevCon.WriteLn("DEV9: Sending Packet from base %x, size %d", base, pbd->length);

\t\t\tpk.size = pbd->length;'''
        new = '''\t\t\tDevCon.WriteLn("DEV9: Sending Packet from base %x, size %d", base, pbd->length);
\t\t\tconst int max_frame = LoadAndroidDev9Mtu() + 14;
\t\t\tif (pbd->length > max_frame)
\t\t\t{
\t\t\t\tINFO_LOG("[DEV9-MTU] Clamping TX frame {} -> {}", pbd->length, max_frame);
\t\t\t\tpbd->length = max_frame;
\t\t\t}

\t\t\tpk.size = pbd->length;'''
        if code.count(old) != 1:
            raise SystemExit(f"{fpath}: expected exactly one DEV9 TX frame size assignment")
        code = code.replace(old, new)

    if code != orig:
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Patched MTU support in {fpath}")

# 2. Add MTU: 1500 cycle pill below MAC pill in MainActivity.kt
for fpath in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
    if not (fpath.endswith("MainActivity.kt") or fpath.endswith("EmulationActivity.kt")):
        continue
    code = open(fpath, encoding="utf-8").read()
    if "mtuToggleBtn" in code or "macToggleBtn" not in code:
        continue

    mtu_ui = r"""
        val mtuFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_mtu.txt")
        val mtuPresets = listOf(1500, 1400, 1360, 1280)
        fun readMtu(): Int {
            mtuFile.parentFile?.mkdirs()
            val v = if (mtuFile.exists()) mtuFile.readText().trim().toIntOrNull() else null
            return if (v != null && v in 576..1500) v else 1500
        }
        val mtubtn = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            fun refreshMtu() {
                text = "MTU: " + readMtu()
                setTextColor(0xFFAE81FF.toInt())
                setBackgroundColor(0x990B0E14.toInt())
            }
            refreshMtu()
            setOnClickListener {
                try {
                    val cur = readMtu()
                    val idx = mtuPresets.indexOf(cur)
                    val next = mtuPresets[(idx + 1) % mtuPresets.size]
                    mtuFile.writeText("$next\n")
                    refreshMtu()
                    android.widget.Toast.makeText(context, "DEV9 MTU set to $next (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }
        val mtulp = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 168; rightMargin = 24
        }
        root.addView(mtubtn, mtulp)
        mtuToggleBtn = mtubtn
"""
    code = code.replace(
        "    private var macToggleBtn: android.widget.TextView? = null",
        "    private var macToggleBtn: android.widget.TextView? = null\n    private var mtuToggleBtn: android.widget.TextView? = null",
        1
    )
    code = code.replace("        macToggleBtn = mbtn", "        macToggleBtn = mbtn\n" + mtu_ui, 1)
    code = code.replace(
        "        macToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        "        macToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE\n        mtuToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        1
    )
    open(fpath, "w", encoding="utf-8").write(code)
    print(f"Patched {fpath} with MTU pill button")
