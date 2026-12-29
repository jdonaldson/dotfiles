#!/usr/bin/env python3
"""Layered memory braille meter for the tmux status bar.

Renders RAM as a stacked horizontal composition bar (WIDTH braille chars =
WIDTH*2 columns, filling left->right, bottom-up within a column). Layers in
fill order, each with its own color:

  wired      #e69875  kernel, unpageable
  app        #a7c080  anonymous - purgeable (Activity Monitor "App Memory")
  compressed #d699b6  compressor pool - grows under pressure
  cached     #7fbbb3  file-backed + purgeable - reclaimable, not pressure

Free space keeps the same 1-dot baseline floor as the idle CPU cores so the
strip never reads as broken. A tmux char takes one color, so each char goes
to the majority owner of its lit dots - color-area tracks actual layer size,
which means wired/compressed are invisible while small and surface only once
they grow to ~half a char (~4GB): purple showing up IS the pressure signal.
Swap gets a separate block char after the bar, only when swap-used crosses
256M (height/heat scale with usage) - absent swap costs zero width.

Reads vm_stat + sysctl; no psutil needed. Emits tmux #[fg=...] escapes; set
MEM_METER_NOCOLOR=1 for plain output, MEM_METER_WIDTH to resize (default 6).

  python3 ~/.claude/popups/mem_meter.py
"""
import os
import re
import subprocess
import sys

DOT = {0: [0x40, 0x04, 0x02, 0x01], 1: [0x80, 0x20, 0x10, 0x08]}  # col%2 -> bottom->top
WIDTH = int(os.environ.get("MEM_METER_WIDTH", "6"))
NCOLOR = bool(os.environ.get("MEM_METER_NOCOLOR"))

LAYERS = [  # (key, color) in fill order
    ("wired", "#e69875"),
    ("app", "#a7c080"),
    ("compressed", "#d699b6"),
    ("cached", "#7fbbb3"),
]
FLOOR_FG = "#4f5b58"
SWAP_RAMP = [(1024, "#dbbc7f"), (2560, "#e69875"), (1 << 30, "#e67e80")]  # MB -> color


def colored(text, fg):
    return text if NCOLOR else f"#[fg={fg}]{text}"


def layer_bytes():
    """Layer sizes in bytes from vm_stat, plus hw.memsize total."""
    total = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True))
    out = subprocess.check_output(["vm_stat"], text=True)
    m = re.search(r"page size of (\d+)", out)
    ps = int(m.group(1)) if m else 16384
    pages = {m.group(1): int(m.group(2)) for m in re.finditer(r"^\"?([^:\"]+)\"?:\s+(\d+)\.", out, re.M)}
    anon = pages.get("Anonymous pages", 0)
    purgeable = pages.get("Pages purgeable", 0)
    sizes = {
        "wired": pages.get("Pages wired down", 0) * ps,
        "app": max(0, anon - purgeable) * ps,
        "compressed": pages.get("Pages occupied by compressor", 0) * ps,
        "cached": (pages.get("File-backed pages", 0) + purgeable) * ps,
    }
    return sizes, total


def swap_used_mb():
    try:
        out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
        m = re.search(r"used = ([\d.]+)M", out)
        return float(m.group(1)) if m else 0.0
    except Exception:
        return 0.0


def dot_counts(sizes, total, total_dots):
    """Largest-remainder rounding of layer fractions onto the dot grid."""
    raw = [sizes[k] / total * total_dots for k, _ in LAYERS]
    counts = [int(r) for r in raw]
    spare = min(total_dots - sum(counts), total_dots)
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - counts[i], reverse=True):
        if spare <= 0:
            break
        if raw[i] - counts[i] > 0:
            counts[i] += 1
            spare -= 1
    return counts


def render_bar(counts):
    """Stacked fill: cell c -> column c//4, row c%4 (bottom-up).

    Char color = majority owner of its lit dots, so color-area tracks actual
    layer size (within half a char at boundaries). Small layers (wired,
    compressed) stay invisible until they own ~half a char - by design:
    purple appearing at all means the compressor has grown into real
    pressure, not that 2GB happened to align with a boundary."""
    cells = []  # layer index per lit cell, in fill order
    for li, n in enumerate(counts):
        cells.extend([li] * n)
    out = ""
    for ch in range(WIDTH):
        bits, owner = 0, [0] * len(LAYERS)
        for side in (0, 1):
            col = ch * 2 + side
            lit = 0
            for row in range(4):
                c = col * 4 + row
                if c < len(cells):
                    bits |= DOT[side][row]
                    owner[cells[c]] += 1
                    lit += 1
            if lit == 0:  # free column: baseline floor dot
                bits |= DOT[side][0]
        if any(owner):
            fg = LAYERS[max(range(len(owner)), key=owner.__getitem__)][1]
        else:
            fg = FLOOR_FG
        out += colored(chr(0x2800 + bits), fg)
    return out


def render_swap(used_mb):
    if used_mb < 256:
        return ""
    h = 1 + sum(used_mb >= t for t in (1024, 2560, 5120))
    bits = sum(DOT[0][i] | DOT[1][i] for i in range(h))
    fg = next(c for t, c in SWAP_RAMP if used_mb < t)
    return colored("·", FLOOR_FG) + colored(chr(0x2800 + bits), fg)


def main():
    sizes, total = layer_bytes()
    counts = dot_counts(sizes, total, WIDTH * 8)
    sys.stdout.write(render_bar(counts) + render_swap(swap_used_mb()))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
