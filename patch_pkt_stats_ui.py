import glob
import re
from pathlib import Path

STATS_PATH = "/storage/emulated/0/Android/ArmReliquary/dev9_pkt_stats.txt"


def find_sockets_cpp() -> Path:
    p = Path("src/pcsx2/DEV9/sockets.cpp")
    if p.exists():
        return p
    matches = list(Path("src").rglob("sockets.cpp"))
    if not matches:
        raise FileNotFoundError("Could not find DEV9/sockets.cpp")
    return matches[0]


def patch_cpp_counters() -> None:
    sockets_path = find_sockets_cpp()
    text = sockets_path.read_text(encoding="utf-8")

    if "RecordDev9PktStats" in text:
        print("[patch_pkt_stats_ui] C++ counters already present")
        return

    stats_helper = f"""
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
"""
    if '#include "sockets.h"' in text:
        text = text.replace('#include "sockets.h"', '#include "sockets.h"\n' + stats_helper, 1)
    else:
        text = stats_helper + "\n" + text

    # Count dropped TX packets when Ethernet is toggled OFF or packet > 1514
    text = text.replace(
        "if (!IsDev9EthLiveEnabled())\n\t\treturn true;",
        "if (!IsDev9EthLiveEnabled())\n\t{\n\t\tRecordDev9PktStats(0, 0, 1);\n\t\treturn true;\n\t}",
        1,
    )
    text = text.replace(
        'Console.Warning("DEV9: Dropping oversized TX packet (%d bytes)", pkt->size);\n\t\treturn true;',
        'Console.Warning("DEV9: Dropping oversized TX packet (%d bytes)", pkt->size);\n\t\tRecordDev9PktStats(0, 0, 1);\n\t\treturn true;',
        1,
    )

    # Count successful TX packets inside SocketAdapter::send
    send_pos = text.find("SocketAdapter::send")
    recv_pos = text.find("SocketAdapter::recv")
    if send_pos != -1 and recv_pos != -1 and recv_pos > send_pos:
        send_body = text[send_pos:recv_pos]
        # Increment TX right before final return true;
        idx = send_body.rfind("return true;")
        if idx != -1:
            send_body = send_body[:idx] + "RecordDev9PktStats(1, 0, 0);\n\t" + send_body[idx:]
            text = text[:send_pos] + send_body + text[recv_pos:]

    # Count successful RX packets inside SocketAdapter::recv
    recv_pos = text.find("SocketAdapter::recv")
    if recv_pos != -1:
        recv_tail = text[recv_pos:recv_pos + 2500]
        idx = recv_tail.find("return true;")
        if idx != -1:
            recv_tail = recv_tail[:idx] + "RecordDev9PktStats(0, 1, 0);\n\t\t" + recv_tail[idx:]
            text = text[:recv_pos] + recv_tail + text[recv_pos + 2500:]

    sockets_path.write_text(text, encoding="utf-8")
    print(f"[patch_pkt_stats_ui] Instrumented TX/RX/DROP counters in {sockets_path}")


def patch_android_overlay() -> None:
    kt_candidates = glob.glob("src/platforms/android/app/src/main/java/**/MainActivity*.kt", recursive=True)
    if not kt_candidates:
        print("[patch_pkt_stats_ui] Warning: MainActivity*.kt not found")
        return

    overlay_helper = f"""
    // [DEV9-PKT-STATS-UI] Live TX / RX / DROP packet counter overlay
    private fun attachDev9PacketStatsOverlay(rootLayout: android.view.ViewGroup) {{
        if (rootLayout.findViewWithTag<android.view.View>("dev9_pkt_stats_tv") != null) return
        val tv = android.widget.TextView(this).apply {{
            tag = "dev9_pkt_stats_tv"
            text = "TX: 0  RX: 0  DROP: 0"
            textSize = 11f
            typeface = android.graphics.Typeface.MONOSPACE
            setTextColor(android.graphics.Color.parseColor("#A5F3FC"))
            setBackgroundColor(android.graphics.Color.parseColor("#B30F172A"))
            setPadding(18, 8, 18, 8)
        }}
        val lp = android.widget.FrameLayout.LayoutParams(
            android.widget.FrameLayout.LayoutParams.WRAP_CONTENT,
            android.widget.FrameLayout.LayoutParams.WRAP_CONTENT
        ).apply {{
            gravity = android.view.Gravity.TOP or android.view.Gravity.END
            topMargin = 24
            marginEnd = 24
        }}
        rootLayout.addView(tv, lp)

        val handler = android.os.Handler(android.os.Looper.getMainLooper())
        val statsFile = java.io.File("{STATS_PATH}")
        var lastDrop = 0L
        val pollTask = object : Runnable {{
            override fun run() {{
                try {{
                    if (statsFile.exists()) {{
                        val parts = statsFile.readText().trim().split(Regex("\\\\s+"))
                        if (parts.size >= 3) {{
                            val tx = parts[0].toLongOrNull() ?: 0L
                            val rx = parts[1].toLongOrNull() ?: 0L
                            val drop = parts[2].toLongOrNull() ?: 0L
                            tv.text = "TX: $tx  RX: $rx  DROP: $drop"
                            if (drop > lastDrop) {{
                                tv.setTextColor(android.graphics.Color.parseColor("#FCA5A5"))
                            }} else if (drop > 0L) {{
                                tv.setTextColor(android.graphics.Color.parseColor("#FDE047"))
                            }} else {{
                                tv.setTextColor(android.graphics.Color.parseColor("#A5F3FC"))
                            }}
                            lastDrop = drop
                        }}
                    }}
                }} catch (_: Exception) {{}}
                handler.postDelayed(this, 500L)
            }}
        }}
        handler.postDelayed(pollTask, 500L)
    }}
"""

    for kt_file in kt_candidates:
        p = Path(kt_file)
        kt = p.read_text(encoding="utf-8")
        if "DEV9 TOOLS" in kt and "attachDev9PacketStatsOverlay" not in kt:
            # Insert helper right before final closing brace of the Activity class
            last_brace = kt.rfind("}")
            if last_brace != -1:
                kt = kt[:last_brace] + overlay_helper + "\n}\n"
                # Hook into onCreate right after setContentView(...)
                kt = re.sub(
                    r'(setContentView\([^\n]+\))',
                    r'\1\n        (findViewById<android.view.ViewGroup>(android.R.id.content))?.let { attachDev9PacketStatsOverlay(it) }',
                    kt,
                    count=1,
                )
                p.write_text(kt, encoding="utf-8")
                print(f"[patch_pkt_stats_ui] Added live packet counter HUD to {kt_file}")
                return


if __name__ == "__main__":
    patch_cpp_counters()
    patch_android_overlay()
