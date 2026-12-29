#!/usr/bin/env python3
"""Use available system memory to bound the native GS texture hash cache."""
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
\tconstexpr u64 HASH_CACHE_FREE_MEMORY_RESERVE = 1024ull * 1024 * 1024;
\tconstexpr u64 FALLBACK_HASH_CACHE_LIMIT = 1024ull * 1024 * 1024;
\tu64 hash_cache_limit = FALLBACK_HASH_CACHE_LIMIT;
\tif (available_memory != 0 && physical_memory != 0)
\t{
\t\t// Add cached bytes back to available RAM to estimate headroom before this cache grew.
\t\tconst u64 available_memory_limit =
\t\t\tavailable_memory > HASH_CACHE_FREE_MEMORY_RESERVE ?
\t\t\t\tavailable_memory - HASH_CACHE_FREE_MEMORY_RESERVE + hash_cache_usage : 0;
\t\tconst u64 physical_memory_limit =
\t\t\tphysical_memory > HASH_CACHE_FREE_MEMORY_RESERVE ?
\t\t\t\tphysical_memory - HASH_CACHE_FREE_MEMORY_RESERVE : 0;
\t\thash_cache_limit = std::min(available_memory_limit, physical_memory_limit);
\t}

\tif (hash_cache_usage > hash_cache_limit)
\t{
\t\tHost::AddKeyedOSDMessage("HashCacheOverflow",
\t\t\tfmt::format(TRANSLATE_FS("GS", "Hash cache used {:.2f} MB (adaptive limit {:.2f} MB), disabling."),
\t\t\t\tstatic_cast<double>(hash_cache_usage) / 1048576.0,
\t\t\t\tstatic_cast<double>(hash_cache_limit) / 1048576.0),
\t\t\tHost::OSD_ERROR_DURATION);
\t\tDropAllDeferredScratchCopies();
\t\tg_texture_cache->RemoveAll(true, false, true);
\t\tg_gs_device->PurgePool();
\t\tGSConfig.TexturePreloading = TexturePreloadingLevel::Partial;
\t}
"""

if "HASH_CACHE_FREE_MEMORY_RESERVE" not in code:
    if code.count(old) != 1:
        raise SystemExit(f"{SOURCE}: expected one 1 GiB texture hash cache guard")
    code = code.replace(old, new, 1)

SOURCE.write_text(code, encoding="utf-8")
