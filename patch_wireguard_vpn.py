#!/usr/bin/env python3
"""Add an in-app WireGuard config picker and app-scoped VPN controls."""
from pathlib import Path


ANDROID = Path("src/platforms/android")
APP = ANDROID / "app"
MAIN = APP / "src/main/java/com/armsx2/Main.kt"
MAIN_ACTIVITY = APP / "src/main/java/com/armsx2/VpnControlActivity.kt"
MANIFEST = APP / "src/main/AndroidManifest.xml"
BUILD = APP / "build.gradle.kts"
SETTINGS = ANDROID / "settings.gradle.kts"
ACTIVITY = APP / "src/main/java/com/armsx2/VpnControlActivity.kt"
TEST = APP / "src/test/java/com/armsx2/VpnConfigScopeTest.kt"

if not all(path.exists() for path in (MAIN, MANIFEST, BUILD, SETTINGS)):
    raise SystemExit("Android app files not found; run from the ARMSX2 repository root.")

build = BUILD.read_text(encoding="utf-8")
if "com.wireguard.android:tunnel:1.0.20260102" not in build:
    anchor = "    implementation(libs.androidx.browser)\n"
    if build.count(anchor) != 1:
        raise SystemExit(f"{BUILD}: expected one androidx.browser dependency")
    BUILD.write_text(
        build.replace(
            anchor,
            anchor + '    implementation("com.wireguard.android:tunnel:1.0.20260102")\n',
            1,
        ),
        encoding="utf-8",
    )

settings = SETTINGS.read_text(encoding="utf-8")
repo = '        maven { url = uri("https://download.wireguard.com/android-repo/") }\n'
if repo.strip() not in settings:
    anchor = "        google()\n        mavenCentral()\n"
    if settings.count(anchor) != 1:
        raise SystemExit(f"{SETTINGS}: expected one dependency repositories block")
    SETTINGS.write_text(settings.replace(anchor, anchor + repo, 1), encoding="utf-8")

manifest = MANIFEST.read_text(encoding="utf-8")
activity_declaration = '        <activity android:name=".VpnControlActivity" android:exported="false" />\n'
if 'android:name=".VpnControlActivity"' not in manifest:
    if manifest.count("</application>") != 1:
        raise SystemExit(f"{MANIFEST}: expected one application closing tag")
    MANIFEST.write_text(
        manifest.replace("</application>", activity_declaration + "    </application>", 1),
        encoding="utf-8",
    )

main = MAIN.read_text(encoding="utf-8")
class_declaration = "class Main : MainActivityRuntime() {"
if "VpnControlActivity::class.java" not in main:
    if main.count(class_declaration) != 1:
        raise SystemExit(f"{MAIN}: expected one open Main activity class")
    main = main.replace(
        class_declaration,
        class_declaration + "\n    private var vpnButton: android.view.View? = null",
        1,
    )
    resume_anchor = "        runCatching { ensureDev9ToggleButton() }\n"
    if main.count(resume_anchor) != 1:
        raise SystemExit(f"{MAIN}: expected one DEV9 button setup in onResume")
    main = main.replace(
        resume_anchor,
        resume_anchor + "        ensureVpnButton()\n",
        1,
    )
    pip_anchor = "        isPipActive = isInPictureInPictureMode\n"
    if main.count(pip_anchor) != 1:
        raise SystemExit(f"{MAIN}: expected one PiP state update")
    main = main.replace(
        pip_anchor,
        pip_anchor
        + "        vpnButton?.visibility = if (isInPictureInPictureMode) "
        + "android.view.View.GONE else android.view.View.VISIBLE\n",
        1,
    )
    vpn_button_method = """
    private fun ensureVpnButton() {
        if (vpnButton != null) return
        val root = findViewById<android.view.ViewGroup>(android.R.id.content) ?: return
        val button = android.widget.TextView(this).apply {
            text = "VPN"
            textSize = 10f
            typeface = android.graphics.Typeface.MONOSPACE
            setPadding(16, 8, 16, 8)
            setTextColor(0xFFFFFFFF.toInt())
            setBackgroundColor(0xCC0B0E14.toInt())
            setOnClickListener {
                startActivity(android.content.Intent(this@Main, VpnControlActivity::class.java))
            }
        }
        val params = android.widget.FrameLayout.LayoutParams(-2, -2).apply {
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 24
            marginEnd = 24
        }
        root.addView(button, params)
        vpnButton = button
    }
"""
    class_end = main.rfind("}")
    if class_end == -1:
        raise SystemExit(f"{MAIN}: expected the Main activity class to close")
    main = main[:class_end] + vpn_button_method + main[class_end:]
    MAIN.write_text(main, encoding="utf-8")

ACTIVITY.write_text(
    r'''package com.armsx2

import android.content.Context
import android.net.VpnService
import android.os.Bundle
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import com.wireguard.android.backend.GoBackend
import com.wireguard.android.backend.Tunnel
import com.wireguard.config.Config
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.concurrent.Executors

internal fun appOnlyConfig(source: String, appPackage: String): String {
    val result = StringBuilder()
    var inInterface = false
    var hasIncludedApplications = false
    for (line in source.lineSequence()) {
        val section = line.trim()
        if (section.startsWith("[") && section.endsWith("]")) {
            if (inInterface && !hasIncludedApplications) {
                result.append("IncludedApplications = ").append(appPackage).append('\n')
                hasIncludedApplications = true
            }
            inInterface = section.equals("[Interface]", ignoreCase = true)
            result.append(line).append('\n')
            continue
        }
        if (inInterface) {
            val key = line.substringBefore('=', "").trim()
            if (key.equals("IncludedApplications", ignoreCase = true) ||
                key.equals("ExcludedApplications", ignoreCase = true)
            ) {
                continue
            }
        }
        result.append(line).append('\n')
    }
    if (inInterface && !hasIncludedApplications) {
        result.append("IncludedApplications = ").append(appPackage).append('\n')
        hasIncludedApplications = true
    }
    check(hasIncludedApplications) { "Config is missing an [Interface] section." }
    return result.toString()
}

class VpnControlActivity : ComponentActivity() {
    private lateinit var status: TextView
    private val configFile by lazy { File(noBackupFilesDir, "armsx2-wireguard.conf") }

    private val configPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importConfig(uri)
    }

    private val vpnPermission = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == RESULT_OK) {
            connect()
        } else {
            showStatus("VPN permission was not granted.")
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 24, 24, 24)
        }
        val title = TextView(this).apply {
            text = "WireGuard VPN"
            textSize = 22f
        }
        status = TextView(this).apply {
            textSize = 15f
            setPadding(0, 16, 0, 16)
        }
        column.addView(title)
        column.addView(status)
        addButton(column, "Import / replace config") {
            if (WireGuardController.isConnected)
                showStatus("Disconnect before replacing the config.")
            else
                configPicker.launch(arrayOf("*/*"))
        }
        addButton(column, "Connect") { requestVpnPermission() }
        addButton(column, "Disconnect") {
            WireGuardController.disconnect { message -> showStatus(message) }
        }
        setContentView(column)
        refreshStatus()
    }

    private fun addButton(parent: ViewGroup, label: String, action: () -> Unit) {
        parent.addView(Button(this).apply {
            text = label
            setOnClickListener { action() }
        })
    }

    private fun requestVpnPermission() {
        if (!configFile.isFile) {
            showStatus("Import a WireGuard .conf file first.")
            return
        }
        val permissionIntent = VpnService.prepare(this)
        if (permissionIntent != null)
            vpnPermission.launch(permissionIntent)
        else
            connect()
    }

    private fun importConfig(uri: android.net.Uri) {
        try {
            val bytes = contentResolver.openInputStream(uri)?.use { input ->
                val output = ByteArrayOutputStream()
                val buffer = ByteArray(4096)
                var total = 0
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count
                    require(total <= MAX_CONFIG_BYTES) { "Config file exceeds 64 KiB." }
                    output.write(buffer, 0, count)
                }
                output.toByteArray()
            } ?: error("Could not read the selected file.")

            val source = bytes.toString(Charsets.UTF_8)
            Config.parse(ByteArrayInputStream(appOnlyConfig(source, packageName).toByteArray(Charsets.UTF_8)))
            configFile.writeBytes(bytes)
            showStatus("Config imported. Its AllowedIPs routes are limited to ARMSX2; other apps are excluded.")
        } catch (e: Exception) {
            showStatus("Config import failed: ${e.message ?: "invalid WireGuard configuration"}")
        }
    }

    private fun connect() {
        if (!configFile.isFile) {
            showStatus("Import a WireGuard .conf file first.")
            return
        }
        showStatus("Connecting...")
        WireGuardController.connect(applicationContext) { message -> showStatus(message) }
    }

    private fun refreshStatus() {
        status.text = when {
            WireGuardController.isConnected -> "Connected. Config routes are limited to ARMSX2; other apps are excluded."
            configFile.isFile -> "Config ready. AllowedIPs routes are limited to ARMSX2; other apps are excluded."
            else -> "Import a WireGuard .conf file to get started."
        }
    }

    private fun showStatus(message: String) {
        runOnUiThread { status.text = message }
    }

    private companion object {
        const val MAX_CONFIG_BYTES = 64 * 1024
    }
}

private object WireGuardController {
    private val executor = Executors.newSingleThreadExecutor()
    @Volatile
    var isConnected = false
        private set
    private var backend: GoBackend? = null
    private val tunnel = object : Tunnel {
        override fun getName() = "armsx2"
        override fun onStateChange(newState: Tunnel.State) {
            isConnected = newState == Tunnel.State.UP
        }
    }

    fun connect(context: Context, callback: (String) -> Unit) {
        executor.execute {
            try {
                if (isConnected) {
                    callback("Already connected. Config routes are limited to ARMSX2; other apps are excluded.")
                    return@execute
                }
                val file = File(context.noBackupFilesDir, "armsx2-wireguard.conf")
                val source = file.readText(Charsets.UTF_8)
                val scoped = appOnlyConfig(source, context.packageName)
                val config = Config.parse(ByteArrayInputStream(scoped.toByteArray(Charsets.UTF_8)))
                val activeBackend = backend ?: GoBackend(context.applicationContext).also { backend = it }
                activeBackend.setState(tunnel, Tunnel.State.UP, config)
                isConnected = true
                callback("Connected. Config routes are limited to ARMSX2; other apps are excluded.")
            } catch (e: Exception) {
                callback("VPN connection failed: ${e.message ?: "unknown WireGuard error"}")
            }
        }
    }

    fun disconnect(callback: (String) -> Unit) {
        executor.execute {
            try {
                val activeBackend = backend
                if (activeBackend != null && isConnected)
                    activeBackend.setState(tunnel, Tunnel.State.DOWN, null)
                isConnected = false
                callback("Disconnected.")
            } catch (e: Exception) {
                callback("VPN disconnect failed: ${e.message ?: "unknown WireGuard error"}")
            }
        }
    }

}
''',
    encoding="utf-8",
)

TEST.parent.mkdir(parents=True, exist_ok=True)
TEST.write_text(
    r'''package com.armsx2

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class VpnConfigScopeTest {
    @Test
    fun importedConfigIsRestrictedToThisApp() {
        val source = """
            [Interface]
            PrivateKey = private-key
            IncludedApplications = com.example.other
            ExcludedApplications = com.example.excluded
            [Peer]
            PublicKey = peer-key
            AllowedIPs = 0.0.0.0/0
        """.trimIndent()

        val scoped = appOnlyConfig(source, "com.example.armsx2")

        assertEquals(1, Regex("(?im)^IncludedApplications\\s*=").findAll(scoped).count())
        assertTrue(Regex("(?im)^IncludedApplications\\s*=\\s*com\\.example\\.armsx2$").containsMatchIn(scoped))
        assertFalse(Regex("(?im)^ExcludedApplications\\s*=").containsMatchIn(scoped))
        assertTrue(scoped.indexOf("IncludedApplications") < scoped.indexOf("[Peer]"))
    }

    @Test(expected = IllegalStateException::class)
    fun configWithoutInterfaceIsRejected() {
        appOnlyConfig("[Peer]\\nAllowedIPs = 0.0.0.0/0", "com.example.armsx2")
    }
}
''',
    encoding="utf-8",
)

print("Added app-scoped WireGuard VPN controls")
