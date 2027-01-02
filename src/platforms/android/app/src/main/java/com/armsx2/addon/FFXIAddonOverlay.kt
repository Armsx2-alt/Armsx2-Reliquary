package com.armsx2.addon

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

object FFXIAddonBridge {
    external fun nativePollPartyAndTarget(): IntArray
    external fun nativeConfigurePointers(partyPtr: Int, entityArrayPtr: Int, targetPtr: Int)
    external fun nativeRescanMemory(): Boolean
}

data class PartySlotUi(
    val active: Boolean = false,
    val hp: Int = 0,
    val mp: Int = 0,
    val tp: Int = 0,
    val hpPct: Int = 0,
    val mpPct: Int = 0
)

data class AddonHudState(
    val party: List<PartySlotUi> = emptyList(),
    val targetHpPct: Int = 0,
    val targetDistance: Float = 0f
)

@Composable
fun FFXIAddonOverlay(
    enabled: Boolean,
    modifier: Modifier = Modifier
) {
    if (!enabled) return

    var hudState by remember { mutableStateOf(AddonHudState()) }

    LaunchedEffect(enabled) {
        while (enabled) {
            val raw = FFXIAddonBridge.nativePollPartyAndTarget()
            if (raw.size >= 38) {
                val members = (0 until 6).map { i ->
                    val b = i * 6
                    PartySlotUi(
                        active = raw[b] == 1,
                        hp = raw[b + 1],
                        mp = raw[b + 2],
                        tp = raw[b + 3],
                        hpPct = raw[b + 4],
                        mpPct = raw[b + 5]
                    )
                }.filter { it.active }

                hudState = AddonHudState(
                    party = members,
                    targetHpPct = raw[36],
                    targetDistance = raw[37] / 100f
                )
            }
            delay(100L) // 10Hz refresh rate, zero emulation overhead
        }
    }

    Box(modifier = modifier.fillMaxSize().padding(12.dp)) {
        // Rescan button (top-end) when zoning or if party table hasn't locked on yet
        if (hudState.party.isEmpty()) {
            Text(
                text = "FFXI HUD: Rescan",
                color = Color(0xFF79C0FF),
                fontSize = 11.sp,
                fontFamily = FontFamily.Monospace,
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .background(Color(0xAA0D1117), RoundedCornerShape(12.dp))
                    .border(1.dp, Color(0x4458A6FF), RoundedCornerShape(12.dp))
                    .clickable { FFXIAddonBridge.nativeRescanMemory() }
                    .padding(horizontal = 10.dp, vertical = 4.dp)
            )
        }

        // TParty TP Overlay (Bottom-Right above PS2 Party List)
        if (hudState.party.isNotEmpty()) {
            Column(
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .padding(bottom = 84.dp, end = 8.dp)
                    .background(Color(0xAA0D1117), RoundedCornerShape(6.dp))
                    .border(1.dp, Color(0x4458A6FF), RoundedCornerShape(6.dp))
                    .padding(horizontal = 8.dp, vertical = 6.dp),
                verticalArrangement = Arrangement.spacedBy(3.dp)
            ) {
                hudState.party.forEachIndexed { index, member ->
                    val tpColor = if (member.tp >= 1000) Color(0xFF3FB950) else Color(0xFFE6EDF3)
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = "P${index + 1}",
                            color = Color(0xFF8B949E),
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace
                        )
                        Text(
                            text = "TP: ${member.tp}",
                            color = tpColor,
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Bold,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                }
            }
        }

        // Distance & Target HP% Pill (Top-Center)
        if (hudState.targetDistance > 0f) {
            Row(
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .background(Color(0xAA0D1117), RoundedCornerShape(16.dp))
                    .border(1.dp, Color(0x4458A6FF), RoundedCornerShape(16.dp))
                    .padding(horizontal = 12.dp, vertical = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = String.format("%.1f yalms", hudState.targetDistance),
                    color = Color(0xFF79C0FF),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    text = "HP: ${hudState.targetHpPct}%",
                    color = Color(0xFFFF7B72),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = FontFamily.Monospace
                )
            }
        }
    }
}
package com.armsx2.addon

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

object FFXIAddonBridge {
    external fun nativePollPartyAndTarget(): IntArray
    external fun nativeConfigurePointers(partyPtr: Int, entityArrayPtr: Int, targetPtr: Int)
    external fun nativeRescanMemory(): Boolean
    external fun nativeScanTargetStep1(): Int
    external fun nativeScanTargetStep2(): IntArray
    external fun nativeGetPointers(): IntArray
}

data class PartySlotUi(
    val active: Boolean = false,
    val hp: Int = 0,
    val mp: Int = 0,
    val tp: Int = 0,
    val hpPct: Int = 0,
    val mpPct: Int = 0
)

data class AddonHudState(
    val party: List<PartySlotUi> = emptyList(),
    val targetHpPct: Int = 0,
    val targetDistance: Float = 0f
)

@Composable
fun FFXIAddonOverlay(
    enabled: Boolean,
    modifier: Modifier = Modifier
) {
    if (!enabled) return

    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("ffxi_addons", Context.MODE_PRIVATE) }

    var hudVisible by remember { mutableStateOf(prefs.getBoolean("hud_visible", true)) }
    var panelOpen by remember { mutableStateOf(false) }
    var hudState by remember { mutableStateOf(AddonHudState()) }

    var partyHex by remember { mutableStateOf(prefs.getString("party_ptr", "00000000") ?: "00000000") }
    var playerHex by remember { mutableStateOf(prefs.getString("player_ptr", "00000000") ?: "00000000") }
    var targetHex by remember { mutableStateOf(prefs.getString("target_ptr", "00000000") ?: "00000000") }
    var scanStatus by remember { mutableStateOf("Step 1: Deselect target -> Tap Scan 0") }
    var candidateList by remember { mutableStateOf<List<Int>>(emptyList()) }

    LaunchedEffect(Unit) {
        val p = partyHex.toLongOrNull(16)?.toInt() ?: 0
        val e = playerHex.toLongOrNull(16)?.toInt() ?: 0
        val t = targetHex.toLongOrNull(16)?.toInt() ?: 0
        if (p != 0 || e != 0 || t != 0) {
            FFXIAddonBridge.nativeConfigurePointers(p, e, t)
        }
    }

    LaunchedEffect(enabled, hudVisible) {
        while (enabled && hudVisible) {
            val raw = FFXIAddonBridge.nativePollPartyAndTarget()
            if (raw.size >= 38) {
                val members = (0 until 6).map { i ->
                    val b = i * 6
                    PartySlotUi(
                        active = raw[b] == 1,
                        hp = raw[b + 1],
                        mp = raw[b + 2],
                        tp = raw[b + 3],
                        hpPct = raw[b + 4],
                        mpPct = raw[b + 5]
                    )
                }.filter { it.active }

                hudState = AddonHudState(
                    party = members,
                    targetHpPct = raw[36],
                    targetDistance = raw[37] / 100f
                )
            }
            delay(100L)
        }
    }
    Box(modifier = modifier.fillMaxSize().padding(12.dp)) {
        Text(
            text = if (hudVisible) "FFXI HUD: ON" else "FFXI HUD: OFF",
            color = if (hudVisible) Color(0xFF3FB950) else Color(0xFF8B949E),
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            modifier = Modifier
                .align(Alignment.TopEnd)
                .background(Color(0xCC0D1117), RoundedCornerShape(12.dp))
                .border(1.dp, Color(0x5558A6FF), RoundedCornerShape(12.dp))
                .clickable { panelOpen = !panelOpen }
                .padding(horizontal = 10.dp, vertical = 5.dp)
        )

        if (hudVisible) {
            if (hudState.party.isNotEmpty()) {
                Column(
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .padding(bottom = 84.dp, end = 8.dp)
                        .background(Color(0xAA0D1117), RoundedCornerShape(6.dp))
                        .border(1.dp, Color(0x4458A6FF), RoundedCornerShape(6.dp))
                        .padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalArrangement = Arrangement.spacedBy(3.dp)
                ) {
                    hudState.party.forEachIndexed { index, member ->
                        val tpColor = if (member.tp >= 1000) Color(0xFF3FB950) else Color(0xFFE6EDF3)
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text("P${index + 1}", color = Color(0xFF8B949E), fontSize = 11.sp, fontFamily = FontFamily.Monospace)
                            Text("TP: ${member.tp}", color = tpColor, fontSize = 12.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
                        }
                    }
                }
            }

            if (hudState.targetHpPct > 0 || hudState.targetDistance > 0f) {
                Row(
                    modifier = Modifier
                        .align(Alignment.TopCenter)
                        .background(Color(0xAA0D1117), RoundedCornerShape(16.dp))
                        .border(1.dp, Color(0x4458A6FF), RoundedCornerShape(16.dp))
                        .padding(horizontal = 12.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(String.format("%.1f yalms", hudState.targetDistance), color = Color(0xFF79C0FF), fontSize = 12.sp, fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace)
                    Text("HP: ${hudState.targetHpPct}%", color = Color(0xFFFF7B72), fontSize = 12.sp, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
                }
            }
        }

        if (panelOpen) {
            Column(
                modifier = Modifier
                    .align(Alignment.Center)
                    .width(340.dp)
                    .background(Color(0xEE161B22), RoundedCornerShape(12.dp))
                    .border(1.dp, Color(0x8858A6FF), RoundedCornerShape(12.dp))
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("FFXI Passive HUD", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    Switch(
                        checked = hudVisible,
                        onCheckedChange = {
                            hudVisible = it
                            prefs.edit().putBoolean("hud_visible", it).apply()
                        }
                    )
                }

                Text("2-Step Target Pointer Scanner (EE RAM)", color = Color(0xFF79C0FF), fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Text(scanStatus, color = Color(0xFF8B949E), fontSize = 11.sp, fontFamily = FontFamily.Monospace)

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(
                        text = "1. Scan No Target (0)",
                        color = Color.White,
                        fontSize = 11.sp,
                        modifier = Modifier
                            .background(Color(0xFF21262D), RoundedCornerShape(6.dp))
                            .border(1.dp, Color(0x5558A6FF), RoundedCornerShape(6.dp))
                            .clickable {
                                val count = FFXIAddonBridge.nativeScanTargetStep1()
                                scanStatus = "Found $count zeros. Now target a 100% HP mob -> Tap Step 2."
                            }
                            .padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                    Text(
                        text = "2. Match Target",
                        color = Color.White,
                        fontSize = 11.sp,
                        modifier = Modifier
                            .background(Color(0xFF238636), RoundedCornerShape(6.dp))
                            .clickable {
                                val hits = FFXIAddonBridge.nativeScanTargetStep2().toList()
                                candidateList = hits
                                scanStatus = if (hits.isEmpty()) "No match. Retry Step 1." else "Matched ${hits.size} pointer(s)! Tap one below:"
                            }
                            .padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                }
                if (candidateList.isNotEmpty()) {
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        candidateList.take(4).forEach { addr ->
                            val hex = String.format("%08X", addr)
                            Text(
                                text = "0x$hex",
                                color = Color(0xFF3FB950),
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace,
                                modifier = Modifier
                                    .background(Color(0xFF0D1117), RoundedCornerShape(4.dp))
                                    .border(1.dp, Color(0xFF3FB950), RoundedCornerShape(4.dp))
                                    .clickable {
                                        targetHex = hex
                                        scanStatus = "Selected Target Ptr: 0x$hex"
                                    }
                                    .padding(horizontal = 6.dp, vertical = 3.dp)
                            )
                        }
                    }
                }

                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    OutlinedTextField(
                        value = partyHex,
                        onValueChange = { partyHex = it.take(8) },
                        label = { Text("Party Hex", fontSize = 10.sp) },
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                    OutlinedTextField(
                        value = playerHex,
                        onValueChange = { playerHex = it.take(8) },
                        label = { Text("Player Hex", fontSize = 10.sp) },
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                    OutlinedTextField(
                        value = targetHex,
                        onValueChange = { targetHex = it.take(8) },
                        label = { Text("Target Hex", fontSize = 10.sp) },
                        singleLine = true,
                        modifier = Modifier.weight(1f)
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Auto-Scan Party",
                        color = Color(0xFF79C0FF),
                        fontSize = 11.sp,
                        modifier = Modifier
                            .background(Color(0xFF21262D), RoundedCornerShape(6.dp))
                            .clickable {
                                val ok = FFXIAddonBridge.nativeRescanMemory()
                                val ptrs = FFXIAddonBridge.nativeGetPointers()
                                if (ptrs.isNotEmpty() && ptrs[0] != 0) {
                                    partyHex = String.format("%08X", ptrs[0])
                                }
                                scanStatus = if (ok) "Party locked: 0x$partyHex" else "Party not found yet"
                            }
                            .padding(horizontal = 8.dp, vertical = 6.dp)
                    )
                    Text(
                        text = "Save & Close",
                        color = Color.White,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        modifier = Modifier
                            .background(Color(0xFF1F6FEB), RoundedCornerShape(6.dp))
                            .clickable {
                                val p = partyHex.toLongOrNull(16)?.toInt() ?: 0
                                val e = playerHex.toLongOrNull(16)?.toInt() ?: 0
                                val t = targetHex.toLongOrNull(16)?.toInt() ?: 0
                                FFXIAddonBridge.nativeConfigurePointers(p, e, t)
                                prefs.edit()
                                    .putString("party_ptr", partyHex)
                                    .putString("player_ptr", playerHex)
                                    .putString("target_ptr", targetHex)
                                    .apply()
                                panelOpen = false
                            }
                            .padding(horizontal = 10.dp, vertical = 6.dp)
                    )
                }
            }
        }
    }
}
