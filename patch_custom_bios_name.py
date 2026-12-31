#!/usr/bin/env python3
"""
Customizes the Console Model string displayed in the PS2 Browser Version screen (Triangle button)
by patching the in-memory BIOS ROM buffer after loading (without altering the BIOS file on disk).
Reads /storage/emulated/0/Android/ArmReliquary/bios_name.txt if present, otherwise defaults to "RELIQUARY".
"""
import os
import re

HELPER = r'''
#include <cstdio>
#include <cstring>
#include <string>

static void Reliquary_ApplyCustomBiosName(u8* rom_ptr, size_t rom_size)
{
    if (!rom_ptr || rom_size < 0x10000)
        return;

    std::string custom_name = "RELIQUARY";
    if (FILE* f = std::fopen("/storage/emulated/0/Android/ArmReliquary/bios_name.txt", "rb"))
    {
        char buf[32] = {};
        if (std::fgets(buf, sizeof(buf), f))
        {
            std::string line(buf);
            while (!line.empty() && (line.back() == '\r' || line.back() == '\n' || line.back() == ' '))
                line.pop_back();
            if (!line.empty())
                custom_name = line;
        }
        std::fclose(f);
    }

    // Scan in-memory BIOS ROM for ASCII "SCPH-" model strings (typically 10 bytes, e.g. "SCPH-50001")
    // and replace them in-place with the custom name (padded with spaces/nulls to preserve exact byte length).
    int replaced = 0;
    for (size_t i = 0; i + 10 <= rom_size; ++i)
    {
        if (std::memcmp(rom_ptr + i, "SCPH-", 5) == 0)
        {
            size_t field_len = 5;
            while (i + field_len < rom_size && field_len < 16 &&
                   ((rom_ptr[i + field_len] >= '0' && rom_ptr[i + field_len] <= '9') ||
                    rom_ptr[i + field_len] == '-' ||
                    (rom_ptr[i + field_len] >= 'A' && rom_ptr[i + field_len] <= 'Z')))
            {
                field_len++;
            }

            std::memset(rom_ptr + i, ' ', field_len);
            const size_t copy_len = std::min(custom_name.size(), field_len);
            std::memcpy(rom_ptr + i, custom_name.data(), copy_len);
            replaced++;
            i += field_len - 1;
        }
    }

    if (replaced > 0)
    {
        Console.WriteLn("[CustomBIOS] Set PS2 Browser Console name to '%s' (%d ROM string(s) updated in RAM)",
            custom_name.c_str(), replaced);
    }
}
'''

patched = 0
for root, _, files in os.walk("src/pcsx2"):
    for fname in files:
        if not fname.endswith(".cpp"):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        # Match LoadBIOS / BiosLoad where eeMem->ROM is populated
        if "eeMem->ROM" in code and "LoadBIOS" in code and "Reliquary_ApplyCustomBiosName" not in code:
            # Inject right after the BIOS file read into eeMem->ROM completes
            read_pat = re.compile(r'(FileSystem::FRead\s*\(\s*eeMem->ROM[^;]+;)')
            if read_pat.search(code):
                code = HELPER + "\n" + read_pat.sub(
                    r'''\1
    Reliquary_ApplyCustomBiosName(eeMem->ROM, Ps2MemSize::Rom);''',
                    code,
                    count=1,
                )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[CustomBIOS] Patched in-memory BIOS name hook in {path}")
            patched += 1

print(f"[CustomBIOS] Total files updated: {patched}")
