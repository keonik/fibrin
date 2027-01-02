# The Common Crawl benchmark

4,000 pages drawn at random from CC-MAIN-2026-51 (seed 20261227). Are aloha-html's trees the same as
html5ever's and parse5's, how fast is it and how much memory does it take against six other parsers,
and what do real scraping jobs cost? Results: `RESULTS.md`; raw samples: `results/`.

`manifest.jsonl` names every page: URL, WARC file, offset, length and sha256. The bodies are other
people's pages and are not committed.

Needs macOS with Blood 0.0.23, Rust 1.100.1, Go 1.27, Homebrew's Node 26, cmake and clang.
The checkout pins a later Blood: `export BLOOD_TOOLCHAIN=0.0.23` to build as the published run did.

```sh
python3 -I bench/cc/fetch.py ~/.cache/aloha-cc/data   # rebuilds the pages from the manifest, checks sha256
bench/cc/build.sh                                      # drivers, into ~/.cache/aloha-cc
python3 -I bench/cc/prepare.py                         # UTF-8 copies
python3 -I bench/cc/run.py ~/.cache/aloha-cc/out
python3 -I bench/cc/report.py ~/.cache/aloha-cc/out bench/cc/results/DATE.json.gz > /tmp/results.md
```

`report.py` writes one run's tables. Paste them into `RESULTS.md` under a dated heading, keeping the
earlier runs.

`run.py` waits for a quiet enough machine and resumes where it stopped; its docstring gives the rules.
`BENCH_LOCK` names the lock folder. To pause for a local model server too, set `MODEL_LOG`, `MODEL_HEALTH_URL` and
`MODEL_GATEWAY_CONTAINER`. These were fixed values in the script when the recorded results were measured.

`sample.py` is how the pages were drawn; its docstring states the method. `PROTOCOL.md` defines the
drivers and the workloads.
