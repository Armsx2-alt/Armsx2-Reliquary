#!/usr/bin/env python3
"""
Adaptive CPU Topology Check (scoped strictly to src/pcsx2):
- Inspects /sys/devices/system/cpu/cpu*/cpu_capacity at runtime.
- On all-big-core SoCs (e.g., Snapdragon 8 Elite / Dimensity 9300+, min capacity >= 600):
  bypasses sched_setaffinity / pthread_setaffinity_np and unlocks masks (0xff) for native dynamic scheduling.
- On pre-2025 mixed big.LITTLE SoCs (with efficiency cores < 600):
  preserves upstream affinity pinning to prevent efficiency-core micro-stutters.
"""
import os
import re

HELPER_FUNC = r'''
#include <cstdio>
#include <cstdlib>
#include <sched.h>
#include <pthread.h>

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

static inline int Reliquary_sched_setaffinity(pid_t pid, size_t cpusetsize, const cpu_set_t* mask)
{
    if (Reliquary_IsAllBigCoreSoC())
        return 0;
    return sched_setaffinity(pid, cpusetsize, mask);
}

static inline int Reliquary_pthread_setaffinity_np(pthread_t thread, size_t cpusetsize, const cpu_set_t* cpuset)
{
    if (Reliquary_IsAllBigCoreSoC())
        return 0;
    return pthread_setaffinity_np(thread, cpusetsize, cpuset);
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
        needs_helper = False

        if "sched_setaffinity(" in code:
            code = code.replace("sched_setaffinity(", "Reliquary_sched_setaffinity(")
            needs_helper = True

        if "pthread_setaffinity_np(" in code:
            code = code.replace("pthread_setaffinity_np(", "Reliquary_pthread_setaffinity_np(")
            needs_helper = True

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
                needs_helper = True

        if needs_helper and "Reliquary_IsAllBigCoreSoC" not in orig:
            code = HELPER_FUNC + "\n" + code

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[AdaptiveHW] Patched {path}")
            patched_files += 1

print(f"[AdaptiveHW] Total files updated: {patched_files}")
