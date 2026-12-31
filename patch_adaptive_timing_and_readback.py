#!/usr/bin/env python3
"""
Adaptive Timing & Telemetry-Driven Hardware Download Mode:
1. On All-Big-Core SoCs (min_capacity >= 600, e.g. Snapdragon 8 Elite):
   Defaults Instant VU1 (vu1Instant) and mVU Flag Hack (vuFlagHack) to OFF for accurate PS2 timing,
   while keeping MTVU, Wait Loop Detection, and INTC Spin Detection ON.
2. In GSRendererHW.cpp:
   Tracks live GS readback bursts per second; dynamically switches HardwareDownloadMode to
   Unsynchronized during heavy 2D readback storms (e.g. PlayOnline Viewer) and restores Accurate
   when normal 3D rendering resumes.
"""
import os
import re
from pathlib import Path

# 1. Patch speedhack defaults in Pcsx2Config
cfg_patched = 0
for root, _, files in os.walk("src/pcsx2"):
    for fname in files:
        if not fname.endswith((".cpp", ".h")):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        if "vu1Instant" in code and "vuFlagHack" in code and "Reliquary_IsAllBigCoreTiming" not in code:
            helper = r'''
#include <cstdio>
static bool Reliquary_IsAllBigCoreTiming()
{
    static int cached = -1;
    if (cached != -1) return cached == 1;
    int cores = 0, min_cap = 1024;
    for (int i = 0; i < 16; ++i) {
        char p[96];
        std::snprintf(p, sizeof(p), "/sys/devices/system/cpu/cpu%d/cpu_capacity", i);
        if (FILE* f = std::fopen(p, "r")) {
            int cap = 0;
            if (std::fscanf(f, "%d", &cap) == 1 && cap > 0) {
                cores++;
                if (cap < min_cap) min_cap = cap;
            }
            std::fclose(f);
        }
    }
    cached = (cores >= 4 && min_cap >= 600) ? 1 : 0;
    return cached == 1;
}
'''
            set_pat = re.compile(r'(void\s+Pcsx2Config::SpeedhackOptions::Set\s*\([^)]+\)\s*\{)')
            if set_pat.search(code):
                code = helper + "\n" + set_pat.sub(
                    r'''\1
    if (Reliquary_IsAllBigCoreTiming())
    {
        vu1Instant = false;
        vuFlagHack = false;
    }''',
                    code,
                    count=1,
                )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[AdaptiveTiming] Patched speedhack defaults in {path}")
            cfg_patched += 1

# 2. Patch GSRendererHW.cpp with self-contained static declarations
gs_hw = Path("src/pcsx2/GS/Renderers/HW/GSRendererHW.cpp")
if gs_hw.is_file():
    code = gs_hw.read_text(encoding="utf-8")
    orig = code

    # Declare atomic readback counter right above GSRendererHW::Draw()
    draw_fn_pat = re.compile(r'(void\s+GSRendererHW::Draw\s*\(\s*\)\s*\{)')
    if draw_fn_pat.search(code) and "s_reliquary_readbacks_window" not in code:
        code = draw_fn_pat.sub(
            r'static u32 s_reliquary_readbacks_window = 0;\n\n\1',
            code,
            count=1,
        )

    # Increment readback counter inside GSRendererHW::Read(...) regardless of exact parameter names
    read_fn_pat = re.compile(r'(void\s+GSRendererHW::Read\s*\([^)]+\)\s*\{)')
    if read_fn_pat.search(code) and "s_reliquary_readbacks_window++;" not in code:
        code = read_fn_pat.sub(
            r'\1\n\ts_reliquary_readbacks_window++;',
            code,
            count=1,
        )

    # Declare local static state inside Draw() right before hash_cache_usage
    draw_hook = "const u64 hash_cache_usage = g_texture_cache->GetHashCacheMemoryUsage();"
    if draw_hook in code and "s_reliquary_frame_counter" not in code:
        adaptive_dl = """static u32 s_reliquary_frame_counter = 0;
\tstatic bool s_reliquary_auto_unsync = false;
\tstatic GSHardwareDownloadMode s_reliquary_saved_dl_mode = GSHardwareDownloadMode::Enabled;
\tif (++s_reliquary_frame_counter >= 60)
\t{
\t\tconst u32 rb_per_sec = s_reliquary_readbacks_window;
\t\ts_reliquary_readbacks_window = 0;
\t\ts_reliquary_frame_counter = 0;

\t\tif (!s_reliquary_auto_unsync &&
\t\t    rb_per_sec > 18 &&
\t\t    GSConfig.HardwareDownloadMode == GSHardwareDownloadMode::Enabled)
\t\t{
\t\t\ts_reliquary_saved_dl_mode = GSConfig.HardwareDownloadMode;
\t\t\tGSConfig.HardwareDownloadMode = GSHardwareDownloadMode::Unsynchronized;
\t\t\ts_reliquary_auto_unsync = true;
\t\t\tConsole.WriteLn("[AdaptiveGS] Readback storm (%u/s) -> HardwareDownloadMode=Unsynchronized", rb_per_sec);
\t\t}
\t\telse if (s_reliquary_auto_unsync && rb_per_sec <= 6)
\t\t{
\t\t\tGSConfig.HardwareDownloadMode = s_reliquary_saved_dl_mode;
\t\t\ts_reliquary_auto_unsync = false;
\t\t\tConsole.WriteLn("[AdaptiveGS] Readbacks settled (%u/s) -> Restored HardwareDownloadMode", rb_per_sec);
\t\t}
\t}

\t""" + draw_hook
        code = code.replace(draw_hook, adaptive_dl, 1)

    if code != orig:
        gs_hw.write_text(code, encoding="utf-8")
        print("[AdaptiveTiming] Patched GSRendererHW.cpp cleanly")

print(f"[AdaptiveTiming] Summary -> Config files: {cfg_patched}")
