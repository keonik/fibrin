# Where knowledge lives

Surveyed 2026-12-27 at `keonik/fibrin@801c613`. The repo had no ADRs, `CONTEXT.md` or issues then.

| Question | Where |
| --- | --- |
| What is it, how do I call it, what does it leave out? | `README.md` |
| What are the headline speed and memory figures, and their caveats? | `README.md`, "Results" |
| How were they measured, against what, and what don't they show? | `bench/RESULTS.md`; raw samples in `bench/results/` |
| Why did peak memory go 67, 102, 71 MiB? | `bench/RESULTS.md`, "Peak memory"; commit `4c5da6c` |
| What did the hostile-input limits, SipHash and legacy encodings cost? | `bench/RESULTS.md`, "What v0.1.0's hardening cost" |
| Which compiler flags were tried and dropped? | `bench/RESULTS.md`, "What this does not show" |
| What was awkward about Blood? | `README.md`, "Writing it in Blood" |
| Where does aloha-html depart from the standard? | `README.md`, "Hostile input"; `Options` in `parser.blood` |
| Which conformance cases fail or are skipped, and why? | `README.md`, "Conformance" |
| What format are the conformance tests in? | `tests/tree-construction/README.md`, `tests/tokenizer/README.md` (both from upstream) |
| What does Bloodwork still need from the parser? | `README.md`, "What comes next" |
| What changed for users, and how do I move from Marrow? | `CHANGELOG.md`, from 0.2.0 on |
| Which other parsers and browsers were around in December 2026? | `docs/research/novelty-check-2026-12-26.md`, a snapshot of v0.1.0 |
| Where do the data tables and tests come from, under which licence? | `NOTICE` |
| How are the generated tables rebuilt? | `tools/gen.py` for `names.blood` and `entity_table.blood`; `tools/gen_encodings.py` for `encoding_table.blood` |
| Why do two old selector patterns no longer hang? | Commits `80ec914` and `f4f8ca3`; [Quadratic input](problem-quadratic-input.md) |
| Why is the CLI a separate package called `aloha.cli`? | Commit `14b51f3`; `README.md`, "Writing it in Blood" |
| Why does the novelty check say Marrow? | [PR #1](https://github.com/keonik/fibrin/pull/1); [Old records keep the old names](decision-rename-keeps-history.md) |
