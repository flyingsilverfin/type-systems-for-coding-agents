# Tier 5: pre-run fairness audit of the hidden scripts

Done before any agent run, to prevent what `tiers/t4/POSTRUN_AMENDMENTS.md` had to repair after the tier-4 runs
(seven underdetermined failure modes). Scope: every script in `tasks/*/hidden_t5/{sql,cluster}/` (83 scripts: 77
SQL, 6 cluster; `bugfix` has no `hidden_t5`) and both `SPEC_t5.md` files (`date`, `release`).

Classes, as at tier 4:

* **A** (test fault): an expected line contradicts the agent-visible material, or the reference is wrong;
* **B** (underdetermined): the line is fixed only by `EXT5_SPEC.md` / the earlier EXT specs or by the reference's
  design, and a reasonable implementation could differ;
* **OK**: the visible material (or the base code, which every implementation shares) determines the line.

Result: **A 0, B 1, OK 82 scripts** (every tested behaviour of 82 scripts OK; one line pair in one script B). One
script was amended (`distinct/hidden_t5/sql/distinct_profile`); no reference solution and no expected value was
changed to a different value.

## Method

**What the agent sees.** The task's `SPEC.md` (+ `SPEC_t2.md` for distinct, `SPEC_t5.md` for date and release), the
tier-2 README (`tiers/t2/<lang>/README.md`, which replaces the workspace README in the runs, so the EXT5_DOCS §9
README section is **not** visible), the tier-5 base code with its doc comments, and the visible script. Not
`EXT5_SPEC.md`, `EXT5_DOCS.md`, the design notes or the task notes.

**Per script.** Every expected line of all 83 scripts was re-derived by hand from that material: values and row
orders, error messages and which of several possible errors comes first, the multiplicity and order of warnings,
names, types and formats over the PostgreSQL protocol, estimates, profile counts, audit sequence numbers and objects,
backup listings. For each line I asked whether it follows from (a) the task spec, (b) a rule of a module doc, or
(c) behaviour the base already has for an existing construct that the task's construct reuses or must mirror
("exactly like the expansion", "exactly as if written as a VALUES row", "as in CREATE TABLE"). Lines that rest only
on the reference's design are B. The tier-4 failure modes were looked for specifically: the multiplicity and order of
lint warnings through BETWEEN/IN and the simple CASE, the estimate of the `Distinct` node, messages of new
combinations, the order of ALTER's own checks against the dependency checks, and which checks DESCRIBE of an ALTER
makes.

**Base precedents probed.** Where a line depends on the base's behaviour for an equivalent existing statement, that
statement was run on a scratch copy of the Python tier-5 base (`tiers/t5/python`) with its SQL runner:

| Probe (base) | Result | Decides |
|---|---|---|
| LINT of CREATE TABLE / CREATE POLICY / SELECT with the BETWEEN/IN expansions written out (`v = 1 OR v = NULL`, `NOT (s >= NULL AND s <= 'z')`, ...) | the same warnings, in the same order, as `between_in_lint_conditions` expects for the abbreviations; no `type_mismatch` in CHECK or policy conditions (unresolved columns, also `n = 'a'` on the existing table of CREATE POLICY) | between_in / case `*_lint_conditions`: OK |
| `FORMAT` / digest of a CREATE TABLE column `C int check (c > 0) default 1 check (c != 5)`, `... CHECK (...) NOT NULL`, `CHECK (((f >= 1.50)))` | CHECKs last among the column's constraints, in written order; `NOT NULL` before them; `1.5` | `alter_checks_format`: OK |
| LINT of a CREATE TABLE column `check (c % 0 = 1) default 1 / 0` | the DEFAULT's warning first (canonical text order) | `alter_checks_lint`: OK |
| `CREATE TABLE x (... CHECK (id > $1))` outside PREPARE; `PREPARE r (INT) AS CREATE TABLE x (... CHECK (id > $1 + 1))`, `EXPLAIN`/`DESCRIBE`/`EXECUTE r (1)` | `parameter $1 can only be used in a prepared statement`; the stored condition `id > 1 + 1`; EXPLAIN and DESCRIBE of the EXECUTE print nothing in the SQL runner | `alter_checks_params`, `alter_checks_prepared`: OK |
| CREATE TABLE of an existing table with each definition of `release_checks_kept` | `table t already exists` for every CHECK problem (unknown column, duplicate or empty constraint name, an aggregate, a type error); `no primary key`, the DEFAULT's error and the parameter error before it | `release_checks_kept`: OK |
| as a policy user, `INSERT INTO dst VALUES (61, 'alice', 60), (63, 'alice', 180)` (WITH CHECK `n < 50`, CHECK `n < 100`) | the policy error of row 61, not the CHECK error of row 63: each row's CHECKs, then its policy, row by row | `release_policies` (`n * 6`): OK by "exactly as one row of a VALUES list" |
| `CREATE POLICY bad ON d USING (count(n) > 1)` | `unknown function count with 1 arguments` | `distinct_policies`: OK |
| `DESCRIBE SELECT id = NULL OR id = NULL, NULL = NULL, s = NULL FROM t` | `BOOLEAN`, unknown, unknown | `between_in_pg_columns` Describe of `id IN ($1, $2)` (two elements) as `bool`: OK both for a lowering and a native IN |
| `SELECT 10 / (id - 4) AS q FROM d LIMIT 1` | `-3`: the executor streams, the plain query stops after its first row | the B finding below |

**Documentation parity.** The module docs of the 26 modules that the tested behaviours depend on (the 20 tier-5
modules of EXT5_DOCS 0, plus `lint`, `describe`, `estimate`, `views`, `prepared`, `parser/format`) were extracted from
both bases and compared word for word after normalizing line breaks: **identical in all 26**. The item docs that
state rules used here (keyword category, column naming, command tag, type tags, COPY field reader, PostgreSQL type map,
functions list, audit class, the materialized-view dependency check, the CHECK row check, the profile function, the
precedence function "from 1 (loosest) to 11 (atoms)", `from_text`'s "Text is never trimmed") are present in both.
"added later" rules occur only in module docs in both languages, no extra hint in either. EXT5_AMENDMENTS 11
recorded the full comment-by-comment parity pass; nothing found here contradicts it.

**Site mapping.** Every `hidden_t5` script is listed in its task's `sites_t5.json` under at least one tier-5 site,
and every listed script exists; the scripts test the sites claimed (the scripts with several tier-5 sites, e.g.
`date_sys_types` = W1 + B1 + S4 and `between_in_sys_categories` = S1 + S2, combine them in one row by design, as the
notes say).

## Finding (B): `distinct/hidden_t5/sql/distinct_profile`, the plain query under a LIMIT

```
> SELECT DISTINCT 10 / (id - 4) AS q FROM t LIMIT 1
---
-3
```

The line contrasted the profile (which runs every node to completion and so divides by zero at `id = 4`) with the
plain query. It passes only if the `Distinct` executor node **streams** its input, so that the LIMIT stops the scan
after the first row. SPEC.md describes SELECT DISTINCT as conceptual steps (the select list for each row, then
duplicates removed, then OFFSET/LIMIT) and says nothing about stopping early; SPEC_t2.md fixes only the plan display.
A `Distinct` node that collects its input before emitting (as the base's `Order` and `Aggregate` nodes do) is a
reasonable implementation and fails this line with `can't divide by zero`. Nothing visible decides between the two.

**Fix:** the plain query and its `-3` were removed; the `EXPLAIN (ANALYZE)` of the same statement, which fails with
`can't divide by zero` in every implementation (profile doc: "every plan node is run to completion before its parent
reads its rows"), and the ORDER BY error are kept. The comment above them now reads "Every node runs to completion:
the profile evaluates every row, also below a LIMIT that a first row satisfies, and fails." Original:
`tiers/t5/prerun_audit_backup/distinct/hidden_t5/sql/distinct_profile`. `tasks/distinct/NOTES_t5.md` (probe table,
new section "Pre-run audit") and the R2 note in `tasks/distinct/sites_t5.json` record the change; the site mapping is
unchanged.

**Coverage lost:** none for the site (R2, the `Distinct` line of a profile); the script no longer checks that a plain
SELECT DISTINCT under a LIMIT stops early, which no visible rule requires.

## Checked and kept (OK), the closest calls

* **`distinct_profile`, the estimate column of `Distinct` lines** (the tier-4 B of POSTRUN_AMENDMENTS 4). Every
  `Distinct` input is no larger than the product of its columns' groups under the base `group_count` (ANALYZEd 7-row
  table: `g` 2 values + NULL = 3, `v` 3 + NULL = 4, product 12; expression columns and `#1` 10), so "the estimate of
  its input" and "like an Aggregate, `min(rows, groups)`" give the same numbers on every line (recomputed).
* **ALTER: order of the checks.** Tested orders: own checks → views → materialized views → CHECK-constraint column
  check → policy column check, and for ADD the CHECK conditions after all own checks. Each step is stated: the
  matviews doc ("after the views check and before the check constraints' check"), the checks doc ("after all of its
  own checks"), the policies doc ("after the check-constraint check"). The one order the docs leave open, own checks
  against the views check (tier-4 B), is not tested: no failing ALTER in `hidden_t5` fails an own check on a table
  that a view or materialized view depends on, except for a missing table, which comes first in every reading.
  Which constraint or policy is named: "the first such constraint" (constraint order, as listed by `toydb_checks`) and
  "the first such policy by name"; `t.a` counts as a reference to `a`, a string literal `'f'` does not.
* **ALTER: privilege check before the own checks** (`alter_privileges`): the privileges doc checks every statement
  "before it is executed", and the base does so before planning (`distinct_audit` shows the same for a planning
  error); ALTER's checks need the catalog or rows, so no implementation makes them earlier.
* **`alter_checks_lint`: no `type_mismatch` for `CHECK (c = 'a') CHECK (s = 1)` on the existing table `t`.** The lint
  doc resolves columns "against the tables and views the statement reads"; ALTER reads none (its access is `alter`),
  and the base's own arms for CREATE TABLE and CREATE POLICY (an existing table too) lint their conditions with an
  empty scope (`Scope([], types)`), which an ALTER arm copies. Kept.
* **`release_audit_objects`: system tables are not objects** (`INSERT ... SELECT ... FROM toydb_tables` →
  `dst (insert)`). Both bases' access functions skip system tables in every arm that reads FROM names (`Select`,
  `CreateView`/`CreateMaterializedView`; Rust by recursing into the query), and the doc says a part added later adds
  accesses "in the same way". Privileges are unaffected either way ("names that are neither tables, views nor
  materialized views are not checked").
* **`release_policies`: CHECK constraints and policies row by row** (probe above), required by "exactly as if it had
  been written as one row of a VALUES list".
* **pgwire names.** `(CASE ... END)` is `case` (the AST keeps no parentheses, and PostgreSQL names it so; `between_in`
  and `distinct` show the same for `(v IN (...))` and `(AVG(DISTINCT f))`); a DATE literal is `?column?` ("an
  expression atom that begins with a keyword **and is not a literal**", as for TRUE and NULL in the base);
  `NOT CASE ...`, `-CASE ...`, `CASE ... END!` are operators, `?column?`.
* **pgwire Describe of CASE with parameters** (`case_pg_describe`): "its parameters replaced by NULL for a statement,
  bound for a portal" plus the tier-4 DESCRIBE rule (NULL constants aside; mixed INTEGER and FLOAT unknown, so text).
* **A completed portal executed again** (`alter_pg_tag`, `release_pg`): the base sends `command_tag(result, count=0)`,
  so `ALTER TABLE` and `INSERT 0 0` follow from the command tag alone.
* **`distinct_backup`: the MATVIEW record `dm` before the VIEW record `dv`.** The backup doc's record list ("VIEW,
  MATVIEW, ... written in this order (... views and materialized views after those they depend on)") is loose about
  independent views and materialized views; the base writes them interleaved by dependencies, then by name. This is
  base behaviour that no task changes, so it is no fairness issue (noted as a documentation imprecision only).
* **`release_checks_insert_select`, `release_checks_kept`, `release_owner_kept*`**: every order follows from SPEC.md
  ("the SELECT is evaluated completely ... an error of the SELECT takes precedence", "reports exactly the error that
  the same statement without IF NOT EXISTS reports today") and the checks/users docs ("a CREATE TABLE that doesn't
  create a table neither checks nor creates constraints", "... doesn't change the existing table's owner"), with the
  base CREATE TABLE behaviour probed above.
* **Keyword categories** (all six tasks): BETWEEN/IN `operator` (level of `=`, 4); CASE/WHEN/THEN/ELSE/END and
  DISTINCT `reserved` (CASE is an atom, level 11, outside "levels 1 to 10"); DATE `type` (first that applies);
  ALTER `statement`, ADD/COLUMN/RENAME/TO `reserved`. Row order is the base's sort by word.
* **Backup bytes** (`date_bk_*`): only the DATE type tag 5 and value tag 5 + display string are task content ("the
  next unused tag, in the order the types are added"; "its display in query results as a string"); the rest is the
  base format. Unknown tag 6 errors are the base messages.

## SPEC_t5.md

`date/SPEC_t5.md` extends "tests that pin the keywords or data types" from unit tests to golden scripts, and
`release/SPEC_t5.md` allows updating tests that pin the set of functions. Both match what the tier-5 base pins
(`ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster`, the `toydb_functions` / `toydb_types` rows and their
unit tests); no other existing test has to change for these tasks. No finding.

## Validation

The amended script was graded with `tiers/t5/grade.py`, one grade at a time, on scratch copies (under
`/tmp/claude-1001/t5scratch/prerun_audit/`, deleted afterwards) of both references (`tiers/t5/refs/distinct/{rust,python}`,
unchanged) and of both unmodified bases (`tiers/t5/{rust,python}`, Rust without its `target/`). Both references
pass the same expected file, i.e. their output is byte-identical; both bases fail it (at line 8, `SELECT DISTINCT`
is not supported); the regression suites stay green.

| Workspace (scratch copy) | `sql/distinct_profile` | Regression | Time |
|---|---|---|---|
| ref `distinct` Rust | **pass** | 1193/1193 (346 golden + 847 unit) | 78 s |
| ref `distinct` Python | **pass** | 816/816 (346 golden + 470 unit) | 100 s |
| base `tiers/t5/rust` | **fail** (`unknown column distinct` at line 8) | 1181/1181 | 74 s |
| base `tiers/t5/python` | **fail** (the same) | 815/815 | 98 s |

The other 82 scripts are unchanged; their grades in the task notes (`tasks/*/NOTES_t5.md`, both refs pass, both bases
fail) stand.

## Delegation

The step asked for mechanical parts to be delegated (Sonnet for routine code, Haiku for running `grade.py` and
searches). The mechanical parts of this step were: running the four grades and summarising them, the searches for
scripts and site entries, and the doc-comment extraction and comparison. This session had no `Agent` (subagent) tool,
so nothing could be delegated; all of it was done directly, with small scripts (a probe runner for the Python base, a
module-doc comparer) in the scratch directory. The review itself (classification, expected outputs, doc parity) is
work the rule keeps for the main agent anyway.
