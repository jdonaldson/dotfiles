#!/usr/bin/env python3
"""Wi-Fi spectrum occupancy for the tmux status bar.

Reads the spectrum cache written by wifi_refresh.sh (CUR|OTH <chan> <band>
<width> per visible AP) and renders one thick braille bar (both columns, same
height) PER BIN, two groups split by a thin dot like the P/E core split:

  2.4GHz (4 bars, ~20MHz each) . 5GHz (4 bars: UNII 36-48, 52-64, 100-144,
  149-165)

Bar height = APs occupying that slice (capped at 4), where an AP occupies
every bin its actual span (center +/- width/2) overlaps by >9MHz - an 80MHz
neighbor is 4 channels wide and should read that way. Empty bins stay blank:
quiet spectrum is the message. One char per bin exists so color can mark
position exactly: YOUR bin is the green bar; others heat by crowding (grey
1-2, yellow 3-4, orange 5+ APs).

No probe of its own: wifi_meter.py already triggers the background refresh.
Emits tmux #[fg] escapes; WIFI_SPECTRUM_NOCOLOR=1 for plain output.
"""
import os
import sys

SPEC = os.path.join(os.environ.get("TMPDIR", "/tmp"), "tmux_wifi_spectrum.dat")
NCOLOR = bool(os.environ.get("WIFI_SPECTRUM_NOCOLOR"))
GREEN, YEL, ORG, GREY, DIM, SEP = "#a7c080", "#dbbc7f", "#e69875", "#859289", "#4f5b58", "#4f5b58"
DOT = {0: [0x40, 0x04, 0x02, 0x01], 1: [0x80, 0x20, 0x10, 0x08]}  # col%2 -> bottom->top

BINS24 = [(2401.0 + i * 20.75, 2401.0 + (i + 1) * 20.75) for i in range(4)]
BINS5 = [(5150, 5250), (5250, 5350), (5470, 5730), (5730, 5850)]  # UNII-1/2A/2C/3


def col(text, fg):
    return text if NCOLOR else f"#[fg={fg}]{text}"


def span(chan, band, width):
    center = (2407 + 5 * chan) if band.startswith("2") else (5000 + 5 * chan)
    return center - width / 2, center + width / 2


def load():
    """Per-bin AP counts + which bins hold the current network."""
    counts, ours = [0] * 8, [False] * 8
    try:
        lines = open(SPEC).read().split("\n")
    except Exception:
        return None, None
    for line in lines:
        parts = line.split()
        if len(parts) != 4:
            continue
        tag, chan, band, width = parts[0], int(parts[1]), parts[2], int(parts[3])
        lo, hi = span(chan, band, width)
        bins = BINS24 if band.startswith("2") else BINS5
        base = 0 if band.startswith("2") else 4
        for i, (blo, bhi) in enumerate(bins):
            if min(hi, bhi) - max(lo, blo) > 9:
                counts[base + i] += 1
                ours[base + i] |= tag == "CUR"
    return counts, ours


def render(counts, ours):
    out = []
    for i in range(8):  # one thick bar per bin: 0-3 = 2.4GHz, 4-7 = 5GHz
        bits = sum(DOT[0][r] | DOT[1][r] for r in range(min(4, counts[i])))
        n = counts[i]
        fg = GREEN if ours[i] else ORG if n >= 5 else YEL if n >= 3 else GREY if n else DIM
        out.append(col(chr(0x2800 + bits), fg))
    return "".join(out[:4]) + col("·", SEP) + "".join(out[4:])


def main():
    counts, ours = load()
    if counts is None:
        sys.stdout.write(col("⠀⠀⠀⠀·⠀⠀⠀⠀", DIM))  # no scan data yet
        return
    sys.stdout.write(render(counts, ours))


if __name__ == "__main__":
    main()
