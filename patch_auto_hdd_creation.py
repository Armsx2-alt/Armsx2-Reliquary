#!/usr/bin/env python3
"""
Automatically creates a sparse 40 GB RAW HDD image when DEV9 HDD is enabled and the target file does not exist yet,
saving mobile storage space via sparse file allocation (ftruncate / resize_file).
"""
import os
import re

HELPER = r'''
#include <cstdio>
#include <string>
#include <filesystem>
#include <fstream>

static void Reliquary_EnsureSparseHddImage(const std::string& hdd_path)
{
    if (hdd_path.empty())
        return;

    std::error_code ec;
    if (std::filesystem::exists(hdd_path, ec) && std::filesystem::file_size(hdd_path, ec) > 0)
        return;

    const std::filesystem::path p(hdd_path);
    if (p.has_parent_path())
        std::filesystem::create_directories(p.parent_path(), ec);

    // Create an empty file and resize sparsely to 40 GiB (standard Sony SCPH-20401 capacity)
    {
        std::ofstream ofs(hdd_path, std::ios::binary | std::ios::trunc);
        if (!ofs.is_open())
            return;
    }

    constexpr std::uintmax_t SPARSE_40GB = 40ULL * 1024ULL * 1024ULL * 1024ULL;
    std::filesystem::resize_file(hdd_path, SPARSE_40GB, ec);
    if (!ec)
    {
        Console.WriteLn("[AutoHDD] Created 40 GiB sparse RAW HDD image at %s (physical usage: 0 MB until formatted)",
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
        # Match ATA::Open or DEV9init where EmuConfig.DEV9.HddFile is opened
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
