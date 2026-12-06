#!/usr/bin/env python3
"""Minimal Unicorn emulator for the challenge ELF on macOS.

The ELF is a static x86-64 Linux binary that only uses a handful of raw
syscalls. This runner maps the PT_LOAD segment, emulates those syscalls, and
saves each stdout write as a terminal frame for render_ansi.py.

Requires: pip install unicorn
Usage: python3 emulate_yeti.py yeti.elf [input] [max_insns] [out_limit] [frames_dir]
"""
import sys
import time
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX, UC_X86_REG_RIP, UC_X86_REG_RSP

BIN = sys.argv[1] if len(sys.argv) > 1 else "yeti.elf"
INPUT = (sys.argv[2] if len(sys.argv) > 2 else "q").encode()
MAX_INSNS = int(sys.argv[3]) if len(sys.argv) > 3 else 4_000_000
OUT_LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 5_000_000
FRAMES = Path(sys.argv[5] if len(sys.argv) > 5 else "frames")
FRAMES.mkdir(exist_ok=True)

BASE = 0x400000
STACK_BASE = 0x7FFFFF000000
STACK_SIZE = 0x200000
ENTRY = 0xD63E16
SYSCALL_ADDRS = {0xD63E2C, 0xD63E51, 0xD641BF, 0xD641FA, 0xD64AAD, 0xD64ADD, 0xD64AF1, 0xD64D17}

data = Path(BIN).read_bytes()
mu = Uc(UC_ARCH_X86, UC_MODE_64)
mu.mem_map(BASE, (len(data) + 0xFFF) & ~0xFFF)
mu.mem_write(BASE, data)
mu.mem_map(STACK_BASE, STACK_SIZE)
mu.reg_write(UC_X86_REG_RSP, STACK_BASE + STACK_SIZE - 0x1000)
mu.reg_write(UC_X86_REG_RIP, ENTRY)

input_pos = 0
output = bytearray()
write_count = 0
insns = 0
syscalls = {}
start = time.time()


def do_syscall(addr):
    global input_pos, write_count
    rax = mu.reg_read(UC_X86_REG_RAX)
    rdi = mu.reg_read(UC_X86_REG_RDI)
    rsi = mu.reg_read(UC_X86_REG_RSI)
    rdx = mu.reg_read(UC_X86_REG_RDX)
    syscalls[rax] = syscalls.get(rax, 0) + 1
    ret = 0
    if rax == 0:  # read
        n = min(rdx, len(INPUT) - input_pos)
        if n:
            mu.mem_write(rsi, INPUT[input_pos : input_pos + n])
            input_pos += n
        ret = n
    elif rax == 1:  # write
        buf = bytes(mu.mem_read(rsi, rdx))
        output.extend(buf)
        write_count += 1
        (FRAMES / f"frame_{write_count:03d}.bin").write_bytes(buf)
        ret = rdx
    elif rax in (16, 35):  # ioctl / nanosleep
        ret = 0
    elif rax == 60:  # exit
        mu.emu_stop()
        return
    else:
        print(f"unknown syscall {rax} at {addr:#x}", file=sys.stderr)
        ret = 0
    mu.reg_write(UC_X86_REG_RAX, ret & 0xFFFFFFFFFFFFFFFF)
    mu.reg_write(UC_X86_REG_RIP, addr + 2)


def hook_code(mu, addr, size, user):
    global insns
    insns += 1
    if addr in SYSCALL_ADDRS:
        do_syscall(addr)
        return
    if insns > MAX_INSNS or len(output) > OUT_LIMIT or time.time() - start > 120:
        print(f"stopping insns={insns} output={len(output)}", file=sys.stderr)
        mu.emu_stop()


def hook_invalid(mu, access, addr, size, value, user):
    print(f"invalid access={access} addr={addr:#x} rip={mu.reg_read(UC_X86_REG_RIP):#x}", file=sys.stderr)
    return False


mu.hook_add(UC_HOOK_CODE, hook_code)
mu.hook_add(UC_HOOK_MEM_INVALID, hook_invalid)
try:
    mu.emu_start(ENTRY, 0, count=MAX_INSNS)
except Exception as e:
    print(f"emu error: {e} rip={mu.reg_read(UC_X86_REG_RIP):#x}", file=sys.stderr)

sys.stdout.buffer.write(bytes(output))
print(f"\nframes={write_count} insns={insns} input_used={input_pos} syscalls={syscalls}", file=sys.stderr)
