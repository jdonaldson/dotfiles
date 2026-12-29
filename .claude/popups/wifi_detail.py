#!/usr/bin/env python3
"""Wi-Fi detail popup for the tmux status bar: signal, channel, and how crowded each band is.

Reads the caches wifi_refresh.sh writes (at most a minute old). b opens bandwhich,
any other key closes. `--print` prints and exits.
"""
import os
import sys
import termios
import tty

import wifi_meter
import wifi_spectrum

NAMES = ["2.4 GHz, bottom", "2.4 GHz, lower middle", "2.4 GHz, upper middle", "2.4 GHz, top", "5 GHz, ch 36-48", "5 GHz, ch 52-64", "5 GHz, ch 100-144", "5 GHz, ch 149-165"]
RESET = "\x1b[0m"


def paint(text, color):
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"\x1b[38;2;{r};{g};{b}m{text}{RESET}"


def report():
    s = wifi_spectrum
    age, signal, noise = wifi_meter.read_cache()
    counts, ours = s.load()
    if signal == "NA":
        print("\n  Not connected, or no reading yet.\n")
    else:
        snr = int(signal) - int(noise)
        word = "excellent" if snr >= 35 else "good" if snr >= 25 else "fair" if snr >= 15 else "poor"
        print(f"\n  Signal {signal} dBm, noise {noise} dBm: {snr} dB apart, {word}  ({age:.0f} s ago)\n")
    for name, n, mine in zip(NAMES, counts or [], ours or []):
        color = s.GREEN if mine else s.ORG if n >= 5 else s.YEL if n >= 3 else s.GREY
        others = n - mine
        print(f"  {name:22s} {paint('█' * n, color)} {others} other{'' if others == 1 else 's'}{paint('  you are here', s.GREEN) if mine else ''}")


def main():
    report()
    if "--print" in sys.argv:
        return
    print("\n  b: traffic by program (bandwhich, asks for your password)   any other key: close")
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        key = sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    if key == "b":
        os.execvp("sudo", ["sudo", "bandwhich"])


if __name__ == "__main__":
    main()
