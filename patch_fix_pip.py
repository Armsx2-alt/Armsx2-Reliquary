import os
import glob, re

# 1. Restore clean AndroidManifest.xml and add supportsPictureInPicture="true" safely ONLY to MainActivity
manifest_path = "src/platforms/android/app/src/main/AndroidManifest.xml"
m = open(manifest_path, encoding="utf-8").read()
m = m.replace('<activity android:supportsPictureInPicture="true" ', '<activity ')
m = m.replace('<activity android:supportsPictureInPicture="true"', '<activity')
m = re.sub(
    r'(<activity(?![-\w])(?:(?!>).)*?"\.Main"(?:(?!>).)*?)(/?>)',
    lambda match: match.group(0) if "supportsPictureInPicture" in match.group(0) else match.group(1) + ' android:supportsPictureInPicture="true"' + match.group(2),
    m,
    flags=re.DOTALL
)
open(manifest_path, "w", encoding="utf-8").write(m)
print("Cleaned & patched AndroidManifest.xml safely")

# 2. Track PiP state via a companion flag on MainActivity so MainActivityRuntime.kt can read it cleanly
for fpath in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
    code = open(fpath, encoding="utf-8").read()
    orig = code

    if os.path.basename(fpath) == "Main.kt":
        # Add companion flag isPipActive and update it inside onPictureInPictureModeChanged
        if "companion object" not in code:
            code = code.replace(
                "    private var pipConsoleView: android.widget.TextView? = null",
                "    companion object { @JvmStatic var isPipActive: Boolean = false }\n    private var pipConsoleView: android.widget.TextView? = null",
                1
            )
            code = code.replace(
                "        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)",
                "        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)\n        isPipActive = isInPictureInPictureMode",
                1
            )
    elif fpath.endswith("MainActivityRuntime.kt"):
        # Replace broken isInPictureInPictureMode with com.armsx2.MainActivity.isPipActive (or MainActivity.isPipActive)
        pkg_match = re.search(r'^package\s+([\w.]+)', code, re.MULTILINE)
        act_files = glob.glob("src/platforms/android/app/src/main/java/**/Main.kt", recursive=True)
        act_pkg = ""
        if act_files:
            am = re.search(r'^package\s+([\w.]+)', open(act_files[0], encoding="utf-8").read(), re.MULTILINE)
            if am:
                act_pkg = am.group(1) + "."
        code = code.replace(
            "if (!isInPictureInPictureMode) { NativeApp.pause() }",
            f"if (!{act_pkg}Main.isPipActive) {{ NativeApp.pause() }}"
        )

    if code != orig:
        open(fpath, "w", encoding="utf-8").write(code)
        print(f"Updated PiP flag in {fpath}")
