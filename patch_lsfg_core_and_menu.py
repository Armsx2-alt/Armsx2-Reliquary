#!/usr/bin/env python3
"""
Integrates fractional LSFG multipliers (x1.25, x1.5, x1.75) cleanly using scaled x100 encoding
in GSConfig.LsfgMultiplier (u8: 125=1.25x, 150=1.50x, 175=1.75x, while 2/3/4 remain 2x/3x/4x)
and adds x1.25 / x1.5 / x1.75 options to the Android Settings UI.
"""
import os
import re
from pathlib import Path

cpp_hits = []
kt_hits = []

# 1. Patch VKSwapChain.cpp (and any LSFG consumer) to support both legacy (2..4) and x100 (125..400) multipliers
for root, _, files in os.walk("src/pcsx2"):
    for fname in files:
        if not fname.endswith((".cpp", ".h", ".hpp")):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code

        # Widen clamp bounds on LsfgMultiplier from (val, 2, 4) to support 125..400 as well
        code = re.sub(
            r'std::clamp<u8>\(([^,]+LsfgMultiplier[^,]*),\s*2,\s*4\)',
            r'static_cast<u8>(std::clamp<int>(\g<1>, 2, 250))',
            code,
        )

        # Replace `const u32 extra = std::max<u32>(GSConfig.LsfgMultiplier, 2u) - 1u;` in VKSwapChain.cpp
        # with a fractional phase accumulator when LsfgMultiplier >= 100 (125 = 1.25x, 150 = 1.5x, 175 = 1.75x)
        target_extra = "const u32 extra = std::max<u32>(GSConfig.LsfgMultiplier, 2u) - 1u;"
        if target_extra in code and "s_lsfg_frac_phase" not in code:
            replacement_extra = """static float s_lsfg_frac_phase = 0.0f;
\t\tu32 extra = 0u;
\t\tif (GSConfig.LsfgMultiplier >= 100u)
\t\t{
\t\t\tconst float mult_f = static_cast<float>(GSConfig.LsfgMultiplier) / 100.0f;
\t\t\ts_lsfg_frac_phase += std::max(0.0f, mult_f - 1.0f);
\t\t\twhile (s_lsfg_frac_phase >= 1.0f - 1e-4f)
\t\t\t{
\t\t\t\ts_lsfg_frac_phase = std::max(0.0f, s_lsfg_frac_phase - 1.0f);
\t\t\t\textra++;
\t\t\t}
\t\t}
\t\telse
\t\t{
\t\t\textra = std::max<u32>(GSConfig.LsfgMultiplier, 2u) - 1u;
\t\t}"""
            code = code.replace(target_extra, replacement_extra, 1)

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            cpp_hits.append(path)

# 2. Patch Android Settings UI ("Generated Frames") to offer 125 (x1.25), 150 (x1.5), 175 (x1.75), 2 (x2), 3 (x3), 4 (x4)
JAVA = Path("src/platforms/android/app/src/main")
for kt in JAVA.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code

    if "Generated Frames" in code or ("LsfgMultiplier" in code and ('"x2"' in code or "listOf(2" in code)):
        code = re.sub(
            r'listOf\(\s*2\s*,\s*3\s*,\s*4\s*\)',
            'listOf(125, 150, 175, 2, 3, 4)',
            code,
        )
        code = re.sub(
            r'"x\$\{(\w+)\}"',
            r'"x${when (\g<1>) { 125 -> "1.25"; 150 -> "1.5"; 175 -> "1.75"; else -> \g<1>.toString() }}"',
            code,
        )

    if code != orig:
        kt.write_text(code, encoding="utf-8")
        kt_hits.append(str(kt))

print(f"[LSFG-Core+Menu] Patched C++ files ({len(cpp_hits)}):")
for p in cpp_hits:
    print(f"  - {p}")
print(f"[LSFG-Core+Menu] Patched Kotlin files ({len(kt_hits)}):")
for p in kt_hits:
    print(f"  - {p}")
