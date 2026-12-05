# Tier 5d: does degraded code quality make strong agents miss sites in Python?

The question comes from the README claim that good architecture, consistent naming and predictable semantics might
do for agents what a type system does. Tier 5d reruns the tier-5 Python arm on a degraded copy of the base:
`toydb/tiers/t5d/` (`DEGRADE_SPEC.md`, `BUILD_REPORT.md`).

* **Held fixed:** behaviour (every script byte-identical), the work each task needs, every docstring and comment,
  the file layout and the public names.
* **Degraded:**
  * dispatch: string-keyed tables whose keys don't spell the class name, getattr visitors, isinstance chains;
  * naming drift between modules;
  * permissive defaults.
* **Effect on the code.** A sibling-name grep finds 34 of 63 compiler-flagged sites, against 63 of 63 on the clean
  base. 25 sites that crash when missed on the clean base fail silently instead.

Runs: 6 tasks × Sonnet-medium and Opus-high × 3 repeats = 36. They used the same prompt, `TASK.md`, README and
hidden tests as the tier-5 runs (`t5r_*`). All 36 finished. The isolation audit is clean: the only out-of-workspace
reads were 4 runs reading their own saved tool output, and every scratchpad write failed on the lock.

## Results

| Model | Degraded Python pass | Clean Python pass | Rust pass |
|---|---|---|---|
| Sonnet · medium | 1/18 | 3/18 | 4/18 |
| Opus · high | 6/18 | 4/18 | 10/18 |
| Both | 7/36 | 7/36 | 14/36 |

No difference in passes. Per model, p ≈ 0.6 (Sonnet) and 0.7 (Opus).

**Missed compiler-flagged sites** (per-site analysis `sites_<task>.{json,md}`; between_in excluded as at tier 5,
because every run rewrote it in the parser, so no new node existed):

| Model | Clean Python | Degraded Python | Rust |
|---|---|---|---|
| Sonnet | 2/15 runs (5 sites) | 3/15 runs (6 sites) | 0/15 |
| Opus | 0/15 | 1/15 (1 site) | 0/15 |

Every one of those misses is in CASE: the JSON writer, DESCRIBE typing and the nullability check. Of the 7 degraded
misses, 5 are at sites the degradation made both unfindable by grep and silent. So the mechanism the degradation
targets did produce misses, but only a handful.

**Unfindable sites were found anyway.** Across date, distinct, alter and release, every site the audit rates
unfindable by a sibling grep was reached by every run it applied to, including the 8 alter sites and the 11 release
sites. The analysts' reading: these sites sit in short dispatch tables and visitor classes, right next to sibling
entries (`_COLUMN_DESCRIBERS`, `_NodeEncoder._json_*`, `Estimator._rows_*`). An agent that opens the file sees
where the new entry belongs and follows the local key spelling. Grep findability underestimates reach when agents
read files rather than grep them.

**Cost didn't change.** Per run, on the degraded vs the clean base:

| Model | Turns | Output tokens | Total tokens, all 18 runs |
|---|---|---|---|
| Sonnet | 50 vs 53 | 37k vs 36k | 131M vs 140M |
| Opus | 72 vs 70 | 51k vs 49k | 223M vs 205M |

**Two smaller shifts**, both within noise at n = 3:

* Sonnet rewrote NOT LIKE in the parser in 3/3 release runs (clean 1/3). That skips five downstream sites, which on
  the degraded base are unspelled table keys with permissive defaults.
* One Sonnet alter run added ALTER to the only list a `DropTable` grep finds, a lint skip list. It is the one error
  that looks like the degradation's prediction coming true.

**Side result.** One Python Opus date run on the degraded base got the DESCRIBE "unknown operand" rule fully right.
On the clean base 0/3 Python Opus runs did, against 3/3 Rust. That weakens the tier-5 hint that Rust's `Option`
notation explains the gap (now Python 1/6 vs Rust 3/3).

## Haiku (18 more runs, added after the above)

Haiku-low ran the same 6 tasks × 3 on the degraded base. Per-site analysis: `sites_<task>_hl.{json,md}`.

| Haiku · low | Degraded Python | Clean Python | Rust |
|---|---|---|---|
| Passes | 0/18 | 0/18 | 1/18 |
| Hidden scripts passed | 533/750 | 527/750 | 550/750 |
| Runs that missed a compiler-flagged site (excl. between_in) | 10/15 | 6/15 | 0/15 |
| Flagged sites missed | 24 | 13 | 0 |
| …of them unfindable by sibling grep in the degraded base | 13 | 4 | — |
| …of them silent when missed in the degraded base | 17 | 11 | — |
| Turns per run · output tokens per run | 74 · 78k | 90 · 81k | 71 · 75k |

Passes can't move from zero, but site-finding got worse. Haiku missed nearly twice as many compiler-flagged sites,
and the new ones are the sites the degradation made unsearchable or silent:

* **CASE.** The JSON writer, DESCRIBE type and nullability were missed in 3/3 runs (clean 1/3). The transcripts
  show why: all three runs found sites by following crashes (a LINT traceback, then `grep "unknown expression"`).
  That search reaches every handler that still raises, and none of the ones that now quietly return None or False.
* **distinct and release.** Case-sensitive sibling greps (`Limit\b`, `Order\b`, `Insert\|CreateTable`) skipped
  lowercase string keys. One run grepped `digest.py` and `lint.py`, got nothing, and never opened either file.
  Sonnet and Opus reached these same sites 6/6 on the same base.
* **date and alter.** Unchanged: Haiku reached every unfindable site there, as the strong models did.

p ≈ 0.27 on runs with a miss, so this is a direction, not a result. It matches the pattern of every tier, though: the
compiler takes Haiku to every flagged site (Rust 0/15), clean Python leaves it missing some, and degraded Python
leaves it missing more.

## Reading

The degradation worked as designed: half the sites became ungreppable by sibling name, and most misses became
silent. Strong agents still found nearly everything, and the pass rate didn't move. They don't navigate by one
grep: they open the dispatching module, see the table or visitor, and add an entry where the siblings are. This
breaks with the code's *structure*, not its naming, and structure was held fixed. File layout, module boundaries,
module docstrings and one dispatcher per concern all stayed.

Haiku is different: it navigates by following crashes and by one literal grep, and degraded naming and silent defaults defeat exactly that.

So the claim needs narrowing. Naming consistency and predictable defaults, degraded realistically, mattered little
for Sonnet and Opus, and somewhat for Haiku, which leaned on them to find sites and has no compiler to fall back on. Layout and module structure were not tested: degrading them changes where code lives, and
would need a different experiment.

Caveats: n = 3 per cell, and the effects are a few site-runs. The degradation is moderate, about what real legacy
code looks like, and is not obfuscation.
