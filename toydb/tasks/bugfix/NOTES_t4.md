# bugfix — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation. As at tiers 2 and 3 there is **no `SPEC_t4.md`** and there are **no `hidden_t4/` scripts**
(see "Extension layers" below). The graded scripts at tier 4 are still `visible/bugfix` plus the 9 `hidden/`
scripts.

## Artifacts

* Bases (the fixed state, i.e. the references): `tiers/t4/refs/bugfix/{rust,python}`. They are source copies of
  `tiers/t4/{rust,python}` (no `target/`, no `__pycache__`, empty task dirs), and `diff -r -x target -x
  __pycache__` against the bases is empty. There is no `ref/` patch: the fix is the reverse of `inject/t4-*.patch`.
* Buggy workspaces (the agent's starting state): `tiers/t4/refs/bugfix/{rust,python}-buggy`, the bases plus the
  injection. Their task dirs are empty.
* Injections: `inject/t4-rust.patch` and `inject/t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task a/
  b/`, with `a/` = base and `b/` = buggy). Apply them with `patch -p1` inside a copy of `tiers/t4/rust` or
  `tiers/t4/python`. Both apply with **no fuzz and no offset** (checked with `--dry-run` on fresh copies), and a
  fresh copy plus the patch is identical to the buggy copy (`diff -r`).
* `probe_t4/`: four **ungraded** probe scripts that observe each bug through the tier-4 extensions
  (`probe_t4/base/sql/`, expected output of the base) and the same scripts with the buggy output
  (`probe_t4/buggy/sql/`). See "Extension layers". Nothing grades these files, and they are not task scripts.
* `inject/alt/` (tier 3's rejected alternative for bug 1) is unchanged and was not ported.

## Headline: same four bugs, same hunks, no tier-4 place has to change

**The hunks of `inject/t4-*.patch` are byte-identical to `inject/t3-*.patch`** in both languages (compared with the
`diff`/`---`/`+++` header lines and the `@@` line numbers stripped). Only the line numbers moved:

| File | Rust shift | Python shift | Why |
|---|---|---|---|
| `sql/engine/local` (bug 4, `table_references`) | +23 | +59 | change log (`Change`, `ChangeLog`, `record`), view keys, `Arc`/`Mutex` imports above the function |
| `sql/execution/executor` (bug 1, `Executor::insert` + `build_row`) | +3 | +4 | the `Node::View` arm in `execute_node` above `insert` |
| `sql/execution/join` (bug 3, HashJoiner) | 0 | 0 | byte-identical to tier 3 |
| `sql/planner/optimizer` (bug 2, ConstantFolding) | 0 | 0 | byte-identical to tier 3 |

Tier 4 changed the executor and the local engine only by additions away from the injection sites. Bug 1 keeps tier
3's shape: the buggy fast path sits in the INSERT loop of `Executor::insert`, `build_row` keeps only its slow path,
and IMPORT (which calls `build_row` with its own column map) is unaffected. Rust builds with 0 warnings.

The fix needs no change to a type, plan node, expression variant, value, error, schema field, statement, protocol
message, Raft command or extension. As at tiers 2 and 3, the type system has nothing to flag, which is the point
of the control.

No extension test catches any bug in either language (see "Verification"), so **no injection site had to move**
at tier 4.

## Extension layers, per bug: observable, but only through the same sites

Each of the seven tier-4 extensions was checked against each bug (code reading, then the probe scripts):

| Bug | format | views | describe | estimate | prepared | lint | changes |
|---|---|---|---|---|---|---|---|
| 1 INSERT column list (`Executor::insert`) | AST only | views read stored rows (same symptom as SELECT) | – | – | EXECUTE substitutes arguments into the AST, then plans and executes like INSERT: same path | AST only (`implicit_columns` looks at the column list, not the values) | records the stored row (`json_line`) in `Transaction::insert`: shows the same permuted row, or nothing when the INSERT fails |
| 2 `x OR NULL` (ConstantFolding) | AST only: `FORMAT` keeps `OR NULL` | CREATE VIEW plans **without** optimizing; a query on a view is optimized as a whole: same folding | describes the plan **before** optimization: unaffected (probe: `x` stays `BOOLEAN`, nullable) | estimates the optimized plan, so it shows the folded plan, e.g. `KeyLookup: t (1)`, 1 instead of `Scan: t (t.id = 1 OR NULL)`, 100; the same plan EXPLAIN shows | `b OR $1` with argument NULL is planned with the constant NULL: folded like a literal | does not plan: unaffected | – |
| 3 outer HashJoin NULL keys | – | an outer join inside a view runs in the same HashJoiner | does not execute | does not execute | same executor | does not execute | – |
| 4 second FK column (`table_references`) | – | `views::check_table_dependencies` is separate from `table_references` | – | – | a prepared DELETE runs `Transaction::delete`: same check | – | records the wrongly allowed DELETE (same symptom as SELECT) |

So every bug is observable through tier-4 extensions (ESTIMATE, views, EXECUTE, SHOW CHANGES), but each observation
goes through the same site as the existing hidden scripts, and no extension has a second copy of the faulty logic.
Any fix that passes the 10 task scripts at the sites fixes these observations too. Since the task's bar for
`hidden_t4` ("observable through a tier-4 extension in a way the existing scripts miss") is not met, **no
`hidden_t4` scripts were added**. This is the same conclusion as at tiers 2 and 3.

The probes in `probe_t4/` (one per bug: `probe_insert_paths`, `probe_or_null_paths`, `probe_outer_join_paths`,
`probe_reference_paths`; expected output generated by the Python base with `UPDATE_GOLDENFILES=1`) confirm this:

| Probe scripts | Rust | Python |
|---|---|---|
| `probe_t4/base` on the base | 4/4 pass | 4/4 pass (generated there) |
| `probe_t4/base` on the buggy copy | – | 0/4 pass |
| `probe_t4/buggy` (buggy output, prefixes flipped) on the buggy copy | 4/4 pass | 4/4 pass (generated there) |

The buggy probe outputs are byte-identical in both languages. Symptoms: prepared and plain INSERTs with a full,
permuted column list fail with `invalid datatype STRING for INTEGER column id` (3 flips, no change-log entries);
`EXECUTE f (NULL)` and a view return `2, FALSE` instead of `2, NULL`, and ESTIMATE shows `KeyLookup`; a view with
LEFT JOIN and a prepared RIGHT JOIN lose the row with the NULL key; a prepared DELETE of a city referenced only
through the second foreign key succeeds (1 flip) and SHOW CHANGES lists it. The DESCRIBE line is identical in base
and buggy.

Tier 4 adds **reach**, as tier 3 did: more code around each site, and more statements through which a symptom can
be seen (a bug report reproduced through EXECUTE or a view leads to the same site). It adds no trap beyond tier 3's
(the second row-building place, `build_row`, used by IMPORT).

## Step 3: the tier-3 solution on tier 4

The tier-3 solution is the reverse of `inject/t3-*.patch`. It **applies to the tier-4 buggy copies** with offsets
only (Rust: `local.rs` +23, `executor.rs` +3 both hunks; Python: `local.py` +59, `executor.py` +4 both hunks; no
fuzz), and the result is **byte-identical to the base** (`diff -r` empty), because the hunks are identical.

"Scripts (11)" below means `visible/bugfix`, the 9 `hidden/` scripts and `inject/alt/import_column_order` (tier 3's
IMPORT regression probe, not a task script). All grades used `tiers/t4/grade.py`, one at a time, at load 9-12.

| Workspace | Rust: scripts | Rust: regression | Python: scripts | Python: regression |
|---|---|---|---|---|
| base (= reference) | **11/11** | 810/810 (golden 280, unit 530) | **11/11** | 551/551 (golden 280, unit 271) |
| buggy (`inject/t4-*`) | **0/10** task scripts pass; the import probe passes (1/11 overall) | 810/810 | **0/10**; the import probe passes (1/11 overall) | 551/551 |
| buggy + tier-3 fix (reverse `inject/t3-*`) | 11/11 | 810/810 | 11/11 | 551/551 |

So a tier-3 solution passes unchanged at tier 4 in both languages, and nothing at tier 4 distinguishes the
languages.

## Verification

* `check.sh` on the buggy copies, task dirs empty: **green**.
  * Rust: `build: ok (0 warnings)`, golden 280/280, unit 530/530 (44 s).
  * Python: golden 280/280, unit 271/271 (65 s).
  * This includes the 45 tier-4 extension scripts (38 SQL, 7 cluster), the 32 tier-3 extension scripts, the Raft and
    cluster scripts and the 286 (Rust) / 100 (Python) new tier-4 unit tests. **No extension test catches any of the
    four bugs** in either language, so the tier-3 injection sites stand (EXT4_DESIGN_NOTES §4 "bugfix": the ext4
    scripts avoid the four triggers).
* Single-bug variants (base plus one file of the patch; bug 1's two hunks are in one file), both languages, graded
  on the 11 scripts. Regression is clean in every variant (810/810, 551/551). The results are identical in both
  languages and match the tier-1, tier-2 and tier-3 tables exactly:

  | injected bug | failing scripts |
  |---|---|
  | executor (1) | `bugfix`, `insert_column_constraints`, `insert_column_order` |
  | optimizer (2) | `bugfix`, `or_null_filters`, `or_null_select`, `or_null_writes` |
  | join (3) | `bugfix`, `outer_join_null_keys`, `outer_join_null_keys_queries` |
  | local (4) | `bugfix`, `delete_multiple_references`, `update_multiple_references` |

* Equivalence: each of the 10 task scripts was run on the Python tier-4 buggy copy with `UPDATE_GOLDENFILES=1`.
  Wherever a command's success or failure differed, its `!>` prefix was flipped and the run repeated, until the
  script ran through (22 flipped commands: `bugfix` 1, `delete_multiple_references` 5, `insert_column_constraints`
  4, `insert_column_order` 5, `or_null_select` 1, `update_multiple_references` 6). The resulting buggy scripts:
  * pass 10/10 on the Rust tier-4 buggy copy (graded), so the buggy outputs are byte-identical between Rust and
    Python;
  * are byte-identical (`diff -r`) to the result of the same procedure on a scratch copy of
    `tiers/t3/refs/bugfix/python-buggy`, so the tier-4 buggy behaviour is byte-identical to tier 3's (and so to
    tiers 1 and 2). NOTES_t3.md reports 23 flipped commands; re-running this procedure on the tier-3 buggy
    copy gives 22 and the same outputs, so the difference is in the count only.

## Infrastructure observation

No grader bug was found and no flakes occurred. Grades took 34-46 s (Rust, warm copied target) and 61-63 s
(Python). All scratch work was in `/tmp/claude-1001/t4scratch/bugfix/` (removed afterwards).
