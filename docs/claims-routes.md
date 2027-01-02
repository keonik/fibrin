# Routes to the claims aloha-html cannot make yet

The claims are those listed as "not to make" after the run of 4,000 Common Crawl pages
(`bench/cc/RESULTS.md`, aloha-html 0.2.1, 27 December 2026). Evidence and commands: `bench/claims/`.
The headline at 0.3.0 is 1,887 MB/s over those 4,000 pages, 2.4x lexbor 3.0.1's best build (LTO, one
reused document; `bench/claims/race-030/`, 29 December 2026). The query, start and other-page-set figures for 0.3.0 are from the check of 29 December 2026
(`bench/claims/pr11-check/`): Apple M4 Max, Blood 0.0.23, 1-minute load 1.4 to 2.4. x86 speed is
unmeasured. Wherever 0.2.1's run compares with lexbor, lexbor 3.0.1 was built without link-time
optimisation and made a new document per page.

## Verdicts

| claim | verdict | evidence | what it would take |
|---|---|---|---|
| "Parses the web correctly" | Leave unclaimed. Claim the measurement: on 5,000 random pages, no disagreement traced to a aloha-html fault | Every differing page shrunk and judged against the standard; html5ever or parse5 is behind it in each | A proof no sample gives. A fault all three share would not show |
| "Identical trees to html5ever and parse5" | Leave unclaimed; they lag the standard. With `processing_instructions: false`, "the same tree as html5ever on 3,999 of 4,000 pages" is measurable | 3,999/4,000 and 1,000/1,000 (html5ever), 3,979/4,000 and 995/1,000 (parse5) | html5ever and parse5 adopting processing instructions and customizable `<select>` |
| "Fastest queries" | Leave unclaimed. Claimable: level with scraper at five common selectors, and close at tables, where scraper is a little quicker | Parsed documents, 0.3.0: selectors 122.7 ms to scraper's 126.2, tables 28.7 to 25.5 | Tables: cheaper tree walking |
| "Starts fastest" | Leave unclaimed: about the same as lexbor for a whole process. A first parse inside a running process is claimable | Start to exit 1.36 ms to lexbor's 1.39; first parse 114 µs to 244 with lexbor built with LTO | Less start-up work in the Blood runtime, which an empty program pays too |
| "Uses far less memory" | Fixable on large pages only | 1.05x less than lexbor under 16 KB, 1.45x over 1 MB | A smaller node record; about 1.9x is the ceiling at today's slopes without it |
| "1.5 GB/s" | Measure better: give it with a page size | 1,887 MB/s at 0.3.0 over the 4,000 pages, 2.4x lexbor's best build; 655 MB/s under 16 KB to 2,693 MB/s over 1 MB (0.2.1). On two further page sets, at least 2x over each set as a whole | Publish the table by size, and give the ratio to lexbor rather than one speed |
| "A random sample of the web" | Measure better: say "of one Common Crawl crawl's captures" | The sample is already random and reproducible; intervals below | A traffic- or domain-weighted population, which Common Crawl's index does not give |
| x86, Linux, scripting, threads | Correct: claimable for Linux x86-64 and arm64. Fast on x86: leave unclaimed until measured | See "What runs where" | An x86 machine for speed |

## Correct on the web, and identical trees

Of the 4,000 pages, 28 build a tree that differs from html5ever's or parse5's. Each was shrunk to the
smallest input that still differs (`bench/claims/minimised.json`).

| pages | smallest input | differs from | who departs from the standard |
|--:|---|---|---|
| 18 | `<select><i>` | parse5 | parse5 drops the element. The standard no longer has an "in select" mode |
| 6 | `<?` | both | html5ever and parse5 make a comment. The standard has processing instruction states |
| 1 | `<svg><feDropShadow>` | parse5 | parse5 writes `fedropshadow`; the SVG name table has `feDropShadow` |
| 1 | `<script></script>` then U+FEFF then `b` | html5ever | html5ever drops a U+FEFF that starts any chunk fed to its tokenizer (`discard_bom` in `tokenizer/mod.rs`, 0.40.1) |
| 2 | U+FEFF U+FEFF | parse5 | Neither: decoding strips one byte order mark, and parse5 takes a string that has not been decoded |

A further page (1704) differs only between its original bytes and the UTF-8 copy: it declares no
encoding, aloha-html takes windows-1252 and the harness's detector took windows-1251.

So aloha-html needed no fix. The second sample (1,000 pages of CC-MAIN-2026-47, seed 20261228) gives the
same: html5ever differs on 2 pages and parse5 on 7, all processing instructions, `<select>` or
`feDropShadow`.

Random markup (`fuzzdiff.py`, 45,000 documents, without `<?` and `<select>`) found one more
disagreement with both: `<template><table><form>` keeps the `form` in aloha-html. The standard ignores
it only when the parser is *not* parsing template contents, so aloha-html is right and both lag.

Conformance suites are in `compat/` (merged in #12), one runner for all engines, on 0.2.1:

| suite | cases | aloha-html | parse5 8.1.1 | html5ever 0.40.1 | lexbor 3.0.0 |
|---|--:|--:|--:|--:|--:|
| tree construction, web-platform-tests `078ddfb` | 1973 | 1967 | 1836 | 1863 | 1870 |
| tree construction, html5lib-tests `a9f4496` (older standard) | 1764 | 1743 | 1764 | 1746 | 1747 |
| tokenizer, html5lib-tests `c5495c5` | 7042 | 7042 | 7014 | 7014 | 7014 |

Never give the first row without the second. aloha-html's 6 misses in the first need a JavaScript
engine; its 21 in the second are newer behaviour (4 processing instructions, 17 `<select>`). parse5's
own test suite run through a bridge to aloha-html also has 22 failures labelled "other", which
neither run has explained.

## Queries

Corpus milliseconds on already parsed documents, 4,000 pages, medians of five rotating rounds.

| | 0.2.1 | 0.3.0 | scraper | 0.3.0 / scraper, per round |
|---|--:|--:|--:|---|
| links | 50.6 | 46.5 | 48.3 | 0.96 to 0.97 |
| tables | 32.9 | 28.7 | 25.5 | 1.12 to 1.14 |
| five selectors | 147.4 | 122.7 | 126.2 | 0.96 to 0.98 |

At the five selectors aloha-html and scraper are level. At tables they are close, and scraper is a
little quicker. Every aloha-html build returns the same counts and bytes on all 4,000 pages. scraper
differs on 173, all of which contain `<template>`: it also matches inside templates.

The profile: time goes to walking the tree and to the per-node match test, not to setup or
allocation. Two changes to the walk in `match.blood`: a compound that names a tag rejects other
elements by comparing two numbers, and the node is loaded once. Measured before and after that change,
links took 7% less time, tables 9% and selectors 14%, with the same results.

Tried and dropped: skipping a copy in `text_content` for a single text child (no change). Not tried:
walking the node array in order instead of following links, which needs a "nodes are in tree order"
flag that every tree change keeps. It is the lever left for tables. The bloom check during ancestor
climbs and a faster `*=` are also in 0.3.0.

## Start

One new process per page, 200 pages, five rounds, median milliseconds from start to exit:

| aloha-html 0.3.0 | lexbor | lexbor with LTO | empty Blood program | empty C program |
|--:|--:|--:|--:|--:|
| 1.36 | 1.39 | 1.37 | 1.11 | 0.94 |

Starting a process to parse one page takes about the same time as with lexbor. The 0.2.1 run had
aloha-html 0.25 ms behind (1.93 to 1.68); in this check 0.2.1 took 1.38. An empty Blood program costs
0.17 ms more than an empty C one, which is the Blood runtime's share, not aloha-html's. Per-document
setup is not the problem: aloha-html's first parse in a process is quicker than lexbor's.

## Memory

Median peak RSS of a whole process (`bench/claims/buckets.md`, from the first run):

| page size | pages | aloha-html MiB | lexbor MiB | lexbor / aloha-html |
|---|--:|--:|--:|--:|
| under 16 KB | 349 | 2.25 | 2.36 | 1.05x |
| 64 to 128 KB | 942 | 2.58 | 3.00 | 1.16x |
| 512 KB to 1 MB | 269 | 3.98 | 5.55 | 1.39x |
| 1 MB and up | 81 | 5.55 | 8.02 | 1.45x |

A line fitted over pages gives aloha-html 2.35 MiB plus 2.4 bytes per input byte, lexbor 2.63 MiB plus
4.7. Small pages are mostly the process, so no parser change widens the lead there. On large pages
the lead tends to about 1.9x. aloha-html's share includes keeping the whole input alive (zero-copy), so a
smaller node record is the lever left; it was not tried.

## Throughput

At 0.3.0 over the 4,000 pages, parsers told the input is UTF-8:

| aloha-html | lexbor without LTO | lexbor with LTO | lexbor with LTO, one reused document |
|--:|--:|--:|--:|
| 1,887 MB/s | 716 MB/s (2.6x) | 765 MB/s (2.5x) | 786 MB/s (2.4x) |

It is a total: against the LTO build with a new document per page, 1,157 pages are under 2x. Letting
aloha-html detect the encoding itself costs about 2%. scraper is at 246 MB/s (7.7x), html5ever at 224
(8.4x) and parse5 at 72 (26x).

The 0.2.1 run by page size (`bench/claims/buckets.md`), MB/s, lexbor without LTO:

| page size | aloha-html | lexbor | aloha-html / lexbor |
|---|--:|--:|--:|
| under 16 KB | 655 | 324 | 2.0x |
| 64 to 128 KB | 1,107 | 539 | 2.1x |
| 256 to 512 KB | 1,572 | 528 | 3.0x |
| 1 MB and up | 2,693 | 1,118 | 2.4x |

Two further page sets at 0.3.0, five rounds, each set taken as a whole, MB/s:

| pages | aloha-html | lexbor | lexbor with LTO | lexbor with LTO, one reused document | aloha-html / best lexbor |
|---|--:|--:|--:|--:|--:|
| 1,000 from a second crawl (CC-MAIN-2026-47) | 1,943 | 809 | 868 | 894 | 2.2x |
| the 22 pages of `bench/fetch.sh` (39.9 MB) | 927 | 338 | 376 | 405 | 2.3x |

The WHATWG standard is one of the 22 pages and 16.1 of their 39.9 MB, so it is not a third set. Alone
it gives 789 MB/s to 360 for lexbor's best build there (LTO), 2.2x. The second draw was taken by seed
and committed before timing. The 22 pages date from 25 December and the parser was developed against
them, so they are not an independent sample.

"At least 2x lexbor 3.0.1 at its best build" holds over each of the two sets as a whole, not on every
page: even against lexbor without LTO, 127 of the 1,000 are under 2x, the lowest 1.14x. "1.5 GB/s"
belongs to one corpus and one build. 0.3.0 parses about as fast as 0.2.1.

## A representative sample

`bench/cc/sample.py` already draws captures uniformly from a crawl's index (status 200,
`text/html`) under a fixed seed, and the manifest rebuilds the pages byte for byte. A claim should
name that population: one crawl's captures, not traffic, not sites, no JavaScript run.

95% half-widths by sample size (`bench/claims/intervals.md`):

| pages | aloha-html MB/s | aloha-html / lexbor | aloha-html / scraper | upper bound on faulty pages when none is seen |
|--:|--:|--:|--:|--:|
| 1,000 | ±6.0% | ±18% | ±1.5% | 0.30% |
| 4,000 | ±3.0% | ±9.2% | ±0.8% | 0.075% |
| 16,000 | ±1.5% | ±4.6% | ±0.4% | 0.019% |

4,000 pages is enough for agreement (99.83%, interval 99.64% to 99.92%), for MB/s and against
scraper. In the 0.2.1 run the ratio to lexbor without LTO was wide (2.19x to 2.62x) because it rests
on a few heavy pages. Intervals were not recomputed for 0.3.0, so "2.4x" describes these 4,000 pages;
for the web the crawl stands for, say "over 2x", or draw 16,000.

## What runs where

Correctness at this branch; Linux x86-64 and arm64 also on every pull request (`platforms.yml`). "Suites" means unit tests, tree construction whole and byte by byte (1967/1973),
tokenizer (7042/7042), encoding sniffing (82/82) and 20,000 chunking fuzz documents.

| platform | correctness | speed |
|---|---|---|
| macOS arm64 (M4 Max) | suites pass | measured |
| Linux arm64 (Debian trixie, Colima VM on the M4) | suites pass | not measured |
| Linux x86-64, `BLOOD_CPU=generic` (cross-built, run under emulation) | suites pass | not measurable under emulation |
| Linux x86-64, default `x86-64-v3` (GitHub runner, AMD EPYC 9V45) | suites pass | not measured |
| Windows, WebAssembly, musl | not tested | not measured |

- **Scripting:** the tree suite runs each case with scripting on and off as the case asks. No web
  page was compared with scripting on. aloha-html runs no JavaScript.
- **Threads:** documents parsed on 16 threads, and one document queried 2,000 times at once, give the
  serial results, with no ThreadSanitizer report (macOS), and on 4 threads on Linux arm64. No
  scaling was measured.
- **x86 speed figures:** GitHub's runners are shared, so good for correctness and for
  before-and-after ratios, not for published figures. Those need a dedicated x86 machine.
