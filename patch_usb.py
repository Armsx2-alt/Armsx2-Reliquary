import glob, os, re

# 1. Patch USB.cpp with Virtual USB (fat32.img) override + filepath & boot-sector validator
usb_cpp = "src/pcsx2/USB/USB.cpp"
if os.path.exists(usb_cpp):
    ucode = open(usb_cpp, encoding="utf-8").read()
    usb_helper = r"""
#include <sys/stat.h>
static bool CheckAndLogVirtualUsbFile(std::string& outPath)
{
    outPath = "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img";
    if (FILE* pf = std::fopen("/storage/emulated/0/Android/ArmReliquary/usb_msd_path.txt", "rb"))
    {
        char buf[512] = {};
        if (std::fgets(buf, sizeof(buf), pf))
        {
            std::string custom(buf);
            while (!custom.empty() && (custom.back() == '\n' || custom.back() == '\r' || custom.back() == ' '))
                custom.pop_back();
            if (!custom.empty())
                outPath = custom;
        }
        std::fclose(pf);
    }

    FILE* flag = std::fopen("/storage/emulated/0/Android/ArmReliquary/usb_msd_enabled.flag", "rb");
    if (!flag)
    {
        INFO_LOG("[USB-Override] Virtual USB toggle is OFF (using physical OTG mode).");
        std::fflush(nullptr);
        return false;
    }
    std::fclose(flag);

    struct stat st = {};
    if (stat(outPath.c_str(), &st) != 0 || !S_ISREG(st.st_mode))
    {
        ERROR_LOG("[USB-Override] Invalid filepath or missing regular file: {}", outPath);
        std::fflush(nullptr);
        return false;
    }

    const size_t slash = outPath.find_last_of("/\\");
    const std::string fname = (slash == std::string::npos) ? outPath : outPath.substr(slash + 1);
    FILE* img = std::fopen(outPath.c_str(), "rb");
    if (!img)
    {
        ERROR_LOG("[USB-Override] Cannot open file at path: {}", outPath);
        std::fflush(nullptr);
        return false;
    }
    u8 sector0[512] = {};
    const size_t nread = std::fread(sector0, 1, sizeof(sector0), img);
    std::fclose(img);

    const bool has_sig = (nread == 512 && sector0[510] == 0x55 && sector0[511] == 0xAA);
    const char* kind = "raw binary/unformatted";
    if (has_sig && std::memcmp(sector0 + 82, "FAT32", 5) == 0)
        kind = "FAT32 VBR (superfloppy - needs MBR partition table for PS2)";
    else if (has_sig)
        kind = "MBR/Boot-sector disk image (0x55AA)";

    INFO_LOG("[USB-Override] Valid file: '{}' | path='{}' | size={} MB | type={}",
        fname, outPath, static_cast<long long>(st.st_size / (1024 * 1024)), kind);
    std::fflush(nullptr);
    return true;
}
"""
    if "CheckAndLogVirtualUsbFile" not in ucode and "void USBinit()" in ucode:
        ucode = ucode.replace("void USBinit()", usb_helper + "\nvoid USBinit()", 1)
        ucode = ucode.replace(
            "void USBinit()\n{",
            'void USBinit()\n{\n\t{\n\t\tstd::string vusbPath;\n\t\tif (CheckAndLogVirtualUsbFile(vusbPath))\n\t\t{\n\t\t\tHost::SetBaseStringSettingValue("USB1", "Type", "msd");\n\t\t\tHost::SetBaseStringSettingValue("USB1", "msd_ImagePath", vusbPath.c_str());\n\t\t\tHost::CommitBaseSettingChanges();\n\t\t}\n\t}',
            1
        )
        open(usb_cpp, "w", encoding="utf-8").write(ucode)
        print("Patched USB.cpp with Virtual USB override + file validator")

# 2. Add USB: OTG / fat32.img toggle pill below ETH: ON in MainActivity.kt / EmulationActivity.kt
for fpath in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
    if os.path.basename(fpath) != "Main.kt":
        continue
    code = open(fpath, encoding="utf-8").read()
    if "usbToggleBtn" in code or "ensureDev9ToggleButton" not in code:
        continue

    usb_ui = r"""
        val usbFlag = java.io.File("/storage/emulated/0/Android/ArmReliquary/usb_msd_enabled.flag")
        val usbPathCfg = java.io.File("/storage/emulated/0/Android/ArmReliquary/usb_msd_path.txt")
        fun resolveUsbImg(): java.io.File {
            val p = if (usbPathCfg.exists()) usbPathCfg.readText().trim() else ""
            return java.io.File(if (p.isNotEmpty()) p else "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img")
        }
        val ubtn = android.widget.TextView(this).apply {
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            fun refreshUsb() {
                val active = usbFlag.exists()
                val target = resolveUsbImg()
                val valid = target.exists() && target.isFile && target.length() > 0L
                text = when {
                    !active -> "USB: OTG"
                    valid -> "USB: ${target.name}"
                    else -> "USB: MISSING!"
                }
                setTextColor(when {
                    !active -> 0xFF66D9EF.toInt()
                    valid -> 0xFF4AF626.toInt()
                    else -> 0xFFFF5555.toInt()
                })
                setBackgroundColor(0x990B0E14.toInt())
            }
            refreshUsb()
            setOnClickListener {
                try {
                    usbFlag.parentFile?.mkdirs()
                    if (usbFlag.exists()) {
                        usbFlag.delete()
                        refreshUsb()
                        android.widget.Toast.makeText(context, "Switched to Physical USB OTG (applies on boot/reset)", android.widget.Toast.LENGTH_SHORT).show()
                    } else {
                        usbFlag.writeText("1")
                        refreshUsb()
                        val f = resolveUsbImg()
                        val msg = if (f.exists() && f.isFile) {
                            "Virtual USB ON -> ${f.name} (${f.length() / (1024 * 1024)} MB)"
                        } else {
                            "WARNING: Invalid path or missing file at ${f.absolutePath}"
                        }
                        android.widget.Toast.makeText(context, msg, android.widget.Toast.LENGTH_LONG).show()
                    }
                } catch (_: Exception) {}
            }
        }
        val ulp = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 72; rightMargin = 24
        }
        root.addView(ubtn, ulp)
        usbToggleBtn = ubtn
"""
    code = code.replace(
        "    private var dev9ToggleBtn: android.widget.TextView? = null",
        "    private var dev9ToggleBtn: android.widget.TextView? = null\n    private var usbToggleBtn: android.widget.TextView? = null",
        1
    )
    code = code.replace("        dev9ToggleBtn = btn", "        dev9ToggleBtn = btn\n" + usb_ui, 1)
    code = code.replace(
        "        dev9ToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        "        dev9ToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE\n        usbToggleBtn?.visibility = if (isInPictureInPictureMode) android.view.View.GONE else android.view.View.VISIBLE",
        1
    )
    open(fpath, "w", encoding="utf-8").write(code)
    print(f"Patched {fpath} with Virtual USB toggle button")

# Add at the bottom of patch_usb.py so C++ USB Mass Storage prefers Usb.fat32
from pathlib import Path

for cpp in Path("src/pcsx2").rglob("*.cpp"):
    text = cpp.read_text(encoding="utf-8", errors="ignore")
    if "fat32.img" in text and "Usb.fat32" not in text:
        if "#include <unistd.h>" not in text:
            text = "#include <unistd.h>\n" + text
        updated = text.replace(
            '"/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img"',
            '(access("/storage/emulated/0/Android/ArmReliquary/hostfs/Usb.fat32", F_OK) == 0 ? "/storage/emulated/0/Android/ArmReliquary/hostfs/Usb.fat32" : "/storage/emulated/0/Android/ArmReliquary/hostfs/fat32.img")',
        )
        if updated != text:
            cpp.write_text(updated, encoding="utf-8")
            print(f"[USB] Updated C++ USB path to prefer Usb.fat32 in {cpp}")

