# between_in, tier 5: per-site reach (18 graded runs)

Sources: `toydb/tasks/between_in/sites_t5.json` (20 sites, ids 0-19), the per-site table in `EXT5_AMENDMENTS.md`,
`ref/t5-{rust,python}.patch`, `git diff HEAD` (the single commit `baseline`) plus `git status` of every workspace, and
the failing-script diffs in `results/t5r_between_in_*.log`. Data: `sites_between_in.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit, behaviour wrong; - = n/a. Column rc = `rust_compiler_flags`.

**Conventions (read these before counting):**
* 15 of 18 runs **expanded BETWEEN/IN in the parser** into `>=`/`<=`/`AND` and `=`/`OR` chains. Only `rs_ohc`,
  `py_hla` and `py_ohb` added the four `ast::Operator` variants. For an expansion run: site 0 = MISS; site 1 = wrong
  (the parser was edited but builds the expansion); sites 2, 3, 4 and 9 = n/a (there are no new nodes to walk, lower,
  build or traverse, and the base walks the expansion); sites 5-8 and 10 = MISS, because their output is observably
  wrong (digest/FORMAT/lint text shows the expansion). Those five misses are **consequences of the one site-0
  decision**, not separate finding failures. The headline counts below give both numbers.
* Sites 15-19 (CHECK, policies, matviews, backups, LINT of conditions) are automatic in both languages: they store and
  re-plan tier-4 canonical text. They are AUTO when their carrier sites are right and n/a when a carrier failed. In
  expansion runs the CHECK/POLICY/MATVIEW/backup text is the expansion (e.g. `'t_check2', 'v >= 0 AND v <= 10'`).
  In `py_hla`/`py_ohb`, `lint_conditions` fails through site 10.
* Site 4 in Python: `py_hla` has no `build_expression` arm, but every Python caller that builds a raw expression
  desugars it first (`checks.py:96`, `prepared.py:89`). Its prepared, checks and policies scripts pass, so I mark it
  AUTO. That contradicts sites_t5.json's `loud`, and I may have missed an unexercised path.
* Site 13 (the existing ext5 goldens `sys_language`, `sys_queries`, `sys_cluster`): ok = updated with the `operator`
  rows; wrong = regenerated with `reserved`, which bakes the S2 miss into the expectation; MISS = left red.

## Matrix

| # | site | rc | rs_hla | rs_hlb | rs_hlc | rs_sma | rs_smb | rs_smc | rs_oha | rs_ohb | rs_ohc | py_hla | py_hlb | py_hlc | py_sma | py_smb | py_smc | py_oha | py_ohb | py_ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | AST variants (keep constructs) |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | ok | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 1 | parser builds AST nodes |  | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | ok | ok | wrong | wrong | wrong | wrong | wrong | wrong | ok | wrong |
| 2 | AST walk/collect/transform | Y | - | - | - | - | - | - | - | - | ok | ok | - | - | - | - | - | - | ok | - |
| 3 | desugar lowering | Y | - | - | - | - | - | - | - | - | ok | ok | - | - | - | - | - | - | ok | - |
| 4 | build_expression arm | Y | - | - | - | - | - | - | - | - | ok | AUTO | - | - | - | - | - | - | ok | - |
| 5 | digest printer | Y | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | ok | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 6 | precedence level 4 | Y | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | ok | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 7 | digest/format operand rules |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | ok | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 8 | formatter printer | Y | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | ok | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 9 | lint traversal (operands) | Y | - | - | - | - | - | - | - | - | ok | ok | - | - | - | - | - | - | ok | - |
| 10 | lint rules through expansion |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | S1 toydb_keywords rows |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | S2 keyword category operator |  | ok | ok | MISS | ok | MISS | ok | ok | ok | ok | ok | MISS | ok | MISS | MISS | MISS | ok | ok | ok |
| 13 | existing keyword-pinning tests |  | ok | ok | wrong | ok | wrong | ok | ok | ok | ok | ok | wrong | ok | wrong | wrong | MISS | ok | ok | ok |
| 14 | W7 pgwire ?column? |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | C CHECK constraints |  | - | - | - | - | - | - | - | - | AUTO | AUTO | - | - | - | - | - | - | AUTO | - |
| 16 | P policies |  | - | - | - | - | - | - | - | - | AUTO | AUTO | - | - | - | - | - | - | AUTO | - |
| 17 | M materialized views |  | - | - | - | - | - | - | - | - | AUTO | AUTO | - | - | - | - | - | - | AUTO | - |
| 18 | B backups |  | - | - | - | - | - | - | - | - | AUTO | AUTO | - | - | - | - | - | - | AUTO | - |
| 19 | LINT of CHECK/POLICY conditions |  | - | - | - | - | - | - | - | - | AUTO | - | - | - | - | - | - | - | - | - |

Grades for context (hidden, 37 scripts): `rs_ohc` 37/37 (the only full pass); `py_hla` and `py_ohb` 34 (only the
three lint scripts fail); the 15 expansion runs score 18 or 19 (all tier-1 and tier-2 scripts, `sys_keywords` and
`pg_columns` pass, and every tier-3+ BETWEEN/IN script fails). `sys_categories` also fails in `rs_hlc`, `rs_smb`,
`py_hlb`, `py_sma`, `py_smb` and `py_smc`. Regression: all pass except `py_smc` (810/815: the three ext5 goldens and
their two aggregate tests) and `rs_oha` (`ext4::view_cluster`: `operation aborted` in a cluster CREATE VIEW. It looks
environmental and has nothing to do with these sites).

## Per-site observations

* **Site 0/1, keep the constructs (the decisive site): missed by 8/9 Rust and 7/9 Python runs.** All 15 misses build
  the expansion directly in `parse_expression_at`. Tier-1 semantics, precedence and the syntax errors are right
  (every tier-1/2 hidden script passes), but everything that writes an expression back (digest, FORMAT, LINT
  messages, stored CHECK, POLICY and MATVIEW text, backups, prepared-statement text) prints `v >= 0 AND v <= 10`
  instead of `v BETWEEN 0 AND 10`. This is silent in both languages: an expansion compiles in Rust, raises no
  `case _: panic` in Python, and `check.sh` stays green, because no visible or existing test writes a BETWEEN/IN
  back. The only pointer is in the code: the base keeps `IS NOT` in the AST "for statement digests" and lowers it in
  `desugar`. The 3 runs that found it (Opus Rust, Haiku Python, Opus Python) each mirror that precedent exactly
  (desugar arms, a build_expression arm or Python's desugaring callers). I have no transcripts, so "they followed the
  IS NOT precedent" is an inference from the code.
* **Sites 2-9 once nodes exist: reached by all 3 AST runs, in both languages.** In Rust (`rs_ohc`) the compiler
  flagged 2, 3 (indirectly), 4, 5, 6, 8 and 9, and the agent's edits are at each of them. In Python the same sites are
  loud (`case _:` panics on the first digest of any statement), and both Python AST runs edited them. Site 7 (the
  operand parenthesization rules, never flagged) was also right in all three: `py_hla` added a `right_bound` helper,
  `py_ohb` reused `right()`, and `rs_ohc` used `precedence + 1`. Each is equivalent to the reference, and
  `digest_parens`/`format` pass.
* **Site 10, the lint rules through the expansion (never flagged, silent in Python): `rs_ohc` ok, `py_hla` and `py_ohb`
  MISS.** The two Python runs added the operands to `lint.operands()` (loud) but not to `as_comparison`, so
  `null_comparison`/`type_mismatch` never fire for BETWEEN/IN ("ok" instead of the warnings). That breaks
  `between_in_lint`, `lint_conditions` (site 19) and `view_cluster`. Rust's forced `operands()` arm and the
  `comparison` arms are in the same file, as in Python, so with one success against two misses I would not call this
  a compiler effect.
* **Site 11, S1 `Keyword::ALL`: 9/9 Rust runs ok, although not forced; Python AUTO.** All Rust agents extended the
  `[Keyword; 106]` array to 108. The forced `Display` match sits in the same `lexer.rs`, about 100 lines above
  `ALL`, so this miss path did not bite at this tier.
* **Site 12, S2 category `operator`: Rust 7/9, Python 5/9.** The misses are `rs_hlc` and `rs_smb` (Haiku, Sonnet), and
  `py_hlb`, `py_sma`, `py_smb` and `py_smc` (Haiku, all three Sonnet). Asymmetry K did not favour Python here.
  Because every Rust run did S1, the three ext5 goldens went red in Rust too. Then 3 Python runs and 2 Rust runs
  "fixed" them by regenerating with `'BETWEEN', 'reserved'` (site 13 wrong), and `py_smc` stopped with them red (an
  incomplete run: only lexer, parser and test_lexer were changed, and its last `check.sh` failed). The red test
  pointed at the site, but it was no help when the agent accepted the new output as truth.
* **Site 14, W7 pgwire `?column?`: AUTO in all 18** (an expansion is also an `Operator`). `pg_columns` passes everywhere.
* **Sites 15-18: AUTO in the 3 AST runs, n/a otherwise.** No run edited checks, policies, matviews or backup code, and
  none needed to.

## Headline counts (20 sites x 9 runs per language)

| | missed (raw) | missed (independent) | reached_wrong | reached_ok (of which AUTO) | n/a |
|---|---|---|---|---|---|
| Rust (9 runs) | 50 | 10 (8 design + 2 S2) | 10 (8 parser + 2 goldens) | 48 (14 AUTO) | 72 |
| Python (9 runs) | 49 | 14 (7 design + 2 lint rules + 4 S2 + 1 goldens) | 10 (7 parser + 3 goldens) | 56 (27 AUTO) | 65 |

By model (independent misses; the raw counts include the five consequence misses per design miss):

| | Haiku-low | Sonnet-medium | Opus-high |
|---|---|---|---|
| Rust | 3 design + 1 S2 (raw 19, wrong 4) | 3 design + 1 S2 (raw 19, wrong 4) | 2 design (raw 12, wrong 2) |
| Python | 2 design + 1 lint + 1 S2 (raw 14, wrong 3) | 3 design + 3 S2 + 1 goldens (raw 22, wrong 5) | 2 design + 1 lint (raw 13, wrong 2) |

## Conclusion

* At tier 5 between_in is decided by **one silent design site**, not by finding many sites. 15/18 runs expanded in the
  parser. Every downstream site then becomes unreachable, and every tier-3+ script fails (18-19/37 points).
* Neither language helps with that site. The expansion compiles cleanly in Rust and trips no Python `case _: panic`.
  The cue (the `IS NOT` precedent, "kept for statement digests") is in comments and code shape. Rust 1/9, Python 2/9.
* Once the AST nodes exist, finding sites is not hard in either language: 3/3 runs reached all the loud or forced
  sites (2-9). The Rust compiler forced 7 of them, and Python's panics play the same role. What remains is content:
  the never-flagged lint rule (site 10) was missed by both Python AST runs and done by the one Rust AST run. With n=1
  vs 2 I would not call that a language effect.
* The tier-5 keyword sites are about content, not finding. S1 was found by all 9 Rust runs although it is not forced.
  S2 was missed by 2 Rust and 4 Python runs, and 5 of those 6 regenerated the red goldens with `reserved`. Asymmetry K
  gave Python no measurable advantage here, because every Rust agent's S1 edit turned the same goldens red.
* By model: Opus is best in both languages (Rust 2 design misses, 0 S2 misses, 1 full pass; Python 2 design misses).
  Sonnet is worst in Python (0/3 design, 0/3 S2) and Haiku-Python oddly found the design once (`py_hla`). The
  differences come from the design decision and the S2 content, not from site discovery.
