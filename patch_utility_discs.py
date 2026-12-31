import os
import re

# 1. Patch ATA_State.cpp / ATA_Cmd.cpp to spoof Sony SCPH-20401 HDD & log HDD_SCE commands
ata_files = [
    "src/pcsx2/DEV9/ATA/ATA_State.cpp",
    "src/pcsx2/DEV9/ATA/ATA_Cmd.cpp",
]

for path in ata_files:
    if not os.path.exists(path):
        continue
    code = open(path, encoding="utf-8").read()
    orig = code

    code = re.sub(
        r'"PCSX2\s+HDD[^"]*"',
        '"SONY    SCPH-20401                      "',
        code,
    )
    code = re.sub(
        r'"PCSX2-HDD[^"]*"',
        '"SCPH-20401          "',
        code,
    )

    if "SONY-SPECIFIC SECURITY CONTROL COMMAND" in code and "[UtilityDisc-SCE]" not in code:
        code = code.replace(
            'DevCon.WriteLn("DEV9: HDD_SCE SONY-SPECIFIC SECURITY CONTROL COMMAND %x", regFeature);',
            'DevCon.WriteLn("DEV9: HDD_SCE SONY-SPECIFIC SECURITY CONTROL COMMAND %x (sec=%x cyl=%x/%x)", regFeature, regSector, regLcyl, regHcyl);\n'
            '\t\t\t\tConsole.WriteLn("[UtilityDisc-SCE] feature=0x%02X status=0x%02X err=0x%02X", regFeature, regStatus, regError);',
        )

    if code != orig:
        open(path, "w", encoding="utf-8").write(code)
        print(f"[UtilityDisc] Patched {path}")

# 2. Patch CDVD.cpp:
#    Match `Unknown cdvdOffset for` AND overwrite the `cdvd.Key[5] = 0; cdvd.Key[6] = 1;` lines right after it!
cdvd_path = "src/pcsx2/CDVD/CDVD.cpp"
if os.path.exists(cdvd_path):
    cdvd = open(cdvd_path, encoding="utf-8").read()
    orig_cdvd = cdvd

    # Match the exact fallback lines in cdvdReadKey() after `Unknown cdvdOffset for %s`
    fallback_pat = re.compile(
        r'(Unknown cdvdOffset for %s"[^;]*;\s*\n\s*cdvd\.Key\[5\]\s*=\s*0;\s*\n\s*cdvd\.Key\[6\]\s*=\s*1;)'
    )
    replacement = (
        r'\1\n'
        r'\t\tif (DiscSerial.starts_with("PBPX-952") || DiscSerial == "SCUS-97395")\n'
        r'\t\t{\n'
        r'\t\t\tcdvd.Key[5] = static_cast<u8>((arg2 >> 8) & 0xFF);\n'
        r'\t\t\tcdvd.Key[6] = static_cast<u8>(arg2 & 0xFF);\n'
        r'\t\t\tConsole.WriteLn("[UtilityDisc] Applied KELF offset 0x%02X%02X (arg2=%d) for %s",\n'
        r'\t\t\t\tcdvd.Key[5], cdvd.Key[6], arg2, DiscSerial.c_str());\n'
        r'\t\t}'
    )

    if "Unknown cdvdOffset for %s" in cdvd and "[UtilityDisc] Applied KELF offset" not in cdvd:
        new_cdvd, count = fallback_pat.subn(replacement, cdvd, count=1)
        if count == 0:
            # Fallback if spacing differs: print surrounding 6 lines in CI log so we never miss it
            idx = cdvd.find("Unknown cdvdOffset for %s")
            print("[UtilityDisc] WARNING: Could not match cdvd.Key[5..6] lines; context:")
            print(cdvd[idx:idx+250])
        else:
            cdvd = new_cdvd
            print("[UtilityDisc] Successfully patched cdvd.Key[5..6] after Unknown cdvdOffset")

    # Optional early SCPH-10000 MechaCon version override
    target = "case 0x03:"
    hook = """case 0x03:
        {
            FILE* f_ud = std::fopen("/storage/emulated/0/Android/ArmReliquary/utility_disc_mode.flag", "rb");
            if (f_ud)
            {
                std::fclose(f_ud);
                SetSCMDResultSize(4);
                cdvd.SCMDResultBuff[0] = 0x00;
                cdvd.SCMDResultBuff[1] = 0x01;
                cdvd.SCMDResultBuff[2] = 0x02;
                cdvd.SCMDResultBuff[3] = 0x00;
                Console.WriteLn("[UtilityDisc] Spoofed early SCPH-10000 MechaCon (0x00010200).");
                break;
            }
        }"""

    if target in cdvd and "utility_disc_mode.flag" not in cdvd:
        cdvd = cdvd.replace(target, hook, 1)

    if cdvd != orig_cdvd:
        open(cdvd_path, "w", encoding="utf-8").write(cdvd)
