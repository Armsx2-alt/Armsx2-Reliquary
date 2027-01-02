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
