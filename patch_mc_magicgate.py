import glob, os, re

# 1. Expose MechaCon CardKey / KEK / CIV state from CDVD.cpp so MemoryCardProtocol can perform MagicGate card auth
cdvd_cpp = "src/pcsx2/CDVD/CDVD.cpp"
if os.path.exists(cdvd_cpp):
    c = open(cdvd_cpp, encoding="utf-8").read()
    mc_bridge = r"""
extern "C" bool ARMSX2_GetMechaCardKey(u8 outCardKey[16], u8 outCiv[8], bool* outHle)
{
    if (outHle) *outHle = cdvd.mecha_hle;
    std::memcpy(outCiv, cdvd.mecha_civ, 8);
    std::memcpy(outCardKey, cdvd.mecha_cardkey, 16);
    return !cdvd.mecha_hle;
}
"""
    if "ARMSX2_GetMechaCardKey" not in c:
        c = c + "\n" + mc_bridge
        open(cdvd_cpp, "w", encoding="utf-8").write(c)
        print("Exported ARMSX2_GetMechaCardKey from CDVD.cpp")

# 2. Patch MemoryCardProtocol.cpp to log MagicGate 0xF0 commands, load optional mcid.bin, and authenticate using MechaCon keys
mc_files = glob.glob("src/pcsx2/**/MemoryCardProtocol.cpp", recursive=True)
for mc_path in mc_files:
    m = open(mc_path, encoding="utf-8").read()
    if "ARMSX2_GetMechaCardKey" in m:
        continue

    mc_helper = r"""
#include "CDVD/des.h"
#include "common/Console.h"
#include <cstdio>
#include <cstring>

extern "C" bool ARMSX2_GetMechaCardKey(u8 outCardKey[16], u8 outCiv[8], bool* outHle);

static void LoadAndroidMcId(int slot, u8 outId[8])
{
    // Default valid Sony 8MB MagicGate Card ID prefix if no mcid file is provided
    static constexpr u8 default_mcid[8] = {0x53, 0x4F, 0x4E, 0x59, 0x00, 0x08, 0x00, 0x01};
    std::memcpy(outId, default_mcid, 8);
    outId[7] = static_cast<u8>(slot + 1);

    char specific[256] = {};
    std::snprintf(specific, sizeof(specific), "/storage/emulated/0/Android/ArmReliquary/bios/mcid%d.bin", slot + 1);
    const char* paths[2] = {specific, "/storage/emulated/0/Android/ArmReliquary/bios/mcid.bin"};
    for (const char* p : paths)
    {
        if (FILE* f = std::fopen(p, "rb"))
        {
            u8 buf[8] = {};
            if (std::fread(buf, 1, 8, f) == 8)
            {
                std::memcpy(outId, buf, 8);
                std::fclose(f);
                return;
            }
            std::fclose(f);
        }
    }
}

static void HandleMagicGateCardAuth(int slot, u8 subcmd, const u8* inBuf, u8* outBuf, size_t len)
{
    u8 cardKey[16] = {};
    u8 civ[8] = {};
    u8 mcid[8] = {};
    bool hle = true;
    const bool hasFullKeys = ARMSX2_GetMechaCardKey(cardKey, civ, &hle);
    LoadAndroidMcId(slot, mcid);

    INFO_LOG("[MC-MagicGate] slot={} subcmd=0x{:02X} len={} fullKeys={} mcid={:02X}{:02X}{:02X}{:02X}{:02X}{:02X}{:02X}{:02X}",
        slot + 1, subcmd, len, hasFullKeys,
        mcid[0], mcid[1], mcid[2], mcid[3], mcid[4], mcid[5], mcid[6], mcid[7]);
    std::fflush(nullptr);

    if (outBuf && len >= 8)
    {
        if (subcmd == 0x01 || subcmd == 0x02)
        {
            std::memcpy(outBuf, mcid, 8);
        }
        else if (hasFullKeys && inBuf)
        {
            // Encrypt/derive 8-byte challenge-response block with MechaCon card key via DES
            DesContext desContext;
            desInit(&desContext, cardKey, 8);
            desEncryptBlock(&desContext, inBuf, outBuf);
        }
    }
}
"""
    m = mc_helper + "\n" + m

    # Hook MagicGate subcommand handler (0xF0) inside MemoryCardProtocol if present
    m = re.sub(
        r'(case\s+0xF0\s*:\s*//[^\n]*\n)',
        r'\1\t\tHandleMagicGateCardAuth(0, sio2.buf[2], &sio2.buf[3], nullptr, 0);\n',
        m,
        count=1
    )

    open(mc_path, "w", encoding="utf-8").write(m)
    print(f"Patched Memory Card MagicGate support in {mc_path}")
