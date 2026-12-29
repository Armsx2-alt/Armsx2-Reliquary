#!/usr/bin/env python3
"""Keep unacknowledged server->PS2 data and resend it (3 duplicate ACKs, or 500 ms without progress)."""
from pathlib import Path

D = "src/pcsx2/DEV9/Sessions/TCP_Session/"

def patch(name, old, new):
    p = Path(D + name)
    code = p.read_text(encoding="utf-8")
    if code.count(old) != 1:
        raise SystemExit(f"{name}: expected exactly one match for {old!r}, found {code.count(old)}")
    p.write_text(code.replace(old, new), encoding="utf-8")

patch("TCP_Session.h", "\t\tstd::atomic<int> windowSize{1460};\n",
    "\t\tstd::atomic<int> windowSize{1460};\n\n"
    "\t\t// Retransmission, all guarded by myNumberSentry\n"
    "\t\tstd::deque<u8> resendData;\n"
    "\t\tu32 resendSeq = 0; // sequence number of resendData.front()\n"
    "\t\tint dupAcks = 0;\n"
    "\t\tstd::chrono::steady_clock::time_point resendTimer;\n")
patch("TCP_Session.h", "#pragma once\n", "#pragma once\n#include <chrono>\n#include <deque>\n")

# New connection: forget old data
patch("TCP_Session.cpp", "\t\t_MySequenceNumber = 1;\n",
    "\t\t_MySequenceNumber = 1;\n\t\tresendData.clear();\n\t\tdupAcks = 0;\n")

# ACK progress frees data
patch("TCP_Session.cpp", "\t\t\t_ReceivedAckNumber = ack;\n",
    "\t\t{\n"
    "\t\t\t_ReceivedAckNumber = ack;\n"
    "\t\t\tdupAcks = 0;\n"
    "\t\t\tresendTimer = std::chrono::steady_clock::now();\n"
    "\t\t\tconst int done = GetDelta(ack, resendSeq);\n"
    "\t\t\tif (done > 0)\n"
    "\t\t\t{\n"
    "\t\t\t\tconst size_t n = std::min<size_t>(done, resendData.size());\n"
    "\t\t\t\tresendData.erase(resendData.begin(), resendData.begin() + n);\n"
    "\t\t\t\tresendSeq += static_cast<u32>(n);\n"
    "\t\t\t}\n"
    "\t\t}\n")

# Count duplicate ACKs
patch("TCP_Session_Out.cpp", "\t\tUpdateReceivedAckNumber(tcp->acknowledgementNumber);\n",
    "\t\t{\n"
    "\t\t\tstd::lock_guard numberlock(myNumberSentry);\n"
    "\t\t\tif (tcp->GetPayload()->GetLength() == 0 && tcp->acknowledgementNumber == _ReceivedAckNumber && !resendData.empty())\n"
    "\t\t\t\tdupAcks++;\n"
    "\t\t}\n"
    "\t\tUpdateReceivedAckNumber(tcp->acknowledgementNumber);\n")

# Remember what we send
patch("TCP_Session_In.cpp", "\t\t\t\tIncrementMyNumber(static_cast<u32>(recived));\n",
    "\t\t\t\t{\n"
    "\t\t\t\t\tstd::lock_guard numberlock(myNumberSentry);\n"
    "\t\t\t\t\tif (resendData.empty())\n"
    "\t\t\t\t\t{\n"
    "\t\t\t\t\t\tresendSeq = _MySequenceNumber;\n"
    "\t\t\t\t\t\tresendTimer = std::chrono::steady_clock::now();\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tresendData.insert(resendData.end(), buffer.get(), buffer.get() + recived);\n"
    "\t\t\t\t}\n"
    "\t\t\t\tIncrementMyNumber(static_cast<u32>(recived));\n")

# Resend before anything that can stall
patch("TCP_Session_In.cpp", "\t\tif (ShouldWaitForAck())\n",
    "\t\t{\n"
    "\t\t\tstd::unique_lock numberlock(myNumberSentry);\n"
    "\t\t\tconst auto now = std::chrono::steady_clock::now();\n"
    "\t\t\tif (!resendData.empty() && (dupAcks == 3 || now - resendTimer > std::chrono::milliseconds(500)))\n"
    "\t\t\t{\n"
    "\t\t\t\tint len = std::min<int>(maxSegmentSize - (sendTimeStamps ? 12 : 0), static_cast<int>(resendData.size()));\n"
    "\t\t\t\tlen = std::max(1, std::min<int>(len, windowSize.load())); // 1 byte probes a closed window\n"
    "\t\t\t\tPayloadData* data = new PayloadData(len);\n"
    "\t\t\t\tstd::copy_n(resendData.begin(), len, data->data.get());\n"
    "\t\t\t\tconst u32 seq = resendSeq;\n"
    "\t\t\t\tif (dupAcks == 3)\n"
    "\t\t\t\t\tdupAcks++; // one fast resend per hole\n"
    "\t\t\t\tresendTimer = now;\n"
    "\t\t\t\tnumberlock.unlock(); // CreateBasePacket takes this lock\n"
    "\t\t\t\tstd::unique_ptr<TCP_Packet> again = CreateBasePacket(data);\n"
    "\t\t\t\tagain->sequenceNumber = seq;\n"
    "\t\t\t\tagain->SetACK(true);\n"
    "\t\t\t\tagain->SetPSH(true);\n"
    "\t\t\t\tConsole.WriteLn(\"[TCP-RETX] port=%d seq=%u len=%d\", static_cast<int>(destPort), seq, len);\n"
    "\t\t\t\treturn ReceivedPayload{destIP, std::move(again)};\n"
    "\t\t\t}\n"
    "\t\t}\n\n"
    "\t\tif (ShouldWaitForAck())\n")
print("Patched DEV9 TCP retransmission")
