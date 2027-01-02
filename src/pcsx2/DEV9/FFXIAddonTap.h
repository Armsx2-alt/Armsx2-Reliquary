#pragma once

#include <array>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>

struct PartyMemberState {
	uint32_t id = 0;
	uint32_t hp = 0;
	uint32_t mp = 0;
	uint16_t tp = 0;
	uint8_t hpPercent = 0;
	uint8_t mpPercent = 0;
	std::string name;
	bool active = false;
};

struct FFXIAddonState {
	std::array<PartyMemberState, 6> party{};
	float playerX = 0.0f;
	float playerY = 0.0f;
	float playerZ = 0.0f;
	float targetX = 0.0f;
	float targetY = 0.0f;
	float targetZ = 0.0f;
	uint32_t targetId = 0;
	uint8_t targetHpPercent = 0;
	float targetDistance = 0.0f;
};

struct FFXIAddressConfig {
	uint32_t partyStructPtr = 0x00000000;
	uint32_t entityArrayPtr = 0x00000000;
	uint32_t targetStructPtr = 0x00000000;
};

class FFXIAddonTap {
public:
	static FFXIAddonTap& Instance();

	void UpdateFromEERam();
	void SetAddressConfig(const FFXIAddressConfig& cfg);
	FFXIAddressConfig GetAddressConfig();
	bool RescanPointers();

	int ScanTargetStep1_NoTarget();
	std::vector<uint32_t> ScanTargetStep2_WithFullHpTarget();

	FFXIAddonState GetStateSnapshot();

private:
	FFXIAddonTap() = default;

	bool AutoScanPointersLocked();
	void ReadPartySlotsLocked();
	void ReadTargetAndPlayerLocked();

	uint8_t ReadEE8(uint32_t addr) const;
	uint16_t ReadEE16(uint32_t addr) const;
	uint32_t ReadEE32(uint32_t addr) const;
	float ReadEEFloat(uint32_t addr) const;
	std::string ReadEEString(uint32_t addr, size_t maxLen) const;

	std::mutex m_mutex;
	FFXIAddonState m_state{};
	FFXIAddressConfig m_cfg{};
	std::vector<uint32_t> m_zeroCandidates;
	bool m_scanned = false;
};
