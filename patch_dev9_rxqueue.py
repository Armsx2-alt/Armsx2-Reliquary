#!/usr/bin/env python3
"""Queue incoming DEV9 packets while the emulated SMAP is busy, instead of discarding them."""

def patch(path, old, new):
    code = open(path, encoding="utf-8").read()
    if code.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one match for {old!r}")
    open(path, "w", encoding="utf-8").write(code.replace(old, new))

SMAP = "src/pcsx2/DEV9/smap.cpp"
NET = "src/pcsx2/DEV9/net.cpp"

# 1. Only report "can receive" when the next RX descriptor is actually free
patch(SMAP, "\t//Check if there is space on fifo\n",
    "\t//Check that the next RX descriptor has been handed back by the game\n"
    "\tconst smap_bd_t* next_bd = ((const smap_bd_t*)&dev9.dev9R[SMAP_BD_RX_BASE & 0xffff]) + dev9.rxbdi;\n"
    "\tif (!(next_bd->ctrl_stat & SMAP_BD_RX_EMPTY))\n"
    "\t\treturn false;\n\n"
    "\t//Check if there is space on fifo\n")

# 2. Drain the host side into a bounded queue, then feed the PS2 as it frees space
code = open(NET, encoding="utf-8").read()
start = code.index("void NetRxThread()")
end = code.index("void tx_put(")
thread = """void NetRxThread()
{
\tconstexpr size_t MAX_QUEUE_BYTES = 16 * 1024 * 1024;
\tconstexpr size_t MAX_QUEUE_PACKETS = MAX_QUEUE_BYTES / sizeof(NetPacket);
\tstd::deque<NetPacket> queue;
\tNetPacket tmp;
\tbool was_full = false;

\twhile (RxRunning)
\t{
\t\t// Bounded batch so a flood can't starve delivery
\t\tfor (int i = 0; i < 64 && queue.size() < MAX_QUEUE_PACKETS && nif->recv(&tmp); i++)
\t\t\tqueue.push_back(tmp);

\t\tconst bool full = queue.size() >= MAX_QUEUE_PACKETS;
\t\tif (full && !was_full)
\t\t\tConsole.Warning("DEV9: RX queue full, pausing host receive");
\t\twas_full = full;

\t\twhile (!queue.empty())
\t\t{
\t\t\tstd::lock_guard rx_lock(rx_mutex);
\t\t\tif (!rx_fifo_can_rx())
\t\t\t\tbreak;
\t\t\trx_process(&queue.front());
\t\t\tqueue.pop_front();
\t\t}

\t\tusing namespace std::chrono_literals;
\t\tstd::this_thread::sleep_for(1ms);
\t}
}

"""
code = code[:start] + thread + code[end:]
open(NET, "w", encoding="utf-8").write("#include <deque>\n" + code)
print("Patched DEV9 RX queue")
