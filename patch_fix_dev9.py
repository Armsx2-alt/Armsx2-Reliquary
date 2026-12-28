import glob, re

for fpath in glob.glob("src/pcsx2/DEV9/**/*.cpp", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    # Supply a valid locally-administered MAC address (02:00:00:12:34:56) when Android blocks SIOCGIFHWADDR
    if "SIOCGIFHWADDR" in code:
        code = re.sub(
            r'(Failed to get MAC address for adapter using SIOCGIFHWADDR[^;]*;)',
            r'\1\n\t\tstatic constexpr u8 fallback_mac[6] = {0x02, 0x00, 0x00, 0x12, 0x34, 0x56};\n\t\tstd::memcpy(adapterMAC, fallback_mac, 6);\n\t\tINFO_LOG("[DEV9-Android] Using fallback PS2 MAC 02:00:00:12:34:56");',
            code
        )
        code = code.replace(
            'Console.Error("DEV9: Socket: Failed to get MAC address for adapter");\n\t\treturn;',
            'INFO_LOG("[DEV9-Android] Continuing socket init with fallback MAC.");'
        )
        code = code.replace(
            'Console.Error("DEV9: Socket: Failed to get MAC address for adapter");\n\t\t\treturn;',
            'INFO_LOG("[DEV9-Android] Continuing socket init with fallback MAC.");'
        )

    if code != orig:
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Patched Android fallback MAC in {fpath}")
