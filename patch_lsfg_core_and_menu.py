#!/usr/bin/env python3
"""
Integrates fractional LSFG multipliers (x1.25, x1.5, x1.75) into:
1. ARMSX2 C++ core (float config parsing, clamping, and fractional phase-accumulator pacing)
2. Android Settings menu (Generated Frames button options + float INI persistence)
"""
import os
import re
from pathlib import Path

cpp_hits = []
kt_hits = []

# ==============================================================================
# PART 1: C++ Core LSFG Float Config & Fractional Phase Pacing
# ==============================================================================
for root, _, files in os.walk("src"):
    for fname in files:
        if not fname.endswith((".cpp", ".cc", ".h", ".hpp")):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code
        if "lsfg" in code.lower():
            # 1. Widen integer multiplier struct/class members to float
            code = re.sub(
                r'\b(int|u8|u32|uint32_t|int32_t)\s+(LSFG\w*Mult\w*|lsfg\w*mult\w*)\s*=\s*2\s*;',
                r'float \g<2> = 2.0f;',
                code,
            )
            code = re.sub(
                r'\b(int|u8|u32|uint32_t|int32_t)\s+(LSFG\w*Mult\w*|lsfg\w*mult\w*)\s*;',
                r'float \g<2>;',
                code,
            )

            # 2. Switch INI config getters from GetIntValue to GetFloatValue for LSFG multiplier
            code = re.sub(
                r'GetIntValue\(([^,]+,\s*"[^"]*LSFG[^"]*Mult[^"]*"\s*,\s*)2\s*\)',
                r'GetFloatValue(\g<1>2.0f)',
                code,
                flags=re.IGNORECASE,
            )

            # 3. Widen clamp bounds from [2, 4] to [1.25f, 4.0f]
            code = re.sub(
                r'std::clamp(?:<int>)?\(\s*([^,]+?)\s*,\s*2\s*,\s*4\s*\)',
                r'std::clamp<float>(static_cast<float>(\g<1>), 1.25f, 4.0f)',
                code,
            )

            # 4. Convert integer repeat loop into fractional phase-accumulator interpolation
            loop_pat = re.compile(
                r'for\s*\(\s*int\s+(\w+)\s*=\s*1\s*;\s*\1\s*<\s*([a-zA-Z0-9_.>-]*[Mm]ult[a-zA-Z0-9_]*)\s*;\s*\+\+\1\s*\)\s*\{'
            )
            if loop_pat.search(code) and "lsfg_phase_acc" not in code:
                code = loop_pat.sub(
                    r'''static float lsfg_phase_acc = 0.0f;
            const float lsfg_mult_f = static_cast<float>(\g<2>);
            lsfg_phase_acc += std::max(0.0f, lsfg_mult_f - 1.0f);
            int lsfg_gen_count = 0;
            while (lsfg_phase_acc >= 1.0f - 1e-4f) {
                lsfg_phase_acc = std::max(0.0f, lsfg_phase_acc - 1.0f);
                lsfg_gen_count++;
            }
            for (int \g<1> = 1; \g<1> <= lsfg_gen_count; ++\g<1>) {''',
                    code,
                    count=1,
                )

            # 5. Update fractional interpolation timestamp `t`
            code = re.sub(
                r'static_cast<float>\((\w+)\)\s*/\s*static_cast<float>\(([a-zA-Z0-9_.>-]*[Mm]ult[a-zA-Z0-9_]*)\)',
                r'static_cast<float>(\g<1>) / static_cast<float>(lsfg_gen_count + 1)',
                code,
            )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            cpp_hits.append(path)

# ==============================================================================
# PART 2: Android Settings UI ("Generated Frames" Menu) & JNI Bridge
# ==============================================================================
JAVA = Path("src/platforms/android/app/src/main")
for kt in JAVA.rglob("*.kt"):
    code = kt.read_text(encoding="utf-8")
    orig = code

    if "Generated Frames" in code or ("lsfg" in code.lower() and ('"x2"' in code or "listOf(2" in code)):
        code = re.sub(
            r'listOf\(\s*2f?\s*,\s*3f?\s*,\s*4f?\s*\)',
            'listOf(1.25f, 1.5f, 1.75f, 2f, 3f, 4f)',
            code,
        )
        code = re.sub(
            r'"x\$\{(\w+)\}"',
            r'"x${if (\g<1> % 1f == 0f) \g<1>.toInt().toString() else \g<1>.toString().trimEnd(\'0\').trimEnd(\'.\')}"',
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

if not cpp_hits or not kt_hits:
    print("[LSFG-Core+Menu] DIAGNOSTIC: Printing grep matches for LSFG symbols:")
    for root, _, files in os.walk("src"):
        for fname in files:
            if fname.endswith((".cpp", ".h", ".kt")):
                p = os.path.join(root, fname)
                txt = open(p, encoding="utf-8", errors="ignore").read()
                for line_no, line in enumerate(txt.splitlines(), 1):
                    if "Generated Frames" in line or "lsfg" in line.lower():
                        if any(k in line.lower() for k in ("mult", "generated", "x2", "lsfg")):
                            print(f"    {p}:{line_no}: {line.strip()[:120]}")
