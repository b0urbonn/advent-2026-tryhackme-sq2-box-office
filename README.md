# Advent of Cyber 2026 — TryHackMe Side Quest Challenge (Medium)

Writeup for the TryHackMe Advent of Cyber 2026 side-quest challenge: an MP4 that hides a Linux ELF, which in turn hides a terminal Sokoban puzzle.

- **Room/quest:** Side Quest 2 — Box Office
- **Difficulty:** Medium
- **Category:** File forensics / steganography / ELF / terminal puzzle
- **Answer format:** `ABC-DEFGH`
- **Answer:** `BCA-BGHCD`

> Spoiler warning: this contains the full solution path and final code.

## Solve path

| # | Stage | Technique |
|---|-------|-----------|
| 1 | Triage the video | `file`, `ffprobe`, `strings`: normal H.264/AAC MP4, no obvious flag |
| 2 | Map MP4 boxes | Walk top-level boxes; find a second ~7.5 KB `free` box appended after `mdat` |
| 3 | Read hidden note | Verse + 128 hex chars beginning `7f454c46` (`\x7fELF`) |
| 4 | Rebuild ELF | Decode the hex to 64 bytes and overwrite the MP4's first 64 bytes |
| 5 | Static analysis | Audit raw `syscall` sites, decrypt the 76×28 map and rolling-XOR strings |
| 6 | Solve puzzle | Sokoban push-state search over crate positions |
| 7 | Read code | Read the tile row left-to-right, crates covering tile letters |

## 1. Triage

The provided file is an ordinary MP4 container with one H.264 video stream and one AAC audio stream. The audio track is preserved in `assets/box-office-audio.m4a`:

```bash
file Side-quest-day2.mp4
ffprobe -hide_banner Side-quest-day2.mp4
strings -n 6 Side-quest-day2.mp4 | grep -E '[A-Z]{3}-[A-Z]{5}|flag|THM'
```

Nothing useful shows up in the streams or plain strings. The useful data is in the **container structure**, not the video/audio payload.

## 2. MP4 box walk

An MP4 is a sequence of boxes/atoms. Each box starts with a 4-byte size and 4-byte type. A small Python walk over the top-level boxes shows the normal `ftyp`, `moov`, small `free`, large `mdat`, and then one unexpected extra `free` box at the end:

```python
import struct

d = open('Side-quest-day2.mp4', 'rb').read()
off = 0
while off < len(d):
    size, typ = struct.unpack('>I4s', d[off:off + 8])
    print(typ, off, size)
    off += size
```

That trailing `free` box is ignored by players, so the video still plays normally while carrying hidden data.

## 3. Hidden ELF header

Inside the trailing box is a verse followed by hex. The hex begins with:

```text
7f454c46
```

which is `\x7fELF`, the ELF magic. It is exactly 128 hex characters = 64 bytes, the size of an ELF64 header. The verse is the instruction: replace the first 64 bytes of the file with this header.

`solution/extract_elf.py` does this:

```bash
python3 solution/extract_elf.py Side-quest-day2.mp4 yeti.elf
chmod +x yeti.elf
```

The result is a valid **x86-64, statically linked ELF** with no section headers. Its single `PT_LOAD` segment maps the whole file, and both the entry point and program header live inside the appended box — the 9.8 MB of video is just mapped cargo.

## 4. Static analysis

The binary does not use libc. Its syscall sites only use:

- `ioctl` with `TCGETS` / `TCSETS` for raw terminal mode
- `read` / `write` for stdin/stdout
- `nanosleep`
- `exit`

There are no file, network, or exec syscalls, so it is a self-contained terminal game.

### Map decryption

The map getter returns a character from a 76×28 table XORed with a coordinate-derived byte:

```python
def cell(table, x, y):
    key = (11 * x + 29 * y + 55) & 0xff
    return chr(table[y * 76 + x] ^ key)
```

Decrypted, it is a small walled room:

- `#` walls are rendered as background color, not visible glyphs
- `@` player
- lowercase `a b c d` are crates `A B C D`
- uppercase `B C D F G H I J` are letter tiles, with a wall between the first three and last five

### Strings

The UI strings use rolling XOR keys. Decrypted, they explain the controls (`wasd` move, `u/z` undo, `r` reset, `q` quit) and the rule: push crates `A B C D` onto letter tiles so their final positions ascend from left to right.

## 5. Solving the Sokoban puzzle

The room is small enough for exhaustive push search. Useful state representation:

- crates: labeled positions of `A`, `B`, `C`, `D`
- player: canonical reachable cell after computing the player's reachable region with crates fixed

Branch only on legal pushes:

```text
for each crate:
  for each direction:
    if player can reach the push-from cell
       and the destination cell is free floor:
         push crate -> new state
```

Goal:

- every crate is on a letter tile
- `x(A) < x(B) < x(C) < x(D)`

The search explores about **357k states** and finds one valid arrangement. The solution uses **32 crate pushes**.

Final crate positions:

```text
A -> (36, 6)
B -> (38, 6)
C -> (41, 6)
D -> (42, 6)
```

## 6. Reading the code

Read the tile row left to right. Where a crate sits, write the crate's letter; elsewhere write the tile's letter. The wall becomes the hyphen.

```text
tiles:  B  C  D  |  F  G  H  I  J
board:  B  C  A  |  B  G  H  C  D
code:   BCA-BGHCD
```

Verification: replaying the generated WASD sequence in the emulator leaves the tile row displaying `BCA BGHCD`, with the brown crates covering the `A`, `B`, `C`, `D` positions.

## Final answer

```text
BCA-BGHCD
```

## Files

- `assets/box-office-audio.m4a` — audio track extracted from the challenge MP4
- `solution/extract_elf.py` — find the hex ELF header in the MP4 and rebuild the executable
- `solution/solve_sokoban.py` — decrypt the map and solve the push puzzle
- `solution/emulate_yeti.py` — optional Unicorn-based x86-64 syscall emulator for running the ELF on macOS
- `solution/render_ansi.py` — minimal ANSI renderer for captured terminal frames
- `solution/keys.txt` — WASD key sequence for the solved state
