"""Replay a failing test with waves on and return the signals near its first error."""
import subprocess

SIGNALS = ["clk", "cmd_wr", "cmd_full", "take", "take_id", "wb_valid", "wb_addr", "wb_data",
           "idle", "tri_count", "pix_count"]


def parse_vcd(text):
    """{signal: [(time in ps, value)]} for the signals we show."""
    names, out, now = {}, {s: [] for s in SIGNALS}, 0
    for line in text.splitlines():
        if line.startswith("$var"):
            part = line.split()
            if part[4] in out and part[3] not in names:
                names[part[3]] = part[4]
        elif line.startswith("#"):
            now = int(line[1:])
        elif line and line[0] in "01xz" and line[1:] in names:
            out[names[line[1:]]].append((now, line[0]))
        elif line.startswith("b"):
            bits, code = line[1:].split()
            if code in names:
                value = "x" if set(bits) - {"0", "1"} else str(int(bits, 2))
                out[names[code]].append((now, value))
    return out


def window(farm, changes, test, seed, error_at, before=12, after=6, clock=10_000):
    key = farm.build(changes)
    folder = farm.dir / key
    subprocess.run(["vvp", "-n", "sim", f"+TEST={test}", f"+SEED={seed}", "+WAVE"],
                   cwd=folder, capture_output=True, timeout=60)
    signals = parse_vcd((folder / "wave.vcd").read_text())
    start, end = max(0, error_at - before * clock), error_at + after * clock
    cut = []
    for name in SIGNALS:
        value, points = "x", []
        for t, v in signals[name]:
            if t <= start:
                value = v
            elif t <= end:
                points.append([t, v])
        cut.append({"name": name, "points": [[start, value]] + points})
    return {"start": start, "end": end, "error_at": error_at, "signals": cut}
