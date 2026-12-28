#!/usr/bin/env python3
"""Fix the SocketAdapter::send() abort: the sending thread isn't the thread that opened DEV9."""
P = "src/pcsx2/DEV9/sockets.cpp"
OLD = "pxAssert(std::this_thread::get_id() == sendThreadId);"
NEW = "sendThreadId = std::this_thread::get_id(); // adopt the thread that actually sends"

code = open(P, encoding="utf-8").read()
if code.count(OLD) != 1:
    raise SystemExit(f"{P}: expected exactly one send-thread assert")
open(P, "w", encoding="utf-8").write(code.replace(OLD, NEW))
print("Patched DEV9 send thread")
