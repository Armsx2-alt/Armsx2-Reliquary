#!/usr/bin/env python3
"""
Generates a custom PS1/Droid-inspired MP4 intro video via ffmpeg and replaces
ARMSX2's bundled intro video in res/raw and assets.
"""
import subprocess
from pathlib import Path

RES_RAW = Path("src/platforms/android/app/src/main/res/raw")
ASSETS = Path("src/platforms/android/app/src/main/assets")
OUT_MP4 = Path("/tmp/reliquary_intro.mp4")

cmd = [
    "ffmpeg", "-y",
    "-f", "lavfi", "-i", "color=c=0x05080F:s=1280x720:d=2.6:r=60",
    "-f", "lavfi", "-i", "sine=frequency=146.83:duration=2.6",
    "-f", "lavfi", "-i", "sine=frequency=220.00:duration=2.6",
    "-f", "lavfi", "-i", "sine=frequency=293.66:duration=2.6",
    "-filter_complex",
    "[0:v]drawbox=x=440:y=160:w=400:h=400:color=0x38BDF8@0.35:t=4,"
    "drawbox=x=470:y=190:w=340:h=340:color=0x3DDC84@0.55:t=3,"
    "drawtext=text='ARMSX2-RELIQUARY':fontcolor=0x3DDC84:fontsize=52:x=(w-text_w)/2:y=(h-text_h)/2-20:alpha='if(lt(t,0.4),0,min(1,(t-0.4)/0.5))',"
    "drawtext=text='DROID CORE // INITIALIZED':fontcolor=0x38BDF8:fontsize=24:x=(w-text_w)/2:y=(h-text_h)/2+45:alpha='if(lt(t,0.8),0,min(1,(t-0.8)/0.4))',"
    "fade=t=in:st=0:d=0.3,fade=t=out:st=2.2:d=0.4[v];"
    "[1:a][2:a][3:a]amix=inputs=3:duration=first,afade=t=in:st=0:d=0.2,afade=t=out:st=1.8:d=0.8,volume=0.35[a]",
    "-map", "[v]", "-map", "[a]",
    "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k",
    str(OUT_MP4)
]

subprocess.run(cmd, check=True)

replaced = 0
for folder in (RES_RAW, ASSETS):
    if folder.exists():
        for mp4 in folder.rglob("*.mp4"):
            mp4.write_bytes(OUT_MP4.read_bytes())
            print(f"[DroidIntro] Replaced intro video: {mp4}")
            replaced += 1

print(f"[DroidIntro] Total intro MP4 files replaced: {replaced}")

# --- Replace the side-drawer header blue crystal icon with reliquary_droid_logo ---
UI_DIR = Path("src/platforms/android/app/src/main/java/com/armsx2/ui")

drawer_icon_hits = 0
for kt in UI_DIR.rglob("*.kt"):
    try:
        code = kt.read_text(encoding="utf-8")
    except Exception:
        continue
    orig = code

    # Swap drawer logo drawable references to reliquary_droid_logo
    code = re.sub(
        r'R\.drawable\.(?:armsx2_logo|ic_armsx2_logo|app_logo|drawer_logo|ic_launcher_foreground|ic_logo)\b',
        'R.drawable.reliquary_droid_logo',
        code,
    )

    if code != orig:
        kt.write_text(code, encoding="utf-8")
        print(f"[DroidDrawerIcon] Replaced drawer header icon in {kt}")
        drawer_icon_hits += 1

# Also replace any PNG/WebP logo files matching *armsx2_logo* or *app_logo* with a symlink/XML redirect
for img in RES.rglob("*logo*.png"):
    if "notification" not in img.name.lower():
        xml_alias = img.with_suffix(".xml")
        xml_alias.write_text(vector_xml, encoding="utf-8")
        img.unlink()
        print(f"[DroidDrawerIcon] Replaced raster {img.name} with vector {xml_alias.name}")

for img in RES.rglob("*logo*.webp"):
    if "notification" not in img.name.lower():
        xml_alias = img.with_suffix(".xml")
        xml_alias.write_text(vector_xml, encoding="utf-8")
        img.unlink()
        print(f"[DroidDrawerIcon] Replaced raster {img.name} with vector {xml_alias.name}")

print(f"[DroidDrawerIcon] Drawer icon replacements complete (Kotlin hits: {drawer_icon_hits})")

