#!/usr/bin/env python3
"""All tmux status bar meters from one long-running process.

tmux shows the latest line a #() command has printed, so this stays running and
prints a line whenever something changed, instead of tmux starting a process per
meter per second. The meters themselves live in core_meter, wifi_meter and
mem_meter; slack, net and battery are here.

Slow-moving things are read less often (see EVERY). The pace follows
core_meter.adapt_interval: every second in active use, down to 10 s when idle, but
activity is checked every second, so the meters are live again as soon as you are.

Exits when tmux stops reading, or when one of these files changes; tmux then
starts it again on the next refresh. `--once` prints one line and exits.
"""
import os
import subprocess
import sys
import time

import core_meter
import mem_meter
import psutil
import wifi_meter

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [os.path.join(HERE, f"{m}.py") for m in ("status_meters", "core_meter", "mem_meter", "wifi_meter")]
EVERY = {"labels": 1.5, "slack": 5, "mem": 3, "battery": 15, "weather": 60}  # seconds; others on every tick
SLACK, CPU, WIFI, MEM, BATTERY = "\uf198", "\uf2db", "\uf1eb", "\uf233", "\uf240"
PILL, FG, GREY, RED, YELLOW = "#374145", "#d3c6aa", "#859289", "#e67e80", "#dbbc7f"
SEP = "#[fg=#4f5b58]⡇"
HEAT = [(2 << 10, PILL), (32 << 10, "#717e5a"), (256 << 10, "#a7c080"), (1 << 20, YELLOW), (4 << 20, "#e69875")]


def slack():
    """Red with a count when something is unread, grey otherwise. Reads the dock badge."""
    out = subprocess.run(["lsappinfo", "info", "-only", "StatusLabel", "Slack"], capture_output=True, text=True, timeout=2).stdout
    count = out.partition('"label"="')[2].partition('"')[0]
    return f"#[fg={RED}]{SLACK}#[fg={FG}] {count}" if count not in ("", "0") else f"#[fg={GREY}]{SLACK}"


def cpu():
    loads = core_meter.sample()
    if len(loads) != 12:
        return core_meter.render(loads, core_meter.P_IDLE)
    return core_meter.render(loads[:8], core_meter.P_IDLE) + core_meter.colored("·", core_meter.SEP_FG) + core_meter.render(loads[8:], core_meter.E_IDLE)


def wifi():
    """Signal only; the neighbours strip is in the click popup, wifi_detail.py."""
    age, signal, noise = wifi_meter.read_cache()
    wifi_meter.maybe_refresh(age)
    if signal == "NA":
        return wifi_meter.col("⠀", wifi_meter.DIM)
    return wifi_meter.col(wifi_meter.cell(wifi_meter.snr_bars(int(signal) - int(noise))), wifi_meter.FG)


def net(last={}):  # noqa: B006 - remembers the previous counters
    """One cell: top half download, bottom half upload."""
    now, io = time.time(), psutil.net_io_counters(pernic=True)["en0"]
    down, up, then = last.get("en0", (io.bytes_recv, io.bytes_sent, now - 1))
    last["en0"] = io.bytes_recv, io.bytes_sent, now
    heat = lambda b: next((c for top, c in HEAT if b < top), RED)  # noqa: E731
    dt = max(now - then, 0.5)
    return f"#[fg={heat((io.bytes_recv - down) / dt)},bg={heat((io.bytes_sent - up) / dt)}]▀#[fg=#e69875,bg={PILL}]"


def mem():
    sizes, total = mem_meter.layer_bytes()
    return mem_meter.render_bar(mem_meter.dot_counts(sizes, total, mem_meter.WIDTH * 8)) + mem_meter.render_swap(mem_meter.swap_used_mb())


def battery():
    """Nothing on mains power, like the swap meter: showing up is the signal."""
    b = psutil.sensors_battery()
    if b is None or b.power_plugged:
        return ""
    return f" {SEP} #[fg={RED if b.percent <= 20 else YELLOW if b.percent <= 40 else FG}]{BATTERY} {b.percent:.0f}%"


def script(name):
    return subprocess.run(["bash", os.path.join(HERE, name)], capture_output=True, text=True, timeout=5).stdout.strip()


def weather():
    """Only on wide terminals (--wide). weather.sh keeps its own 15 minute cache."""
    return f" #[fg={YELLOW}]{script('weather.sh')} {SEP}" if "--wide" in sys.argv else ""


def labels():
    """Not shown here: refreshes the window labels and status marks the window list reads."""
    return script("update_labels.sh")


def line(kept):
    """The whole meter pill, from the Slack icon to the last separator. kept: name -> (when read, text)."""
    for name, read in (("labels", labels), ("slack", slack), ("cpu", cpu), ("wifi", wifi), ("net", net), ("mem", mem), ("battery", battery), ("weather", weather)):
        if time.monotonic() - kept.get(name, (-1e9,))[0] >= EVERY.get(name, 0):
            try:
                kept[name] = time.monotonic(), read()
            except Exception:  # one broken meter must not blank the bar
                kept[name] = time.monotonic(), kept.get(name, (0, "#[fg=#4f5b58]?"))[1]
    t = {name: text for name, (_, text) in kept.items()}
    return (
        f"#[range=user|slack] {t['slack']} #[norange]{SEP} "
        f"#[range=user|cpu]#[fg=#a7c080]{CPU} {t['cpu']}#[norange] {SEP} "
        f"#[range=user|net]#[fg=#e69875]{WIFI} {t['wifi']} {t['net']}#[norange] {SEP} "
        f"#[range=user|mem]#[fg=#7fbbb3]{MEM} {t['mem']}#[norange]{t['battery']} {SEP}{t['weather']}"
    )


def main():
    born, kept, shown, due = [os.path.getmtime(f) for f in FILES], {}, None, 0.0
    if "--once" in sys.argv:
        core_meter.sample()
        time.sleep(0.5)
        print(line(kept))
        return
    while [os.path.getmtime(f) for f in FILES] == born:
        pace = core_meter.adapt_interval()
        now = time.monotonic()
        if now >= due or now + pace < due:
            due = now + pace - 0.1
            text = line(kept)
            if text != shown:
                print(text, flush=True)
                shown = text
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt, FileNotFoundError):
        os._exit(0)  # tmux went away, or a file is being replaced
