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

# 1. Patch speedhack defaults in Pcsx2Config / Android settings initialization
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
        # Hook into Pcsx2Config::SpeedhackOptions::Set() or LoadSave where vu1Instant / vuFlagHack are finalized
        if "vu1Instant" in code and "vuFlagHack" in code and "Reliquary_ApplyAdaptiveTiming" not in code:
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
            # When SpeedhackOptions::Set(BaseSpeedhackOptions) runs, disable timing-distorting VU hacks on All-Big-Core SoCs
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

# 2. Patch GSRendererHW.cpp for telemetry-driven HardwareDownloadMode (Accurate <-> Unsynchronized)
gs_hw = Path("src/pcsx2/GS/Renderers/HW/GSRendererHW.cpp")
if gs_hw.is_file():
    code = gs_hw.read_text(encoding="utf-8")
    orig = code

    # Track readbacks inside Read() / Download() and adapt HardwareDownloadMode dynamically every 60 frames
    read_anchor = "void GSRendererHW::Read(GSOffset& off, const GSVector4i& r, bool invalidate_tc)"
    if read_anchor in code and "s_reliquary_readbacks_window" not in code:
        tracker_decl = """static u32 s_reliquary_readbacks_window = 0;
static bool s_reliquary_auto_unsync = false;
static GSHardwareDownloadMode s_reliquary_saved_dl_mode = GSHardwareDownloadMode::Enabled;

"""
        code = code.replace(read_anchor, tracker_decl + read_anchor, 1)
        code = code.replace(
            read_anchor + "\n{",
            read_anchor + "\n{\n\ts_reliquary_readbacks_window++;",
            1,
        )

    # Evaluate readback storm rate once per frame inside Draw() right near the hash cache check
    draw_hook = "const u64 hash_cache_usage = g_texture_cache->GetHashCacheMemoryUsage();"
    if draw_hook in code and "s_reliquary_frame_counter" not in code:
        adaptive_dl = """static u32 s_reliquary_frame_counter = 0;
\tif (++s_reliquary_frame_counter >= 60)
\t{
\t\tconst u32 rb_per_sec = s_reliquary_readbacks_window;
\t\ts_reliquary_readbacks_window = 0;
\t\ts_reliquary_frame_counter = 0;

\t\t// If readbacks exceed 18/sec (2D UI / POL readback storm), shift to Unsynchronized to stop GMEM stalls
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
        print("[AdaptiveTiming] Patched GSRendererHW.cpp with live readback-driven HardwareDownloadMode")

print(f"[AdaptiveTiming] Summary -> Config files: {cfg_patched}")
