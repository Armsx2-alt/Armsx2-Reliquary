#!/usr/bin/env python3
"""Dynamically scales GS texture hash cache and preloading level in real time as available RAM fluctuates."""
from pathlib import Path

SOURCE = Path("src/pcsx2/GS/Renderers/HW/GSRendererHW.cpp")
if not SOURCE.is_file():
    raise SystemExit(f"{SOURCE} not found; run from the ARMSX2 Reliquary repository root.")

code = SOURCE.read_text(encoding="utf-8")

host_sys_include = '#include "common/HostSys.h"\n'
if host_sys_include not in code:
    anchor = '#include "common/Console.h"\n'
    if code.count(anchor) != 1:
        raise SystemExit(f"{SOURCE}: expected one common/Console.h include")
    code = code.replace(anchor, anchor + host_sys_include, 1)

old = """\tif (g_texture_cache->GetHashCacheMemoryUsage() > 1024 * 1024 * 1024)
\t{
\t\tHost::AddKeyedOSDMessage("HashCacheOverflow",
\t\t\tfmt::format(TRANSLATE_FS("GS", "Hash cache has used {:.2f} MB of VRAM, disabling."),
\t\t\t\tstatic_cast<float>(g_texture_cache->GetHashCacheMemoryUsage()) / 1048576.0f),
\t\t\tHost::OSD_ERROR_DURATION);
\t\tDropAllDeferredScratchCopies();
\t\tg_texture_cache->RemoveAll(true, false, true);
\t\tg_gs_device->PurgePool();
\t\tGSConfig.TexturePreloading = TexturePreloadingLevel::Partial;
\t}
"""
new = """\tconst u64 hash_cache_usage = g_texture_cache->GetHashCacheMemoryUsage();
\tconst u64 available_memory = GetAvailablePhysicalMemory();
\tconst u64 physical_memory = GetPhysicalMemory();
\tconstexpr u64 FALLBACK_HASH_CACHE_LIMIT = 1024ull * 1024 * 1024;
\tu64 hash_cache_limit = FALLBACK_HASH_CACHE_LIMIT;
\tstatic bool s_auto_downgraded_preload = false;

\tif (available_memory != 0 && physical_memory != 0)
\t{
\t\t// Adaptive RAM-tier safety reserve evaluated live every frame:
\t\t// - >= 10.5 GiB (12GB+ flagships like S25): 1.25 GiB reserve (~6.75-7.75 GiB cache cap)
\t\t// - >= 6.5 GiB (8GB devices): 1.75 GiB reserve
\t\t// - < 6.5 GiB (6GB or less): 2.0 GiB reserve
\t\tconst u64 free_memory_reserve =
\t\t\t(physical_memory >= 10752ull * 1024 * 1024) ? (1280ull * 1024 * 1024) :
\t\t\t(physical_memory >= 6656ull * 1024 * 1024)  ? (1792ull * 1024 * 1024) :
\t\t\t                                             (2048ull * 1024 * 1024);

\t\tconst u64 available_memory_limit =
\t\t\tavailable_memory > free_memory_reserve ?
\t\t\t\tavailable_memory - free_memory_reserve + hash_cache_usage : 0;
\t\tconst u64 physical_memory_limit =
\t\t\tphysical_memory > free_memory_reserve ?
\t\t\t\tphysical_memory - free_memory_reserve : 0;
\t\thash_cache_limit = std::min(available_memory_limit, physical_memory_limit);

\t\t// Auto-recover Full texture preloading once free RAM rebounds (+1.5 GiB hysteresis)
\t\tif (s_auto_downgraded_preload &&
\t\t    GSConfig.TexturePreloading == TexturePreloadingLevel::Partial &&
\t\t    available_memory > (free_memory_reserve + 1536ull * 1024 * 1024))
\t\t{
\t\t\tGSConfig.TexturePreloading = TexturePreloadingLevel::Full;
\t\t\ts_auto_downgraded_preload = false;
\t\t\tHost::AddKeyedOSDMessage("HashCacheRecover",
\t\t\t\tTRANSLATE_FS("GS", "Available RAM recovered; re-enabling Full texture preloading."),
\t\t\t\tHost::OSD_QUICK_DURATION);
\t\t}
\t}

\tif (hash_cache_usage > hash_cache_limit)
\t{
\t\tHost::AddKeyedOSDMessage("HashCacheOverflow",
\t\t\tfmt::format(TRANSLATE_FS("GS", "Hash cache used {:.2f} MB (live limit {:.2f} MB), trimming."),
\t\t\t\tstatic_cast<double>(hash_cache_usage) / 1048576.0,
\t\t\t\tstatic_cast<double>(hash_cache_limit) / 1048576.0),
\t\t\tHost::OSD_ERROR_DURATION);
\t\tDropAllDeferredScratchCopies();
\t\tg_texture_cache->RemoveAll(true, false, true);
\t\tg_gs_device->PurgePool();
\t\tif (GSConfig.TexturePreloading == TexturePreloadingLevel::Full)
\t\t{
\t\t\tGSConfig.TexturePreloading = TexturePreloadingLevel::Partial;
\t\t\ts_auto_downgraded_preload = true;
\t\t}
\t}
"""

if "s_auto_downgraded_preload" not in code:
    if code.count(old) != 1:
        raise SystemExit(f"{SOURCE}: expected one 1 GiB texture hash cache guard")
    code = code.replace(old, new, 1)

SOURCE.write_text(code, encoding="utf-8")
print("[AdaptiveRAM] Updated GSRendererHW.cpp with live tiered RAM limits and auto-recovery")
