import glob, re

# 1. Patch DEV9 socket adapter to read custom/unique MAC from dev9_mac.txt when Android blocks SIOCGIFHWADDR
mac_loader = r"""
static void LoadOrGenerateAndroidMac(u8 outMac[6])
{
    const char* macFile = "/storage/emulated/0/Android/ArmReliquary/dev9_mac.txt";
    unsigned int b[6] = {};
    if (FILE* f = std::fopen(macFile, "rb"))
    {
        char line[64] = {};
        if (std::fgets(line, sizeof(line), f) &&
            std::sscanf(line, "%x:%x:%x:%x:%x:%x", &b[0], &b[1], &b[2], &b[3], &b[4], &b[5]) == 6)
        {
            for (int i = 0; i < 6; i++)
                outMac[i] = static_cast<u8>(b[i] & 0xFF);
            std::fclose(f);
            return;
        }
        std::fclose(f);
    }

    // Generate a persistent unique locally-administered unicast MAC (02:xx:xx:xx:xx:xx)
    std::srand(static_cast<unsigned int>(std::time(nullptr)));
    outMac[0] = 0x02;
    for (int i = 1; i < 6; i++)
        outMac[i] = static_cast<u8>(std::rand() & 0xFF);

    if (FILE* fw = std::fopen(macFile, "wb"))
    {
        std::fprintf(fw, "%02X:%02X:%02X:%02X:%02X:%02X\n",
            outMac[0], outMac[1], outMac[2], outMac[3], outMac[4], outMac[5]);
        std::fclose(fw);
    }
}
"""

for fpath in glob.glob("src/pcsx2/DEV9/**/*.cpp", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    if "SIOCGIFHWADDR" in code and "LoadOrGenerateAndroidMac" not in code:
        code = "#include <ctime>\n" + mac_loader + "\n" + code
        code = re.sub(
            r'(Failed to get MAC address for adapter using SIOCGIFHWADDR[^;]*;)',
            r'\1\n\t\tLoadOrGenerateAndroidMac(adapterMAC);\n\t\tINFO_LOG("[DEV9-Android] Active MAC: {:02X}:{:02X}:{:02X}:{:02X}:{:02X}:{:02X}", adapterMAC[0], adapterMAC[1], adapterMAC[2], adapterMAC[3], adapterMAC[4], adapterMAC[5]);\n\t\tstd::fflush(nullptr);',
            code
        )
        code = re.sub(
            r'Console\.Error\("DEV9: Socket: Failed to get MAC address for adapter"\);\s*return;',
            'INFO_LOG("[DEV9-Android] Socket adapter initialized with custom/unique MAC.");',
            code
        )

    if code != orig:
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Patched custom/unique MAC support in {fpath}")

# 2. Add MAC pill button below USB pill in MainActivity.kt (tap to randomize, or edit dev9_mac.txt)
for fpath in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
    if not (fpath.endswith("MainActivity.kt") or fpath.endswith("EmulationActivity.kt")):
        continue
    code = open(fpath, encoding="utf-8").read()
    if "macToggleBtn" in code or "usbToggleBtn" not in code:
        continue

    mac_ui = r"""
        val macFile = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9_mac.txt")
        fun ensureMac(): String {
            macFile.parentFile?.mkdirs()
            if (macFile.exists()) {
                val cur = macFile.readText().trim()
                if (cur.matches(Regex("^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$"))) return cur.uppercase()
            }
            val rnd = java.util.Random()
            val bytes = ByteArray(6).also { rnd.nextBytes(it) }
            bytes[0] = ((bytes[0].toInt() and 0xFE) or 0x02).toByte()
            val gen = bytes.joinToString(":") { "%02X".format(it) }
            macFile.writeText(gen + "\n")
            return gen
        }
        val mbtn = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            fun refreshMac() {
                text = "MAC: " + ensureMac()
                setTextColor(0xFFFFD866.toInt())
                setBackgroundColor(0x990B0E14.toInt())
            }
            refreshMac()
            setOnClickListener {
                try {
                    if (macFile.exists()) macFile.delete()
                    val nextMac = ensureMac()
                    refreshMac()
                    android.widget.Toast.makeText(context, "New MAC: $nextMac (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {}
            }
        }
        val mlp = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 120; rightMargin = 24
        }
        root.addView(mbtn, mlp)
        macToggleBtn = mbtn
"""
    code = code.replace(
        "    private var usbToggleBtn: android.widget.TextView? = null",
        "    private var usbToggleBtn: android.widget.TextView? = null\n    private var macToggleBtn: android.widget.TextView? = null",
        1
    )
    code = code.replace("        usbToggleBtn = ubtn", "        usbToggleBtn = ubtn\n" + mac_ui, 1)
    code = code.replace(
        "        usbToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        "        usbToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE\n        macToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        1
    )
    open(fpath, "w", encoding="utf-8").write(code)
    print(f"Patched {fpath} with MAC pill button")
