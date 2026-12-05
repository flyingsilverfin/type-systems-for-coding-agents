# Tier 5d per-site reach: `release`, Haiku-low runs

These are the 3 graded tier-5d Python Haiku-low runs (`hla`, `hlb`, `hlc`) on the degraded base. They use the 43 sites
and ids of `reviews/t5/sites_release.json`. I classified each cell from the agent's `git diff HEAD` (HEAD is the commit
named "baseline"), then checked it against the failing hidden scripts in `results/t5d_release_py_hl*.log`. I attributed
every failing diff line after normalising the NOT LIKE spelling. The transcripts were used only to see how each agent
searched: `hla` = agent-a7e6e09a7b14fe2eb, `hlb` = agent-afd0477f1ea5f3884, `hlc` = agent-aedde6d7c7959b827. The
machine-readable version is `sites_release_hl.json`. The t5r columns are copied from the tier-5 analysis.

Cells: `ok` = reached and correct. `AUTO` = the base handles it with no edit. `wrong` = edited, but the content is wrong.
`MISS` = missed. `-` = n/a. Sites 1, 2, 13, 17 and 18 need a NotLike variant, and no Haiku run in any column kept one.
Rust 32/33 are the same code as 31.

| # | site | t5d hla | t5d hlb | t5d hlc | t5r py_hla | t5r py_hlb | t5r py_hlc | t5r rs_hla | t5r rs_hlb | t5r rs_hlc |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | NotLike AST variant | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 1 | NOT LIKE lowering + planner arm | - | - | - | - | - | - | - | - | - |
| 2 | digest NOT LIKE (prec 4) | - | - | - | - | - | - | - | - | - |
| 3 | digest IF NOT EXISTS | MISS | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | digest INSERT SELECT | MISS | ok | ok | ok | ok | ok | ok | ok | ok |
| 5 | JSON abs/length/lower/upper | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | JSON bool_and/bool_or | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 7 | JSON CreateTable flag | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | desugar pass: flag + INSERT source | ok | ok | ok | ok | AUTO | ok | ok | ok | ok |
| 9 | stats/EXPORT/IMPORT/digest rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 10 | statement expressions (params) | ok | ok | ok | ok | MISS | ok | ok | ok | ok |
| 11 | InsertSource Clone | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | AUTO | ok |
| 12 | shared traversal: query half | ok | ok | ok | ok | MISS | ok | ok | ok | ok |
| 13 | format NOT LIKE | - | - | - | - | - | - | - | - | - |
| 14 | format IF NOT EXISTS | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | format INSERT SELECT | wrong | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | lint INSERT SELECT | MISS | MISS | MISS | ok | MISS | wrong | ok | ok | ok |
| 17 | lint like_without_wildcard via NOT LIKE | - | - | - | - | - | - | - | - | - |
| 18 | lint NOT LIKE operands | - | - | - | - | - | - | - | - | - |
| 19 | describe fn types | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | describe fn nullability | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 21 | describe bool_and/or types | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong |
| 22 | describe bool_and/or nullability | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | F/L generic calls, is_constant | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | estimates | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | change log | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | views | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | plan cache tables | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | session classification etc. | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 29 | U4 accesses INSERT SELECT | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 30 | A3 audit objects INSERT SELECT | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | U5 owner kept: plain | ok | ok | ok | ok | MISS | ok | MISS | ok | ok |
| 32 | U5 owner kept: EXECUTE | ok | MISS | ok | ok | MISS | ok | - | - | - |
| 33 | U5 owner kept: EXPLAIN ANALYZE | ok | MISS | ok | ok | MISS | ok | - | - | - |
| 34 | S3 toydb_functions rows | ok | ok | ok | ok | ok | ok | MISS | ok | ok |
| 35 | pinning tests (sys_language etc.) | ok | ok | ok | ok | ok | ok | - | ok | ok |
| 36 | C4 checks kept by IF NOT EXISTS | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | C5 checks of INSERT SELECT rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | P1/P2 policies | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 39 | W pgwire | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 40 | B7 backups | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 41 | M matviews | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 42 | R3 profiles | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Headline counts (non-automatic sites)

| | missed | reached_wrong | hidden scripts passed |
|---|---|---|---|
| t5d Python Haiku | **10** (hla: 0, 3, 4, 16; hlb: 0, 16, 32, 33; hlc: 0, 16) | **4** (site 21 x3; hla: 15) | 32, 29, 32 of 43 |
| t5r Python Haiku | 9 (hla: 0; hlb: 0, 10, 12, 16, 31, 32, 33; hlc: 0) | 4 (site 21 x3; hlc: 16) | |
| t5r Rust Haiku | 5 (hla: 0, 31, 34; hlb: 0; hlc: 0) | 3 (site 21 x3) | |

Three adjustments:

* **Without site 0** (a design choice, missed by all 9 Haiku runs): t5d has 7 misses, t5r Python 6, t5r Rust 2.
* **Counting Python's three U5 paths as one omission:** t5d has 6 and t5r Python has 4.
* **The misses spread differently.** On the clean base, all 6 non-site-0 Python misses are in one bad run
  (`py_hlb`). On t5d, every run misses at least one site besides site 0, and site 16 is missed 3/3.

## Failing scripts, attributed

* **hla and hlc** each fail the same 11 scripts as t5d Sonnet `sma`/`smc`:
  `release_{changes,describe,digests,ext_tables,format,lint,not_like_digests,prepared,views}` and the
  `ext`/`ext4` cluster scripts.
  * After normalising the NOT LIKE spelling, what is left is:
    * `release_describe`: `bool_and(name)` and `bool_or(NULL)` are BOOLEAN, not NULL (site 21).
    * `release_lint` and `release_ext4_cluster`: every `type_mismatch`, `null_comparison`, `order_by_constant` and
      `constant_condition` row of an INSERT ... SELECT query is missing (site 16).
  * hla also loses IF NOT EXISTS from every CREATE TABLE digest (site 3). Its INSERT ... SELECT digests read
    `'INSERT INTO q VALUES '`, which merges distinct statements into one row (site 4). This shows up in `digests`,
    `ext_tables`, `format`, `lint`, `prepared`, `views` and both cluster scripts.
  * hla's FORMAT of INSERT ... SELECT puts the query's first line on the INSERT line. The expected output starts the
    query on its own line (site 15).
* **hlb** fails 14 scripts: those 11, plus `release_owner_kept_execute`, `release_owner_kept_profile` and
  `release_profile`.
  * The three extra scripts abort with `invalid input: table t already exists` on `EXECUTE` or
    `EXPLAIN (ANALYZE)` of an IF NOT EXISTS no-op. `release_prepared` aborts the same way at line 72
    (`EXECUTE mk`).
  * Its digests and format are correct.
* All three pass 815/815 regression tests, including `test_lint`, `test_digest` and the format tests. The
  "existing test" label in m1 for sites 4, 15 and 16 does not hold here, so those misses were silent.

## Per-site observations

* **Site 16, the lint of INSERT ... SELECT: missed 3/3 (t5r Python: 1 MISS, 1 wrong, 1 ok; t5r Rust: 3/3 ok).**
  * m1 marks it unfindable by sibling grep in the degraded tree (already in pass 1). The handler is
    `Linter._visit_insert(self, stmt: Any, ...)`, reached by `getattr(self, "_visit_" + _snake(...))`, so it never
    spells `Insert`.
  * The transcripts show the search failing:
    * hla grepped `Insert\|CreateTable` across `digest.py`, `lint.py`, `json.py`, `format.py`, `checks.py`,
      `prepared.py`, `describe.py` and `estimate.py`. Only json/estimate/describe hits came back, and it never
      opened `lint.py`.
    * hlc's repo-wide `grep -rn "CreateTable\|Insert\b"` had no `lint.py` hit, and `lint.py` appears once in its whole
      transcript, in a file listing.
    * hlb grepped format, digest, privileges and checks for the same names, and also never looked at lint.
  * The miss is silent: the base handler still emits `implicit_columns`, so the output looks plausible. hla even ran
    `LINT INSERT INTO dst SELECT id, name FROM src`, saw just the `implicit_columns` row, and moved on.
  * Sonnet and Opus reached it 6/6 on t5d, so the extra cost hits Haiku only.
* **Sites 3 and 4, the digest of IF NOT EXISTS and of INSERT ... SELECT: hla missed both (t5r: 0/6 missed).**
  * m1 marks both unfindable in t5d (`_stmt_create_table(stmt)` and `_stmt_insert(stmt)` in a `_STATEMENTS` table
    keyed by `"create table"`/`"insert"`). Site 3 is silent in both bases. Site 4 is "existing test" in m1 but was
    silent in practice.
  * The grep above returned nothing from `digest.py`, and hla never read the file.
  * hlb and hlc got there by other routes:
    * hlb grepped the literal `'CREATE TABLE'`, which hits `digest.py:63`.
    * hlc reasoned that "the digest/format output should show the new syntax". It then went to `_stmt_insert` and
      `_stmt_create_table` by name, after a `format_exprs` hit in `digest.py`.
  * These are exactly the m1 "unfindable + silent" sites, missed by the run whose only search tool was the sibling
    class name.
* **Site 15, the format of INSERT ... SELECT: hla wrong (t5r 3/3 ok).**
  * Site 15 is m1-unfindable (`visit_insert(self, stmt)`), but hla found it through a case-insensitive `insert` grep
    on `format.py`. The error is in the content: `[f"{line} {query[0]}", *query[1:]]`.
  * hla printed this output itself (`FORMAT INSERT INTO dst (id) SELECT id FROM src ...` gave
    `'INSERT INTO dst (id) SELECT id'`) and accepted it, so it had no reference to compare against. This is not a
    search failure.
* **Sites 32 and 33, U5 owner kept via EXECUTE and EXPLAIN (ANALYZE): hlb missed both (t5r `py_hlb` missed all three).**
  * hlb didn't add a `created` flag, and the plan doesn't carry `if_not_exists`. The existence test sits in the
    plain-statement closure of `session.py` and returns `StatementResult.CreateTable(name)` before executing. So
    site 31 (and C4, site 36) work on the plain path. The EXECUTE and profiled paths still run `create_table` and
    raise.
  * hlb's own grep printed all three `isinstance(result, ...CreateTable)` lines (`session.py:183/239/373`), and it
    edited only the first. Its tests never ran an IF NOT EXISTS through EXECUTE or EXPLAIN (ANALYZE), so these
    misses are loud but unexercised.
  * This is the same omission as t5r `py_hlb` and t5d Sonnet `smb`. The degradation left this code unchanged (phase3
    only moved it), so it is a reasoning miss, not a findability one. R3 (site 42) fails in hlb only because of this
    miss, so I left it AUTO.
* **Site 0 (NotLike kept): 3/3 missed, as in t5r (Python 3/3, Rust 3/3).** All three lowered `a NOT LIKE b` to
  `Not(Like)` in the parser: hla/hlb in `InfixOperator.into_expression`, and hlc as an `_INFIX_OPS["not_like"]`
  lambda. So the degraded downstream tables (m1-unfindable and silent sites 2, 13 and 18) never came into play. For
  Haiku this is the same design on both bases, so the degradation explains none of it.
* **Site 21, the type of bool_and/bool_or: wrong 3/3, as in t5r (6/6).** Each run returns `DataType.Boolean`
  unconditionally from the new `aggregate_type` isinstance branch. This content error is unchanged by the
  degradation.
* **Sites 10 and 12, the INSERT traversals that sank t5r `py_hlb`: 3/3 reached.**
  * All three changed `_exprs_insert` (m1-unfindable) and the `transform_expressions` match (found).
  * hla and hlb found `_exprs_insert` through a `def _exprs_` / `Insert` grep in `ast.py`. hlc found it through the
    `def expressions` grep.
* **Other m1-unfindable sites (5, 14, 19) and the silent ones (6, 8, 20, 22, 29, 34): 3/3 reached.**
  * These were reached through the feature's own sibling: grepping `sqrt`/`squareroot` led to `_EXPRESSIONS`,
    `_EXPRESSION_TYPERS` and `_UNARY_OPERATORS`, and grepping `avg`/`Aggregate` led to `_AGGREGATE_NAMES`.
  * The insert/create grep led to `visit_create_table`.
* **Automatic sites (7, 9, 11, 23-28, 30, 36-42):** every script passes, or fails only on NOT LIKE text or on the
  hlb no-op abort above.

## Conclusion

* **Counts:** degraded Haiku missed 10 sites and got 4 wrong. Clean Python Haiku missed 9 and got 4 wrong, and clean
  Rust Haiku missed 5 and got 3 wrong. Without site 0 it is 7 vs 6 vs 2. The total barely moves. The pattern
  changes: on t5d the misses are spread over all three runs, not concentrated in one bad run.
* **The new misses are the m1 unfindable sites.** Sites 3, 4 (hla) and 16 (3/3) have handlers that never spell
  `Insert`/`CreateTable`, sit in tables keyed by lower-case words, and fail silently in practice. hla's
  `Insert\|CreateTable` grep over `digest.py` and `lint.py` returned nothing, and it never opened either file. Sonnet
  and Opus reached these sites 6/6 on the same base.
* **Where they recover, it is through string literals or feature reasoning,** not sibling names: hlb grepped
  `'CREATE TABLE'`, and hlc reasoned about digest/format output.
* **Many unfindable sites were still reached** (5, 10, 14, 15, 19, by 3/3), because Haiku reached them through the
  new feature's neighbours (`sqrt`, `avg`, a case-insensitive `insert`). Being unfindable by sibling grep is necessary
  for these misses, not sufficient.
* **The remaining losses aren't from the degradation.** Site 0 (design, 9/9 Haiku), site 21 (content, 9/9 Haiku) and
  hlb's U5 paths (unchanged code, the same miss as on the clean base) look the same on both bases.
* **Caveat:** n=3 vs n=3. The clearest effect is site 16 (3/3 missed vs 1/3 missed on the clean base), and it is
  silent in both bases.
