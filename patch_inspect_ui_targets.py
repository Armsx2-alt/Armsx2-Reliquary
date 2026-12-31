from pathlib import Path

JAVA = Path("src/platforms/android/app/src/main/java")
for kt in JAVA.rglob("*.kt"):
    lines = kt.read_text(encoding="utf-8", errors="ignore").splitlines()
    for i, line in enumerate(lines):
        if '"x2"' in line or "lsfgMultiplier" in line or "setContent" in line or "Splash" in line:
            start = max(0, i - 3)
            end = min(len(lines), i + 12)
            print(f"[UI-Target] {kt}:{i+1}")
            for j in range(start, end):
                print(f"  {j+1}: {lines[j]}")
