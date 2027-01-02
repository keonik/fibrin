# Changelog

## Unreleased

- Building a clone beside Blood 0.0.30 or newer works again: the README's command now names the version,
  `BLOOD_TOOLCHAIN=0.0.27`.
- The checkout now pins Blood 0.0.27. The README's setup installs it by number and gives the command for
  people on another version, and CI runs both from an empty `HOME`.
- The speed of this release is tuned for Blood 0.0.27 and 0.0.28. Built with either, parsing and queries
  are at least as fast as v0.3.1 built with 0.0.23. v0.3.1 itself has slower table and selector queries
  on 0.0.27 and 0.0.28.
- **On Blood 0.0.23, stay on v0.3.1 or move to 0.0.27.** A 0.0.23 project can still build this code as a
  dependency, but compared with v0.3.1 its link queries take 28% longer, table queries 41% longer and
  selector queries 42% longer. Parse speed is unchanged.
- `parser.wasm` built with 0.0.27 is no larger than with 0.0.23.

## 0.3.1 (2026-12-29)

**Upgrade if you parse bytes you did not write without naming their encoding.** A crash fix, and no
other change to the parser: every input that parsed before parses the same. The npm package is 0.2.1.

**npm 0.3.1:** npm numbers now match the parser; the code is the same as npm 0.2.1.

**Fixed**

- Parsing bytes with no encoding given trapped when `<!--` started at byte 1023 and at least four
  bytes of the input were from byte 1023 on. It is in every release from 0.1.0, and in the npm
  package 0.1.0 and 0.2.0.
  - A Blood program and the `aloha` command ended at once, with exit status 101. A trap cannot be
    caught, `defer` does not run, and a trap in one task ends the whole process.
  - In npm, `load` of a `Buffer`, `Uint8Array` or `ArrayBuffer` threw `ParserError`, in Node and in
    browsers. The process went on, and other documents still worked. `load` of a string was not affected.
  - `parse_str`, `parse_with` with an `encoding`, and input that starts with a byte order mark were
    not affected.

## 0.3.0 (2026-12-28)

Parsing is about as fast as 0.2.1. Selector queries on parsed documents took 7% less time (16
selectors over 22 pages) to 17% less (five selectors over 4,000 pages), on an Apple M4 Max. Also fixes
from a review of the whole library. Parsing gives the same trees as 0.2.1 on every conformance case and
corpus page.

**Added**

- **`compile_jquery(css)`:** `compile` that also accepts jQuery's `:contains(text)`, which is not
  CSS. It matches an element whose `textContent` has the text in it. `compile` and
  `query_selector` refuse it as before.
- **`Document.table()`:** the whole tree as flat arrays in document order (`Table`, 7 words per node
  as `TABLE_STRIDE` says), for a host that reads memory instead of calling back for every node.
  The JavaScript package in `packages/npm`, `aloha-html` on npm, is built on it.

**What may change for you**

- The Blood package and the command are now `aloha`, was `fibrin`.
- `[type=checkbox]` and the HTML standard's other case-insensitive attribute values now match in any
  case. The `s` flag still asks for an exact match.
- A selector with an unclosed `[`, `(` or quote, such as `[title=b`, is accepted, as in browsers. The new
  `Selector.unclosed` returns where the open one is, and the CLI prints a warning.
- Attribute lookups by name on HTML elements ignore case, as `set_attribute` already did.
- Selectors that CSS does not allow are refused: `-`, `#-1` and `[a=-1]`. So is a chain of more than
  256 compounds, which could overflow the stack.
- `set_inner_html` parses with the options the document was parsed with, not the defaults.
- A document of more than 2 GiB of decoded text stops with an assertion. Its text could be wrong before.
- The CLI refuses extra arguments, prints usage errors to stderr, and colours only a terminal.
- `conform` exits 1 when a case fails, so `conform tree` exits 1 for its six known failures.
- The npm package is 0.2.0 and has the selector and attribute changes above. A chain of more than 256
  compounds, which 0.1.0 ran, now throws `SelectorError`.

**Fixed**

- `Options.hash_seed` was ignored by `parse_with` and `parse_fragment_with`. If you set it because an
  attacker can time you, upgrade.
- `set_text_content(0, ..)` could hang after `append_child(0, ..)`, and `max_depth: 1` could trap.
- `outer_html` of a processing instruction or doctype was empty, and it escaped text inside
  `<script>` and `<style>`.
- `set_inner_html` overwrote edited `<selectedcontent>` elements.
- UTF-16 input lost a line feed after a carriage return and a character outside the basic plane.
- `aloha pretty` escaped the text of `<iframe>`, `<noembed>`, `<noframes>`, `<plaintext>` and `<xmp>`.
- Input that took quadratic time or worse: `&` over and over, NULs in CDATA, long scripts and comments
  fed in small chunks, `:last-of-type` and its family, and `:has()` with several parts.

## 0.2.1 (2026-12-27)

Two ways a selector could hang a program on a large or hostile page. Matches are the same as before.

- **Fixed: some selectors took exponential time.** A chain of descendant or `~` combinators tried
  every subset of the ancestors or siblings when it failed. It was only slow when the page also had
  an element matching the first part of the selector: `section div div div div div` over 120 nested
  `<div>`s with a `<section>` in the page took 1.2 s, and it grew combinatorially with depth.
- **Fixed: sibling selectors took quadratic time on long rows of siblings.** `div ~ p` and
  `p:has(~ div)` took 12 s over 80,000 siblings. `:has()` with two or more parts, such as
  `:has(~ a b)`, can still be quadratic.

## 0.2.0 (2026-12-27)

**Marrow is now called Fibrin.** This breaks every user of the library and the CLI. Parsing,
selectors, serialization and the API are otherwise the same as 0.1.1.

What to change:

| was | now |
|---|---|
| `Dep { name: "marrow" }` | `Dep { name: "fibrin" }` |
| `github:keonik/marrow` | `github:keonik/fibrin` |
| `marrow.parse`, `marrow.Document` and every other `marrow.` name | `fibrin.parse`, `fibrin.Document`, ... |
| `blood build bmarrow.main -o bmarrow` | `blood build fibrin.cli.main -o fibrin` |

- For a Git dependency: `blood pkg remove marrow`, then
  `blood pkg add github:keonik/fibrin@v0.2.0`.
- The CLI's help and error messages say `fibrin`. Its commands, options and exit statuses are the same.
- The `v0.1.0` and `v0.1.1` tags stay as they were, with the package and namespace `marrow`.
- The published benchmarks were measured under the old name and have not been run again.
