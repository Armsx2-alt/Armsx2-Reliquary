#!/usr/bin/env python3
"""
Automatically creates a sparse 40 GiB RAW HDD image in /storage/emulated/0/Android/ArmReliquary/hostfs/hdd.raw
(or the configured EmuConfig.DEV9.HddFile path) when DEV9 HDD is enabled and no image exists yet.
"""
import os
import re

HELPER = r'''
#include <cstdio>
#include <string>
#include <filesystem>
#include <fstream>

static void Reliquary_EnsureSparseHddImage(std::string& hdd_path)
{
    if (hdd_path.empty())
    {
        hdd_path = "/storage/emulated/0/Android/ArmReliquary/hostfs/hdd.raw";
    }
    else if (hdd_path[0] != '/')
    {
        hdd_path = "/storage/emulated/0/Android/ArmReliquary/hostfs/" + hdd_path;
    }

    std::error_code ec;
    if (std::filesystem::exists(hdd_path, ec) && std::filesystem::file_size(hdd_path, ec) > 0)
        return;

    const std::filesystem::path p(hdd_path);
    if (p.has_parent_path())
        std::filesystem::create_directories(p.parent_path(), ec);

    {
        std::ofstream ofs(hdd_path, std::ios::binary | std::ios::trunc);
        if (!ofs.is_open())
            return;
    }

    constexpr std::uintmax_t SPARSE_40GB = 40ULL * 1024ULL * 1024ULL * 1024ULL;
    std::filesystem::resize_file(hdd_path, SPARSE_40GB, ec);
    if (!ec)
    {
        Console.WriteLn("[AutoHDD] Created 40 GiB sparse RAW HDD image at %s (0 MB physical until formatted)",
            hdd_path.c_str());
    }
    else
    {
        Console.WriteLn("[AutoHDD] Failed to create sparse HDD image at %s: %s",
            hdd_path.c_str(), ec.message().c_str());
    }
}
'''

patched = 0
for root, _, files in os.walk("src/pcsx2/DEV9"):
    for fname in files:
        if not fname.endswith(".cpp"):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        if "EmuConfig.DEV9.HddFile" in code and "Reliquary_EnsureSparseHddImage" not in code:
            open_pat = re.compile(r'(if\s*\(\s*EmuConfig\.DEV9\.HddEnable\s*\)\s*\{)')
            if open_pat.search(code):
                code = HELPER + "\n" + open_pat.sub(
                    r'''\1
        Reliquary_EnsureSparseHddImage(EmuConfig.DEV9.HddFile);''',
                    code,
                    count=1,
                )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[AutoHDD] Patched sparse HDD auto-creator in {path}")
            patched += 1

print(f"[AutoHDD] Total files updated: {patched}")
