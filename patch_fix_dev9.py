import glob

for fpath in glob.glob("src/pcsx2/DEV9/**/*.cpp", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    # Supply a locally-administered MAC address when Android blocks SIOCGIFHWADDR.
    if "SIOCGIFHWADDR" in code:
        old = '''\tif (ioctl(sd, SIOCGIFHWADDR, &ifr) < 0)
\t{
\t\tConsole.Error("DEV9: Failed to get MAC address for adapter using SIOCGIFHWADDR");
\t\treturn std::nullopt;
\t}'''
        new = '''\tif (ioctl(sd, SIOCGIFHWADDR, &ifr) < 0)
\t{
\t\tstatic constexpr unsigned char fallback_mac[6] = {0x02, 0x00, 0x00, 0x12, 0x34, 0x56};
\t\tstd::memcpy(&macAddr, fallback_mac, sizeof(macAddr));
\t\tConsole.Warning("DEV9: Failed to get adapter MAC; using fallback 02:00:00:12:34:56");
\t\treturn macAddr;
\t}'''
        if code.count(old) != 1:
            raise SystemExit(f"{fpath}: expected exactly one SIOCGIFHWADDR failure block")
        code = code.replace(old, new)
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
