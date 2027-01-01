#!/usr/bin/env python3
"""
Replaces the app launcher foreground/monochrome vectors, swaps the side-drawer
and About screen blue crystal icon with reliquary_droid_logo, and generates a
custom PS1/Droid MP4 intro video via ffmpeg.
"""
import re
import shutil
import subprocess
from pathlib import Path

RES = Path("src/platforms/android/app/src/main/res")
JAVA = Path("src/platforms/android/app/src/main/java")
UI_DIR = JAVA / "com/armsx2/ui"

dot = chr(46)
android_ns = f"http://schemas{dot}android{dot}com/apk/res/android"

vector_xml = f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="{android_ns}"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#070B14"
        android:strokeColor="#38BDF8"
        android:strokeWidth="2.5"
        android:pathData="M54,14 L88,34 L88,74 L54,94 L20,74 L20,34 Z" />
    <path
        android:fillColor="#3DDC84"
        android:pathData="M54,22 L78,52 L54,46 L30,52 Z" />
    <path
        android:fillColor="#0EA5E9"
        android:pathData="M54,86 L78,56 L54,62 L30,56 Z" />
    <path
        android:fillColor="#E0F2FE"
        android:pathData="M36,52 L72,52 L68,56 L40,56 Z" />
</vector>
'''

# 1. Write reliquary_droid_logo.xml and overwrite foreground/monochrome vectors
for sub in ("drawable", "drawable-v24", "drawable-anydpi-v24"):
    d = RES / sub
    if d.exists() or sub == "drawable":
        d.mkdir(parents=True, exist_ok=True)
        (d / "reliquary_droid_logo.xml").write_text(vector_xml, encoding="utf-8")
        for target_name in ("ic_launcher_foreground.xml", "ic_launcher_monochrome.xml"):
            target_file = d / target_name
            if target_file.exists() or sub == "drawable":
                target_file.write_text(vector_xml, encoding="utf-8")
                print(f"[DroidStartup] Replaced {target_file}")

# 2. Swap the blue crystal icon in UI Kotlin files (Drawer Header + About Screen)
drawer_hits = 0
if UI_DIR.exists():
    for kt in UI_DIR.rglob("*.kt"):
        try:
            code = kt.read_text(encoding="utf-8")
        except Exception:
            continue
        orig = code

        # Replace R.drawable.* crystal/app icons with reliquary_droid_logo
        code = re.sub(
            r'R\.drawable\.(?:armsx2_logo|ic_armsx2_logo|app_logo|drawer_logo|ic_launcher_foreground|ic_launcher|ic_logo|logo)\b',
            'R.drawable.reliquary_droid_logo',
            code,
        )
        # Also catch any R.mipmap.ic_launcher* used inside UI screens (About / Drawer)
        code = re.sub(
            r'R\.mipmap\.ic_launcher(?:_round|_foreground)?\b',
            'R.drawable.reliquary_droid_logo',
            code,
        )

        if code != orig:
            kt.write_text(code, encoding="utf-8")
            print(f"[DroidDrawerIcon] Updated UI crystal icon in {kt}")
            drawer_hits += 1

print(f"[DroidDrawerIcon] UI Kotlin files updated: {drawer_hits}")

# 3. Generate custom PS1/Droid MP4 intro video via ffmpeg and replace bundled .mp4 files
if shutil.which("ffmpeg"):
    out_mp4 = Path("/tmp/reliquary_intro.mp4")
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
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and out_mp4.exists():
        replaced_mp4 = 0
        for folder in (RES / "raw", JAVA.parent / "assets"):
            if folder.exists():
                for mp4 in folder.rglob("*.mp4"):
                    mp4.write_bytes(out_mp4.read_bytes())
                    print(f"[DroidIntro] Replaced intro MP4: {mp4}")
                    replaced_mp4 += 1
        print(f"[DroidIntro] Total intro MP4 files replaced: {replaced_mp4}")
    else:
        print(f"[DroidIntro] ffmpeg failed: {res.stderr[:300]}")
else:
    print("[DroidIntro] ffmpeg not found; skipped MP4 regeneration")
