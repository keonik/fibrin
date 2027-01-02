"""Runs the whole Common Crawl benchmark as a list of short units, resuming where it stopped.

Usage: python3 -I bench/cc/run.py OUT_DIR [--limit N]

Build and prepare first (bench/cc/README.md). The rules of the machine it was run on:

- One measured run at a time: a shared lock directory is held while units run.
- Start only with the 1-minute load under 6. Pause when it passes 8, when macOS memory pressure reaches
  2, when a CI job is running here, or when the local model servers are answering a real request.
- No timed unit starts from :53 to :10 (another scheduled job runs on the hour). The tree comparison is
  not timed and runs through it.
- Conditions are sampled through every unit. A timed unit that was disturbed is discarded and run
  again, whatever its numbers were.

A unit is saved only when it finishes, so a stopped run resumes. Every pause and discard is written to
OUT_DIR/events.jsonl.
"""
import argparse, gzip, json, os, pathlib, platform, random, re, signal, subprocess, sys, tempfile, threading, time, urllib.request

here = pathlib.Path(__file__).resolve().parent
CC = pathlib.Path(os.environ.get("ALOHA_BENCH_DIR", pathlib.Path.home() / ".cache/aloha-cc"))
NODE = "/opt/homebrew/opt/node/bin/node"
DRIVER = str(CC / "build/node/driver.mjs")
ENGINES = {
    "aloha": [str(CC / "bin/aloha")],
    "lexbor": [str(CC / "bin/lexbor")],
    "html5ever": [str(CC / "bin/rust"), "html5ever"],
    "scraper": [str(CC / "bin/rust"), "scraper"],
    "go": [str(CC / "bin/go")],
    "parse5": [NODE, DRIVER, "parse5"],
    "cheerio": [NODE, DRIVER, "cheerio"],
}
START_LOAD, MAX_LOAD, ROUNDS, WARM, PASSES, SHARD, SUBSAMPLE, SUBSAMPLE_SEED = 6.0, 8.0, 3, 1, 3, 250, 500, 20261227
WORKLOADS = ["links", "tables", "select"]


def rotated(k):
    names = list(ENGINES)
    k %= len(names)
    return names[k:] + names[:k]


def passes(mode, engine, pages, scratch):
    """Rows of one process over `pages`; a page that kills the process is recorded and left out."""
    pages, failed = list(pages), {}
    while True:
        listing = scratch / "list"
        listing.write_text("".join(f"{p}\n" for p in pages))
        out = scratch / "out"
        with out.open("wb") as f, (scratch / "err").open("wb") as e:
            try:
                status = subprocess.run([*ENGINES[engine], mode, str(listing), str(WARM), str(PASSES)],
                                        stdout=f, stderr=e, timeout=900).returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
        lines = [s.split(" ", 2) for s in out.read_text().splitlines()]
        if status == 0:
            break
        last = int(lines[-1][1]) if lines else -1
        bad = pages.pop((last + 1) % len(pages))
        failed[bad.stem] = f"{status}: {(scratch / 'err').read_text(errors='replace').strip()[:200]}"
        if len(failed) > 20:
            raise SystemExit(f"{engine} {mode}: too many crashes: {failed}")
    rows = {p.stem: {"w": [], "t": []} for p in pages}
    for tag, i, rest in lines:
        stem = pages[int(i)].stem
        if tag == "E":
            failed[stem] = rest
            rows.pop(stem, None)
        elif stem in rows:
            values = [int(v) for v in rest.split()]
            rows[stem][tag].append(values[0] if mode == "parse" else values[:4])
            if mode == "work":
                rows[stem]["check"] = values[4:]
    return {"pages": rows, "failed": failed}


def once(engine, page, what, scratch):
    """One new process: [parse ns, work ns, process ns, peak RSS bytes], or why it failed."""
    cmd = [*ENGINES[engine], "once", str(page), what]
    with (scratch / "out").open("wb") as out, (scratch / "err").open("wb") as err:
        start = time.perf_counter_ns()
        pid = os.posix_spawn(cmd[0], cmd, os.environ,
                             file_actions=[(os.POSIX_SPAWN_DUP2, out.fileno(), 1), (os.POSIX_SPAWN_DUP2, err.fileno(), 2)])
        killer = threading.Timer(120, os.kill, (pid, signal.SIGKILL))
        killer.start()
        _, status, usage = os.wait4(pid, 0)
        whole = time.perf_counter_ns() - start
        killer.cancel()
    if status:
        return {"failed": f"status {status}: {(scratch / 'err').read_text(errors='replace').strip()[:200]}"}
    fields = (scratch / "out").read_text().split()
    return [int(fields[2]), int(fields[3]), whole, usage.ru_maxrss]


def units(shards, subsample):
    """(name, what to do). Ordered so that a run cut short is still a complete set of what it has."""
    for s in range(len(shards)):
        yield f"diff-{s:02}", ("diff", s)
    for s in range(len(shards)):
        yield f"cold-{s:02}", ("cold", s)

    def timed(mode, r):
        for s in range(len(shards)):
            for e in rotated(s + r):
                yield f"{mode}-r{r}-{s:02}-{e}", (mode, s, e)

    yield from timed("parse", 0)
    yield from timed("work", 0)
    for r in range(1, ROUNDS):
        yield from timed("parse", r)
        yield from timed("work", r)
    for s in range(0, len(subsample), SHARD // 2):
        yield f"workrss-{s // (SHARD // 2):02}", ("workrss", s)


def perform(job, shards, subsample, out, scratch):
    kind = job[0]
    if kind == "diff":
        target = scratch / "diff.json"
        listing = scratch / "list"
        listing.write_text("".join(f"{p}\n" for p in shards[job[1]]))
        subprocess.run([sys.executable, "-I", str(here / "diff.py"), str(listing), str(target)], check=True)
        return json.loads(target.read_text())
    if kind == "cold":
        rows = {}
        for i, page in enumerate(shards[job[1]]):
            rows[page.stem] = {e: once(e, page, "none", scratch) for e in rotated(i)}
        return rows
    if kind == "workrss":
        rows = {}
        for i, page in enumerate(subsample[job[1]: job[1] + SHARD // 2]):
            rows[page.stem] = {what: {e: once(e, page, what, scratch) for e in rotated(i)
                                      if not (what == "select" and e in ("html5ever", "parse5"))}
                               for what in ["none", *WORKLOADS]}
        return rows
    return passes(kind, job[2], shards[job[1]], scratch)


def sh(*cmd, cwd=here):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, check=True).stdout.strip()


def details():
    lock = json.loads((here / "engines/node/package-lock.json").read_text())["packages"]
    return {
        "harness_commit": sh("git", "rev-parse", "HEAD"),
        "uncommitted": sh("git", "status", "--porcelain"),
        "aloha": sh("git", "describe", "--tags", "--abbrev=0"),
        "aloha_commit": sh("git", "rev-list", "-n1", sh("git", "describe", "--tags", "--abbrev=0")),
        "library_sources_changed_since_tag": sh("git", "diff", "--name-only", sh("git", "describe", "--tags", "--abbrev=0"), "--", ":/*.blood", ":(exclude,top)bench", ":(exclude,top)workspace.blood"),
        "versions": {
            "blood": sh("blood", "--version").removeprefix("blood "),
            "lexbor": "3.0.1",
            "rustc": sh("rustc", "+1.100.1", "--version").removeprefix("rustc "),
            "html5ever": "0.40.1", "markup5ever_rcdom": "0.40.1", "scraper": "0.29.0",
            "go": sh("go", "env", "GOVERSION").removeprefix("go"), "golang.org/x/net": "0.65.0", "cascadia": "1.3.5",
            "node": sh(NODE, "--version"),
            "parse5": lock["node_modules/parse5"]["version"], "cheerio": lock["node_modules/cheerio"]["version"],
            "clang": sh("clang", "--version").splitlines()[0],
        },
        "machine": sh("sysctl", "-n", "machdep.cpu.brand_string") + f", {os.cpu_count()} cores, "
                   + f"{int(sh('sysctl', '-n', 'hw.memsize')) >> 30} GiB",
        "os": f"macOS {platform.mac_ver()[0]} ({sh('sw_vers', '-buildVersion')})",
        "settings": {"rounds": ROUNDS, "warm_passes": WARM, "timed_passes": PASSES, "shard": SHARD,
                     "subsample": SUBSAMPLE, "subsample_seed": SUBSAMPLE_SEED},
    }


LOCK = pathlib.Path(os.environ.get("BENCH_LOCK", pathlib.Path.home() / ".cache/bench-run.lock"))
OWNER = "aloha Common Crawl benchmark"
MODEL_LOG = pathlib.Path(os.environ["MODEL_LOG"]) if os.environ.get("MODEL_LOG") else None
MODEL_HEALTH = os.environ.get("MODEL_HEALTH_URL")
GATEWAY = os.environ.get("MODEL_GATEWAY_CONTAINER")


def quiet_output(*cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout + p.stderr


def live_ai():
    """A request to the model servers that is not one of the monitor's one-token probes."""
    since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 90))
    if MODEL_LOG and MODEL_LOG.exists():
        with MODEL_LOG.open("rb") as f:
            f.seek(max(0, MODEL_LOG.stat().st_size - 200_000))
            for line in f.read().decode(errors="replace").splitlines():
                if line[:19] >= since and re.search(r"(Chat completion|Completion):", line) and not re.search(r"request_max_tokens=1\b", line):
                    return True
    if MODEL_HEALTH:
        try:
            pid = json.load(urllib.request.urlopen(MODEL_HEALTH, timeout=5))["pid"]
            if float(quiet_output("ps", "-o", "pcpu=", "-p", str(pid)) or 0) > 25:
                return True
        except (OSError, ValueError, KeyError):
            pass
    log = quiet_output("docker", "logs", "--since", "90s", GATEWAY) if GATEWAY else ""
    return any('"REQUEST"' in s and '"POST"' in s and "Python-urllib" not in s for s in log.splitlines())


def disturbance():
    """Why nothing should be measured right now, or None."""
    if os.getloadavg()[0] > MAX_LOAD:
        return "load over 8"
    if int(quiet_output("sysctl", "-n", "kern.memorystatus_vm_pressure_level") or 1) >= 2:
        return "memory pressure"
    if any(s.endswith("Runner.Worker") for s in quiet_output("ps", "-axo", "comm=").splitlines()):
        return "CI job"
    if live_ai():
        return "live AI request"
    return None


class Watch(threading.Thread):
    """Samples the conditions while a unit runs."""

    def __init__(self):
        super().__init__(daemon=True)
        self.done, self.seen = threading.Event(), None

    def run(self):
        while not self.done.wait(10):
            self.seen = self.seen or disturbance()

    def stop(self):
        self.done.set()
        self.join()
        return self.seen or disturbance()


def held():
    try:
        return (LOCK / "owner").read_text().startswith(OWNER)
    except OSError:
        return False


def release():
    if held():
        (LOCK / "owner").unlink()
        LOCK.rmdir()


class Gate:
    def __init__(self, log):
        self.log, self.waiting, self.since, self.started = log, None, 0.0, False

    def note(self, event, **more):
        row = {"at": time.strftime("%F %T"), "event": event, "load": round(os.getloadavg()[0], 2)} | more
        with self.log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)

    def reason(self, timed):
        if timed and not 11 <= time.localtime().tm_min < 53:
            return "hourly job"
        if not self.started or self.waiting not in (None, "hourly job"):
            if os.getloadavg()[0] >= START_LOAD:
                return "load not under 6"
        return disturbance()

    def open(self, timed):
        """Waits until a unit may start, holding the lock."""
        while True:
            why = self.reason(timed)
            if why is None and not held():
                try:
                    LOCK.mkdir(parents=False)
                except FileExistsError:
                    if self.waiting != "lock":
                        self.waiting, self.since = "lock", time.monotonic()
                        self.note("pause", why="lock held")
                    time.sleep(300)
                    continue
                (LOCK / "owner").write_text(f"{OWNER}\nstarted {time.strftime('%F %T %Z')}\n")
                self.note("lock taken")
            if why is None:
                if self.waiting:
                    self.note("resume", after=self.waiting, seconds=round(time.monotonic() - self.since))
                self.waiting, self.started = None, True
                return
            if why != self.waiting:
                if self.waiting is None:
                    self.since = time.monotonic()
                self.waiting = why
                self.note("pause", why=why)
            if held() and time.monotonic() - self.since > 1200:
                release()
                self.note("lock released while waiting")
            time.sleep(30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--limit", type=int, help="only the first N pages, for trying the harness out")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    ids = [json.loads(s)["id"] for s in (here / "manifest.jsonl").read_text().splitlines()]
    pages = [CC / "data/utf8" / f"{i}.html" for i in ids][:a.limit]
    shards = [pages[i:i + SHARD] for i in range(0, len(pages), SHARD)]
    subsample = sorted(random.Random(SUBSAMPLE_SEED).sample(pages, min(SUBSAMPLE, len(pages))))
    if not (a.out / "details.json").exists():
        (a.out / "details.json").write_text(json.dumps(details(), indent=1))

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda n, _: sys.exit(128 + n))
    gate = Gate(a.out / "events.jsonl")
    todo = [(n, j) for n, j in units(shards, subsample) if not (a.out / f"{n}.json.gz").exists()]
    gate.note("start", units=len(todo))
    try:
        for name, job in todo:
            timed = job[0] != "diff"
            while True:
                gate.open(timed)
                began, load, clock = time.strftime("%F %T"), os.getloadavg()[0], time.monotonic()
                watch = Watch()
                watch.start()
                with tempfile.TemporaryDirectory() as scratch:
                    data = perform(job, shards, subsample, a.out, pathlib.Path(scratch))
                why = watch.stop()
                if not (timed and why):
                    break
                gate.note("discard", unit=name, why=why)
            record = {"started": began, "load_before": load, "load_after": os.getloadavg()[0],
                      "seconds": round(time.monotonic() - clock, 1), "data": data}
            part = a.out / f"{name}.part"
            with gzip.open(part, "wt") as f:
                json.dump(record, f, separators=(",", ":"))
            part.rename(a.out / f"{name}.json.gz")
            print(f"{name} {record['seconds']}s load {record['load_after']:.1f}", flush=True)
        gate.note("complete")
    finally:
        release()


main()
