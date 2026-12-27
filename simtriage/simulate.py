"""Build the design with a set of changes and run tests on it with Icarus Verilog."""
import hashlib
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RTL = Path(__file__).resolve().parent.parent / "rtl"
FILES = ["fifo.v", "arbiter.v", "raster.v", "blend.v", "gpu.v", "tb.v"]
TESTS = ["random", "small", "burst", "solid", "slow", "overlap"]


class ChangeDoesNotApply(Exception):
    pass


def sources(changes):
    """The text of every file with the changes applied in order."""
    text = {f: (RTL / f).read_text() for f in FILES}
    for c in changes:
        if text[c.file].count(c.old) != 1:
            raise ChangeDoesNotApply(c.id)
        text[c.file] = text[c.file].replace(c.old, c.new)
    return text


class Farm:
    """Runs simulations and counts them. A result is kept, so nothing runs twice."""

    def __init__(self, workers=os.cpu_count()):
        self.dir = Path(tempfile.mkdtemp(prefix="simtriage-"))
        self.pool = ThreadPoolExecutor(workers)
        self.built = {}
        self.logs = {}
        self.sims = 0

    def build(self, changes):
        text = sources(changes)
        key = hashlib.sha256("".join(text.values()).encode()).hexdigest()[:16]
        if key not in self.built:
            folder = self.dir / key
            folder.mkdir()
            for name, body in text.items():
                (folder / name).write_text(body)
            subprocess.run(["iverilog", "-g2012", "-o", "sim", *FILES], cwd=folder,
                           check=True, capture_output=True)
            self.built[key] = folder / "sim"
        return key

    def _simulate(self, job):
        key, test, seed = job
        out = subprocess.run(["vvp", "-n", self.built[key], f"+TEST={test}", f"+SEED={seed}"],
                             capture_output=True, text=True, timeout=60)
        return out.stdout

    def run(self, changes, jobs):
        """Logs for a list of (test, seed) on one version of the design."""
        key = self.build(changes)
        wanted = [(key, t, s) for t, s in jobs]
        new = [j for j in dict.fromkeys(wanted) if j not in self.logs]
        for job, log in zip(new, self.pool.map(self._simulate, new)):
            self.logs[job] = log
        self.sims += len(new)
        return [self.logs[j] for j in wanted]

    def fails(self, changes, jobs):
        return ["\nPASS " not in log for log in self.run(changes, jobs)]
