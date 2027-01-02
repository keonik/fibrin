"""The timed measurements behind docs/claims-routes.md: queries before and after, throughput on
other corpora, and process start.

Usage: python3 -I bench/claims/timed.py OUT.json.gz

Binaries are taken from $BIN (~/.cache/aloha-claims/bin): aloha-021, aloha-base and aloha-new are
bench/cc's driver built from 0.2.1, from the branch this one is stacked on and from this one. Corpora are the Common Crawl sample and its second draw
(bench/claims/README.md) and the pages bench/fetch.sh fetches ($PAGES). Waits its turn in
$BENCH_QUEUE (~/.cache/bench-run.queue), then holds the shared lock under the rules bench/cc/run.py states; a
disturbed unit is discarded and run again, the lock kept. A stopped run resumes from OUT.
"""
import gzip, json, os, pathlib, random, sys, tempfile, time

here = pathlib.Path(__file__).resolve().parent
run = {"__name__": "run", "__file__": str(here.parent / "cc/run.py")}
exec(compile((here.parent / "cc/run.py").read_text().removesuffix("main()\n"), "run.py", "exec"), run)

home = pathlib.Path.home()
BIN = pathlib.Path(os.environ.get("BIN", home / ".cache/aloha-claims/bin"))
PAGES = pathlib.Path(os.environ.get("PAGES", here.parent / "corpus"))
QUEUE = pathlib.Path(os.environ.get("BENCH_QUEUE", home / ".cache/bench-run.queue"))
PLACE = "aloha-claim-routes"
run["OWNER"] = PLACE
run["ENGINES"].clear()
run["ENGINES"].update({
    "aloha-021": [str(BIN / "aloha-021")],
    "aloha-base": [str(BIN / "aloha-base")],
    "aloha-new": [str(BIN / "aloha-new")],
    "lexbor": [str(BIN / "lexbor")],
    "html5ever": [str(BIN / "rust"), "html5ever"],
    "scraper": [str(BIN / "rust"), "scraper"],
})
ROUNDS = 3


def in_line():
    QUEUE.touch()
    lines = [s for s in QUEUE.read_text().splitlines() if s.strip()]
    if PLACE not in lines:
        with QUEUE.open("a") as f:
            f.write(PLACE + "\n")
        lines.append(PLACE)
    return lines.index(PLACE)


def leave_line():
    lines = QUEUE.read_text().splitlines(keepends=True)
    part = QUEUE.with_name(QUEUE.name + ".claims")
    part.write_text("".join(s for s in lines if s.strip() != PLACE))
    part.replace(QUEUE)


def rotated(names, k):
    return names[k % len(names):] + names[:k % len(names)]


def units():
    cc = sorted((home / ".cache/aloha-cc/data/utf8").glob("*.html"))
    second = sorted((home / ".cache/aloha-cc2/data/utf8").glob("*.html"))
    pages = sorted(PAGES.glob("*.html"))
    corpora = {"cc-second": second, "fetched-pages": pages, "whatwg-spec": [PAGES / "spec.html"]}
    assert len(cc) == 4000 and second and pages, "a corpus is missing"
    starts = random.Random(20261228).sample(cc, 200)
    for r in range(ROUNDS):
        for e in rotated(["aloha-021", "aloha-base", "aloha-new", "lexbor", "scraper"], r):
            yield f"work/cc/r{r}/{e}", ("work", e, cc)
        for name, files in corpora.items():
            for e in rotated(["aloha-new", "lexbor", "html5ever", "scraper"], r):
                yield f"parse/{name}/r{r}/{e}", ("parse", e, files)
        yield f"start/r{r}", ("start", r, starts)


def start(r, pages, scratch):
    names = ["aloha-021", "aloha-new", "lexbor", "html5ever", "scraper", "bempty", "cempty"]
    out = {n: {} for n in names}
    for i, page in enumerate(pages):
        for name in rotated(names, r + i):
            if name.endswith("empty"):
                run["ENGINES"][name] = [str(BIN / name)]
                t = time.perf_counter_ns()
                pid = os.posix_spawn(str(BIN / name), [name], os.environ)
                _, status, usage = os.wait4(pid, 0)
                assert status == 0
                out[name][page.stem] = [0, 0, time.perf_counter_ns() - t, usage.ru_maxrss]
                del run["ENGINES"][name]
            else:
                out[name][page.stem] = run["once"](name, page, "none", scratch)
    return out


def main():
    dest = pathlib.Path(sys.argv[1])
    todo = list(units())
    done = json.load(gzip.open(dest))["units"] if dest.exists() else {}
    gate = run["Gate"](dest.with_suffix(".events"))
    try:
        for n, (key, job) in enumerate(todo):
            if key in done:
                continue
            while True:
                if not run["held"]():
                    while in_line() > 0:
                        time.sleep(30)
                gate.open(True)
                if PLACE in QUEUE.read_text():
                    leave_line()
                watch = run["Watch"]()
                watch.start()
                load, began = os.getloadavg()[0], time.strftime("%F %T")
                with tempfile.TemporaryDirectory() as tmp:
                    if job[0] == "start":
                        data = start(job[1], job[2], pathlib.Path(tmp))
                    else:
                        data = run["passes"](job[0], job[1], job[2], pathlib.Path(tmp))
                why = watch.stop()
                if not why:
                    break
                gate.note("discard", unit=key, why=why)
            done[key] = {"started": began, "load": [load, os.getloadavg()[0]], "data": data}
            print(f"{n + 1}/{len(todo)} {key}", flush=True)
            with gzip.open(dest, "wt") as f:
                json.dump({"commands": sys.argv, "units": done}, f, separators=(",", ":"))
    finally:
        run["release"]()
        if PLACE in QUEUE.read_text():
            leave_line()


main()
