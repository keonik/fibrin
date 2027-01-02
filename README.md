![aloha-html: HTML goes in, the good stuff comes out](docs/aloha-html.svg)

# aloha-html

**HTML goes in, the good stuff comes out. A stupidly fast HTML parser. In Blood, obviously.**

A WHATWG HTML5 parser, arena DOM, CSS selector engine and serializer, written from scratch in
[Blood](https://github.com/anomalyco/blood). Nothing but `std`. No C. It reads the standard so you
don't have to, and recovers from your markup without comment.

## Set up

Needs macOS or Linux with `git`, `curl` and clang at `/usr/bin/clang` (on macOS, `xcode-select --install`).
Paste this into a terminal:

```sh
git clone https://github.com/keonik/aloha-html.git
cd aloha-html
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh | sh -s -- --version 0.0.27
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC=/usr/bin/clang
blood build aloha.cli.main -o aloha
```

The result is the [`aloha` command](#the-cli). The installer puts [Blood](https://github.com/anomalyco/blood)
in `~/.blood` and makes 0.0.27 your default; add the `export PATH` line to your shell's startup file to
keep `blood` on your `PATH`.

If you already use another Blood version, skip that block: it would change your default. In your clone,
this installs the pinned version beside yours and builds with it:

```sh
BLOOD_TOOLCHAIN=0.0.27 BLOOD_TOOLCHAIN_AUTO=1 blood build aloha.cli.main -o aloha
```

Put the same two settings before any other `blood` command in the clone. Without the version, a newer
Blood can refuse the checkout's older pin.

## As a dependency

From a directory outside the clone:

```sh
blood new app && cd app
blood pkg add github:keonik/aloha-html@v0.3.1 --name aloha
```

Keep the `--name`: Blood would name the dependency after the repository, and it refuses the hyphen.

Put this in `main.blood`:

```blood
namespace app

pub fn main() needs { std.sys.Stdio } fails { aloha.SelectorError, std.sys.IoError } {
    let d = aloha.parse("<ul class=nav><li><a href=/one>One</a><li><a href=/two>Two</a></ul>")
    let links = aloha.compile("ul.nav > li a[href]")?
    for a in links.select_all(d, d.root()) {
        let href = d.attribute(a, "href") ?? ""
        let label = d.text_content(a)
        std.sys.Stdio.write_out("${label} ${href}\n")?
    }
}
```

`blood run` prints:

```
One /one
Two /two
```

JavaScript developers: `npm install aloha-html` ([packages/npm](packages/npm)).

Builds and tests with Blood 0.0.27. The speed, memory and size figures here were measured with Blood 0.0.23.

## Results

4,000 random Common Crawl pages (782.3 MB), aloha-html 0.3.0 on Blood 0.0.23, one Apple M4 Max,
29 December 2026, every parser told the input is UTF-8. Parse and free. Full tables, method and raw
data: [bench/cc/RESULTS.md](bench/cc/RESULTS.md).
0.3.1 parses at the same speed within noise: 446.8 ms before its change and 444.2 ms after, with no
encoding given, over 3,999 pages, median of 10 rounds ([#22](https://github.com/keonik/aloha-html/pull/22)).

| parser | parse MB/s | total ms | aloha-html's ratio |
|---|--:|--:|--:|
| **aloha-html 0.3.0** | **1,887** | **414.5** | |
| lexbor 3.0.1 (C), LTO, one document reused | 786 | 995.9 | **2.4x** |
| lexbor 3.0.1 (C), LTO | 765 | 1,023.0 | 2.5x |
| lexbor 3.0.1 (C), library without LTO | 716 | 1,092.8 | 2.6x |
| scraper 0.29.0 (Rust, on html5ever) | 246 | 3,178.5 | 7.7x |
| html5ever 0.40.1 + rcdom (Rust) | 224 | 3,494.7 | 8.4x |
| parse5 8.1.1 (Node) | 72 | 10,806.9 | 26x |

**2.4x lexbor** is against its fastest build measured here: link-time optimisation (LTO) and one reused
document. aloha-html built the same tree as html5ever on 3,993 of the 4,000 pages, and as parse5 on 3,973.

### Memory and queries, aloha-html 0.2.1

The same pages, 27 December 2026, not measured again at 0.3.0. lexbor is built without LTO here and
makes a new document per page.

| parser | median peak memory | links | tables | selectors |
|---|--:|--:|--:|--:|
| **aloha-html 0.2.1** | **2.6 MiB** | **563 ms** | **543 ms** | **666 ms** |
| lexbor 3.0.1 (C), without LTO | 3.1 MiB | 1,261 ms | 1,240 ms | 1,420 ms |
| scraper 0.29.0 (Rust, on html5ever) | 3.4 MiB | 3,428 ms | 3,403 ms | 3,514 ms |
| x/net/html 0.65.0 + cascadia 1.3.5 (Go) | 5.7 MiB | 3,697 ms | 3,708 ms | 3,904 ms |
| html5ever 0.40.1 + rcdom (Rust) | 3.4 MiB | 3,683 ms | 3,669 ms | no engine |
| parse5 8.1.1 (Node) | 76.0 MiB | 11,867 ms | 11,792 ms | no engine |
| cheerio 1.2.0 (Node) | 76.7 MiB | 17,687 ms | 16,759 ms | 18,044 ms |

Links, tables and selectors are totals over all the pages, parse included. Memory is the peak of a
whole process per page, runtime included.

**Read this part first.** It is what stops the numbers being a lie.

- **aloha-html is not first at everything.** At 0.3.0, on an already parsed document, selectors are level
  with scraper (123 and 126 ms) and scraper is a little quicker at tables (25.5 to 28.7 ms). The lead in
  the query columns comes from parsing. A new process, start to exit, takes about as long as lexbor's
  (1.36 and 1.39 ms).
- **2.4x is over the whole corpus, not every page.** Against the LTO build with a new document per page,
  the geometric mean of the per-page ratios is 2.2x and 1,157 pages are under 2x.
- **The memory lead over native parsers is small.** Much of each figure is the process itself. The
  large gap is against Node.
- **Zero-copy.** Text and attribute values point into the decoded input, so a document keeps the
  whole source alive until it is dropped. Removed nodes and replaced strings stay in the arena too.
  That is part of the speed and memory figures. Great for parse, query, drop. A long-lived document
  that is edited over and over only grows.
- **One machine**, shared, scanning 16 bytes at a time with SIMD. No x86 or Linux figures.
- **One sample** of one crawl's captures, not weighted by traffic. No JavaScript was run, and
  scripting is off in every parser.
- **Inputs are UTF-8 copies and parsers are told so.** Letting aloha-html detect the encoding itself
  costs about 2%. Legacy decoding is not timed. No build used PGO.
- **Not quite the same work in the query columns.** scraper, x/net/html and cheerio also match inside
  `<template>`, so their counts differ on some pages.

An older, smaller run (22 pages, aloha-html v0.1.1) is in [bench/RESULTS.md](bench/RESULTS.md), with
[the other new parsers in Blood, and Parsec](bench/RESULTS.md#against-the-other-new-parsers-blood-0023).
aloha-html is not the only one.

To run the Common Crawl benchmark yourself, see [bench/cc/README.md](bench/cc/README.md).

## API in one screen

```blood
let d = aloha.parse(bytes)                       // sniffs the encoding; never fails
let d = aloha.parse_with(bytes, aloha.Options { encoding: aloha.encoding_for_label("sjis") })
let p = aloha.Parser.new()                       // or stream it
p.feed(chunk)
let d = p.finish()

let links = aloha.compile("ul.nav > li a[href]")?  // compile once, reuse
for a in links.select_all(d, d.root()) {
    let href = d.attribute(a, "href")             // Option<str>
    let label = d.text_content(a)
}
d.query_selector("ul")?                           // Option<u32>
d.query_selector_all("li:has(> a)")?              // Vec<u32>

// nodes are u32 ids; 0 means none
d.kind(n)  d.name(n)  d.data(n)  d.namespace_of(n)
d.parent(n)  d.first_child(n)  d.last_child(n)  d.next_sibling(n)  d.prev_sibling(n)
d.template_contents(n)  d.document_element()  d.quirks()  d.encoding()

let li = d.create_element("li")                   // also create_text, create_comment
d.set_attribute(li, "class", "new")               // remove_attribute
d.set_text_content(li, "hi")
d.append_child(ul, li)                            // insert_before, remove
d.set_inner_html(li, "<b>bold</b>")
d.inner_html(n)  d.outer_html(n)  d.to_html()
d.outer_html_into(n, out)                         // appends to a Vec<u8>

aloha.parse_fragment("<td>cell", "tr")
aloha.decode(bytes, .EucKr)                      // just the decoder
```

`Options`: `encoding` (from your HTTP header), `scripting`, `processing_instructions`, `max_depth`
(512), `max_formatting` (32), `hash_seed`.

Two debug views serve the conformance runner:

- `d.dump(n)` writes the children of `n` in the html5lib tree format. It recurses, so keep it away from
  hostile input parsed with `max_depth: 0`.
- `aloha.dump_tokens(text, state, last_start_tag)` runs only the tokenizer, starting in `state` (`.Data`
  for ordinary HTML), with `last_start_tag` as the tag that closes raw text. Each token ends with byte
  0xFE and its fields are separated by 0xFF, which UTF-8 never uses. Adjacent characters are joined, and
  attributes keep their source order.

A few other type names are visible (`Tree`, `Tokenizer` and friends). Blood has no package-private
types. They have no public fields or functions; ignore them.

What the screen above leaves out:

- **Input.** `parse_str(html)` takes text and skips encoding sniffing. `sniff(bytes)` returns the encoding
  the bytes seem to be in and the length of their byte order mark. `decode` does not look for a mark,
  and turns invalid bytes into U+FFFD. `encoding_for_label` ignores case and surrounding whitespace.
  A late `<meta charset>` cannot restart a streaming `Parser`, as it does `parse` and browsers, because
  the parser does not keep the bytes it was fed.
- **Options.** `scripting: true` treats `<noscript>` as a browser with JavaScript would.
  `processing_instructions: false` parses `<?a b?>` as a comment, as the standard used to. `max_depth: 0`
  removes the depth cap.
- **Reading.** `name(n)` is an element's tag as serialized (`foreignObject`), an instruction's target or a
  doctype's name; `is_named(n, "li")` compares it without allocating. `attribute_count(n)`,
  `attribute_name(n, i)` and `attribute_value(n, i)` go through attributes in order. `data` and
  `attribute_value` return bytes borrowed from the document. `text_content_into(n, out)` appends the text
  below `n`, or a text node's own data, to a `Vec<u8>`.
- **Changing.** `append_child(parent, child)` and `insert_before(parent, child, before)` move a child
  that is already in the tree. `before` 0 means at the end. They return `false` and change nothing if
  the result would not be a tree. A removed node stays usable, and `node_count()` still counts it.
- **Fragments.** The context can be `"svg path"` or `"math mi"`. The parsed nodes are the children of
  `document_element()`.
- **Selectors.** `select_all(d, n)` and `select_first(d, n)` look below `n`, in document order;
  `matches(d, n)` tests `n` itself. A selector that is not valid fails with `SelectorError { at }`, a
  byte offset into it.
- **Unclosed selectors.** As in browsers, the end of the text closes an open `[`, `(`, quote or comment, so
  `[title=b` means `[title=b]`. `selector.unclosed()` returns the byte offset of the innermost one left
  open, or `.None`. It is usually a typo or a selector cut short, so check it when selectors come from
  somewhere else. `query_selector` and `query_selector_all` cannot tell you: use `compile`.

## The CLI

[Set up](#set-up) builds it. From the clone:

```sh
./aloha select 'a[href]' page.html      # outerHTML of every match
./aloha count 'img[alt]' page.html
curl -s https://example.com | ./aloha text
./aloha pretty page.html
./aloha html page.html                  # parse and serialize, as a browser would
./aloha text 'p' page.html              # text of every match; from stdin, `text 'p' -`
```

Exit status: 0 found, 1 nothing matched, 2 you broke it. Set `NO_COLOR` to drain the red. The binary
is 877 KiB (Blood 0.0.23), a good part of it Chinese, Japanese and Korean lookup tables.

## Conformance

Run on Blood 0.0.27.

| suite | result |
|---|---|
| tree construction (web-platform-tests, `078ddfb`) | **1967 / 1973**, same when fed one byte at a time |
| tokenizer (html5lib-tests, `c5495c5`) | **7042 / 7042**, 4 skipped |
| encoding sniffing (html5lib-tests, same commit) | **82 / 82** |
| decoders against `encoding_rs` 0.8.44 | 23590 cases, **0 differences** |

- The six tree failures all need a JavaScript engine to run a `<script>` that edits the document
  during parsing: `scripted_adoption01` #1, `scripted_ark` #1, `scripted_foster01` #1 and #2,
  `scripted_webkit01` #1 and #2.
- The 4 skipped tokenizer cases contain lone surrogates, which UTF-8 input cannot hold.
  `xmlViolation.test` tests an optional XML coercion aloha-html does not do.
- Where a sniffing test expects the windows-1252 default for a pure ASCII file, aloha-html's UTF-8 counts
  as a pass: the text is identical.

```sh
blood run conform.main -- tree tests/tree-construction        # -c feeds 1-byte chunks; exits 1 for the six
blood run conform.main -- tokenizer tests/tokenizer
blood run conform.main -- encoding tests/encoding
blood run conform.main -- fuzz 100000                         # chunked against one-shot
cargo run --release --manifest-path tools/encdiff/Cargo.toml > /tmp/cases.bin
blood run conform.main -- decoders /tmp/cases.bin
```

## Other parsers' test suites

`./compat/run.sh` runs the test suites of parse5, cheerio, html5ever, scraper, golang.org/x/net/html
and lexbor against aloha-html, each next to the unmodified library, through adapters written for the
purpose. aloha-html does not ship those adapters, so this measures parser behaviour and is not a claim
that aloha-html drops into any of them. What passes, what fails and why is in
[compat/README.md](compat/README.md).

## Encodings

Every encoding in the WHATWG Encoding Standard, decode only: UTF-8, UTF-16, the single-byte family,
GBK, gb18030, Big5, EUC-JP, ISO-2022-JP, Shift_JIS, EUC-KR. A byte order mark wins, then
`Options.encoding`, then `<meta>` or `<?xml`, then UTF-8 if the bytes are valid UTF-8, else
windows-1252. A `<meta charset>` found late restarts `parse`; a streaming `Parser` cannot restart and
keeps its first guess. Decoding also turns CR and CRLF into LF, in `aloha.decode` too.

## Hostile input

Somebody will send you 80,000 unclosed `<b>` tags. aloha-html parses them and moves on.

- Open elements are capped at 512, as in browsers.
- A document can be up to 2 GiB of decoded text. Parsing stops with an assertion past that.
- **A deliberate departure from the standard:** at most 32 formatting elements stay open since the
  last cell or similar boundary, and rebuilding them has a budget set by the input size. Without
  this, some markup costs quadratic time and memory. None of the conformance cases or benchmark pages
  parses differently. `max_formatting: 0` turns both limits off.
- Names the standard does not know are hashed with SipHash. The key comes from the nanosecond clock
  unless you pass a `hash_seed` other than 0; pass bytes from your operating system if an attacker can
  time you.
- The tests in `bounds_tests.blood` hold pathological inputs to a time limit.

This is not a security audit. Blood is pre-alpha and so is this.

## What it does not do

- **Selectors:** types, `*`, `#id`, `.class`, attributes (all operators, `i`/`s`), all four
  combinators, `:not :is :where :has :root :empty :scope`, and the child and of-type families. No
  form or interaction pseudo-classes (`:checked`, `:disabled`, `:hover`), no pseudo-elements, no
  namespace prefixes.
- **No encoders**, so no form submission or URL query encoding.
- **No scripting, layout or networking.** It is a parser.

## Writing it in Blood

Noted on Blood 0.0.22, where it was written, except where it says otherwise. It went well. The first full test run passed, type checking takes seconds, SIMD (`u8x16 == byte`)
just works, and default release flags beat lexbor without tuning. The rough edges:

- **The inliner is touchy.** Adding the legacy decoders, which UTF-8 never runs, cost 12% of parse
  speed, because the hot loop stopped being inlined. `@inline(always)` on the hot functions bought it
  back.
- **Privacy is per file for methods and types, per package only for free functions.** So the internals
  are free functions, and their types are public but hollow.
- **A dependency may only declare its own namespace**, so the CLI and test tools are separate
  workspace members. That also keeps them out of installs.
- **No borrowed `str` from validated bytes.** Text accessors return `[u8]` or an owned `str`.
- **`std.json.Value` cannot list an object's keys.** The test runner re-encodes and reads the string.
- **On 0.0.23, growing a block over 2 MiB on macOS copies it**, so both copies are resident. aloha-html
  now reserves enough not to grow.
- **`??` binds looser than `==`**, so `env("X") ?? "" == ""` does not mean what it looks like.
- **`test` is a keyword**, so no field or parameter can have that name.
- **`std.bytes.find_byte3` was not inlined** and showed up at 11% of a profile; `scan.blood` replaces it.
- **`--lto thin` made an early version slower**, by up to 19%. PGO makes this one about 20% faster (measured on 0.0.23).

On duplication: Blood's `pkg/html` covers escaping and entity decoding. A draft,
[anomalyco/blood#1168](https://github.com/anomalyco/blood/pull/1168), proposes a partial parser there.

## What comes next

aloha-html is the parsing layer for Bloodwork, a headless browser driver being written in Blood. Things it
still needs from here:

- **To answer a DevTools-style protocol:** change notifications, the source position of a node, and
  parse errors. Node ids are already stable and never reused.
- **To run scripts:** a parser that pauses at `</script>` and accepts `document.write` (which also
  covers the six failing tests), mutation hooks, events, an id index, more of the DOM, and reclaiming
  removed nodes.

## Licence

MIT: see [LICENSE](LICENSE). The data taken from the WHATWG standards and the test suites keep their
own terms: see [NOTICE](NOTICE).
