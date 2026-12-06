#!/usr/bin/env python3
"""Rebuild the hidden ELF from the challenge MP4.

The trailing MP4 `free` box contains a verse, then 128 hex chars encoding the
64-byte ELF64 header, then the rest of the ELF program data. Overwriting the
first 64 bytes of the MP4 with that header produces a working x86-64 ELF.
"""
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} input.mp4 output.elf")
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    data = bytearray(src.read_bytes())
    pos = data.find(b"7f454c46")
    if pos == -1:
        raise SystemExit("ELF hex header not found")
    header = bytes.fromhex(data[pos : pos + 128].decode("ascii"))
    if len(header) != 64 or header[:4] != b"\x7fELF":
        raise SystemExit("unexpected ELF header")
    data[:64] = header
    dst.write_bytes(data)
    dst.chmod(0o755)
    print(f"wrote {dst} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
