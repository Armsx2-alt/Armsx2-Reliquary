#!/usr/bin/env python3
"""Make the emulated memory card answer the real (non-HLE) MagicGate handshake."""
from pathlib import Path

def read(p): return Path(p).read_text(encoding="utf-8")
def once(code, old, new, path):
    if code.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one match for {old!r}, found {code.count(old)}")
    return code.replace(old, new)

CDVD = "src/pcsx2/CDVD/CDVD.cpp"
MC = "src/pcsx2/SIO/Memcard/MemoryCardProtocol.cpp"

# Card side of the exchange. It mirrors verifyCardChallenge().
bridge = r'''
// Fills `out` with the 8 bytes the card sends for F0 subcommand `mode`.
// Returns false when the card has nothing to add (HLE mode, or other subcommands).
bool ARMSX2_CardAuthReply(u8 mode, u8 out[8])
{
	static const u8 nonce[8] = {0x41, 0x52, 0x4D, 0x53, 0x10, 0x32, 0x54, 0x76};
	if (cdvd.mecha_hle)
		return false;
	if (mode == 0x04)
	{
		std::memcpy(out, nonce, 8);
		return true;
	}
	if (mode != 0x0f && mode != 0x11 && mode != 0x13)
		return false;

	// The console may reverse byte order in transit: see how our nonce arrived.
	u8 flipped[8];
	for (int i = 0; i < 8; i++)
		flipped[i] = nonce[7 - i];
	const bool reversed = std::memcmp(cdvd.memcard_nonce, flipped, 8) == 0;
	if (!reversed && std::memcmp(cdvd.memcard_nonce, nonce, 8) != 0)
	{
		Console.Error("[MC-MagicGate] Console did not receive the card nonce");
		return false;
	}

	// Per-slot session key, kept stable so files bound to this card stay readable.
	u8 session[8] = {0x52, 0x45, 0x4C, 0x49, 0x51, 0x55, 0x41, 0x00};
	session[7] = static_cast<u8>(cdvd.cardKeySlot);

	u8 r1[8], r2[8], r3[8];
	xor_bit(cdvd.memcard_nonce, g_keyStore.ChallengeIV, r1, 8);
	doubleDesEncrypt(cdvd.memcard_key, r1);
	xor_bit(cdvd.memcard_random, r1, r2, 8);
	doubleDesEncrypt(cdvd.memcard_key, r2);
	xor_bit(session, r2, r3, 8);
	doubleDesEncrypt(cdvd.memcard_key, r3);

	const u8* r = (mode == 0x0f) ? r1 : (mode == 0x11) ? r2 : r3;
	for (int i = 0; i < 8; i++)
		out[i] = reversed ? r[7 - i] : r[i];
	Console.WriteLn("[MC-MagicGate] Card reply for F0 %02X (reversed=%d)", mode, reversed ? 1 : 0);
	return true;
}
'''

c = read(CDVD)
if "ARMSX2_CardAuthReply" not in c:
    c += bridge

m = read(MC)
if "ARMSX2_CardAuthReply" not in m:
    m = once(m, "void MemoryCardProtocol::AuthXor()",
             "bool ARMSX2_CardAuthReply(u8 mode, u8 out[8]);\n\nvoid MemoryCardProtocol::AuthXor()", MC)
    m = once(m, "\t\t\tg_Sio2FifoOut.push_back(xorResult);\n",
             "\t\t\tu8 reply[8];\n"
             "\t\t\tif (ARMSX2_CardAuthReply(modeByte, reply))\n"
             "\t\t\t{\n"
             "\t\t\t\t// Swap the placeholder zeros for the card's data and checksum\n"
             "\t\t\t\txorResult = 0x00;\n"
             "\t\t\t\tfor (size_t i = 0; i < 8; i++)\n"
             "\t\t\t\t{\n"
             "\t\t\t\t\tg_Sio2FifoOut[g_Sio2FifoOut.size() - 8 + i] = reply[i];\n"
             "\t\t\t\t\txorResult ^= reply[i];\n"
             "\t\t\t\t}\n"
             "\t\t\t}\n"
             "\t\t\tg_Sio2FifoOut.push_back(xorResult);\n", MC)

Path(CDVD).write_text(c, encoding="utf-8")
Path(MC).write_text(m, encoding="utf-8")
print("Patched memory card MagicGate replies")
