#include "DEV9/FFXIAddonTap.h"
#include "Memory.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace {
	constexpr uint32_t kEERamSize = 0x02000000; // 32 MB
	constexpr uint32_t kEERamMask = 0x01FFFFFF;
	constexpr uint32_t kPartyStride = 0x7C;
} // namespace

FFXIAddonTap& FFXIAddonTap::Instance() {
	static FFXIAddonTap instance;
	return instance;
}

void FFXIAddonTap::SetAddressConfig(const FFXIAddressConfig& cfg) {
	std::lock_guard<std::mutex> lock(m_mutex);
	m_cfg = cfg;
	m_scanned = (cfg.partyStructPtr != 0 || cfg.entityArrayPtr != 0 || cfg.targetStructPtr != 0);
}

FFXIAddressConfig FFXIAddonTap::GetAddressConfig() {
	std::lock_guard<std::mutex> lock(m_mutex);
	return m_cfg;
}

bool FFXIAddonTap::RescanPointers() {
	std::lock_guard<std::mutex> lock(m_mutex);
	m_scanned = false;
	return AutoScanPointersLocked();
}

uint8_t FFXIAddonTap::ReadEE8(uint32_t addr) const {
	if (!eeMem || !eeMem->Main)
		return 0;
	const uint32_t phys = addr & kEERamMask;
	return eeMem->Main[phys];
}

uint16_t FFXIAddonTap::ReadEE16(uint32_t addr) const {
	if (!eeMem || !eeMem->Main)
		return 0;
	const uint32_t phys = addr & kEERamMask;
	if (phys + sizeof(uint16_t) > kEERamSize)
		return 0;
	uint16_t val = 0;
	std::memcpy(&val, &eeMem->Main[phys], sizeof(uint16_t));
	return val;
}

uint32_t FFXIAddonTap::ReadEE32(uint32_t addr) const {
	if (!eeMem || !eeMem->Main)
		return 0;
	const uint32_t phys = addr & kEERamMask;
	if (phys + sizeof(uint32_t) > kEERamSize)
		return 0;
	uint32_t val = 0;
	std::memcpy(&val, &eeMem->Main[phys], sizeof(uint32_t));
	return val;
}

float FFXIAddonTap::ReadEEFloat(uint32_t addr) const {
	const uint32_t bits = ReadEE32(addr);
	float val = 0.0f;
	std::memcpy(&val, &bits, sizeof(float));
	return std::isfinite(val) ? val : 0.0f;
}

std::string FFXIAddonTap::ReadEEString(uint32_t addr, size_t maxLen) const {
	if (!eeMem || !eeMem->Main || maxLen == 0)
		return {};
	const uint32_t phys = addr & kEERamMask;
	const size_t avail = std::min<size_t>(maxLen, kEERamSize - phys);
	char buf[64] = {0};
	const size_t copyLen = std::min<size_t>(avail, sizeof(buf) - 1);
	std::memcpy(buf, &eeMem->Main[phys], copyLen);
	buf[copyLen] = '\0';
	return std::string(buf);
}

bool FFXIAddonTap::AutoScanPointersLocked() {
	if (!eeMem || !eeMem->Main)
		return false;

	for (uint32_t addr = 0x00100000; addr < 0x01F00000; addr += 4) {
		const uint32_t serverId = ReadEE32(addr);
		if ((serverId & 0xFF000000) != 0x01000000)
			continue;

		const uint32_t hp = ReadEE32(addr + 0x04);
		const uint32_t mp = ReadEE32(addr + 0x08);
		const uint16_t tp = ReadEE16(addr + 0x0C);
		const uint8_t hpPct = ReadEE8(addr + 0x18);
		const uint8_t mpPct = ReadEE8(addr + 0x19);
		const char firstChar = static_cast<char>(ReadEE8(addr + 0x1C));

		if (hp > 0 && hp < 9999 && mp < 9999 && tp <= 3000 &&
			hpPct >= 1 && hpPct <= 100 && mpPct <= 100 &&
			firstChar >= 'A' && firstChar <= 'Z') {
			m_cfg.partyStructPtr = addr;
			m_scanned = true;
			return true;
		}
	}

	return false;
}
void FFXIAddonTap::ReadPartySlotsLocked() {
	if (m_cfg.partyStructPtr == 0)
		return;

	for (int i = 0; i < 6; ++i) {
		const uint32_t slotAddr = m_cfg.partyStructPtr + (static_cast<uint32_t>(i) * kPartyStride);
		const uint32_t id = ReadEE32(slotAddr);
		const uint32_t hp = ReadEE32(slotAddr + 0x04);
		const uint32_t mp = ReadEE32(slotAddr + 0x08);
		const uint16_t tp = ReadEE16(slotAddr + 0x0C);
		const uint8_t hpPct = ReadEE8(slotAddr + 0x18);
		const uint8_t mpPct = ReadEE8(slotAddr + 0x19);

		auto& slot = m_state.party[i];
		if (id != 0 && hpPct > 0 && hpPct <= 100) {
			slot.active = true;
			slot.id = id;
			slot.hp = hp;
			slot.mp = mp;
			slot.tp = tp;
			slot.hpPercent = hpPct;
			slot.mpPercent = mpPct;
			slot.name = ReadEEString(slotAddr + 0x1C, 16);
		} else {
			slot = PartyMemberState{};
		}
	}
}

void FFXIAddonTap::ReadTargetAndPlayerLocked() {
	if (m_cfg.entityArrayPtr != 0) {
		const uint32_t playerPtr = ReadEE32(m_cfg.entityArrayPtr);
		if (playerPtr != 0) {
			m_state.playerX = ReadEEFloat(playerPtr + 0x0C);
			m_state.playerZ = ReadEEFloat(playerPtr + 0x10);
			m_state.playerY = ReadEEFloat(playerPtr + 0x14);
		}
	}

	if (m_cfg.targetStructPtr != 0) {
		const uint32_t targetPtr = ReadEE32(m_cfg.targetStructPtr);
		if (targetPtr != 0) {
			m_state.targetId = ReadEE32(targetPtr + 0x04);
			m_state.targetX = ReadEEFloat(targetPtr + 0x0C);
			m_state.targetZ = ReadEEFloat(targetPtr + 0x10);
			m_state.targetY = ReadEEFloat(targetPtr + 0x14);
			m_state.targetHpPercent = ReadEE8(targetPtr + 0x1E);

			const float dx = m_state.targetX - m_state.playerX;
			const float dy = m_state.targetY - m_state.playerY;
			const float dz = m_state.targetZ - m_state.playerZ;
			m_state.targetDistance = std::sqrt(dx * dx + dy * dy + dz * dz);
		} else {
			m_state.targetId = 0;
			m_state.targetHpPercent = 0;
			m_state.targetDistance = 0.0f;
		}
	}
}
void FFXIAddonTap::UpdateFromEERam() {
	if (!eeMem || !eeMem->Main)
		return;

	std::lock_guard<std::mutex> lock(m_mutex);

	if (!m_scanned || m_cfg.partyStructPtr == 0) {
		if (!AutoScanPointersLocked())
			return;
	}

	ReadPartySlotsLocked();
	ReadTargetAndPlayerLocked();
}

FFXIAddonState FFXIAddonTap::GetStateSnapshot() {
	std::lock_guard<std::mutex> lock(m_mutex);
	return m_state;
}

int FFXIAddonTap::ScanTargetStep1_NoTarget() {
	if (!eeMem || !eeMem->Main)
		return 0;

	std::lock_guard<std::mutex> lock(m_mutex);
	m_zeroCandidates.clear();
	m_zeroCandidates.reserve(250000);

	for (uint32_t addr = 0x00100000; addr < 0x01F00000; addr += 4) {
		if (ReadEE32(addr) == 0) {
			m_zeroCandidates.push_back(addr);
		}
	}
	return static_cast<int>(m_zeroCandidates.size());
}

std::vector<uint32_t> FFXIAddonTap::ScanTargetStep2_WithFullHpTarget() {
	std::vector<uint32_t> matches;
	if (!eeMem || !eeMem->Main)
		return matches;

	std::lock_guard<std::mutex> lock(m_mutex);
	for (uint32_t addr : m_zeroCandidates) {
		const uint32_t ptr = ReadEE32(addr);
		if ((ptr & 0x3) == 0 && ptr >= 0x00100000 && ptr < 0x01F00000) {
			if (ReadEE8(ptr + 0x1E) == 100) {
				matches.push_back(addr);
			}
		}
	}
	m_zeroCandidates.clear();
	return matches;
}
