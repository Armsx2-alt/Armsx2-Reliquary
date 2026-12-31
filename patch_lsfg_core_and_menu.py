#!/usr/bin/env python3
"""
Integrates fractional LSFG multipliers (x1.25, x1.5, x1.75) into:
1. ARMSX2 C++ core (VKSwapChain.cpp fractional phase accumulator + clamp bounds)
2. LsfgSection.kt SegmentedRow options & index mapping
"""
import os
import re
from pathlib import Path

cpp_hits = []
kt_hits = []

# PART 1: C++ Core LSFG Scaled Multiplier (125 = 1.25x, 150 = 1.5x, 175 = 1.75x)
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
        code = re.sub(
            r'std::clamp<u8>\(([^,]+LsfgMultiplier[^,]*),\s*2,\s*4\)',
            r'static_cast<u8>(std::clamp<int>(\g<1>, 2, 250))',
            code,
        )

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

# PART 2: Exact patch for LsfgSection.kt SegmentedRow
lsfg_kt = Path("src/platforms/android/app/src/main/java/com/armsx2/ui/common/LsfgSection.kt")
if lsfg_kt.is_file():
    code = lsfg_kt.read_text(encoding="utf-8")
    orig = code

    old_block = '''        SegmentedRow(
            label = str("perf.lsfg.multiplier.label"),
            options = listOf("x2", "x3", "x4"),
            selectedIndex = (multiplier - 2).coerceIn(0, 2),
            description = str("perf.lsfg.multiplier.description"),
        ) { index -> onChange(enabled, index + 2, path, performance, flowScale, targetRate, fp16) }'''

    new_block = '''        val reliquaryMultValues = listOf(125, 150, 175, 2, 3, 4)
        SegmentedRow(
            label = str("perf.lsfg.multiplier.label"),
            options = listOf("x1.25", "x1.5", "x1.75", "x2", "x3", "x4"),
            selectedIndex = reliquaryMultValues.indexOf(multiplier).let { if (it >= 0) it else 3 },
            description = str("perf.lsfg.multiplier.description"),
        ) { index -> onChange(enabled, reliquaryMultValues.getOrElse(index) { 2 }, path, performance, flowScale, targetRate, fp16) }'''

    if old_block in code:
        code = code.replace(old_block, new_block, 1)
    else:
        # Fallback regex in case indentation uses tabs or slightly different spacing
        code = re.sub(
            r'options\s*=\s*listOf\("x2",\s*"x3",\s*"x4"\),\s*selectedIndex\s*=\s*\(multiplier\s*-\s*2\)\.coerceIn\(0,\s*2\),\s*description\s*=\s*str\("perf\.lsfg\.multiplier\.description"\),\s*\)\s*\{\s*index\s*->\s*onChange\(enabled,\s*index\s*\+\s*2,',
            'options = listOf("x1.25", "x1.5", "x1.75", "x2", "x3", "x4"),\n'
            '            selectedIndex = listOf(125, 150, 175, 2, 3, 4).indexOf(multiplier).let { if (it >= 0) it else 3 },\n'
            '            description = str("perf.lsfg.multiplier.description"),\n'
            '        ) { index -> onChange(enabled, listOf(125, 150, 175, 2, 3, 4).getOrElse(index) { 2 },',
            code,
            count=1,
        )

    if code != orig:
        lsfg_kt.write_text(code, encoding="utf-8")
        kt_hits.append(str(lsfg_kt))

print(f"[LSFG-Core+Menu] Patched C++ files ({len(cpp_hits)}): {cpp_hits}")
print(f"[LSFG-Core+Menu] Patched Kotlin files ({len(kt_hits)}): {kt_hits}")
