#!/usr/bin/env python3
"""Accept an ACK that lands anywhere in recently sent data, not only on a remembered segment boundary."""
from pathlib import Path

p = Path("src/pcsx2/DEV9/Sessions/TCP_Session/TCP_Session_Out.cpp")
code = p.read_text(encoding="utf-8")
old = "if (std::find(oldSeqNums.begin(), oldSeqNums.end(), tcp->acknowledgementNumber) == oldSeqNums.end())"
new = "if (oldSeqNums.empty() || static_cast<u32>(seqNum - tcp->acknowledgementNumber) > static_cast<u32>(seqNum - oldSeqNums.front()))"
if code.count(old) != 1:
    raise SystemExit(f"{p}: expected exactly one old-ACK check, found {code.count(old)}")
p.write_text(code.replace(old, new), encoding="utf-8")
print("Patched DEV9 TCP ACK check")
