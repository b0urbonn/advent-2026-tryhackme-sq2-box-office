#!/usr/bin/env python3
"""Render a captured ANSI terminal frame as plain text.

Usage: python3 render_ansi.py frame_003.bin
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "frames/frame_003.bin"
data = open(path, "rb").read().decode("utf-8", "ignore")
cut = data.find("\x1b[?7h")
if cut != -1:
    data = data[:cut]

W, H = 80, 32
grid = [[" "] * W for _ in range(H)]
r = c = 0
saved = (0, 0)
i = 0
while i < len(data):
    ch = data[i]
    if ch == "\x1b" and i + 1 < len(data) and data[i + 1] == "[":
        j = i + 2
        while j < len(data) and not ("@" <= data[j] <= "~"):
            j += 1
        if j >= len(data):
            break
        params, final = data[i + 2 : j], data[j]
        nums = []
        for p in params.split(";") if params else []:
            try:
                nums.append(int(p) if p else 0)
            except ValueError:
                nums.append(0)
        if final in "Hf":
            r = (nums[0] - 1) if len(nums) > 0 and nums[0] else 0
            c = (nums[1] - 1) if len(nums) > 1 and nums[1] else 0
        elif final == "A":
            r = max(0, r - (nums[0] if nums else 1))
        elif final == "B":
            r = min(H - 1, r + (nums[0] if nums else 1))
        elif final == "C":
            c = min(W - 1, c + (nums[0] if nums else 1))
        elif final == "D":
            c = max(0, c - (nums[0] if nums else 1))
        elif final == "J":
            if not nums or nums[0] == 2:
                grid = [[" "] * W for _ in range(H)]
            elif nums[0] == 0:
                for cc in range(c, W):
                    grid[r][cc] = " "
                for rr in range(r + 1, H):
                    grid[rr] = [" "] * W
        elif final == "K":
            for cc in range(c, W):
                grid[r][cc] = " "
        elif final == "s":
            saved = (r, c)
        elif final == "u":
            r, c = saved
        i = j + 1
        continue
    if ch == "\x1b":
        i += 2
        continue
    if ch == "\n":
        r = min(H - 1, r + 1)
        c = 0
    elif ch == "\r":
        c = 0
    elif ch == "\x08":
        c = max(0, c - 1)
    else:
        if 0 <= r < H and 0 <= c < W:
            grid[r][c] = ch
        c += 1
        if c >= W:
            c = W - 1
    i += 1

for y, row in enumerate(grid, 1):
    print(f"{y:02d} " + "".join(row).rstrip())
