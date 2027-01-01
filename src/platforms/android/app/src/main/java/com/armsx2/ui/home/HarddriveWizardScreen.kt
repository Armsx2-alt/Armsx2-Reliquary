package com.armsx2.ui.home

import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.armsx2.ReliquaryStorageMenu
import com.armsx2.ui.common.ArmsBackdrop
import com.armsx2.ui.common.ArmsTopBar
import com.armsx2.ui.common.GlassPanel
import com.armsx2.ui.common.RoundAction
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
fun HarddriveDiskWizardPanel(onBack: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val scroll = rememberScrollState()

    val presets = listOf(
        "8 GiB (Standard Sparse)" to 8L,
        "20 GiB (Compact FFXI / PSBBN)" to 20L,
        "40 GiB (Official PS2 HDD)" to 40L,
        "120 GiB (Expanded Archive)" to 120L,
    )

    var folderPath by remember { mutableStateOf("/storage/emulated/0/Android/ArmReliquary/hdd") }
    var fileName by remember { mutableStateOf("DEV9hdd.raw") }
    var selectedPreset by remember { mutableIntStateOf(1) }
    var sparseMode by remember { mutableStateOf(true) }
    var formatApa by remember { mutableStateOf(true) }
    var overwriteExisting by remember { mutableStateOf(false) }
    var usbSizeMb by remember { mutableIntStateOf(512) }
    var busy by remember { mutableStateOf(false) }
    var statusLog by remember {
        mutableStateOf("Ready. Configure target folder, capacity, and partition layout below.")
    }
    ArmsBackdrop {
        Column(
  modifier = Modifier
      .fillMaxSize()
      .verticalScroll(scroll)
      .padding(bottom = 24.dp),
  verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
  ArmsTopBar(
      title = "Harddrive Disk Wizard",
      subtitle = "DEV9 Virtual HDD (.raw / .img) & FAT32 USB Media",
      leading = { RoundAction("←", "Back", onBack) },
  )

  Column(
      modifier = Modifier
          .fillMaxWidth()
          .padding(horizontal = 8.dp),
      verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
      GlassPanel(Modifier.fillMaxWidth()) {
          Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
              Text(
                  "1. Target Location & Image Filename",
                  style = MaterialTheme.typography.titleMedium,
                  fontWeight = FontWeight.Bold,
                  color = MaterialTheme.colorScheme.primary,
              )
              OutlinedTextField(
                  value = folderPath,
                  onValueChange = { folderPath = it },
                  label = { Text("Directory Path") },
                  singleLine = true,
                  modifier = Modifier.fillMaxWidth(),
              )
              OutlinedTextField(
                  value = fileName,
                  onValueChange = { fileName = it },
                  label = { Text("Image Filename (.raw / .img / .vhd)") },
                  singleLine = true,
                  modifier = Modifier.fillMaxWidth(),
              )
          }
      }

      GlassPanel(Modifier.fillMaxWidth()) {
          Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
              Text(
                  "2. Virtual Drive Capacity",
                  style = MaterialTheme.typography.titleMedium,
                  fontWeight = FontWeight.Bold,
                  color = MaterialTheme.colorScheme.primary,
              )
              presets.forEachIndexed { index, (label, _) ->
                  val selected = selectedPreset == index
                  Surface(
                      onClick = { selectedPreset = index },
                      shape = RoundedCornerShape(6.dp),
                      color = if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.18f)
                              else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                      border = BorderStroke(
                          1.dp,
                          if (selected) MaterialTheme.colorScheme.primary
                          else MaterialTheme.colorScheme.outline.copy(alpha = 0.35f),
                      ),
                      modifier = Modifier.fillMaxWidth(),
                  ) {
                      Row(
                          modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                          verticalAlignment = Alignment.CenterVertically,
                      ) {
                          Text(
                              text = if (selected) "●  $label" else "○  $label",
                              style = MaterialTheme.typography.bodyMedium,
                              fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
                              color = if (selected) MaterialTheme.colorScheme.primary
                                      else MaterialTheme.colorScheme.onSurface,
                          )
                      }
                  }
              }
          }
      }
      GlassPanel(Modifier.fillMaxWidth()) {
          Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
              Text(
                  "3. Partition & Allocation Options",
                  style = MaterialTheme.typography.titleMedium,
                  fontWeight = FontWeight.Bold,
                  color = MaterialTheme.colorScheme.primary,
              )
              WizardCheckRow(
                  checked = sparseMode,
                  label = "Sparse auto-truncation (saves phone storage; grows dynamically)",
                  onToggle = { sparseMode = !sparseMode },
              )
              WizardCheckRow(
                  checked = formatApa,
                  label = "Pre-format PS2 APA + __mbr / __net / __system / __sysconf / __common",
                  onToggle = { formatApa = !formatApa },
              )
              WizardCheckRow(
                  checked = overwriteExisting,
                  label = "Overwrite if target file already exists",
                  onToggle = { overwriteExisting = !overwriteExisting },
              )

              Spacer(Modifier.height(6.dp))
              Button(
                  enabled = !busy,
                  onClick = {
                      val gib = presets[selectedPreset].second
                      busy = true
                      statusLog = "Creating ${gib} GiB PS2 HDD image..."
                      scope.launch {
                          val result = withContext(Dispatchers.IO) {
                              buildPs2Hdd(
                                  dirPath = folderPath.trim(),
                                  rawName = fileName.trim().ifEmpty { "DEV9hdd.raw" },
                                  sizeGiB = gib,
                                  sparse = sparseMode,
                                  apa = formatApa,
                                  overwrite = overwriteExisting,
                              )
                          }
                          busy = false
                          result.onSuccess { fullPath ->
                              statusLog = "SUCCESS: Created & linked $fullPath in PCSX2.ini (DEV9 HDD enabled)."
                              Toast.makeText(context, "HDD Ready: $fullPath", Toast.LENGTH_LONG).show()
                          }.onFailure { err ->
                              statusLog = "ERROR: ${err.message}"
                          }
                      }
                  },
                  shape = RoundedCornerShape(6.dp),
                  modifier = Modifier.fillMaxWidth().height(44.dp),
              ) {
                  Text("Create & Link PS2 Harddrive Image", fontWeight = FontWeight.Bold)
              }
          }
      }

      GlassPanel(Modifier.fillMaxWidth()) {
          Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
              Text(
                  "4. Companion Virtual USB Stick (Usb.fat32)",
                  style = MaterialTheme.typography.titleMedium,
                  fontWeight = FontWeight.Bold,
                  color = MaterialTheme.colorScheme.secondary,
              )
              Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                  listOf(512, 2048, 4096).forEach { mb ->
                      val active = usbSizeMb == mb
                      OutlinedButton(
                          onClick = { usbSizeMb = mb },
                          shape = RoundedCornerShape(6.dp),
                          colors = ButtonDefaults.outlinedButtonColors(
                              containerColor = if (active) MaterialTheme.colorScheme.secondary.copy(alpha = 0.2f)
                                               else MaterialTheme.colorScheme.surface,
                          ),
                          modifier = Modifier.weight(1f),
                      ) {
                          Text(if (mb < 1024) "${mb} MB" else "${mb / 1024} GB")
                      }
                  }
              }
              OutlinedButton(
                  enabled = !busy,
                  onClick = {
                      busy = true
                      statusLog = "Formatting ${usbSizeMb} MB MBR+FAT32 Usb.fat32..."
                      scope.launch {
                          val res = withContext(Dispatchers.IO) {
                              runCatching {
                                  val usb = File(ReliquaryStorageMenu.DEFAULT_USB_PATH)
                                  if (usb.exists()) usb.delete()
                                  ReliquaryStorageMenu.createPs2UsbImage(usb, usbSizeMb)
                                  usb.absolutePath
                              }
                          }
                          busy = false
                          res.onSuccess { p ->
                              statusLog = "SUCCESS: Formatted $p (${usbSizeMb} MB MBR+FAT32 for mass:)."
                          }.onFailure { e ->
                              statusLog = "USB ERROR: ${e.message}"
                          }
                      }
                  },
                  shape = RoundedCornerShape(6.dp),
                  modifier = Modifier.fillMaxWidth(),
              ) {
                  Text("Create / Format Usb.fat32 (${if (usbSizeMb < 1024) "$usbSizeMb MB" else "${usbSizeMb / 1024} GB"})")
              }
          }
      }
      GlassPanel(Modifier.fillMaxWidth()) {
          Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
              if (busy) CircularProgressIndicator(modifier = Modifier.height(20.dp))
              Text(
                  text = statusLog,
                  style = MaterialTheme.typography.bodySmall,
                  fontFamily = FontFamily.Monospace,
                  color = MaterialTheme.colorScheme.onSurface,
              )
          }
      }
  }
        }
    }
}

@Composable
private fun WizardCheckRow(checked: Boolean, label: String, onToggle: () -> Unit) {
    Row(
        modifier = Modifier
  .fillMaxWidth()
  .clickable(onClick = onToggle)
  .padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(checked = checked, onCheckedChange = { onToggle() })
        Text(
  text = label,
  style = MaterialTheme.typography.bodySmall,
  color = MaterialTheme.colorScheme.onSurface,
  modifier = Modifier.weight(1f),
        )
    }
}

private fun buildPs2Hdd(
    dirPath: String,
    rawName: String,
    sizeGiB: Long,
    sparse: Boolean,
    apa: Boolean,
    overwrite: Boolean,
): Result<String> = runCatching {
    val dir = File(dirPath).apply { mkdirs() }
    val out = File(dir, rawName)
    if (out.exists() && !overwrite) throw IllegalStateException("File exists (enable Overwrite to replace)")
    if (out.exists()) out.delete()

    val totalBytes = sizeGiB * 1024L * 1024L * 1024L
    RandomAccessFile(out, "rw").use { raf ->
        raf.setLength(totalBytes)
        if (sparse) {
  raf.seek(totalBytes - 512L)
  raf.write(ByteArray(512))
        } else {
  val buf = ByteArray(1024 * 1024)
  var written = 0L
  raf.seek(0L)
  while (written < totalBytes) {
      val n = minOf(buf.size.toLong(), totalBytes - written).toInt()
      raf.write(buf, 0, n)
      written += n
  }
        }

        if (apa) {
  val totalSectors = (totalBytes / 512L).toInt()
  val specs = listOf(
      Triple("__mbr", 0, 262144),
      Triple("__net", 262144, 262144),
      Triple("__system", 524288, 524288),
      Triple("__sysconf", 1048576, 524288),
      Triple("__common", 1572864, 1048576),
  ).filter { it.second + it.third <= totalSectors }

  for (i in specs.indices) {
      val (partName, sec, len) = specs[i]
      val next = if (i + 1 < specs.size) specs[i + 1].second else 0
      val prev = if (i > 0) specs[i - 1].second else specs.last().second
      val hdr = ByteBuffer.allocate(1024).order(ByteOrder.LITTLE_ENDIAN)
      hdr.putInt(4, 0x00415041)
      hdr.putInt(8, next)
      hdr.putInt(12, prev)
      partName.toByteArray(Charsets.US_ASCII).forEachIndexed { idx, b ->
          if (idx < 32) hdr.put(16 + idx, b)
      }
      hdr.putInt(0x50, sec)
      hdr.putInt(0x54, len)
      hdr.putShort(0x58, if (i == 0) 0x0001 else 0x0100)
      var sum = 0
      for (off in 4 until 1024 step 4) sum += hdr.getInt(off)
      hdr.putInt(0, sum)
      raf.seek(sec.toLong() * 512L)
      raf.write(hdr.array())
  }
        }
    }

    val ini = File("/storage/emulated/0/Android/ArmReliquary/inis/PCSX2.ini")
    if (ini.exists()) {
        val lines = ini.readLines().toMutableList()
        var inDev9 = false
        var hitE = false
        var hitF = false
        for (i in lines.indices) {
  val t = lines[i].trim()
  if (t.startsWith("[")) inDev9 = t.equals("[DEV9/Hdd]", ignoreCase = true)
  else if (inDev9 && t.startsWith("HddEnable")) { lines[i] = "HddEnable = true"; hitE = true }
  else if (inDev9 && t.startsWith("HddFile")) { lines[i] = "HddFile = ${out.absolutePath}"; hitF = true }
        }
        if (!hitE || !hitF) {
  lines.add("\n[DEV9/Hdd]")
  if (!hitE) lines.add("HddEnable = true")
  if (!hitF) lines.add("HddFile = ${out.absolutePath}")
        }
        ini.writeText(lines.joinToString("\n") + "\n")
    }
    out.absolutePath
}
