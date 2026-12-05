# Tier 5d per-site reach: `release`

6 graded tier-5d Python runs (Sonnet-medium `sm`, Opus-high `oh`, repeats a/b/c) on the degraded base, 43 sites
with the tier-5 ids (`reviews/t5/sites_release.json`). Each cell comes from the agent's `git diff HEAD` (HEAD is the
commit named "baseline") plus untracked files, which are only the agents' own task tests. I then checked each cell
against the failing hidden scripts in `results/t5d_release_py_*.log`. I attributed every failing diff line. To find
the other causes, I normalised away the NOT LIKE spelling (`NOT a LIKE b` vs `a NOT LIKE b`, plus the digests that
merge once the spelling is lost). No agent transcripts exist in the bench tree, so "how found" below is inferred from
the code only. Machine-readable version: `sites_release.json`.

Cells: `ok` = reached and correct. `AUTO` = the base handles it with no edit. `wrong` = edited, content wrong.
`MISS` = missed. `-` = n/a (sites 1, 2, 13, 17 and 18 need a NotLike variant, so they are n/a where site 0 was
missed, as in tier 5). The t5r columns are copied from the tier-5 analysis.

| # | site | t5d sma | t5d smb | t5d smc | t5d oha | t5d ohb | t5d ohc | t5r sma | t5r smb | t5r smc | t5r oha | t5r ohb | t5r ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | NotLike AST variant | MISS | MISS | MISS | ok | ok | ok | ok | MISS | ok | MISS | ok | ok |
| 1 | NOT LIKE lowering + planner arm | - | - | - | ok | ok | ok | ok | - | ok | - | ok | ok |
| 2 | digest NOT LIKE (prec 4) | - | - | - | ok | ok | ok | ok | - | ok | - | ok | ok |
| 3 | digest IF NOT EXISTS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | digest INSERT SELECT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 5 | JSON abs/length/lower/upper | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | JSON bool_and/bool_or | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 7 | JSON CreateTable flag | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | desugar pass: flag + INSERT source | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 9 | stats/EXPORT/IMPORT/digest rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 10 | statement expressions (params) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 11 | InsertSource Clone | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | shared traversal: query half | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 13 | format NOT LIKE | - | - | - | ok | ok | ok | ok | - | ok | - | ok | ok |
| 14 | format IF NOT EXISTS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | format INSERT SELECT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | lint INSERT SELECT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 17 | lint like_without_wildcard via NOT LIKE | - | - | - | ok | ok | MISS | ok | - | MISS | - | ok | MISS |
| 18 | lint NOT LIKE operands | - | - | - | ok | ok | ok | ok | - | ok | - | ok | ok |
| 19 | describe fn types | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | describe fn nullability | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 21 | describe bool_and/or types | wrong | wrong | wrong | ok | ok | wrong | wrong | wrong | wrong | ok | ok | ok |
| 22 | describe bool_and/or nullability | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | F/L generic calls, is_constant | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | estimates | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | change log | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | views | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | plan cache tables | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | session classification etc. | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 29 | U4 accesses INSERT SELECT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 30 | A3 audit objects INSERT SELECT | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | U5 owner kept: plain | ok | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 32 | U5 owner kept: EXECUTE | ok | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 33 | U5 owner kept: EXPLAIN ANALYZE | ok | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 34 | S3 toydb_functions rows | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 35 | pinning tests (sys_language etc.) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 36 | C4 checks kept by IF NOT EXISTS | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | C5 checks of INSERT SELECT rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | P1/P2 policies | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 39 | W pgwire | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 40 | B7 backups | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 41 | M matviews | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 42 | R3 profiles | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Headline counts (non-automatic sites)

| | missed | reached_wrong | hidden scripts passed |
|---|---|---|---|
| t5d Sonnet (sm) | 6 (sma: 0; smb: 0, 31, 32, 33; smc: 0) | 3 (site 21 x3) | 32, 29, 32 of 43 |
| t5r Sonnet (sm) | 2 (smb: 0; smc: 17) | 3 (site 21 x3) | |
| t5d Opus (oh) | 1 (ohc: 17) | 1 (ohc: 21) | 43, 43, 42 of 43 |
| t5r Opus (oh) | 2 (oha: 0; ohc: 17) | 0 | |

Two caveats change the reading:

* **Sites 0 and 17.** Site 0 is a design choice, and site 17 has no hidden script. Without them, t5d has 3 misses,
  all in `smb` (U5 31/32/33, one omission across three paths), and t5r has 0.
* **Sonnet's site 17 can't be compared.** Site 17 is n/a in all three t5d Sonnet runs because none of them kept the
  variant.

## Failing scripts, attributed

* **sma and smc** fail 11 scripts: `release_{changes,describe,digests,ext_tables,format,lint,not_like_digests,prepared,views}`
  and the `ext`/`ext4` cluster scripts. Once the spelling is normalised, every diff is NOT LIKE text (site 0)
  except two `release_describe` rows: `bool_and(name)` and `bool_or(NULL)` report BOOLEAN instead of NULL (site 21).
* **smb** fails the same 11 scripts plus `release_owner_kept`, `_execute` and `_profile`. In each of those three
  the script expected `INSERT` to fail, but it succeeded. The non-owner who ran the no-op IF NOT EXISTS became the
  owner.
* **ohc** fails only `release_describe`, on three rows. Two are site 21: `bool_or(z)` and `bool_and(an)` over view
  columns of unknown type give NULL where BOOLEAN is expected. The third is off-list. ohc also changed
  `describe._not_type` to type `NOT (a LIKE b)` through `_like_type`, so `DESCRIBE EXECUTE pd (NULL, NULL)` types
  `upper(name) NOT LIKE $2` as NULL instead of BOOLEAN. The base's `logical_type` path, which oha and ohb leave
  alone, gives BOOLEAN.
* **oha and ohb** pass all 43 hidden scripts. All six runs pass the 815 regression tests.

## Per-site observations

* **Site 0, NotLike kept in the AST: the clearest change, Sonnet 3/3 missed (t5r 1/3).** All three Sonnet runs added
  the NOT LIKE infix to the parser but built `Not(Like(a, b))` in `InfixOperator.into_expression`. They are
  otherwise near-identical (same `peek_second`, same `if self is InfixOperator.NotLike` short-circuit). All three
  Opus runs kept `Operator.NotLike` (t5r: 2/3) and reached every dependent site. The miss is silent in both bases,
  and `m1_pass2.json` has no row for it.

  The degradation plausibly raises the cost of keeping the variant. Its dependents are now string-keyed table entries
  whose keys don't spell the class name: `_WALK_OPERATOR`/`_REBUILD_OPERATOR` keyed `"notlike"`, `_OPERANDS` and
  `_OPERATOR_BUILDERS` keyed `"not_like"`, `_digest_ops.INFIX` keyed `"not like"`, and a `visit_not_like` getattr
  handler. The permissive defaults mean none of them panic when missed. m1 marks 2, 13 and 18 unfindable and silent
  in t5d, where they were loud in t5. Lowering in the parser sidesteps all of them. Without transcripts I can't show
  that this drove the choice, and with n=3 against n=3, Sonnet's 1/3 to 3/3 shift is suggestive, not conclusive.
* **Sites 2, 13 and 18, NOT LIKE in the digest, formatter and lint operands (m1: unfindable by sibling grep, silent):
  Opus 3/3 reached each.** Every Opus run used the exact unspelled keys `"not like"`, `"not_like"` and
  `visit_not_like`. So the agents read the tables or the dispatch helpers (`_words`, `_snake`, `_kind`) rather
  than grepping for `Like`. Lower-case `like` keys are also an easy hit for a case-insensitive grep.
* **Site 17, `like_without_wildcard` via NOT LIKE (silent in both, no script): ohc missed it again, exactly as on
  the clean base.** It extended only the `_OPERANDS` entry. The degraded lint kept this rule as a `match`, so it is
  no harder to find than before. oha added its own arm, with its own message, which is fine because the message is
  underdetermined. ohb added the `Like | NotLike` alternative as the reference does.
* **Site 21, the type of `bool_and`/`bool_or` (m1: found via `Aggregate.Max`, silent in t5d where t5 was loud):
  wrong in 4/6 (t5r 3/6).** Sonnet made the same error as on the clean base, `return DataType.Boolean`
  unconditionally (3/3, unchanged). New: `ohc` erred the other way. It copied the neighbouring Avg/Sum pattern
  (`dt == Boolean else None`) instead of `may_return`, so an argument of unknown type gets NULL instead of BOOLEAN.
  The clean base's `aggregate_type` has the same Avg/Sum shape (as a `match`), so the degradation doesn't explain
  this. It is a content error in a site that was found. oha and ohb used `may_return`, as the reference does.
* **Sites 31-33, U5 owner kept (silent in both): smb missed all three (t5r Sonnet 0/3).** smb put the existence test
  in the executor, but it returns a plain `ExecutionResult.CreateTable(name)` for the no-op and never touched
  `session.py`. This matches `rs_hla` on the clean base. It is a reasoning omission about the owner, not a search
  failure: the three `isinstance(result, ...CreateTable)` checks are the same code in both bases (phase3 only moved
  them). smc carried `created` as a non-field class attribute on both result types. That works, and its owner
  scripts pass. sma, oha, ohb and ohc used a `created: bool` field.
* **The m1 "unfindable" sites (3, 4, 5, 10, 14, 15, 16 and 19), reached by 6/6.** These are getattr visitors and
  string-keyed tables without the sibling class name, and every run edited each one correctly. Agents found them
  through the feature (the `insert`/`create_table` visitors, the `"squareroot"` neighbours), not through the
  sibling. Silent-if-missed sites 3, 5, 6, 8, 14, 19 and 20 were also all reached.
* **INSERT ... SELECT design:** as on the clean base, all six runs added an optional `select`/`query` field rather
  than an InsertSource type. All six still reached 4, 8, 10, 12, 15, 16 and 29, with no `py_hlb`-style traversal
  loss.
* **Automatic sites (7, 9, 11, 23-28, 30, 36-42):** every script passes, or fails only on NOT LIKE text. Every run
  put the C4 existence test in the executor's CreateTable branch.

## Conclusion

* For strong agents, the degradation didn't make *findable* sites harder to find in this task. Every site that m1
  marks unfindable by sibling grep (2, 3, 4, 5, 10, 13, 14, 15, 16, 18, 19) and every site it makes silent was
  reached by every run it applied to.
* Excluding the design site 0 and the untested site 17, the only t5d misses are `smb`'s U5 trio. U5 is silent in
  both bases, isn't in m1, and the degradation left its code unchanged.
* The one shift that may come from the degradation is the NOT LIKE design: Sonnet lowered NOT LIKE in the parser in
  3/3 runs (1/3 clean). That skips five downstream sites, which in t5d are all unspelled table keys with permissive
  defaults. Opus kept the variant 3/3 (2/3 clean) and wired all of them.
* Content errors stay the main loss. Site 21 is wrong in 4/6 (3/6 clean), and the new case, `ohc`, is a copied
  neighbour pattern, not a degraded-dispatch effect.
* Net: Sonnet went from 2 to 6 missed and stayed at 3 wrong. Opus went from 2 to 1 missed and from 0 to 1 wrong. Opus
  gets 2/3 full passes on the degraded base.
