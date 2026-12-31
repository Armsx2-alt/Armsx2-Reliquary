import os
import re

# 1. Patch DEV9 ATA Identify to report official Sony 40GB PS2 HDD (SCPH-20401)
ata_candidates = [
    "src/pcsx2/DEV9/ATA/ATA_State.cpp",
    "src/pcsx2/DEV9/ATA/ATA_Transfer.cpp",
    "src/pcsx2/DEV9/ATA/ATA.cpp",
]

for ata_path in ata_candidates:
    if not os.path.exists(ata_path):
        continue
    code = open(ata_path, encoding="utf-8").read()
    orig = code

    # Replace generic PCSX2 HDD model/firmware strings with official Sony OEM drive ID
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

    # Inject optional hddid.bin support for Sony custom ATA security commands (0xF1/0xF2/0x8E)
    if "HDD_Identify" in code and "hddid.bin" not in code:
        code = code.replace(
            "#include <cstring>",
            '#include <cstring>\n#include <cstdio>\n#include "common/Console.h"',
            1,
        )
        helper = """
static void ApplySonyHddIdOverride(u8* idBuf)
{
    // Populate Sony Computer Entertainment Inc. signature at standard offsets if hddid.bin exists
    FILE* f = std::fopen("/storage/emulated/0/Android/ArmReliquary/bios/hddid.bin", "rb");
    if (f)
    {
        std::fread(idBuf, 1, 512, f);
        std::fclose(f);
        INFO_LOG("[UtilityDisc] Loaded custom hddid.bin into ATA Identify buffer.");
        std::fflush(nullptr);
    }
}
"""
        code = helper + code

    if code != orig:
        open(ata_path, "w", encoding="utf-8").write(code)
        print(f"Patched Sony HDD identity in {ata_path}")

# 2. Patch CDVD MechaCon SCMD 0x03 (Version) to support early SCPH-10000/15000 Utility Discs
cdvd_path = "src/pcsx2/CDVD/CDVD.cpp"
if os.path.exists(cdvd_path):
    cdvd = open(cdvd_path, encoding="utf-8").read()
    orig_cdvd = cdvd

    # Log and optionally spoof early MechaCon version (0x01, 0x02, 0x00 -> CXP101064-605R)
    target = "case 0x03: // MechaCon version"
    if target not in cdvd:
        target = "case 0x03:"

    hook = """case 0x03:
        {
            FILE* f_ud = std::fopen("/storage/emulated/0/Android/ArmReliquary/utility_disc_mode.flag", "rb");
            if (f_ud)
            {
                std::fclose(f_ud);
                // Report SCPH-10000 MechaCon CXP101064-605R (v1.02_0) for PBPX-95201/95202/95203
                SetSCMDResultSize(4);
                cdvd.SCMDResultBuff[0] = 0x00;
                cdvd.SCMDResultBuff[1] = 0x01;
                cdvd.SCMDResultBuff[2] = 0x02;
                cdvd.SCMDResultBuff[3] = 0x00;
                INFO_LOG("[UtilityDisc] Spoofed early SCPH-10000 MechaCon version (0x010200).");
                std::fflush(nullptr);
                break;
            }
        }"""

    if target in cdvd and "utility_disc_mode.flag" not in cdvd:
        cdvd = cdvd.replace(target, hook, 1)
        open(cdvd_path, "w", encoding="utf-8").write(cdvd)
        print("Patched CDVD.cpp with Utility Disc MechaCon version toggle")
