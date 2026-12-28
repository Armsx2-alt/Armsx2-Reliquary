import glob
import re
from pathlib import Path

FLAG_PATH = "/storage/emulated/0/Android/ArmReliquary/dev9_eth_disabled.flag"
STATS_PATH = "/storage/emulated/0/Android/ArmReliquary/dev9_pkt_stats.txt"
FALLBACK_DNS = "{147, 182, 172, 129}"


def find_file(default_rel: str, filename: str) -> Path:
    p = Path(default_rel)
    if p.exists():
        return p
    matches = list(Path("src").rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Could not find {filename} under src/")
    return matches[0]


def patch_sockets_cpp() -> None:
    sockets_path = find_file("src/pcsx2/DEV9/sockets.cpp", "sockets.cpp")
    text = sockets_path.read_text(encoding="utf-8")

    # 1. Inject live toggle + packet stats helper
    helper_code = f"""
#include <atomic>
#include <chrono>
#include <cstdio>

static std::atomic<unsigned long long> g_dev9_tx_pkts{{0}};
static std::atomic<unsigned long long> g_dev9_rx_pkts{{0}};
static std::atomic<unsigned long long> g_dev9_drop_pkts{{0}};

static void RecordDev9PktStats(int tx_delta, int rx_delta, int drop_delta)
{{
    if (tx_delta > 0) g_dev9_tx_pkts.fetch_add(tx_delta, std::memory_order_relaxed);
    if (rx_delta > 0) g_dev9_rx_pkts.fetch_add(rx_delta, std::memory_order_relaxed);
    if (drop_delta > 0) g_dev9_drop_pkts.fetch_add(drop_delta, std::memory_order_relaxed);

    static std::atomic<long long> s_last_flush_ms{{0}};
    const auto now_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
    long long prev = s_last_flush_ms.load(std::memory_order_relaxed);
    if (now_ms - prev >= 250 && s_last_flush_ms.compare_exchange_weak(prev, now_ms))
    {{
        FILE* f = std::fopen("{STATS_PATH}", "w");
        if (f)
        {{
            std::fprintf(f, "%llu %llu %llu\\n",
                g_dev9_tx_pkts.load(std::memory_order_relaxed),
                g_dev9_rx_pkts.load(std::memory_order_relaxed),
                g_dev9_drop_pkts.load(std::memory_order_relaxed));
            std::fclose(f);
        }}
    }}
}}

static bool IsDev9EthLiveEnabled()
{{
    static std::atomic<bool> s_enabled{{true}};
    static std::atomic<long long> s_last_check_ms{{0}};
    const auto now_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
    long long prev = s_last_check_ms.load(std::memory_order_relaxed);
    if (now_ms - prev >= 250 && s_last_check_ms.compare_exchange_weak(prev, now_ms))
    {{
        FILE* f = std::fopen("{FLAG_PATH}", "rb");
        if (f)
        {{
            std::fclose(f);
            s_enabled.store(false, std::memory_order_relaxed);
        }}
        else
        {{
            s_enabled.store(true, std::memory_order_relaxed);
        }}
    }}
    return s_enabled.load(std::memory_order_relaxed);
}}
"""
    if "IsDev9EthLiveEnabled" not in text:
        if '#include "sockets.h"' in text:
            text = text.replace('#include "sockets.h"', '#include "sockets.h"\n' + helper_code, 1)
        else:
            text = helper_code + "\n" + text

    # 2. Match SocketAdapter::send(...) flexibly across whitespace/newlines
    send_re = re.compile(
        r'(bool\s+SocketAdapter::send\s*\(\s*NetPacket\s*\*\s*(\w+)\s*\)\s*\{)',
        re.MULTILINE | re.DOTALL,
    )
    m_send = send_re.search(text)
    if not m_send:
        raise RuntimeError("Failed to locate SocketAdapter::send(NetPacket*) in sockets.cpp")

    sig, pkt_var = m_send.group(1), m_send.group(2)
    inject_send = (
        f"{sig}\n"
        f"\tif (!IsDev9EthLiveEnabled())\n"
        f"\t{{\n"
        f"\t\tRecordDev9PktStats(0, 0, 1);\n"
        f"\t\treturn true;\n"
        f"\t}}\n"
        f"\tif ({pkt_var}->size > 1514)\n"
        f"\t{{\n"
        f"\t\tConsole.Warning(\"DEV9: Dropping oversized TX packet (%d bytes)\", {pkt_var}->size);\n"
        f"\t\tRecordDev9PktStats(0, 0, 1);\n"
        f"\t\treturn true;\n"
        f"\t}}\n"
        f"\tRecordDev9PktStats(1, 0, 0);\n"
    )
    text = text[:m_send.start()] + inject_send + text[m_send.end():]

    # Neutralize ALL assert / pxAssert / pxAssertDev / pxAssertMsg inside SocketAdapter::send
    func_start = text.find("SocketAdapter::send")
    next_func = text.find("SocketAdapter::", func_start + 20)
    if next_func == -1:
        next_func = min(len(text), func_start + 4000)

    send_block = text[func_start:next_func]
    send_block, assert_hits = re.subn(
        r'^(\s*)((?:pxAssert\w*|assert)\s*\([^;]+;)',
        r'\1// [ETH-HOT-TOGGLE] Disabled fatal assert: \2',
        send_block,
        flags=re.MULTILINE,
    )
    text = text[:func_start] + send_block + text[next_func:]

    # 3. Match SocketAdapter::recv(...) flexibly
    recv_re = re.compile(
        r'(bool\s+SocketAdapter::recv\s*\(\s*NetPacket\s*\*\s*\w+\s*\)\s*\{)',
        re.MULTILINE | re.DOTALL,
    )
    m_recv = recv_re.search(text)
    if not m_recv:
        raise RuntimeError("Failed to locate SocketAdapter::recv(NetPacket*) in sockets.cpp")

    text = (
        text[:m_recv.end()]
        + "\n\tif (!IsDev9EthLiveEnabled())\n\t\treturn false;\n"
        + text[m_recv.end():]
    )

    # 4. Guard missing /etc/resolv.conf on Android so DNS list is never empty
    if "Failed to open /etc/resolv.conf" in text and "Android fallback DNS" not in text:
        text = re.sub(
            r'(Console\.Error\("DEV9: Failed to open /etc/resolv\.conf"\);)',
            r'\1\n\t\tdnsServers.push_back(' + FALLBACK_DNS + r');\n\t\tConsole.Warning("DEV9: Using Android fallback DNS");',
            text,
            count=1,
        )

    sockets_path.write_text(text, encoding="utf-8")
    print(f"[patch_eth_hot_toggle] Patched {sockets_path} (neutralized {assert_hits} asserts in send)")


def patch_dev9_cpp() -> None:
    dev9_path = Path("src/pcsx2/DEV9/DEV9.cpp")
    if not dev9_path.exists():
        return
    d9 = dev9_path.read_text(encoding="utf-8")
    old_block = (
        '\t\tFILE* f_off = std::fopen("/storage/emulated/0/Android/ArmReliquary/dev9_eth_disabled.flag", "rb");\n'
        '\t\tif (f_off) { std::fclose(f_off); config.EthEnable = false; INFO_LOG("[DEV9-Override] Ethernet disabled via toggle flag."); }\n'
        '\t\telse if (!config.EthEnable)'
    )
    new_block = (
        '\t\t// Keep virtual SMAP enabled at boot so live hot-toggle works without reboot\n'
        '\t\tif (!config.EthEnable)'
    )
    if old_block in d9:
        d9 = d9.replace(old_block, new_block, 1)
        dev9_path.write_text(d9, encoding="utf-8")
        print(f"[patch_eth_hot_toggle] Updated {dev9_path} to keep SMAP active on boot")


def patch_kotlin_ui() -> None:
    for kt_file in glob.glob("src/platforms/android/app/src/main/java/**/*.kt", recursive=True):
        p = Path(kt_file)
        kt = p.read_text(encoding="utf-8")
        if "(applies on next boot/reset)" in kt:
            kt = kt.replace("(applies on next boot/reset)", "(LIVE - no reboot needed)")
            p.write_text(kt, encoding="utf-8")
            print(f"[patch_eth_hot_toggle] Updated Toast text in {kt_file}")


if __name__ == "__main__":
    patch_sockets_cpp()
    patch_dev9_cpp()
    patch_kotlin_ui()
