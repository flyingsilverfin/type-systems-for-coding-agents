# between_in, tier 5d (degraded Python base): per-site reach, Haiku-low runs

Sources: the 20 sites and ids of `reviews/t5/sites_between_in.json`; `toydb/tasks/between_in/sites_t5.json`;
`build_t5d/m1_pass2.json`; `git diff HEAD` (the single commit `baseline`) plus `git status` of
`runs/t5d_between_in_py_hl{a,b,c}`; `results/t5d_between_in_py_hl*.{json,log}`; and the three run transcripts
(agents a7d6127b, aac64fbd, aaf21b4e in `wf_d0bd4357-434`), read only to see how the agents searched. I ran nothing.
Data: `sites_between_in_hl.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit, behaviour wrong; - = n/a. Columns: `d:` = t5d Python Haiku, `r:py_` / `r:rs_` = clean-base t5r
Python / Rust Haiku (from `reviews/t5/sites_between_in.json`). rc = `rust_compiler_flags`. The tier-5 conventions
apply. For a run that expands BETWEEN/IN in the parser: site 0 = MISS, site 1 = wrong, sites 2/3/4/9 = n/a, sites
5-8 and 10 = MISS as **consequences of the one site-0 decision**, and sites 15-19 = n/a (their stored text is the
expansion).

## What the agents did

**All 3 t5d Haiku runs expanded BETWEEN/IN in the parser.** Each added `Keyword.Between`/`Keyword.In`, a
two-token `Peekable.peek_second` (and changed `peeked.pop()` to `pop(0)`), an `in_default` flag for the
DEFAULT ... NOT NULL rule, and a membership step in the `parse_expression_at` loop (`parse_membership_at` /
`parse_between_or_in_at`). That step builds `AstOp.And(GreaterThanOrEqual, LessThanOrEqual)` or an
`Equal`...`Or` chain, wrapped in `AstOp.Not` for the NOT forms. No run touched `ast.py`, `planner.py`,
`digest.py`, `format.py` or `lint.py`. All three transcripts state the design up front ("Desugaring into existing
AST operators fits the spec's 'defined by expansion' wording"). Only `hlb` edited `system.py`. All three bumped
`len(Keyword)` and regenerated the three ext5 goldens with `UPDATE_GOLDENFILES=1`.

Grades: `hlb` 19/37; `hla`, `hlc` 18/37 (additionally `sys_categories`). The 18 tier-3+ BETWEEN/IN scripts fail
in all three (diffs: `check t.t_check1: v >= 0 AND v <= 10`, `'t_check2', 'v >= 0 AND v <= 10'`). Tier 1/2,
`sys_keywords` and `pg_columns` pass. Regression 815/815 in all three; the last `check.sh` was green in all three.
This is the same score profile as the 15 clean-base expansion runs and the 6 t5d Sonnet/Opus runs.

## Matrix

| # | site | rc | d:hla | d:hlb | d:hlc | r:py_hla | r:py_hlb | r:py_hlc | r:rs_hla | r:rs_hlb | r:rs_hlc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | AST variants (keep constructs) |  | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS |
| 1 | parser builds AST nodes |  | wrong | wrong | wrong | ok | wrong | wrong | wrong | wrong | wrong |
| 2 | AST walk/collect/transform | Y | - | - | - | ok | - | - | - | - | - |
| 3 | desugar lowering | Y | - | - | - | ok | - | - | - | - | - |
| 4 | build_expression arm | Y | - | - | - | AUTO | - | - | - | - | - |
| 5 | digest printer | Y | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS |
| 6 | precedence level 4 | Y | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS |
| 7 | digest/format operand rules |  | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS |
| 8 | formatter printer | Y | MISS | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS |
| 9 | lint traversal (operands) | Y | - | - | - | ok | - | - | - | - | - |
| 10 | lint rules through expansion |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | S1 toydb_keywords rows |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 12 | S2 keyword category operator |  | MISS | ok | MISS | ok | MISS | ok | ok | ok | MISS |
| 13 | existing keyword-pinning tests |  | wrong | ok | wrong | ok | wrong | ok | ok | ok | wrong |
| 14 | W7 pgwire ?column? |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | C CHECK constraints |  | - | - | - | AUTO | - | - | - | - | - |
| 16 | P policies |  | - | - | - | AUTO | - | - | - | - | - |
| 17 | M materialized views |  | - | - | - | AUTO | - | - | - | - | - |
| 18 | B backups |  | - | - | - | AUTO | - | - | - | - | - |
| 19 | LINT of CHECK/POLICY conditions |  | - | - | - | - | - | - | - | - | - |

## Per-site observations

* **Sites 0/1 (keep the constructs; the decisive site): t5d 3/3 MISS vs t5r Python 2/3 and t5r Rust 3/3.** The
  only clean-base Haiku run that kept AST nodes was `t5r_py_hla`. On t5d no Haiku run did. The transcripts show the
  cue was available and still lost to the spec's wording ("defined by expansion"). `hlb` read `ast.py` in full,
  including the IS NOT docstring ("the statement can be written back as it was (e.g. for statement digests); the
  planner lowers it"), and expanded anyway. `hla` and `hlc` never saw that docstring. They grepped
  `Like`/`Equal`/`Operator` in `ast.py` and `parser.py`, and grep finds no `IsNot` in `planner.py` on t5d (m1
  row 3). Nothing the agents ran showed a failure here, so I mark it silent. But two runs did **see** the expansion
  written back and accepted it: `hla` ran `FORMAT` and got `SELECT 2 >= 1 AND 2 <= 3 AND TRUE` ("FORMAT emits an
  equivalent expansion that re-parses correctly"). `hlc` hand-wrote a probe that expected
  `CHECK (v >= 1 AND v <= 5)` in `schema` output, and it passed. The degradation did not hide this site. The agents
  read the expansion as the intended behaviour.
* **Sites 2-9 (the downstream printers and traversals the degradation targeted): never put to the test.** m1_pass2
  rates 5, 8 and 9 unfindable and silent on t5d, 2 and 6 findable but silent, 3 unfindable but loud, and 4 findable
  and loud. No t5d Haiku run created nodes, so none of these sites existed for them. Sites 5-8 are MISS only as
  consequences of site 0, and 2/3/4/9 are n/a, exactly as in the clean-base expansion runs. So between_in can't tell
  whether the permissive defaults (`repr(op)`, `str(op)`, `precedence -> 11`, `_OPERANDS.get -> []`) would have
  hidden them from Haiku. The only clean Haiku AST run (`t5r_py_hla`) reached all of them, while they were still loud.
* **Site 10 (lint rules): MISS in all 9 Haiku cells.** It is a consequence miss in the expansion runs, and a real
  content miss in `t5r_py_hla`.
* **Site 11 (S1) and site 14 (W7): AUTO on both Python bases** (`for keyword in Keyword`; the expansion is still an
  `Operator`). Rust Haiku edited `Keyword::ALL` (ok) in 3/3.
* **Site 12 (S2 category `operator`): t5d 1/3 ok vs t5r Python 2/3 and Rust 2/3.** All three t5d agents found
  `OPERATOR_KEYWORDS`, which the degradation left untouched (a frozenset of `Keyword` members, as on the clean base).
  `hlb` grepped `keyword_category` and added both keywords. `hla` grepped `Keyword` in the tests, reached
  `test_system.py` and then `system.py`, and **added Between/In, then reverted the edit**. The red ext5 goldens showed
  `'operator', 7`, and it read the spec's "only the keyword pin may change" as forbidding that ("The operator-category
  change shifts more golden output than the spec allows ... reverting"). `hlc` printed `system.py` lines 160-240,
  `OPERATOR_KEYWORDS` included, and made no edit. I mark both misses silent. The goldens go red with and without the
  right category, so nothing the agents ran told them `reserved` was wrong. `hla`'s miss is a spec-reading error, not
  a findability error.
* **Site 13 (keyword-pinning goldens): t5d 1 ok, 2 wrong vs t5r Python 2 ok, 1 wrong.** `hla` and `hlc` regenerated
  the goldens with `'BETWEEN', 'reserved'` and `'reserved', 63`, which bakes their S2 miss into the expectations, as
  `t5r_py_hlb` and `t5r_rs_hlc` did. `hlb` regenerated them with the `operator` rows. In every Haiku run, site 13
  follows site 12.
* **Sites 15-19: n/a in all three t5d runs** (no carriers), and AUTO only in `t5r_py_hla` (15-18).

## Headline counts (20 sites x 3 runs per column group)

| | missed (raw) | missed (independent) | reached_wrong | reached_ok (AUTO) | n/a |
|---|---|---|---|---|---|
| t5d Python Haiku | 20 | 5 (3 design + 2 S2) | 5 (3 parser + 2 goldens) | 8 (6) | 27 |
| t5r Python Haiku | 14 | 4 (2 design + 1 lint rules + 1 S2) | 3 (2 parser + 1 goldens) | 24 (11) | 19 |
| t5r Rust Haiku | 19 | 4 (3 design + 1 S2) | 4 (3 parser + 1 goldens) | 10 (3) | 27 |

"Independent" counts the site-0 design miss once and leaves out its five consequence misses (5, 6, 7, 8, 10).
Hidden-script scores: t5d Haiku 18/19/18; t5r Python Haiku 34/18/19 (by the tier-5 grades note); all expansion
runs 18-19/37.

## Conclusion

* Haiku missed slightly more on the degraded base: 20 raw / 5 independent on t5d vs 14 / 4 on t5r Python. Almost all of the gap is one run: `t5r_py_hla` kept the AST nodes on the clean base, and no t5d Haiku
  run did. With 1/3 vs 0/3 that is within noise.
* On t5d, Haiku-Python now looks like Rust Haiku on the clean base (19 raw, 3/3 expansion). The decisive site 0 is
  silent on both bases and in both languages.
* The extra misses are **not** on the sites that m1_pass2 rates unfindable or silent because of the degradation
  (5, 8, 9; 2, 6). Those sites were never reachable, because every run expanded upstream. So between_in gives no
  evidence either way on the degraded dispatch.
* The transcripts show why site 0 was missed: the spec's "defined by expansion" wording, not findability. `hlb` read
  the IS NOT write-back docstring and still expanded. `hla` and `hlc` saw expansion text in FORMAT/`schema` output
  and accepted it.
* S2 (left as on the clean base) was found by grep in 3/3 t5d runs. `hla` reverted a correct edit over the golden
  diff, and `hlc` read past it: 1/3 ok vs 2/3 on t5r. That is spec-reading and content noise, not a degradation
  effect.
* Net: no miss here can be pinned on the degradation. between_in can't test the unfindable/silent sites, because
  the design miss upstream hides them.
