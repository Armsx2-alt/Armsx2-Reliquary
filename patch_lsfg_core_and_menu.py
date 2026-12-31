#!/usr/bin/env python3
"""
Integrates fractional LSFG multipliers (x1.25, x1.5, x1.75) into:
1. ARMSX2 C++ core (VKSwapChain.cpp fractional phase accumulator + clamp bounds)
2. Android Settings menu (LsfgSection chips + preference persistence)
"""
import os
import re
from pathlib import Path

cpp_hits = []
kt_hits = []

# ==============================================================================
# PART 1: C++ Core LSFG Scaled Multiplier (125 = 1.25x, 150 = 1.5x, 175 = 1.75x)
# ==============================================================================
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

# ==============================================================================
# PART 2: Android Settings UI ("LsfgSection" / "lsfgMultiplier")
# ==============================================================================
JAVA = Path("src/platforms/android/app/src/main")
for kt in JAVA.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code

    if "LsfgSection" in code or "lsfgMultiplier" in code or "LsfgMultiplier" in code:
        code = re.sub(
            r'\b(listOf|arrayOf)\(\s*2\s*,\s*3\s*,\s*4\s*\)',
            r'\g<1>(125, 150, 175, 2, 3, 4)',
            code,
        )
        code = re.sub(
            r'\(\s*2\s*\.\.\s*4\s*\)',
            'listOf(125, 150, 175, 2, 3, 4)',
            code,
        )
        code = re.sub(
            r'2\s+to\s+"x2"\s*,\s*3\s+to\s+"x3"\s*,\s*4\s+to\s+"x4"',
            '125 to "x1.25", 150 to "x1.5", 175 to "x1.75", 2 to "x2", 3 to "x3", 4 to "x4"',
            code,
        )
        code = re.sub(
            r'"x\$\{(\w+)\}"',
            r'"x${when (\g<1>) { 125 -> "1.25"; 150 -> "1.5"; 175 -> "1.75"; else -> \g<1>.toString() }}"',
            code,
        )
        code = re.sub(
            r'\.coerceIn\(\s*2\s*,\s*4\s*\)',
            '.coerceIn(2, 250)',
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

for kt in JAVA.rglob("*.kt"):
    lines = kt.read_text(encoding="utf-8", errors="ignore").splitlines()
    for i, line in enumerate(lines):
        if "fun LsfgSection" in line or '"x2"' in line or "Splash" in line or "monolith" in line.lower():
            start = max(0, i - 3)
            end = min(len(lines), i + 18)
            print(f"[UI-Target] {kt}:{i+1}")
            for j in range(start, end):
                print(f"  {j+1}: {lines[j]}")
