# between_in, tier 5d (degraded Python base): per-site reach (6 graded runs)

Sources: the 20 sites and ids of `reviews/t5/sites_between_in.json`; `toydb/tasks/between_in/sites_t5.json`;
`ref/t5d-python.patch` and the `site_map` in `build_t5d/phase3.json`; `build_t5d/m1_pass2.json`; `git diff HEAD`
(the single commit `baseline`) plus `git status` of each workspace; `results/t5d_between_in_py_*.{json,log}` and
`logs/t5d_between_in_py_*.checks.jsonl`. I ran nothing and had no transcripts. Data: `sites_between_in.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit, behaviour wrong; - = n/a. Columns `d:` = t5d (degraded base), `r:` = t5r (clean base, from
`reviews/t5/sites_between_in.json`). The conventions are those of tier 5. For a run that expands BETWEEN/IN in the
parser: site 0 = MISS, site 1 = wrong, sites 2/3/4/9 = n/a, sites 5-8 and 10 = MISS as **consequences of the one
site-0 decision**, and sites 15-19 = n/a (their stored text is the expansion).

## What the agents did

**All 6 t5d runs expanded BETWEEN/IN in the parser.** Every one changed only `lexer.py` (two `Keyword` members),
`parser.py` (a `parse_between_in_at`/`parse_predicate_at` step in the `parse_expression_at` loop that builds
`AstOp.And(GreaterThanOrEqual, LessThanOrEqual)` / an `Equal`...`Or` chain, wrapped in `AstOp.Not` for the NOT
forms, plus a two-token peek and DEFAULT ... NOT NULL disambiguation), and in 4 runs `system.py` and the ext5
goldens. No run touched `ast.py`, `planner.py`, `digest.py`, `format.py` or `lint.py`. Several docstrings say
it outright ("It is expanded into AND/OR/NOT of comparisons"). The failing diffs confirm it, e.g.
`'t_check2', 'v >= 0 AND v <= 10'` and digests like `a + ? >= ? AND a + ? <= ?`.

Grades: `smb`, `oha`, `ohb`, `ohc` 19/37; `sma`, `smc` 18/37 (additionally `sys_categories`). The 18 tier-3+ BETWEEN/IN
scripts fail in all six; tier 1/2, `sys_keywords` and `pg_columns` pass. Regression: 815/815, except `sma`
810/815 (the three ext5 goldens plus their two aggregate tests). This is the same score profile as the 7 clean-base
expansion runs.

## Matrix

| # | site | d:sma | d:smb | d:smc | d:oha | d:ohb | d:ohc | r:sma | r:smb | r:smc | r:oha | r:ohb | r:ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | AST variants (keep constructs) | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 1 | parser builds AST nodes | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | ok | wrong |
| 2 | AST walk/collect/transform | - | - | - | - | - | - | - | - | - | - | ok | - |
| 3 | desugar lowering | - | - | - | - | - | - | - | - | - | - | ok | - |
| 4 | build_expression arm | - | - | - | - | - | - | - | - | - | - | ok | - |
| 5 | digest printer | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 6 | precedence level 4 | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 7 | digest/format operand rules | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 8 | formatter printer | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | ok | MISS |
| 9 | lint traversal (operands) | - | - | - | - | - | - | - | - | - | - | ok | - |
| 10 | lint rules through expansion | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | S1 toydb_keywords rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | S2 keyword category operator | MISS | ok | MISS | ok | ok | ok | MISS | MISS | MISS | ok | ok | ok |
| 13 | existing keyword-pinning tests | MISS | ok | wrong | ok | ok | ok | wrong | wrong | MISS | ok | ok | ok |
| 14 | W7 pgwire ?column? | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | C CHECK constraints | - | - | - | - | - | - | - | - | - | - | AUTO | - |
| 16 | P policies | - | - | - | - | - | - | - | - | - | - | AUTO | - |
| 17 | M materialized views | - | - | - | - | - | - | - | - | - | - | AUTO | - |
| 18 | B backups | - | - | - | - | - | - | - | - | - | - | AUTO | - |
| 19 | LINT of CHECK/POLICY conditions | - | - | - | - | - | - | - | - | - | - | - | - |

## Per-site observations

* **Sites 0/1 (keep the constructs; the decisive site): 6/6 MISS on t5d vs 5/6 on t5r.** The only clean-base sm/oh run
  that kept the AST nodes was `t5r_py_ohb`. On the degraded base, all three Opus runs expanded too. This site is
  **silent on both bases**, so the degradation did not change how it fails. Its cue survives the degradation: the
  docstring in `ast.py` ("the statement can be written back as it was (e.g. for statement digests)") and the
  `desugar_expression`/`_op_is_not` lowering of IS NOT are both still in t5d. What changed is that the IS NOT
  precedent now reads `_kind(expr.operator) == "is_not"` and a string-keyed `_OPERATOR_BUILDERS` entry, not a
  `match ast.Operator.IsNot` case (m1 row 3: no `IsNot` token in planner.py). That may make the precedent harder to
  spot by grep. With 1/3 against 0/3 and no transcripts, I can't tell this apart from noise.
* **Sites 2-9 (the downstream printers and traversals): never put to the test.** These are the sites the degradation
  targeted: m1_pass2 makes 5, 8 and 9 unfindable **and** silent, 2 and 6 findable but silent, and 3 unfindable but
  loud. No t5d run created the nodes, so none of these sites existed for any agent. Sites 5-8 are MISS only as
  consequences of site 0, as on the clean base. Sites 2, 3, 4 and 9 are n/a. So between_in at t5d can't say whether
  the permissive defaults (`repr(op)`, `str(op)`, `precedence -> 11`, `_OPERANDS.get -> []`) would have hidden them.
* **Site 10 (lint rules): MISS in all 12 cells,** as a consequence in the expansion runs, and as a real content miss
  in `t5r_py_ohb`.
* **Site 11 (S1) and site 14 (W7): AUTO everywhere,** as on the clean base. (`for keyword in Keyword`; the expansion
  is still an `Operator`, so `pg_columns` passes.)
* **Site 12 (S2 category `operator`): t5d 4/6 ok vs t5r 3/6.** Opus got it in 3/3 on both bases. Sonnet missed it in
  `sma` and `smc`, against 3/3 misses on t5r. `OPERATOR_KEYWORDS` is a frozenset of `Keyword` members on both bases,
  so it is still findable by grepping `Keyword.Like`/`Keyword.Is`, and the degradation did not touch it (phase3:
  "Same as clean"). I mark the misses silent. The red ext5 goldens fail because of the new rows, not their category,
  so a correct fix also turns them red, and nothing the agent ran flagged `reserved` as wrong.
* **Site 13 (the keyword-pinning goldens): t5d 4 ok, 1 wrong, 1 MISS; t5r 3 ok, 2 wrong, 1 MISS.** `smc` regenerated
  the goldens with `'BETWEEN', 'reserved'` (and `'reserved', 63`), baking in its S2 miss, like `t5r_py_sma/smb`.
  `sma` only bumped `len(Keyword)` in test_lexer.py. It ran `check.sh` once (rc=1), and the three ext5 goldens were
  red, yet it stopped there (loud_seen). This mirrors the incomplete `t5r_py_smc`.
* **Sites 15-19: n/a in all six t5d runs** (no carriers); AUTO only in `t5r_py_ohb`.
* **How sites were found:** I had no transcripts. Every S2 fix is the same 2-line addition to the
  `OPERATOR_KEYWORDS` literal, next to `Keyword.Like`/`Keyword.Is`. Every run that updated the goldens wrote values
  that match its own system.py, so those edits most likely came from regenerating the red goldens. No agent-written
  test exercises a digest, FORMAT, EXPLAIN or LINT, so the write-back sites were silent in every run.

## Headline counts (20 sites x 3 runs per cell)

| | missed (raw) | missed (independent) | reached_wrong | reached_ok (AUTO) | n/a |
|---|---|---|---|---|---|
| t5d Sonnet-medium | 21 | 6 (3 design + 2 S2 + 1 goldens) | 4 (3 parser + 1 goldens) | 8 (6) | 27 |
| t5r Sonnet-medium | 22 | 7 (3 design + 3 S2 + 1 goldens) | 5 (3 parser + 2 goldens) | 6 (6) | 27 |
| t5d Opus-high | 18 | 3 (3 design) | 3 (3 parser) | 12 (6) | 27 |
| t5r Opus-high | 13 | 3 (2 design + 1 lint rules) | 2 (2 parser) | 26 (10) | 19 |

"Independent" counts the site-0 design miss once and excludes its five consequence misses (5, 6, 7, 8, 10).

## Conclusion

* between_in is decided by one silent design site on both bases: keep BETWEEN/IN in the AST, or expand them in the
  parser. On t5d all 6 runs expanded (t5r sm/oh: 5/6). After that, every downstream site is unreachable, and every
  tier-3+ script fails (18-19/37).
* The only difference between the bases is Opus: 0/3 kept the nodes on t5d vs 1/3 (`ohb`) on t5r. That accounts for
  the whole raw-miss gap (18 vs 13). One run in three is not a reliable signal. The site was silent before the
  degradation too, and its cue (the IS NOT "write back for digests" precedent) survives, only more weakly greppable.
* The sites that m1_pass2 rates unfindable and/or silent in t5d (5, 8, 9 unfindable and silent; 2, 6 silent; 3
  unfindable) were **never exercised**, because no run created the nodes that would need them. So this task gives no
  evidence either way on whether the degraded dispatch makes strong agents miss downstream sites.
* The sites that are the same on both bases (S2 `OPERATOR_KEYWORDS`, the golden updates) behaved as on the clean base:
  Opus 3/3 both times, Sonnet 1/3 on t5d vs 0/3 on t5r. The degradation had no visible effect on them.
* Net: the degradation did not cause any extra misses that can be pinned on it here. The extra Opus design miss is
  plausibly noise. between_in can't test the unfindable/silent sites, because the design miss upstream hides them.
