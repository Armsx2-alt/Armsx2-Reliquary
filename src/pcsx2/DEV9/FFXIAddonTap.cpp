
#include <vector> // Add with the top includes

// Add inside class FFXIAddonTap under public:
	int ScanTargetStep1_NoTarget();
	std::vector<uint32_t> ScanTargetStep2_WithFullHpTarget();
	FFXIAddressConfig GetAddressConfig();

// Add under private:
	std::vector<uint32_t> m_zeroCandidates;
FFXIAddressConfig FFXIAddonTap::GetAddressConfig() {
	std::lock_guard<std::mutex> lock(m_mutex);
	return m_cfg;
}

int FFXIAddonTap::ScanTargetStep1_NoTarget() {
	if (!eeMem || !eeMem->Main)
		return 0;

	std::lock_guard<std::mutex> lock(m_mutex);
	m_zeroCandidates.clear();
	m_zeroCandidates.reserve(250000);

	// Step 1: Record every 4-byte aligned EE RAM address currently holding 0 (no target selected)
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
		// Valid 4-byte aligned EE RAM pointer whose target entity has 100% HP at +0x1E
		if ((ptr & 0x3) == 0 && ptr >= 0x00100000 && ptr < 0x01F00000) {
			if (ReadEE8(ptr + 0x1E) == 100) {
				matches.push_back(addr);
			}
		}
	}
	m_zeroCandidates.clear();
	return matches;
}
