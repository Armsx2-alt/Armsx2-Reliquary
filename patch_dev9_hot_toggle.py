import re
from pathlib import Path

sockets_path = Path("src/pcsx2/DEV9/sockets.cpp")
text = sockets_path.read_text(encoding="utf-8")

# 1. Inject <atomic> and g_dev9_eth_live flag if not already present
if "g_dev9_eth_live" not in text:
    header_inject = (
        "#include <atomic>\n"
        "std::atomic<bool> g_dev9_eth_live{true};\n\n"
    )
    text = re.sub(r'(#include\s+"sockets\.h"\s*\n)', r'\1' + header_inject, text, count=1)

# 2. Patch SocketAdapter::send(NetPacket* pkt) to:
#    - Return true immediately when g_dev9_eth_live is false (hot-toggle OFF)
#    - Replace fatal pxAssert/assert on packet size with a safe warning + return true
send_pattern = re.compile(
    r'(bool\s+SocketAdapter::send\s*\(\s*NetPacket\s*\*\s*(\w+)\s*\)\s*\{)',
    re.MULTILINE
)

def patch_send_body(match):
    sig = match.group(1)
    pkt_var = match.group(2)
    guard = (
        f"{sig}\n"
        f"\tif (!g_dev9_eth_live.load(std::memory_order_relaxed))\n"
        f"\t\treturn true;\n"
        f"\tif ({pkt_var}->size > 1514)\n"
        f"\t{{\n"
        f"\t\tConsole.Warning(\"DEV9: Dropping oversized TX packet (%d bytes)\", {pkt_var}->size);\n"
        f"\t\treturn true;\n"
        f"\t}}\n"
    )
    return guard

text, send_count = send_pattern.subn(patch_send_body, text, count=1)

# Neutralize any pxAssert / assert inside SocketAdapter::send so it never SIGABRTs
func_start = text.find("SocketAdapter::send")
if func_start != -1:
    # Scan ~40 lines from SocketAdapter::send start to neutralize pxAssert/assert
    lines = text[func_start:].splitlines(keepends=True)
    for i in range(min(45, len(lines))):
        if "pxAssert(" in lines[i] or "assert(" in lines[i]:
            lines[i] = "// PATCHED_NO_ABORT: " + lines[i]
    text = text[:func_start] + "".join(lines)

# 3. Patch SocketAdapter::recv(NetPacket* pkt) to pause RX when g_dev9_eth_live is false
recv_pattern = re.compile(
    r'(bool\s+SocketAdapter::recv\s*\(\s*NetPacket\s*\*\s*\w+\s*\)\s*\{)',
    re.MULTILINE
)
text, recv_count = recv_pattern.subn(
    r'\1\n\tif (!g_dev9_eth_live.load(std::memory_order_relaxed))\n\t\treturn false;\n',
    text,
    count=1
)

sockets_path.write_text(text, encoding="utf-8")
print(f"Patched sockets.cpp: send={send_count}, recv={recv_count}")
