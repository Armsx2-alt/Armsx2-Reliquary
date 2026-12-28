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

# Fall back to /storage/emulated/0/Android/ArmReliquary/bios if a keyfile isn't in EmuFolders::Bios
key_hook = "const std::string path = Path::Canonicalize(filename);"
assert key_hook in s, "keyfile hook not found"
s = s.replace(key_hook, """std::string path = Path::Canonicalize(filename);
\tif (!FileSystem::FileExists(path.c_str()))
\t\tpath = Path::Combine("/storage/emulated/0/Android/ArmReliquary/bios", Path::GetFileName(filename));
\tINFO_LOG("[MagicGate] Looking for {} at {}", description, path);""", 1)

s = s.replace('\tprintf("===== KEYSTORE =====\\n\\n");', '\tINFO_LOG("[MagicGate] Keystore decrypted (mode={})", static_cast<int>(keyStoreMode)); std::fflush(nullptr);\n\tprintf("===== KEYSTORE =====\\n\\n");', 1)
s = s.replace("\t\tcdvd.mecha_hle = false;", '\t\tcdvd.mecha_hle = false;\n\t\tINFO_LOG("[MagicGate] Full keyset active."); std::fflush(nullptr);', 1)
s = s.replace("\t\tcdvd.mecha_hle = true;", '\t\tcdvd.mecha_hle = true;\n\t\tWARNING_LOG("[MagicGate] Keyfiles missing; using HLE mode."); std::fflush(nullptr);', 1)
open(p, "w", encoding="utf-8").write(s)

# Prevent Android UI bridge from resetting DEV9 Ethernet off at launch; honor toggle file
dev9_path = "src/pcsx2/DEV9/DEV9.cpp"
d9 = open(dev9_path, encoding="utf-8").read()
helper = r"""// DEV9 has its own ini, which wins over the app's settings at boot and on every settings reload.
static const char* const DEV9_INI = "/storage/emulated/0/Android/ArmReliquary/dev9.ini";

static void ApplyDev9Ini()
{
	if (!FileSystem::FileExists(DEV9_INI))
	{
		FileSystem::WriteStringToFile(DEV9_INI,
			"; Read at boot. These override the app's network and HDD settings.\n"
			"EthEnable=true\n"
			"EthDevice=wlan0\n"
			"; Internal, Auto or Manual. Manual uses the address below it.\n"
			"DNS1Mode=Internal\n"
			"DNS1=0.0.0.0\n"
			"DNS2Mode=Internal\n"
			"DNS2=0.0.0.0\n"
			"; Remove the ; to override the app's HDD settings.\n"
			";HddEnable=true\n"
			";HddFile=/storage/emulated/0/Android/ArmReliquary/hostfs/playonline.raw\n");
	}

	// Ethernet defaults apply even if the file can't be read or a line is missing.
	auto& cfg = EmuConfig.DEV9;
	cfg.EthEnable = true;
	cfg.EthApi = Pcsx2Config::DEV9Options::NetApi::Sockets;
	cfg.EthDevice = "wlan0";
	cfg.ModeDNS1 = cfg.ModeDNS2 = Pcsx2Config::DEV9Options::DnsMode::Internal;

	const std::optional<std::string> text = FileSystem::ReadFileToString(DEV9_INI);
	if (!text.has_value())
	{
		Console.Error("[DEV9-ini] Can't read %s, using defaults.", DEV9_INI);
		return;
	}

	for (const std::string_view line : StringUtil::SplitString(text.value(), '\n', true))
	{
		std::string_view key, value;
		if (line.empty() || line.front() == ';' || !StringUtil::ParseAssignmentString(line, &key, &value) || value.empty())
			continue;

		const auto mode = [&value]() {
			if (value == "Manual")
				return Pcsx2Config::DEV9Options::DnsMode::Manual;
			if (value == "Auto")
				return Pcsx2Config::DEV9Options::DnsMode::Auto;
			return Pcsx2Config::DEV9Options::DnsMode::Internal;
		};
		const auto address = [&value](u8* out) {
			unsigned int b[4];
			if (std::sscanf(std::string(value).c_str(), "%u.%u.%u.%u", &b[0], &b[1], &b[2], &b[3]) == 4)
				for (int i = 0; i < 4; i++)
					out[i] = static_cast<u8>(b[i]);
		};

		if (key == "EthEnable")
			cfg.EthEnable = (value == "true");
		else if (key == "EthDevice")
			cfg.EthDevice = value;
		else if (key == "DNS1Mode")
			cfg.ModeDNS1 = mode();
		else if (key == "DNS2Mode")
			cfg.ModeDNS2 = mode();
		else if (key == "DNS1")
			address(cfg.DNS1);
		else if (key == "DNS2")
			address(cfg.DNS2);
		else if (key == "HddEnable")
			cfg.HddEnable = (value == "true");
		else if (key == "HddFile")
			cfg.HddFile = value;
	}
	Console.WriteLn("[DEV9-ini] Eth=%d device=%s HDD=%d file=%s", cfg.EthEnable ? 1 : 0, cfg.EthDevice.c_str(),
		cfg.HddEnable ? 1 : 0, cfg.HddFile.c_str());
}

"""
def once(text, old, new):
    assert old in text, "DEV9.cpp hook not found: " + old
    return text.replace(old, new, 1)

d9 = once(d9, 'DevCon.WriteLn("DEV9: DEV9open");', 'DevCon.WriteLn("DEV9: DEV9open");\n\tApplyDev9Ini();')
d9 = once(d9, "\t//Eth\n\tReconfigureLiveNet(old_config);", "\tApplyDev9Ini();\n\n\t//Eth\n\tReconfigureLiveNet(old_config);")
first = d9.index("s32 DEV9open()")
d9 = d9[:first] + helper + d9[first:]
open(dev9_path, "w", encoding="utf-8").write(d9)
print("Patched DEV9.cpp with Ethernet toggle override")

# MagicGate/BIOS log: log real S-commands, and copy matching lines to logs/magicgate_log.txt
def edit(path, old, repl, start=None):
    text = open(path, encoding="utf-8").read()
    at = text.index(start) if start else 0
    assert old in text[at:], f"hook not found in {path}: {old}"
    open(path, "w", encoding="utf-8").write(text[:at] + text[at:].replace(old, repl, 1))

scmd_log = 'if (rt >= 0x80 && rt <= 0x98) { INFO_LOG("[MagicGate] SCMD 0x{:02X} hle={} st={} res=0x{:03X} err=0x{:02X} ret=0x{:02X}", rt, cdvd.mecha_hle, (int)cdvd.mecha_state, (int)cdvd.mecha_result, cdvd.mecha_errorcode, cdvd.SCMDResultBuff[0]); }\n'
cdvd_cpp = "src/pcsx2/CDVD/CDVD.cpp"
dispatcher = "static void cdvdWrite16(u8 rt) // SCOMMAND"
# normal path first (last reset in the function), then the HLE early return
edit(cdvd_cpp, "\t\tcdvd.SCMDParamPos = 0;\n\t\tcdvd.SCMDParamCnt = 0;\n", "\t\t" + scmd_log + "\t\tcdvd.SCMDParamPos = 0;\n\t\tcdvd.SCMDParamCnt = 0;\n", dispatcher)
edit(cdvd_cpp, "cdvdWrite16MechaHle(rt))\n\t\t{\n", "cdvdWrite16MechaHle(rt))\n\t\t{\n\t\t\t" + scmd_log, dispatcher)

console_cpp = "src/common/Console.cpp"
edit(console_cpp, "#include <vector>\n", "#include <vector>\n#include <cstdio>\n")
edit(console_cpp, "void Log::ExecuteCallbacks(LOGLEVEL level, ConsoleColors color, std::string_view message)\n{", r"""static void WriteMagicGateLog(std::string_view message)
{
	static const char* const words[] = {"[MagicGate]", "BIOS", "Mechacon", "NVRAM", "cdvdLoadElf", "ELF Loading", "rom0:"};
	bool wanted = false;
	for (const char* word : words)
		wanted |= (message.find(word) != std::string_view::npos);
	if (!wanted)
		return;

	static std::mutex mutex;
	static std::FILE* file = nullptr;
	const std::lock_guard lock(mutex);
	if (!file)
	{
		const std::string dir = "/storage/emulated/0/Android/ArmReliquary/logs/";
		std::rename((dir + "magicgate_log.txt").c_str(), (dir + "magicgate_log_previous.txt").c_str());
		file = std::fopen((dir + "magicgate_log.txt").c_str(), "w");
		if (!file)
			return;
	}
	std::fprintf(file, "[%10.4f] %.*s\n", Log::GetCurrentMessageTime(), static_cast<int>(message.size()), message.data());
	std::fflush(file);
}

void Log::ExecuteCallbacks(LOGLEVEL level, ConsoleColors color, std::string_view message)
{""")
edit(console_cpp, "\tif (level <= s_file_level)\n", "\tWriteMagicGateLog(message);\n\n\tif (level <= s_file_level)\n")

edit("src/pcsx2/ps2/BiosTools.cpp", "\t// Checksum for ROM1, ROM2?", '\tConsole.WriteLn("BIOS %s loaded from %s", ext, Bios1.c_str());\n\t// Checksum for ROM1, ROM2?')
print("Added magicgate_log.txt")

manifest_path = "src/platforms/android/app/src/main/AndroidManifest.xml"
m = open(manifest_path, encoding="utf-8").read()
m = re.sub(
    r'<activity(?![-\w])(?![^>]*supportsPictureInPicture)',
    r'<activity android:supportsPictureInPicture="true" ',
    m
)
open(manifest_path, "w", encoding="utf-8").write(m)

all_kt = glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True)
for fpath in all_kt:
    txt = open(fpath, encoding="utf-8").read()
    orig = txt
    if "NativeApp.pause()" in txt and "isInPictureInPictureMode" not in txt:
        txt = txt.replace("NativeApp.pause()", "if (!isInPictureInPictureMode) { NativeApp.pause() }")
    if txt != orig:
        open(fpath, "w", encoding="utf-8").write(txt)
        print(f"Guarded NativeApp.pause() in {fpath}")

for fpath in all_kt:
    if os.path.basename(fpath) != "Main.kt":
        continue
    code = open(fpath, encoding="utf-8").read()
    if "enterPictureInPictureMode" in code:
        continue
    code = code.replace("class Main : MainActivityRuntime()\n", "class Main : MainActivityRuntime() {\n}\n")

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
        val ini = java.io.File("/storage/emulated/0/Android/ArmReliquary/dev9.ini")
        fun ethOn(): Boolean = !ini.exists() || ini.readLines().none { it.trim() == "EthEnable=false" }
        val btn = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            fun refresh() {
                val enabled = ethOn()
                text = if (enabled) "ETH: ON" else "ETH: OFF"
                setTextColor(if (enabled) 0xFF4AF626.toInt() else 0xFFFF5555.toInt())
                setBackgroundColor(0x990B0E14.toInt())
            }
            refresh()
            setOnClickListener {
                try {
                    ini.parentFile?.mkdirs()
                    val line = "EthEnable=" + !ethOn()
                    val lines = if (ini.exists()) ini.readLines() else emptyList()
                    val out = if (lines.any { it.startsWith("EthEnable=") })
                        lines.map { if (it.startsWith("EthEnable=")) line else it }
                    else lines + line
                    ini.writeText(out.joinToString("\n", postfix = "\n"))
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
            try { isPipActive = enterPictureInPictureMode(android.app.PictureInPictureParams.Builder().build()) } catch (_: Exception) {}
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

