# Tier 4: post-run amendments to the hidden scripts

Made after the 108 `t4r` runs (`bench/runs_t4r.json`), in an audit of every hidden script (all tiers, as graded)
that failed in at least 3 runs. Each failure mode was classified as

* **A** (test fault): the expected output contradicts what the agent-visible material implies (the code and its
  doc comments, TASK.md, the tier-2 README), or the reference is wrong;
* **B** (underdetermined): the agent-visible material doesn't determine the expected output (it is fixed only in
  `EXT4_SPEC.md` / `EXT_SPEC.md` or by the reference's design), and a reasonable implementation could differ;
* **C** (genuine miss): the visible material determines the behaviour and the agent didn't implement it, or got it
  wrong.

**No failure mode was classified A**, so no expected output was changed to a different value and no reference
solution was changed. Every amendment below is a **B** fix: an underdetermined detail was removed from a script or
replaced by a case on which the visible material, or every reasonable design, agrees. The C failure modes (the
large majority) are unchanged; they are listed in the audit report, not here.

Backups of every amended directory, as it was during the runs: `tasks/<task>/prerun_backup/hidden_t4/` for
`alter`, `between_in`, `case`, `distinct`, `release`. The results of the runs before re-scoring:
`results/t4r_prefix_backup/`.

Conventions in the quotes: "lint doc" = the module doc of `sql/execution/lint.{rs,py}` (EXT4_DOCS 6), "estimate
doc" = `sql/planner/estimate.{rs,py}` (EXT4_DOCS 4), and so on; these texts are identical in both workspaces and
were visible to the agents. EXT4_SPEC was not.

## Validation

Every amended script was graded with `tiers/t4/grade.py`, one grade at a time, on scratch copies of both references
(`tiers/t4/refs/<task>/{rust,python}`, unchanged) and of both unmodified bases (`tiers/t4/{rust,python}`). Each
passes on both references (byte-identical output: both pass the same expected file) and fails on both bases;
the regression suites stay green. The expected outputs of the amended lines were first derived by hand from the
quoted rules, then compared with the Python reference's output (identical), then graded.

| Workspace (scratch copy) | Amended scripts | Regression |
|---|---|---|
| ref `between_in` Rust / Python | 2/2 pass / 2/2 pass | 833/833 / 554/554 |
| ref `case` Rust / Python | 1/1 / 1/1 | 828/828 / 552/552 |
| ref `release` Rust / Python | 2/2 / 2/2 | 837/837 / 551/551 |
| ref `distinct` Rust / Python | 3/3 / 3/3 | 820/820 / 551/551 |
| ref `alter` Rust / Python | 4/4 / 4/4 | 823/823 / 553/553 |
| base `tiers/t4/rust` (all 12 amended scripts) | **0/12** | 810/810 |
| base `tiers/t4/python` (all 12 amended scripts) | **0/12** | 551/551 |

## 1. `between_in`

### 1.1 `hidden_t4/sql/between_in_lint`: how many warnings a construct gets, and in which order (B)

The lint rules applied through the expansion of BETWEEN/IN are discoverable (C when absent): TASK.md says
"`x IN (e1, e2, ..., eN)` | means exactly `x = e1 OR x = e2 OR ... OR x = eN`" and the lint doc says
"`null_comparison`: a comparison with the NULL constant" and "`type_mismatch`: a column compared with a literal or
parameter of a type it can't be compared with". What the visible material does **not** fix:

* **How many** `null_comparison` warnings a construct with several NULL comparisons gets. The expected output
  gave two identical lines for `NULL IN (1, 2)` and for `n NOT BETWEEN NULL AND NULL`, from EXT4_SPEC 7.1 ("One
  warning is given per comparison of the expansion that the rule applies to"). One warning per construct (the
  construct is one expression, and the existing `comparison()` gives at most one `null_comparison` per expression)
  is an equally reasonable reading.
* **The order of the NULL warning and the type warnings of one construct** when a NULL element follows a typed one
  (`n IN ('x', NULL, n / 0, 'y')`): rule order (EXT4_SPEC 7.2, "warnings about the same part in the order of the
  table above") gives NULL, 'x', 'y'; comparison order gives 'x', NULL, 'y'. The lint doc only says "Warnings are
  listed in the order of the statement's canonical text", and all these warnings concern the same part; an
  existing single comparison can't have both kinds.

Changes (the warning texts are unchanged, as is everything else in the script):

| Before | After | Expected |
|---|---|---|
| `LINT SELECT NULL IN (1, 2), n NOT BETWEEN NULL AND NULL, n IN (1, 2) FROM t` | `LINT SELECT NULL IN (n), n NOT BETWEEN 1 AND NULL, n IN (1, 2) FROM t` | one `null_comparison` per construct (one NULL comparison each) |
| `LINT SELECT * FROM t WHERE n IN ('x', NULL, n / 0, 'y')` | `LINT SELECT * FROM t WHERE n IN (NULL, 'x', n / 0, 'y')` | NULL, 'x', 'y', then `division_by_zero` (both orders agree) |

The header comment no longer claims "one warning per comparison of the expansion".

### 1.2 `hidden_t4/cluster/between_in_view_cluster`: the same order question (B)

`c1:> LINT SELECT * FROM mid WHERE name IN (1, NULL) AND id BETWEEN 1 AND 'z'` became `... name IN (NULL, 1) ...`
(expected: the NULL warning, now `name IN (NULL, 1)`, then the two type warnings; rule order and comparison order
agree). The digest line is unchanged (`IN (?, ?)`, 3 rows).

## 2. `case`: `hidden_t4/sql/case_lint` (B)

The same two details for the simple form `CASE x WHEN v ...`, which TASK.md defines as having "exactly the meaning
(results, NULL handling and errors) of the searched form `CASE WHEN x = v1 THEN r1 WHEN x = v2 THEN r2 ...`". The
multiplicity (one warning per `WHEN NULL`, two for `CASE NULL WHEN 1 ... WHEN 2`) and the NULL-before-type order
within one CASE come from EXT4_SPEC 7.1/7.2, not from visible text.

| Before | After |
|---|---|
| `CASE NULL WHEN 1 THEN 'a' WHEN 2 THEN 'b' END` (2 warnings) | `CASE NULL WHEN 1 THEN 'a' ELSE 'b' END` (1) |
| `CASE n WHEN 1 THEN 'a' WHEN NULL THEN 'b' WHEN 2 THEN 'c' WHEN NULL THEN 'd' END` (2) | `CASE n WHEN 1 THEN 'a' WHEN NULL THEN 'b' WHEN 2 THEN 'c' END` (1) |
| `CASE n WHEN 'x' THEN n / 0 WHEN NULL THEN s LIKE 'abc' WHEN 'y' THEN ...` (NULL warning before the 'x' warning) | `CASE n WHEN NULL THEN s LIKE 'abc' WHEN 'x' THEN n / 0 WHEN 'y' THEN ...` (NULL value first; the parts' warnings follow in the new written order: LIKE, then `n / 0`) |
| `CASE $2 WHEN s THEN 0 WHEN NULL THEN 1 END` | `CASE $2 WHEN NULL THEN 1 WHEN s THEN 0 END` |

That the CASE's own warnings come before those of its parts, which come in written order, is kept: it follows the
existing `Linter::expression` (the operator's checks, then the clause check, then `operands` in order) and the lint
doc's "in the order of the statement's canonical text".

## 3. `release`: the message of `like_without_wildcard` for NOT LIKE (B)

`hidden_t4/sql/release_lint` and `hidden_t4/cluster/release_ext4_cluster`.

TASK.md: "`a NOT LIKE b` means exactly `NOT (a LIKE b)`"; lint doc: "`like_without_wildcard`: LIKE with a pattern
without `%` or `_`." So a NOT LIKE with such a pattern should be reported (C when absent). But the **message** was
fixed only by EXT4_SPEC 7.1 (the abbreviation gets the LIKE rule's message, `LIKE without wildcards matches like =:
<the NOT LIKE as written>`). The visible code has that message for LIKE only; two Opus runs (Rust `oha`, Python
`ohc`) wrote `NOT LIKE without wildcards matches like !=: s NOT LIKE 'abc'`, which is at least as accurate (a NOT LIKE
without wildcards behaves like `!=`). Nothing visible decides between the two.

Change: every NOT LIKE pattern in these LINT statements that had no wildcard got one (`'abc'` → `'abc%'`,
`'it''s'` → `'it''s_'`, `'b'` → `'b%'`, `'y'` → `'y%'`, `'q'` → `'q%'`, `'X'` → `'X%'`, `'a'` → `'a%'`, `'z'` → `'z%'`;
in the cluster script `un NOT LIKE 'q'` → `'q%'`). The 11 NOT LIKE warnings (10 + 1) are gone, the `rows` of the
LINT digests in `SHOW STATEMENTS` drop accordingly, and the `constant_condition` text is now `'x' NOT LIKE 'y%'`.
Everything else (INSERT ... SELECT, the other rules inside and around NOT LIKE, the digests keeping NOT LIKE) is
unchanged.

**Coverage lost:** these scripts no longer check that LINT reports a NOT LIKE without wildcards at all. That
presence is a C requirement, but no golden line can check it without also fixing the message. A run that never
implemented the rule (Rust `ohc`) now passes these two scripts; the audit report says so.

## 4. `distinct`: the row estimate of the Distinct node (B)

The estimate doc says "Each node estimates its rows from its inputs; a column keeps the statistics of the table
column it passes on unchanged", and nothing about a node that removes duplicates. The expected outputs used
EXT4_SPEC 5.3 ("a node added later | the estimate of its first input"). Four runs (Rust `oha`, `ohc`; Python `sma`,
`ohb`) estimated the Distinct node like the existing Aggregate node (`rows.min(groups)` with the existing `groups()`:
the column's distinct values, + 1 for NULLs, or 10 without statistics). SELECT DISTINCT is a GROUP BY of all its
columns, so this is a reasonable reading. Column statistics passing through the Distinct node stay tested (that is
determined by "a column keeps the statistics of the table column it passes on unchanged").

Kept: every Distinct whose input has no more rows than its columns have groups (both readings give the input's
estimate). Replaced:

* `hidden_t4/sql/distinct_estimate`: `ESTIMATE SELECT DISTINCT cat FROM item` (5 rows, 3 groups) →
  `ESTIMATE SELECT DISTINCT id, cat FROM item` (5 groups: Distinct 5); `ESTIMATE SELECT DISTINCT cat FROM item LIMIT 2
  OFFSET 4` → `ESTIMATE SELECT DISTINCT id FROM item LIMIT 2 OFFSET 4` (Limit 1, Offset 1, Distinct 5, as before). The
  header comment no longer says the node "is estimated as its input".
* `hidden_t4/sql/distinct_prepared`: `ESTIMATE EXECUTE gs (3)` (Distinct over 333 estimated rows, no statistics) →
  `ESTIMATE EXECUTE cnt ('c')`, which still shows that ESTIMATE of an EXECUTE works on the bound statement:
  `'Aggregate: t.g, count(distinct t.v), count(t.v), sum(distinct t.v)', 10` over
  `'└─ Scan: t (NOT t.g = \'c\')', 900` (existing rules: 1000 rows, NOT of an equality without statistics, 10
  groups). `SHOW PREPARED` is unchanged.
* `hidden_t4/cluster/distinct_view_cluster`: the estimate before ANALYZE `c1:> ESTIMATE SELECT * FROM gv WHERE v = 5`
  (Distinct over 1000 rows without statistics: 1000 vs 100) → `c1:> ESTIMATE SELECT * FROM t WHERE v = 5`
  (`'Scan: t (t.v = 5)', 100`). The estimate after ANALYZE through the view (5 rows, 9 groups) is kept.

## 5. `alter`

### 5.1 Order of the view check and the ALTER's own checks (B)

The views doc decides that an ALTER of a table a view depends on fails: "no statement may change the definition of
a table that a view depends on" (C when absent). The order relative to ALTER's own checks comes from EXT4_SPEC 3.3
("The check comes after all of the statement's own checks"). TASK.md lists ALTER's checks "in the order listed" but
the view check isn't among them; reporting `table emp is used by view all_emp` for an ALTER that would also fail an
own check is consistent with the views doc. Two runs (Python `hla`, `smb`) check the view first. Only the table
existence comes first in any reading (TASK.md: "For every action, first: 1. The table must exist").

* `hidden_t4/sql/alter_views`: the block "The statement's own checks come first" lost its 9 cases on `emp`, which has
  views (`ADD COLUMN name`, `... PRIMARY KEY`, `... NOT NULL`, `... UNIQUE DEFAULT 1`, `... REFERENCES dept`, `DROP
  COLUMN nosuch`, `DROP COLUMN id`, `RENAME ... TO name`, `RENAME ... TO ""`). It keeps `ALTER TABLE nosuch ...` and
  `ALTER TABLE staff ...` (a view is not a table). In the read-only block, `ALTER TABLE emp DROP COLUMN nosuch` (own
  check vs view check) was removed; the view check before the read-only error is kept (the read-only error comes
  from the write, after every check, as for DROP TABLE in the base).
* `hidden_t4/cluster/alter_ext4_cluster`: `c3:!> ALTER TABLE t DROP COLUMN nosuch` (expected `unknown column`, t has
  the view vt) → `c3:!> ALTER TABLE nosuch DROP COLUMN n` (`table nosuch does not exist`). It is still a failing
  ALTER, so the versions in the later SHOW CHANGES are unchanged.

### 5.2 Which checks DESCRIBE / ESTIMATE of an ALTER report (B)

The describe doc says the statement is "described from its plan", so a DESCRIBE reports planning errors. But which
of ALTER's checks are made when planning and which when executing is not visible. In the base, DML resolves tables
and columns at planning (`DESCRIBE DELETE FROM nosuch` and `DESCRIBE INSERT INTO t (nosuch) ...` fail), while DROP
TABLE and CREATE TABLE's name check run at execution (`DESCRIBE DROP TABLE nosuch` succeeds); TASK.md even gives
DROP COLUMN's message as "the same message as for an unknown column in an INSERT column list", a planning error.
Runs differ both ways: Python `hla` and Rust `smc` check nothing on DROP when planning (`DESCRIBE ALTER TABLE nosuch
DROP COLUMN x` succeeds), while Python `hlb`, `hlc` and Rust `smb` check DROP's column when planning (`DESCRIBE ALTER
TABLE emp DROP COLUMN nosuch` fails).

What stays determined: TASK.md check 3, "The DEFAULT expression is evaluated as in CREATE TABLE, with the same
errors" (in the base, CREATE TABLE evaluates defaults when planning: `DESCRIBE CREATE TABLE w (..., x INT DEFAULT 1 /
0)` fails), and the order "makes the checks below in the order listed, and reports the first one that fails" puts
checks 1 (table exists) and 2 (no primary key) before it. The row checks need the table's rows, which planning
(given only the catalog) doesn't read.

* `hidden_t4/sql/alter_describe`: `!> DESCRIBE ALTER TABLE nosuch DROP COLUMN x` → `!> DESCRIBE ALTER TABLE nosuch
  ADD COLUMN x INT DEFAULT 1 / 0` (still `table nosuch does not exist`: check 1 precedes the default's evaluation);
  removed the successful `DESCRIBE ALTER TABLE emp DROP COLUMN nosuch`, `... ADD COLUMN name STRING` and `... RENAME
  COLUMN id TO name` (checks that a planner may make); kept the PK, `1 / 0`, `DEFAULT id` errors and the successful
  `... ADD COLUMN x INT NOT NULL` (a row check). Comment updated.
* `hidden_t4/sql/alter_estimate_lint`: `!> ESTIMATE ALTER TABLE nosuch DROP COLUMN x` → `!> ESTIMATE ALTER TABLE
  nosuch ADD COLUMN x INT DEFAULT 'a' + 1` (still `table nosuch does not exist`).

## Not amended

`tasks/date/hidden_t4/sql/date_describe` (failing in 17 of 18 date runs) was suspected of being a test fault. It is
not: the expected output gives `d + (NULL + 1)` the type DATE and the agents give NULL (unknown), not the other way
round (in both log formats the `-` lines are the expected script). The describe doc decides for DATE: "an operand of
unknown type may return values of any type", and a date plus anything succeeds only with an integer, giving a DATE.
The base code implements that rule for floats in `float_datatype` with `may_return` (`f + (NULL + 1)` is FLOAT).
Likewise `(NULL + 1) - d` is INTEGER and `d - (NULL + 1)` unknown. These lines are C.

## Re-score

The 11 runs that failed only amended scripts were graded again with `bench/grade_toydb.py`, one at a time (the
other 97 runs fail at least one unamended script, so their verdict can't change):

| Run | Before | After | Still failing (all C) |
|---|---|---|---|
| `t4r_release_rs_oha`, `t4r_release_py_ohc` | fail | **pass** | — (their only failure was their own NOT LIKE message, section 3) |
| `t4r_release_rs_ohc` | fail | **pass** | — but it never implemented the NOT LIKE lint rule: it passes because of the coverage lost in section 3 |
| `t4r_distinct_rs_oha`, `_rs_ohc`, `_py_sma`, `_py_ohb` | fail | **pass** | — (their only failure was the Distinct estimate, section 4) |
| `t4r_alter_rs_oha` | fail | fail | `alter_views`, `alter_ext4_cluster`: no view check for ALTER |
| `t4r_between_in_rs_ohb`, `_py_oha`, `_py_ohc` | fail | fail | `between_in_lint`, `between_in_view_cluster`: no lint rule applied through BETWEEN/IN |

Passing runs: 13 → 20 of 108 (Haiku Rust 2/18, Python 1/18; Sonnet Rust 3/18, Python 1 → 2/18; Opus Rust 4 → 8/18,
Python 2 → 4/18). Counting `t4r_release_rs_ohc` as a miss, as the audit does: 19.
