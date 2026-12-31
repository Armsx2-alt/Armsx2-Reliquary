#!/usr/bin/env python3
"""
Adaptive CPU Topology Check (scoped strictly to src/pcsx2):
- Inspects /sys/devices/system/cpu/cpu*/cpu_capacity at runtime.
- On all-big-core SoCs (e.g., Snapdragon 8 Elite / Dimensity 9300+, min capacity >= 600):
  bypasses sched_setaffinity and unlocks masks (0xff) for native dynamic scheduling.
- On pre-2025 mixed big.LITTLE SoCs (with efficiency cores < 600):
  preserves upstream affinity pinning to prevent efficiency-core micro-stutters.
"""
import os
import re

BASE_HELPER = r'''
#include <cstdio>
#include <cstdlib>

static bool Reliquary_IsAllBigCoreSoC()
{
    static int cached = -1;
    if (cached != -1)
        return cached == 1;

    int core_count = 0;
    int min_cap = 1024;
    for (int i = 0; i < 16; ++i)
    {
        char path[96];
        std::snprintf(path, sizeof(path), "/sys/devices/system/cpu/cpu%d/cpu_capacity", i);
        FILE* f = std::fopen(path, "r");
        if (!f)
            continue;
        int cap = 0;
        if (std::fscanf(f, "%d", &cap) == 1 && cap > 0)
        {
            core_count++;
            if (cap < min_cap)
                min_cap = cap;
        }
        std::fclose(f);
    }

    cached = (core_count >= 4 && min_cap >= 600) ? 1 : 0;
    std::fprintf(stderr, "[AdaptiveHW] Detected %d cores, min_capacity=%d -> %s\n",
        core_count, min_cap, cached ? "All-Big-Core (Dynamic Native Threads)" : "big.LITTLE (Affinity Pinning Kept)");
    return cached == 1;
}
'''

SCHED_WRAPPER = r'''
#include <sched.h>
static inline int Reliquary_sched_setaffinity(pid_t pid, size_t cpusetsize, const cpu_set_t* mask)
{
    if (Reliquary_IsAllBigCoreSoC())
        return 0;
    return sched_setaffinity(pid, cpusetsize, mask);
}
'''

patched_files = 0

for root, _, files in os.walk("src/pcsx2"):
    for fname in files:
        if not fname.endswith((".cpp", ".cc")):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        needs_base = False
        needs_sched = False

        if "sched_setaffinity(" in code:
            code = code.replace("sched_setaffinity(", "Reliquary_sched_setaffinity(")
            needs_base = True
            needs_sched = True

        if "Placement:" in code or "helpers" in code or "GSBack" in code:
            before_mask = code
            code = re.sub(
                r'\b([a-zA-Z0-9_]*[Mm]ask)\s*=\s*0x3f\b',
                r'\g<1> = Reliquary_IsAllBigCoreSoC() ? 0xff : 0x3f',
                code,
            )
            code = re.sub(
                r'&\s*0x3f\b',
                r'& (Reliquary_IsAllBigCoreSoC() ? 0xff : 0x3f)',
                code,
            )
            code = re.sub(
                r'&\s*~0xc0\b',
                r'& (Reliquary_IsAllBigCoreSoC() ? 0xff : ~0xc0)',
                code,
            )
            if code != before_mask:
                needs_base = True

        if needs_base and "Reliquary_IsAllBigCoreSoC" not in orig:
            header_inject = BASE_HELPER + (SCHED_WRAPPER if needs_sched else "")
            code = header_inject + "\n" + code

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[AdaptiveHW] Patched {path}")
            patched_files += 1

print(f"[AdaptiveHW] Total files updated: {patched_files}")
