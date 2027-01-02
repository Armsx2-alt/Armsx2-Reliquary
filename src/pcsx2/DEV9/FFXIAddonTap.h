#include <vector> // Add with the top includes

// Add inside class FFXIAddonTap under public:
	int ScanTargetStep1_NoTarget();
	std::vector<uint32_t> ScanTargetStep2_WithFullHpTarget();
	FFXIAddressConfig GetAddressConfig();

// Add under private:
	std::vector<uint32_t> m_zeroCandidates;
