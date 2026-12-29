#!/usr/bin/env python3
"""Put the LOG WINDOW button back in the Tools menu, and trace card commands and TCP stalls."""
from pathlib import Path

def patch(path, old, new):
    p = Path(path)
    code = p.read_text(encoding="utf-8")
    if code.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one match for {old!r}, found {code.count(old)}")
    p.write_text(code.replace(old, new), encoding="utf-8")

# 1. LOG WINDOW pill inside the drawer
patch("src/platforms/android/app/src/main/java/com/armsx2/Main.kt",
      "        itemsBox.addView(mtuBtn, itemLp)\n",
      '''        itemsBox.addView(mtuBtn, itemLp)
        val logBtn = makePill().apply {
            text = "LOG WINDOW"
            setTextColor(0xFFFFFFFF.toInt())
            setOnClickListener {
                startActivity(android.content.Intent(this@Main, LogActivity::class.java).addFlags(
                    android.content.Intent.FLAG_ACTIVITY_NEW_TASK or
                        android.content.Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT or
                        android.content.Intent.FLAG_ACTIVITY_NO_USER_ACTION))
            }
        }
        itemsBox.addView(logBtn, itemLp)
''')

# 2. Every memory card command (repeats of the same one are skipped)
patch("src/pcsx2/SIO/Sio2.cpp",
      "\tmcd = &mcds[port][mtap.GetMemcardSlot()];\n",
      '''\tmcd = &mcds[port][mtap.GetMemcardSlot()];

\tif (!g_Sio2FifoIn.empty())
\t{
\t\tstatic int lastTrace = -1;
\t\tconst int cmd = g_Sio2FifoIn.front();
\t\tconst int sub = g_Sio2FifoIn.size() > 1 ? g_Sio2FifoIn[1] : 0;
\t\tconst int key = (port << 16) | (cmd << 8) | (cmd == 0xF0 || cmd == 0xF1 ? sub : 0);
\t\tif (key != lastTrace)
\t\t\tConsole.WriteLn("[MC-TRACE] port=%d cmd=%02X next=%02X", static_cast<int>(port), cmd, sub);
\t\tlastTrace = key;
\t}
''')

# 3. Every 2 seconds, what each TCP connection is waiting on
IN = "src/pcsx2/DEV9/Sessions/TCP_Session/TCP_Session_In.cpp"
patch(IN, "\t\tif (ShouldWaitForAck())\n",
      '''\t\t{
\t\t\tstatic std::chrono::steady_clock::time_point lastTrace;
\t\t\tconst auto now = std::chrono::steady_clock::now();
\t\t\tif (now - lastTrace > std::chrono::seconds(2))
\t\t\t{
\t\t\t\tlastTrace = now;
\t\t\t\tConsole.WriteLn("[TCP-TRACE] port=%d unacked=%u window=%d mss=%d waitAck=%d",
\t\t\t\t\tstatic_cast<int>(destPort), GetOutstandingSequenceLength(), windowSize.load(),
\t\t\t\t\tstatic_cast<int>(maxSegmentSize), ShouldWaitForAck() ? 1 : 0);
\t\t\t}
\t\t}

\t\tif (ShouldWaitForAck())
''')
p = Path(IN)
p.write_text("#include <chrono>\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
print("Added LOG WINDOW pill and traces")
