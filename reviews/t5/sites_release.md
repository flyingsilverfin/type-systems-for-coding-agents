# Tier 5 per-site reach: `release`

18 graded runs, 43 sites (`toydb/tasks/release/sites_t5.json`, ids 0-42). Each cell was classified from the agent's
`git diff` against the `baseline` commit, then checked against the failing hidden scripts in `results/t5r_release_*.log`.
Every failing diff line in all 18 logs is attributed below. I normalised away the NOT LIKE spelling (`NOT a LIKE b` vs
`a NOT LIKE b`) to find the rest. Machine-readable version: `sites_release.json`. Rust entries there also carry
`compiler_forced`.

Cells: `ok` = reached and correct. `AUTO` = the base handles it with no site-specific edit. `wrong` = edited but the
content is wrong. `MISS` = missed. `-` = n/a. RF = `rust_compiler_flags`.

| # | site | RF | rs_hla | rs_hlb | rs_hlc | rs_sma | rs_smb | rs_smc | rs_oha | rs_ohb | rs_ohc | py_hla | py_hlb | py_hlc | py_sma | py_smb | py_smc | py_oha | py_ohb | py_ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | NotLike AST variant |  | MISS | MISS | MISS | ok | ok | ok | ok | ok | ok | MISS | MISS | MISS | ok | MISS | ok | MISS | ok | ok |
| 1 | NOT LIKE lowering + planner arm | y | - | - | - | ok | ok | ok | ok | ok | ok | - | - | - | ok | - | ok | - | ok | ok |
| 2 | digest NOT LIKE (prec 4) | y | - | - | - | ok | ok | ok | ok | ok | ok | - | - | - | ok | - | ok | - | ok | ok |
| 3 | digest IF NOT EXISTS | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | digest INSERT SELECT | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 5 | JSON abs/length/lower/upper | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | JSON bool_and/bool_or | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 7 | JSON CreateTable flag | y | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | desugar pass: flag + INSERT source | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | ok | ok | ok | ok | ok | ok | ok |
| 9 | stats/EXPORT/IMPORT/digest rows |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 10 | statement expressions (params) | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 11 | InsertSource Clone | y | ok | AUTO | ok | AUTO | AUTO | AUTO | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | shared traversal: query half |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 13 | format NOT LIKE | y | - | - | - | ok | ok | ok | ok | ok | ok | - | - | - | ok | - | ok | - | ok | ok |
| 14 | format IF NOT EXISTS | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | format INSERT SELECT | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | lint INSERT SELECT | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | wrong | ok | ok | ok | ok | ok | ok |
| 17 | lint like_without_wildcard via NOT LIKE |  | - | - | - | ok | ok | MISS | ok | ok | MISS | - | - | - | ok | - | MISS | - | ok | MISS |
| 18 | lint NOT LIKE operands | y | - | - | - | ok | ok | ok | ok | ok | ok | - | - | - | ok | - | ok | - | ok | ok |
| 19 | describe fn types | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | describe fn nullability | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 21 | describe bool_and/or types | y | wrong | wrong | wrong | wrong | wrong | ok | ok | ok | ok | wrong | wrong | wrong | wrong | wrong | wrong | ok | ok | ok |
| 22 | describe bool_and/or nullability | y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | F/L generic calls, is_constant |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | estimates |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | change log |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | views |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | plan cache tables |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | session classification etc. |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 29 | U4 accesses INSERT SELECT |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 30 | A3 audit objects INSERT SELECT |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | U5 owner kept: plain |  | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 32 | U5 owner kept: EXECUTE |  | - | - | - | - | - | - | - | - | - | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 33 | U5 owner kept: EXPLAIN ANALYZE |  | - | - | - | - | - | - | - | - | - | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 34 | S3 toydb_functions rows |  | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 35 | pinning tests (sys_language etc.) |  | - | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 36 | C4 checks kept by IF NOT EXISTS | y | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | C5 checks of INSERT SELECT rows |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | P1/P2 policies |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 39 | W pgwire |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 40 | B7 backups |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 41 | M matviews |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 42 | R3 profiles |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

n/a cells: sites 1, 2, 13, 17 and 18 only exist once an `Operator::NotLike` variant exists, so they are n/a wherever
site 0 was missed. Rust sites 32 and 33 are the same `set_creator` code as site 31, so they are n/a in Rust and the
scripts for them follow site 31. Site 35 is n/a for `rs_hla` because it never changed `FUNCTIONS`.

## Headline counts (non-automatic sites only)

| | missed | reached_wrong |
|---|---|---|
| Rust Haiku (hl) | 5 (hla: 0, 31, 34; hlb: 0; hlc: 0) | 3 (site 21 x3) |
| Rust Sonnet (sm) | 1 (smc: 17) | 2 (site 21: sma, smb) |
| Rust Opus (oh) | 1 (ohc: 17) | 0 |
| **Rust total** | **7** | **5** |
| Python Haiku (hl) | 9 (hla: 0; hlb: 0, 10, 12, 16, 31, 32, 33; hlc: 0) | 4 (site 21 x3; hlc: 16) |
| Python Sonnet (sm) | 2 (smb: 0; smc: 17) | 3 (site 21 x3) |
| Python Opus (oh) | 2 (oha: 0; ohc: 17) | 0 |
| **Python total** | **13** | **7** |

Two adjustments change the picture:

* **Without site 0 (a design decision) and site 17 (no hidden script):** Rust has 2 misses, both in `rs_hla` (31, 34).
  Python has 6, all in `py_hlb` (10, 12, 16, and 31/32/33).
* **Counting Python's three U5 paths as one:** Python has 4 distinct misses outside sites 0 and 17.

## Per-site observations

* **Site 0, NotLike kept in the AST (silent in both): 8/18 missed.** Rust 3/9 (all three Haiku). Python 5/9 (all three
  Haiku, `smb`, `oha`). Every one of these runs added a NOT LIKE infix operator to the parser but built
  `Not(Like(a, b))`. The semantics are right, but the spelling is lost. That one choice causes most failing scripts in
  these 8 runs: `release_{changes,digests,ext_tables,format,lint,not_like_digests,prepared,views}`,
  `release_ext_cluster` and `release_ext4_cluster`. Each of those diffs is pure NOT LIKE text once the spelling is
  normalised, apart from py_hlb/py_hlc, below. This is a design miss, not a search miss. The base's `IS NOT` precedent
  (kept by the parser, lowered in `desugar`) is right next to it in both languages. Neither compiler nor tests point
  there.
* **Sites that depend on site 0 (1, 2, 13, 17, 18).** In every run that kept the variant (6 Rust, 4 Python), sites 1, 2,
  13 and 18 were all reached. Rust gets them from exhaustive matches (forced). Python gets them from `case _: panic`
  (loud). The one silent dependent is site 17 (the `like_without_wildcard` rule, which has a `_ =>`/`case _` fallback).
  It was missed by 2/6 Rust (`ohc`, `smc`) and 2/4 Python (`ohc`, `smc`). Those agents fixed exactly the arm that went
  red (`operands`) and nothing more. No hidden script checks site 17 any more (t4 POSTRUN_AMENDMENTS 3), so these misses
  cost nothing.
* **Site 21, the type of `bool_and`/`bool_or`: wrong in 11/18 runs.** Rust 5/9, Python 6/9. All 6 Haiku, 5/6 Sonnet
  (only `rs_smc` is right) and 0/6 Opus. The wrong version always returns `BOOLEAN`. The reference returns `BOOLEAN`
  only when the argument may be BOOLEAN, so `bool_and(name)` and `bool_or(NULL)` should have type NULL. The Rust
  compiler forced the arm, and Python's `case _` was loud, so every run reached the site. The miss is in the content.
  It is the sole failure of `rs_sma`, `rs_smb`, `py_sma` and `py_smc`.
* **Sites 10, 12 and 16, the INSERT ... SELECT traversals.** All 9 Python runs (and 4 Rust: `hlb`, `sma`, `smb`, `smc`)
  added an optional `select`/`query` field instead of an `InsertSource` type. In Python, `Insert(table, columns,
  values)` and `Insert(values=values)` still match, so all three sites are **silent**. That contradicts
  `python_if_missed`, which says "existing test"; that label only fits an InsertSource-style design. `py_hlb` missed
  all three:
  * `expressions()` returns only the values.
  * `transform_expressions` never substitutes parameters in the query, which panics with
    `unknown expression Parameter(n)` in `release_prepared`, `release_privileges` and `release_audit_objects`. The
    cluster EOF errors on `EXECUTE` are probably the same panic.
  * `lint.py` was not touched.

  `py_hlc` reached site 16 but linted the query with `types=None`, which loses the PREPARE parameter types (2
  `type_mismatch` rows are missing). In Rust the same Option design still breaks every `Insert { table, columns, values
  }` destructuring (E0027), so all 9 Rust runs were forced to sites 4, 8, 10, 15 and 16, and all were correct. This is
  the clearest case of the compiler finding sites in this task.
* **Sites 31-33, U5 owner kept (asymmetry O).** Rust: 8/9 reached. Each of them added `created`/`existed` to
  `ExecutionResult::CreateTable`, which makes `set_creator`'s `{ name }` pattern fail with E0027. The site is "not
  forced" in `sites_t5.json`, but the agents' own design made the compiler point to it. `rs_hla` returned the unchanged
  `CreateTable { name }` for the no-op, got no signal, and missed it, failing all three owner scripts. Python: 8/9
  found all three inline checks (`session.py:220/347/523`) even though they are silent and the base is asymmetric
  against Python. `py_hlb` added no flag and missed all three. I did not check transcripts, so I can't say what led the
  Python agents to the three sites.
* **Site 34, S3 `toydb_functions` (silent in both):** only `rs_hla` missed it. So it was also the only run that did not
  need to update the pinning tests (site 35). Every other run updated `sys_language` and `sys_cluster`, and the Rust
  runs also updated the `system.rs` unit test. All regression suites pass.
* **Site 29, U4 accesses (silent and not forced in both): 18/18 reached.** In `py_hlb` the code matches the SELECT arm,
  but the script aborted at the site-12 panic, so its output is unconfirmed. Site 30 follows from site 29.
* **Sites 3-6, 14, 15, 19, 20 and 22:** reached and correct in all 18 runs.
* **Automatic sites (7, 9, 23-28, 36-42):** every script passes, or fails only on NOT LIKE text. For C4 (site 36),
  every run put the existence test in the executor's CreateTable arm, so the constraints follow automatically.
* **Off-list failure:** `py_hlb` also fails `insert_select_errors` and a `release_digests` row. It inserts while still
  reading the query, so a row-count error comes before the query's division-by-zero error. Rust `rs_hla`, `hlb` and
  `hlc` buffer the query for exactly this reason.

## Conclusion

* At about 20k lines, *finding* sites is still mostly not hard for this task. Sonnet and Opus missed nothing in either
  language except the NOT LIKE representation (site 0, 2/12) and the untested site 17 (4/12). Every other non-automatic
  site was reached, including the silent, unforced U4, S3 and U5 sites.
* The misses concentrate in Haiku. Each language has one "bad" Haiku run: `rs_hla` (S3, U5) and `py_hlb` (traversals,
  lint, U5).
* The Rust compiler helped where the agent's design changed a type:
  * The INSERT field change forced sites 4, 8, 10, 15 and 16 in all 9 Rust runs. Python's matching patterns stayed
    silent, and `py_hlb` lost three sites to that.
  * Adding `created` turned U5 into a forced site for 8/9 Rust runs.
  * The compiler did nothing for sites that are silent in both (0, 34), or when the design added no field (`rs_hla`
    U5).
* Content errors matter as much as misses. Site 21 is wrong in 11/18 runs (Haiku 6/6, Sonnet 5/6, Opus 0/6) in both
  languages, and the compiler forced every one of those arms: the types say *where*, not *what*.
* By language: Rust 7 missed / 5 wrong, Python 13 / 7. Most of the gap is one Python run (`py_hlb`, 7 misses) plus
  two more site-0 misses in Python. With n=3 per cell, I'd call this a modest Rust advantage in site-finding, driven by
  forced traversals. Model strength (Opus 0 wrong, 2 site-0/17 misses total) matters more than language.
