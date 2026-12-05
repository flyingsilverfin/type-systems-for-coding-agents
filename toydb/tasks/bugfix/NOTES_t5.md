# bugfix — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents at tier 5 get the unchanged `SPEC.md`. As at tiers 2-4 there is **no
`SPEC_t5.md`** and there are **no `hidden_t5/` scripts** (see "Extension layers" below). The graded scripts at tier 5
are still `visible/bugfix` plus the 9 `hidden/` scripts.

## Artifacts

* Bases (the fixed state, i.e. the references): `tiers/t5/refs/bugfix/{rust,python}`. They are source copies of
  `tiers/t5/{rust,python}` (no `target/`, no `__pycache__`, empty task dirs), and `diff -r -x target -x
  __pycache__` against the tier-5 workspaces is empty. There is no `ref/` patch: the fix is the reverse of
  `inject/t5-*.patch`.
* Buggy workspaces (the agent's starting state): `tiers/t5/refs/bugfix/{rust,python}-buggy`, the bases plus the
  injection. Their task dirs are empty.
* Injections: `inject/t5-rust.patch` and `inject/t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task a/
  b/`, with `a/` = base and `b/` = buggy). Apply them with `patch -p1` inside a copy of `tiers/t5/rust` or
  `tiers/t5/python`. Both apply with **no fuzz and no offset** (checked with `--dry-run` on fresh copies), and a
  fresh source copy plus the patch is identical to the buggy copy (`diff -r`).
* `probe_t5/`: four **ungraded** probe scripts that observe each bug through the tier-5 extensions
  (`probe_t5/base/sql/`, expected output of the base) and the same scripts with the buggy output
  (`probe_t5/buggy/sql/`). See "Extension layers". Nothing grades these files, and they are not task scripts.
* `probe_t4/` and `inject/alt/` are unchanged and were not ported (the tier-4 probes still run unchanged at tier 5
  in principle, but were not re-graded; `probe_t5` covers the new layers).

## Headline: same four bugs, same code, one new context line

The injected code of `inject/t5-*.patch` is **byte-identical to `inject/t4-*.patch`** in both languages. Compared
with the `diff`/`---`/`+++` header lines and the `@@` line numbers stripped, the only difference is one unchanged
**context** line of bug 1's first hunk: tier 5's CHECK constraints and policies added `self.check_rows(&table,
&rows)?;` (Python `self.check_rows(table, rows)`) between `let count = ...` and `self.txn.insert(...)` in
`Executor::insert`, so the hunk's trailing context now ends one line earlier. (The tier-4 patch therefore applies to
tier 5 only with fuzz 2 on that hunk; the tier-5 patch needs none.) Line numbers moved:

| File | Rust shift | Python shift | Why |
|---|---|---|---|
| `sql/engine/local` (bug 4, `table_references`) | +82 | +261 | the tier-5 catalog keys (`Key::{User,Membership,Grant,Owner,Checks,Policy,MaterializedView,MaterializedViewRow}`, with serde in Python), `delete_owner_and_grants`, `delete_keys`, `set_materialized_view_rows` above the function |
| `sql/execution/executor` (bug 1, `Executor::insert` + `build_row`) | +104 / +106 | +80 / +81 | the user/session fields and the profiling constructor, the `Node::{MaterializedView,SystemTable}` arms, the policy-filtered `Node::Scan`, the `policies`/`read`/`check_rows` helpers above `insert`; `check_rows` inside it (second hunk +2/+1 more) |
| `sql/execution/join` (bug 3, HashJoiner) | 0 | 0 | byte-identical to tier 4 |
| `sql/planner/optimizer` (bug 2, ConstantFolding) | 0 | 0 | byte-identical to tier 4 |

Bug 1 keeps tier 3's and tier 4's shape: the buggy fast path sits in the INSERT loop of `Executor::insert`,
`build_row` keeps only its slow path, and IMPORT (which calls `build_row` with its own column map) is unaffected.
The CHECK and policy check (`check_rows`) runs after the loop on the rows it built, so the buggy permuted row is what
the constraints see. Rust builds with 0 warnings.

The fix needs no change to a type, plan node, expression variant, value, error, schema field, statement, protocol
message, Raft command, backup record, system table or extension. As at tiers 2-4, the type system has nothing to
flag, which is the point of the control.

No extension test catches any bug in either language (see "Verification"), so **no injection site had to move** at
tier 5. This matches `EXT5_DESIGN_NOTES` §4 "bugfix" (the ext5 scripts avoid the four triggers) and the per-site
table of `EXT5_AMENDMENTS` (bugfix: "no site" for every tier-5 extension, "automatic" for profile).

## Extension layers, per bug: observable, but only through the same sites

Each of the nine tier-5 extensions was checked against each bug (code reading in both languages, then the probe
scripts):

| Bug | users | audit | checks | policies | pgwire | backup | catalog | matviews | profile |
|---|---|---|---|---|---|---|---|---|---|
| 1 INSERT column list (`Executor::insert`) | privilege check before execution; a non-admin INSERT runs the same path | records the statement and its error: follows the symptom | `check_rows` runs on the row the loop built: a CHECK now sees the permuted row and can fail first (probe: `can't compare 'x' and 0` instead of the constraint violation or the type error) — **a new symptom, the same site** | WITH CHECK sees the permuted row likewise (probe: `can't compare 'alice' and 0` from the CHECK before the policy) | executes through the session: same path | RESTORE writes the stored rows itself, not through `Executor::insert`/`build_row` | – | stores query results, not INSERT rows | `EXPLAIN (ANALYZE) INSERT` executes the INSERT: same error |
| 2 `x OR NULL` (ConstantFolding) | – | – | CHECK conditions are planned with `build_table_condition` (Python `build_condition`) and **not optimized**: unaffected (probe: `CHECK (n > 0 OR NULL)` accepts `n = -4` in both) | USING / WITH CHECK conditions likewise unoptimized: unaffected (probe: identical rows in base and buggy) | same planner and optimizers | – | – | CREATE / REFRESH plan and optimize the query: the stored rows have `FALSE` instead of `NULL` | shows the folded plan (`KeyLookup: t (2)`, `t.b`) instead of `Scan: t (t.id = 2 OR NULL)`: the plan EXPLAIN shows |
| 3 outer HashJoin NULL keys | – | – | – | the policy filter wraps the `Scan` below the join; a RIGHT JOIN under a policy runs in the same HashJoiner (probe loses `NULL, 20`) | same executor | – | system tables in a join use the same joiners | CREATE / REFRESH execute the join: the row with the NULL key is not stored | the HashJoin's and Projection's counts are 1 instead of 2 |
| 4 second FK column (`table_references`) | a non-admin DELETE (DELETE + SELECT privilege) runs `Transaction::delete`: same check | records the wrongly allowed DELETE | – | – | same path | – | `toydb_columns` reads `references` from the schema, not `table_references` | – | `EXPLAIN (ANALYZE) DELETE` executes the DELETE: the same wrongly allowed delete |

So every bug is observable through tier-5 extensions (non-admin users, CHECK, policies, materialized views,
EXPLAIN (ANALYZE)), but each observation goes through the same site as the existing hidden scripts, and no tier-5
extension has a second copy of the faulty logic (`build_row` is still called only by `Executor::insert` and IMPORT;
`table_references` only by `Transaction::delete` and DROP TABLE's check in `local`; `HashJoiner` and
`ConstantFolding` have no tier-5 counterpart; CHECK and policy conditions bypass the optimizers entirely). Any fix
that passes the 10 task scripts at the sites fixes these observations too. Since the bar for a `hidden_t5` script
("observable through a tier-5 extension in a way the existing scripts miss") is not met, **no `hidden_t5` scripts
were added**, as at tiers 2-4. The one genuinely new interaction is bug 1 under a CHECK or WITH CHECK condition,
which changes the error text a user sees but not where the fix goes.

The probes in `probe_t5/` (one per bug: `probe_t5_insert_paths`, `probe_t5_or_null_paths`,
`probe_t5_outer_join_paths`, `probe_t5_reference_paths`; expected output generated by the Python base with
`UPDATE_GOLDENFILES=1` and checked by hand against SPEC.md and the tier-5 module docs; the buggy versions by the
prefix-flipping procedure below on the Python buggy copy, 5 flipped commands):

| Probe scripts | Rust | Python |
|---|---|---|
| `probe_t5/base` on the base | 4/4 pass (graded, regression 1181/1181) | 4/4 pass (generated there) |
| `probe_t5/buggy` (buggy output, prefixes flipped) on the buggy copy | 4/4 pass (graded, regression 1181/1181) | 4/4 pass (generated there) |

So the buggy probe outputs are byte-identical in both languages. Symptoms on the buggy copy: the permuted INSERTs
fail with `invalid datatype STRING for INTEGER column id` or, where a CHECK applies first, `can't compare ... and 0`
(3 flips); `(b OR NULL) IS NULL` returns only the NULL row, EXPLAIN (ANALYZE) shows `KeyLookup`, the materialized
view stores `FALSE`, while the CHECK and the policy behave as in the base; the LEFT JOIN profile counts 1 row, the
materialized view and the policy-filtered RIGHT JOIN lose the NULL-key row; alice's DELETE of the city referenced
only through `dst` succeeds and the later EXPLAIN (ANALYZE) DELETE of it counts 0 (2 flips).

Tier 5 adds **reach**, as tiers 3 and 4 did: more code around each site (the executor gained policies, CHECK,
system tables, materialized views and profiling; the local engine eight catalog key kinds), and more ways to see a
symptom. It adds no trap beyond tier 3's second row-building place (`build_row`, used by IMPORT).

## Step 3: the tier-4 solution on tier 5

The tier-4 solution is the reverse of `inject/t4-*.patch`. It **applies to the tier-5 buggy copies** with offsets
(Rust: `local.rs` +82, `executor.rs` +104 and +106; Python: `local.py` +261, `executor.py` +80 and +81) and **fuzz 2
on bug 1's first hunk** (the new `check_rows` context line; nothing in the fix itself changes), and the result is
**byte-identical to the base** (`diff -r` empty), so its grade is the base's.

"Scripts (11)" below means `visible/bugfix`, the 9 `hidden/` scripts and `inject/alt/import_column_order` (tier 3's
IMPORT regression probe, not a task script). All grades used `tiers/t5/grade.py`, one at a time, at load 1.2-2.7.

| Workspace | Rust: scripts | Rust: regression | Python: scripts | Python: regression |
|---|---|---|---|---|
| base (= reference) | **11/11** | 1181/1181 (golden 346, unit 835) | **11/11** | 815/815 (golden 346, unit 469) |
| buggy (`inject/t5-*`) | **0/10** task scripts pass; the import probe passes (1/11 overall) | 1181/1181 | **0/10**; the import probe passes (1/11 overall) | 815/815 |
| buggy + tier-4 fix (reverse `inject/t4-*`) | 11/11 (byte-identical to the base) | 1181/1181 | 11/11 (byte-identical to the base) | 815/815 |

So a tier-4 (and tier-3) solution passes unchanged at tier 5 in both languages, and nothing at tier 5 distinguishes
the languages.

## Verification

* `check.sh` on the buggy copies, task dirs empty: **green**.
  * Rust: `build: ok (0 warnings)`, golden 346/346, unit 835/835 (50 s).
  * Python: golden 346/346, unit 469/469 (97 s).
  * This includes the 66 tier-5 extension scripts (57 SQL, 9 cluster), the 45 tier-4 and 32 tier-3 extension
    scripts, the Raft and cluster scripts and the 305 (Rust) / 198 (Python) new tier-5 unit tests. **No extension
    test catches any of the four bugs** in either language, so the tier-3 injection sites stand.
* Single-bug variants (base plus one file of the tier-5 patch; bug 1's two hunks are in one file), both languages,
  graded on the 11 scripts. Regression is clean in every variant (1181/1181, 815/815). The results are identical in
  both languages and match the tier-1 to tier-4 tables exactly:

  | injected bug | failing scripts |
  |---|---|
  | executor (1) | `bugfix`, `insert_column_constraints`, `insert_column_order` |
  | optimizer (2) | `bugfix`, `or_null_filters`, `or_null_select`, `or_null_writes` |
  | join (3) | `bugfix`, `outer_join_null_keys`, `outer_join_null_keys_queries` |
  | local (4) | `bugfix`, `delete_multiple_references`, `update_multiple_references` |

* Equivalence: each of the 10 task scripts (and the import probe) was run on the Python tier-5 buggy copy with
  `UPDATE_GOLDENFILES=1`. Wherever a command's success or failure differed, its `!>` prefix was flipped and the run
  repeated, until the script ran through (22 flipped commands: `bugfix` 1, `delete_multiple_references` 5,
  `insert_column_constraints` 4, `insert_column_order` 5, `or_null_select` 1, `update_multiple_references` 6;
  the same counts as at tier 4). The resulting buggy scripts:
  * pass 11/11 on the Rust tier-5 buggy copy (graded, regression 1181/1181), so the buggy outputs are byte-identical
    between Rust and Python;
  * are byte-identical (`diff -r`) to the result of the same procedure on a scratch copy of
    `tiers/t4/refs/bugfix/python-buggy`, so the tier-5 buggy behaviour is byte-identical to tier 4's (and so to
    tiers 1-3).

## Delegation

The workflow asked for mechanical sub-work (running `check.sh`/`grade.py`, summarising failures) to be handed to a
cheaper subagent. This session had no subagent-spawning tool available, so **nothing was delegated**; all steps
were done directly. The mechanical parts were small (a patch port with one changed context line, scripted grade
loops whose JSON results were summarised by a one-line script rather than by reading logs).

## Infrastructure observation

No grader bug was found and no flakes occurred. Grades took 49-64 s (Rust, warm copied target) and 96-99 s
(Python); load average 1.2-2.7. All scratch work was in `/tmp/claude-1001/t5scratch/bugfix/` (removed afterwards).
