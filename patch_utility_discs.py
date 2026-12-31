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
        print(f"Patched {path}")

# 2. Patch CDVD.cpp:
#    a) Fix cdvdReadKey() for Utility Disc KELF offsets (e.g. arg2=4246 on PBPX-95202)
#    b) Optional early MechaCon override via utility_disc_mode.flag
cdvd_path = "src/pcsx2/CDVD/CDVD.cpp"
if os.path.exists(cdvd_path):
    cdvd = open(cdvd_path, encoding="utf-8").read()
    orig_cdvd = cdvd

    # Fix Unknown cdvdOffset in cdvdReadKey so KELF decryption succeeds on Utility Discs
    unknown_offset_pattern = r'(Console\.Warning\("cdvdReadKey : Unknown cdvdOffset for %s",\s*DiscSerial\.c_str\(\)\);)'
    replacement = (
        r'\1\n'
        r'\t\tif (DiscSerial.starts_with("PBPX-952") || DiscSerial == "SCUS-97395")\n'
        r'\t\t{\n'
        r'\t\t\t// Compute KELF offset bytes from arg2 (e.g. 4246 -> 0x1096) for Utility Disc DVD/HDD installers\n'
        r'\t\t\tcdvd.Key[5] = static_cast<u8>((arg2 >> 8) & 0xFF);\n'
        r'\t\t\tcdvd.Key[6] = static_cast<u8>(arg2 & 0xFF);\n'
        r'\t\t\tConsole.WriteLn("[UtilityDisc] Applied KELF cdvdKey offset 0x%02X%02X for %s", cdvd.Key[5], cdvd.Key[6], DiscSerial.c_str());\n'
        r'\t\t}'
    )
    if "Unknown cdvdOffset for %s" in cdvd and "[UtilityDisc] Applied KELF" not in cdvd:
        cdvd = re.sub(unknown_offset_pattern, replacement, cdvd, count=1)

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
        print("Patched CDVD.cpp for Utility Disc KELF offsets and MechaCon mode")
