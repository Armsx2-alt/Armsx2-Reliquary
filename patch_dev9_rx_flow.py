#!/usr/bin/env python3
"""
patch_dev9_rx_flow.py
Prevents POL-1161 / SMAP 16KB RX ring buffer overruns during large TCP bursts:
  1. Exposes smap_rx_free_bytes() in DEV9/smap.{h,cpp}
  2. Pauses SocketAdapter::recv() when SMAP RX ring free space < 3200 bytes
  3. Caps DEV9 emulated TCP receive window from 16384 -> 8192 bytes across DEV9 TCP files
"""

import os
import re
import sys
from pathlib import Path

def get_search_root() -> Path:
    src = Path.cwd() / "src"
    return src if src.is_dir() else Path.cwd()

def find_file(root: Path, filename_lower: str) -> Path:
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower() == filename_lower and "dev9" in dirpath.lower():
                return Path(dirpath) / fn
    raise FileNotFoundError(f"Could not locate {filename_lower} under {root}/**/DEV9")

def patch_smap(smap_h: Path, smap_cpp: Path) -> None:
    h_txt = smap_h.read_text(encoding="utf-8")
    cpp_txt = smap_cpp.read_text(encoding="utf-8")

    if "smap_rx_free_bytes" in cpp_txt:
        print("[OK] smap.cpp already patched with smap_rx_free_bytes()")
        return

    m = re.search(
        r"SMAP DMA READ START:\s*rd_ptr=%d,\s*wr_ptr=%d[^;]*?([a-zA-Z0-9_.>-]*rd_ptr)\s*,\s*([a-zA-Z0-9_.>-]*wr_ptr)",
        cpp_txt,
        re.DOTALL,
    )
    if m:
        rd_expr, wr_expr = m.group(1).strip(), m.group(2).strip()
    else:
        # This upstream revision stores the RX read pointer in the SMAP register
        # SMAP_R_RXFIFO_RD_PTR; rxfifo_rd_ptr is not a dev9Struct member.
        rd_expr = "dev9Ru32(SMAP_R_RXFIFO_RD_PTR)"
        wr_expr = "dev9.rxfifo_wr_ptr"

    print(f"[INFO] Detected SMAP RX pointers: rd={rd_expr}, wr={wr_expr}")

    if "smap_rx_free_bytes" not in h_txt:
        decl = "\nu32 smap_rx_free_bytes();\n"
        if "#endif" in h_txt:
            idx = h_txt.rfind("#endif")
            h_txt = h_txt[:idx] + decl + "\n" + h_txt[idx:]
        else:
            h_txt += decl
        smap_h.write_text(h_txt, encoding="utf-8")
        print(f"[PATCHED] {smap_h}")

    impl = f"""
u32 smap_rx_free_bytes()
{{
\tconst u32 ring_size = 16384;
\tu32 rd = static_cast<u32>({rd_expr});
\tu32 wr = static_cast<u32>({wr_expr});
\tu32 used = (wr >= rd) ? (wr - rd) : (ring_size - rd + wr);
\tif (used >= ring_size - 4)
\t\treturn 0;
\treturn (ring_size - 4) - used;
}}
"""
    cpp_txt = cpp_txt.rstrip() + "\n" + impl
    smap_cpp.write_text(cpp_txt, encoding="utf-8")
    print(f"[PATCHED] {smap_cpp}")

def patch_sockets(sockets_cpp: Path, smap_h: Path) -> None:
    txt = sockets_cpp.read_text(encoding="utf-8")

    if "smap_rx_free_bytes" in txt:
        print("[OK] sockets.cpp already patched with SMAP RX backpressure")
        return

    rel_smap_h = os.path.relpath(smap_h, sockets_cpp.parent).replace("\\", "/")
    if not re.search(r'#include\s+["<].*smap\.h[">]', txt):
        txt = re.sub(
            r'(#include\s+["<][^">]+[">]\s*\n)',
            rf'\1#include "{rel_smap_h}"\n',
            txt,
            count=1,
        )

    recv_pattern = re.compile(
        r"(bool\s+SocketAdapter::recv\s*\([^)]*\)\s*\{)",
        re.MULTILINE,
    )
    guard = (
        r"\1\n"
        r"\t// Pause host TCP reads when PS2 SMAP 16KB RX ring has < 3200 bytes free\n"
        r"\tif (smap_rx_free_bytes() < 3200)\n"
        r"\t\treturn false;\n"
    )
    new_txt, count = recv_pattern.subn(guard, txt, count=1)
    if count == 0:
        raise RuntimeError("Could not find bool SocketAdapter::recv(...) in sockets.cpp")

    sockets_cpp.write_text(new_txt, encoding="utf-8")
    print(f"[PATCHED] {sockets_cpp}")

def patch_tcp_window(root: Path) -> None:
    total_patched = 0
    for dirpath, _, filenames in os.walk(root):
        if "dev9" not in dirpath.lower():
            continue
        for fn in filenames:
            if not fn.lower().endswith((".cpp", ".h")):
                continue
            if "tcp" not in fn.lower() and "tcp" not in dirpath.lower():
                continue

            fpath = Path(dirpath) / fn
            txt = fpath.read_text(encoding="utf-8", errors="ignore")
            new_txt, c1 = re.subn(
                r"\b(window(?:Size)?\s*(?:=|\()\s*)16384\b",
                r"\g<1>8192",
                txt,
            )
            new_txt, c2 = re.subn(
                r"\b(window(?:Size)?\s*(?:=|\()\s*)0x4000\b",
                r"\g<1>0x2000",
                new_txt,
                flags=re.IGNORECASE,
            )
            if (c1 + c2) > 0:
                fpath.write_text(new_txt, encoding="utf-8")
                total_patched += c1 + c2
                print(f"[PATCHED] {fpath} (updated {c1 + c2} TCP window occurrence(s) -> 8192)")

    if total_patched == 0:
        print("[WARN] No 16384 window constant found in DEV9 TCP files; SMAP RX backpressure will still protect the ring.")

def main() -> None:
    root = get_search_root()
    smap_h = find_file(root, "smap.h")
    smap_cpp = find_file(root, "smap.cpp")
    sockets_cpp = find_file(root, "sockets.cpp")

    patch_smap(smap_h, smap_cpp)
    patch_sockets(sockets_cpp, smap_h)
    patch_tcp_window(root)
    print("[DONE] DEV9 RX flow-control patch applied successfully.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
