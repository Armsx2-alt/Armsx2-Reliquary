import os
import re

patched_files = 0

for root, _, files in os.walk("src"):
    for fname in files:
        if not fname.endswith((".cpp", ".cc", ".c", ".h", ".hpp")):
            continue
        path = os.path.join(root, fname)
        try:
            code = open(path, encoding="utf-8").read()
        except Exception:
            continue

        orig = code

        # 1. Neutralize Linux/Android thread affinity pinning so the OS scheduler manages all threads natively
        if "sched_setaffinity" in code or "pthread_setaffinity_np" in code:
            code = re.sub(
                r'\bsched_setaffinity\s*\([^;]+;',
                '0; // [UnlockAllThreads] native OS scheduling',
                code,
            )
            code = re.sub(
                r'\bpthread_setaffinity_np\s*\([^;]+;',
                '0; // [UnlockAllThreads] native OS scheduling',
                code,
            )

        # 2. Unlock all placement masks (EE, GS, GSBack, VU1, IOP, helpers) to full 8-core mask (0xff)
        if "Placement:" in code or "helpers" in code or "GSBack" in code:
            code = re.sub(
                r'\b([a-zA-Z0-9_]*[Mm]ask)\s*=\s*0x3f\b',
                r'\1 = 0xff',
                code,
            )
            code = re.sub(
                r'&\s*0x3f\b',
                r'& 0xff',
                code,
            )
            code = re.sub(
                r'&\s*~0xc0\b',
                r'& 0xff',
                code,
            )

        if code != orig:
            open(path, "w", encoding="utf-8").write(code)
            print(f"[UnlockAllThreads] Patched {path}")
            patched_files += 1

print(f"[UnlockAllThreads] Total files updated: {patched_files}")
