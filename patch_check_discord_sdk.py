from pathlib import Path

for f in list(Path("src/platforms/android").rglob("*.kts")) + list(Path("src/platforms/android").rglob("Discord*.kt")):
    txt = f.read_text(encoding="utf-8", errors="ignore")
    for i, line in enumerate(txt.splitlines()):
        if "discord" in line.lower():
            print(f"[DiscordSDK-Check] {f}:{i+1}: {line}")
