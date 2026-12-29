#!/usr/bin/env python3
"""Log TCP traffic on port 53001: both payloads in hex, and which side closes."""
from pathlib import Path

D = "src/pcsx2/DEV9/Sessions/TCP_Session/"

def patch(name, old, new):
    p = Path(D + name)
    code = p.read_text(encoding="utf-8")
    if code.count(old) != 1:
        raise SystemExit(f"{name}: expected exactly one match for {old!r}, found {code.count(old)}")
    p.write_text(code.replace(old, new), encoding="utf-8")

def note(port, text):
    return f'if ({port} == 53001) Console.WriteLn("[P53001] ps2port=%d {text}", static_cast<int>(srcPort));'

# Hex dump helper
patch("TCP_Session.h", "namespace Sessions\n{\n", r'''#include <algorithm>
#include <cstdio>
#include "common/Console.h"

namespace Sessions
{
	inline void Dump53001(const char* dir, int ps2Port, const u8* data, int len)
	{
		Console.WriteLn("[P53001] ps2port=%d %s len=%d", ps2Port, dir, len);
		for (int i = 0; i < std::min(len, 512); i += 16)
		{
			char line[16 * 3 + 1] = {};
			for (int j = 0; j < 16 && i + j < len; j++)
				std::snprintf(line + j * 3, 4, "%02X ", data[i + j]);
			Console.WriteLn("[P53001] ps2port=%d   %04X: %s", ps2Port, i, line);
		}
	}

''')

O, I = "TCP_Session_Out.cpp", "TCP_Session_In.cpp"

# PS2 -> server payload
old = "\t\t\t\twhile (sent != payload->GetLength())\n"
patch(O, old, '\t\t\t\tif (destPort == 53001)\n\t\t\t\t\tDump53001("PS2->SRV", srcPort, &payload->data[0], payload->GetLength());\n' + old)

# Server -> PS2 payload
old = '\t\t\t\tDevCon.WriteLn("DEV9: TCP: [SRV] Sending %d bytes", recived);\n'
patch(I, old, old + '\t\t\t\tif (destPort == 53001)\n\t\t\t\t\tDump53001("SRV->PS2", srcPort, buffer.get(), recived);\n')

# PS2 opens
old = "\t\tdestPort = tcp->destinationPort;\n\t\tsrcPort = tcp->sourcePort;\n"
patch(O, old, old + "\t\t" + note("destPort", "PS2 sent SYN (open)") + "\n")

# PS2 closes (FIN) or resets (RST)
old = "\t\tif (ValidateEmptyPacket(tcp, false)) // Check if valid packet for FIN\n\t\t\treturn true;\n\n\t\treceivedPS2SeqNumbers.erase(receivedPS2SeqNumbers.begin());\n\t\treceivedPS2SeqNumbers.push_back(expectedSeqNumber);\n\t\texpectedSeqNumber += 1;\n\n\t\tstate = TCP_State::Closing_ClosedByPS2;\n"
patch(O, old, "\t\t" + note("destPort", "PS2 sent FIN (PS2 closed first)") + "\n" + old)
old = "bool TCP_Session::CloseByRemoteStage3_4(TCP_Packet* tcp)\n\t{\n"
patch(O, old, old + "\t\t" + note("destPort", "PS2 sent FIN (after server closed)") + "\n")
old = "\t\tif (tcp.GetRST() == true)\n\t\t{\n"
patch(O, old, old + "\t\t\t" + note("destPort", "PS2 sent RST") + "\n")

# Emulator resets the PS2 side
old = "void TCP_Session::CloseByRemoteRST()\n\t{\n"
patch(O, old, old + "\t\t" + note("destPort", "emulator sent RST to PS2") + "\n")

# Server closes
old = "\t\t\t\tif (recived == 0)\n\t\t\t\t{\n"
patch(I, old, old + "\t\t\t\t\t" + note("destPort", "server closed its side") + "\n")

# Destination IP of every 53001 open
patch(O, note("destPort", "PS2 sent SYN (open)"), 'if (destPort == 53001) Console.WriteLn("[P53001] ps2port=%d PS2 sent SYN (open) to %d.%d.%d.%d", static_cast<int>(srcPort), destIP.bytes[0], destIP.bytes[1], destIP.bytes[2], destIP.bytes[3]);')

# Handshake: SYN-ACK delivered to the stack, then PS2's ACK
old = "\t\t\tstate = TCP_State::SentSYN_ACK;\n"
patch(I, old, old + "\t\t\t" + note("destPort", "server connected, sending SYN-ACK to PS2") + "\n")
old = "\t\t// Next packet will be data\n\t\tstate = TCP_State::Connected;\n"
patch(O, old, old + "\t\t" + note("destPort", "PS2 ACKed, handshake complete") + "\n")

# Headers of the handshake and close packets, with the session state when each was seen
patch("TCP_Session.h", "\tinline void Dump53001(", r'''	inline void Header53001(const char* dir, int ps2Port, int state, PacketReader::IP::TCP::TCP_Packet& tcp)
	{
		u8 raw[64] = {};
		int length = 0;
		for (const auto* option : tcp.options)
			if (length + option->GetLength() <= static_cast<int>(sizeof(raw)))
				option->WriteBytes(raw, &length);
		char hex[sizeof(raw) * 3 + 1] = {};
		for (int i = 0; i < length; i++)
			std::snprintf(hex + i * 3, 4, "%02X ", raw[i]);
		Console.WriteLn("[P53001] ps2port=%d HDR %s state=%d flags=%s%s%s%s seq=%u ack=%u win=%u opts=%s", ps2Port, dir, state,
			tcp.GetSYN() ? "S" : "", tcp.GetACK() ? "A" : "", tcp.GetRST() ? "R" : "", tcp.GetFIN() ? "F" : "",
			tcp.sequenceNumber, tcp.acknowledgementNumber, static_cast<unsigned>(tcp.windowSize), hex);
	}

''' + "\tinline void Dump53001(")

# From the PS2: SYN, RST, FIN, and whatever answers our SYN-ACK
old = "\t\t// Maybe untested\n\t\tif (tcp.GetRST() == true)\n"
patch(O, old, "\t\tif (tcp.destinationPort == 53001 && (tcp.GetSYN() || tcp.GetRST() || tcp.GetFIN() || state == TCP_State::SentSYN_ACK))\n"
              '\t\t\tHeader53001("PS2->EMU", tcp.sourcePort, static_cast<int>(state), tcp);\n\n' + old)

# To the PS2: the SYN-ACK, once all its options are set
old = "\t\t\t\tret->options.push_back(new TCPopTS(timestampSeconds, lastRecivedTimeStamp));\n\t\t\t}\n\t\t\treturn ReceivedPayload{destIP, std::move(ret)};\n"
new = old.replace("\t\t\treturn ReceivedPayload", '\t\t\tif (destPort == 53001)\n\t\t\t\tHeader53001("EMU->PS2", srcPort, static_cast<int>(state), *ret);\n\t\t\treturn ReceivedPayload')
patch(I, old, new)
