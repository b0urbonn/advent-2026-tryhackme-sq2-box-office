#!/usr/bin/env python3
"""Solve the hidden Sokoban puzzle in the reconstructed ELF.

Usage:
    python3 solve_sokoban.py /path/to/yeti.elf

The script decodes the 76x28 map table, searches push-states, prints the
final code and the WASD key sequence that reaches it.
"""
import struct
import sys
from collections import deque
from pathlib import Path

MAP_VA = 0xD65176
W, H = 76, 28
TILE_ORDER = [(34, 6), (35, 6), (36, 6), (38, 6), (39, 6), (40, 6), (41, 6), (42, 6)]
LABELS = ["A", "B", "C", "D"]
DIRS = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}


def load_map(path: Path):
    data = path.read_bytes()
    e_phoff = struct.unpack("<Q", data[32:40])[0]
    p_type, p_flags, p_offset, p_vaddr = struct.unpack("<IIQQ", data[e_phoff : e_phoff + 24])
    off = MAP_VA - p_vaddr + p_offset
    tab = data[off : off + W * H]
    return [[chr(tab[y * W + x] ^ ((11 * x + 29 * y + 55) & 0xFF)) for x in range(W)] for y in range(H)]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} yeti.elf")
    grid = load_map(Path(sys.argv[1]))
    wall = [[grid[y][x] == "#" for x in range(W)] for y in range(H)]

    crate_start = {}
    player = None
    for y in range(H):
        for x in range(W):
            ch = grid[y][x]
            if "a" <= ch <= "d":
                crate_start[ch.upper()] = (x, y)
            elif ch == "@":
                player = (x, y)

    tile_label = {pos: grid[pos[1]][pos[0]] for pos in TILE_ORDER}
    start_crates = tuple(crate_start[label] for label in LABELS)

    def inside(x, y):
        return 0 <= x < W and 0 <= y < H

    def reachable(start, crates):
        crate_set = set(crates)
        seen = {start}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for dx, dy in DIRS.values():
                n = (x + dx, y + dy)
                if inside(*n) and not wall[n[1]][n[0]] and n not in crate_set and n not in seen:
                    seen.add(n)
                    q.append(n)
        return seen

    def canon(start, crates):
        return min(reachable(start, crates))

    def legal_pushes(state):
        crates, player_pos = state
        crate_set = set(crates)
        reach = reachable(player_pos, crates)
        for i, pos in enumerate(crates):
            for name, (dx, dy) in DIRS.items():
                stand = (pos[0] - dx, pos[1] - dy)
                target = (pos[0] + dx, pos[1] + dy)
                if stand in reach and inside(*target) and not wall[target[1]][target[0]] and target not in crate_set:
                    new_crates = list(crates)
                    new_crates[i] = target
                    new_crates = tuple(new_crates)
                    yield (new_crates, canon(pos, new_crates)), (i, name, pos, target)

    def is_goal(crates):
        if not all(pos in tile_label for pos in crates):
            return False
        xs = [crates[i][0] for i in range(len(LABELS))]
        return xs == sorted(xs) and len(set(xs)) == len(xs)

    def code_for(crates):
        occupied = {pos: LABELS[i] for i, pos in enumerate(crates)}
        parts = []
        for idx, pos in enumerate(TILE_ORDER):
            if idx == 3:
                parts.append("-")
            parts.append(occupied.get(pos, tile_label[pos]))
        return "".join(parts)

    start = (start_crates, canon(player, start_crates))
    q = deque([start])
    parent = {start: None}
    parent_move = {}
    goal = None
    expanded = 0

    while q:
        state = q.popleft()
        expanded += 1
        crates, _ = state
        if is_goal(crates):
            goal = state
            break
        for new_state, move in legal_pushes(state):
            if new_state not in parent:
                parent[new_state] = state
                parent_move[new_state] = move
                q.append(new_state)

    if goal is None:
        raise SystemExit("no solution found")

    pushes = []
    state = goal
    while parent[state] is not None:
        pushes.append(parent_move[state])
        state = parent[state]
    pushes.reverse()

    def path_between(start_pos, crates, target):
        crate_set = set(crates)
        prev = {start_pos: None}
        q = deque([start_pos])
        while q:
            cur = q.popleft()
            if cur == target:
                break
            for name, (dx, dy) in DIRS.items():
                nxt = (cur[0] + dx, cur[1] + dy)
                if inside(*nxt) and not wall[nxt[1]][nxt[0]] and nxt not in crate_set and nxt not in prev:
                    prev[nxt] = (cur, name)
                    q.append(nxt)
        if target != start_pos and target not in prev:
            return None
        out = []
        cur = target
        while prev[cur] is not None:
            cur, name = prev[cur]
            out.append(name)
        return "".join(reversed(out))

    crates = list(start_crates)
    player_pos = player
    keys = []
    for _idx, name, old_pos, target in pushes:
        stand = (old_pos[0] - DIRS[name][0], old_pos[1] - DIRS[name][1])
        path = path_between(player_pos, crates, stand)
        if path is None:
            raise SystemExit(f"could not path to {stand}")
        for key in path:
            dx, dy = DIRS[key]
            player_pos = (player_pos[0] + dx, player_pos[1] + dy)
        crate_idx = crates.index(old_pos)
        crates[crate_idx] = target
        player_pos = old_pos
        keys.append(path + name)

    print(f"states={len(parent)} pushes={len(pushes)}")
    print(f"final_crates={goal[0]}")
    print(f"code={code_for(goal[0])}")
    print(f"keys={''.join(keys)}")


if __name__ == "__main__":
    main()
