# Tier 5: did the Rust–Python difference come from the type system?

Rust passed 15 of 54 runs and Python 7 of 54, a gap of +8. Every cell where the two languages differ in passes (task ×
model, 3 repeats per language) was traced to the sites that decided it, using the per-site files
`sites_<task>.json`, the grades, and for `alter` and `date` the code and transcripts.

## Per cell

| Cell | Rust − Python | What decided it | Type system? |
|---|---|---|---|
| distinct · Haiku | 1 − 0 | `py_hla` failed **only** on two compiler-flagged sites it missed (the digest printer for `SELECT DISTINCT` and `f(DISTINCT x)`). Rust Haiku was forced to both. | **Yes, compiler helped (+1)** |
| distinct · Sonnet | 1 − 3 | `rs_sma` and `rs_smb` failed only on content at forced JSON sites (aggregate op casing; an extra field in the JSON node). Python's generic JSON fallback handled both automatically and correctly. | **Yes, the compiler cost Rust (−2)** |
| alter · Sonnet | 2 − 0 | `py_smb` and `py_smc` failed **only** because ALTER isn't in the change log; `py_sma` also had digest/FORMAT content wrong. | No: base asymmetry (below) |
| alter · Opus | 1 − 0 | All three Python Opus runs miss the change log (`py_ohb` and `py_ohc` only that; `py_oha` also statistics). Rust `oha`/`ohb` miss it too; `ohc` records it. | No: base asymmetry |
| date · Opus | 2 − 0 | All three Python Opus runs failed **only** on DESCRIBE of date arithmetic with an operand of unknown type (`d + (NULL + 1)` is DATE, by the module doc). All three Rust Opus runs got it right; Rust `ohc` failed on an unrelated column name. | Maybe, a soft effect (below) |
| between_in · Opus | 1 − 0 | Both `rs_ohc` and `py_ohb` kept BETWEEN/IN as AST nodes. `py_ohb` then missed the silent lint rule, which no type checks. | No: silent site, chance |
| release · Opus | 3 − 2 | `py_oha` rewrote NOT LIKE in the parser, a design choice nothing flags in either language (Rust Haiku made it 3 times). | No |
| release · Sonnet | 1 − 0 | DESCRIBE type of bool_and/bool_or: wrong in 5 of 6 Sonnet runs, both languages; `rs_smc` happened to get it right. | No: content, chance |
| distinct · Opus | 3 − 2 | `py_ohb` added a separate `"distinct": true` key at a JSON site it did reach. | No: content, chance |
| **Total** | **+8** | | |

## By cause

| Cause | Net passes for Rust |
|---|---|
| Compiler-checked types: a flagged site Python missed and that alone failed the run | **+1** (Haiku distinct) |
| Compiler-checked types: a forced site filled wrongly where Python's fallback was automatically right | **−2** (Sonnet distinct) |
| Base asymmetry: Python's unit test `test_kind` pins the list of change kinds | **+3** (alter) |
| Option spelling in DESCRIBE (soft, unverified) | **+2** (Opus date) |
| Silent sites and content, no type involvement (looks like chance at n = 3) | **+4** |

**Net effect of the compiler on passes: −1.** None of the 8-run gap, and none of Opus's 10 vs 4, comes from the
compiler catching something Python agents missed. The only rescue was one Haiku run. At the level of sites, though,
the help is real: Python missed compiler-flagged sites in 6/15 Haiku runs and 2/15 Sonnet runs, against 0 in Rust.
It rarely turns into a pass, because those runs fail elsewhere too.

## The change log: a base asymmetry, not types (corrects the tier-4 reading)

Python's base has `tests/sql/engine/test_changes.py::test_kind`, which asserts the exact list of `ChangeKind` values.
Rust has no equivalent test: a Rust test can't enumerate enum variants without extra machinery. Python agents
treated that test as a reason not to add an `alter_table` kind:

* tier 5: `py_hla`, `py_hlb`, `py_oha`, `py_sma` say so explicitly. `py_sma`: "`test_kind` pins the list of change
  kinds, so I did not add one". `py_oha`: "adding a new change kind would have broken the existing test_kind test".
* tier 4: `py_hlb`, `py_ohb`, `py_ohc` say so too.

Result: Python recorded ALTER in the change log in 0/9 runs at tier 5 (0/9 at tier 4); Rust did in 4/9 (8/9 at
tier 4). Tier 4's report guessed that Rust's data-carrying `enum Change` made the variant look natural; the
transcripts show the main driver is the Python-only pinning test. The pinning test reflects a real language
difference (Python can iterate an enum, Rust can't), but it is a property of the test suite, not of type checking.
Remove the pinning test (or add an equivalent Rust test) and this site should even out.

## Date DESCRIBE: perhaps types as notation

The rule ("an operand of unknown type may return values of any type") is in the module doc of both languages. The
three Rust Opus runs wrote it as patterns over `Option<DataType>`, e.g.
`(true, Some(Date), Some(Integer) | None)`, so the unknown case is a visible value of the type being matched.
The three Python Opus runs wrote `case (Expression.Add(), DataType.Date, DataType.Integer)` and never matched `None`,
although `operand()` is annotated `DataType | None`. This is not compiler enforcement: both use a catch-all, and no
Rust error points there. It may be that Rust's `Option` makes the unknown case harder to overlook. Two things cut
against reading much into it: Rust Haiku and Sonnet got it wrong 6/6, and n = 3 (3/3 vs 0/3, p = 0.1). No reasoning
about it appears in the transcripts.

## Reading

At tier 5 the type checker's net contribution to passes is about zero (+1 −2). The Rust lead comes from:

* a test-suite asymmetry: the change-kind pinning test;
* possibly from `Option` making an "unknown" case visible;
* otherwise from silent semantic sites and content, which with 3 repeats look like noise.

The site-level result stands: the compiler reliably takes weak models to the sites it names. But at this scale the
runs that get there fail on something else, so it hardly shows up in passes.
