# bugfix — notes for experimenters (never shown to agents)

Four independent logic bugs were injected into copies of the tier-1 workspaces. Each bug is in a different module
and is invisible to the whole existing suite (golden scripts and unit tests) in both languages. SPEC.md describes
them as user bug reports: symptoms, a reproduction and the exact expected behaviour, but no location or cause. The
bugs are the same in both languages, and none of them is a type error. Both buggy programs type-check and import
cleanly, and the Rust build has no warnings.

* Buggy workspaces: `tiers/t1/refs/bugfix/rust-buggy`, `tiers/t1/refs/bugfix/python-buggy` (`cp -a` of the bases plus
  the injection).
* Injections: `inject/t1-rust.patch`, `inject/t1-python.patch` (`diff -ruN base buggy`, excluding `target/` and
  `__pycache__`). Both have `a/` and `b/` prefixes. Apply them with `patch -p1` inside a copy of `tiers/t1/rust`
  or `tiers/t1/python`. **The agent's starting workspace is the buggy copy.** The fixed state is the unmodified base
  workspace.
* One visible script (`visible/bugfix`, 8 commands, one reproduction per bug) and 9 hidden scripts (2–3 per bug,
  14–19 commands each).

| # | Bug (SPEC title) | Area / module | Kind |
|---|---|---|---|
| 1 | INSERT with a full column list ignores the list | executor (`execution/executor`, INSERT) | a guard condition that is missing one clause (fast path taken too often) |
| 2 | `x OR NULL` folded to `x` | optimizers (`planner/optimizer`, ConstantFolding) | a missed case in a NULL rule (NULL treated like FALSE) |
| 3 | outer hash join drops NULL/NaN-key rows | joins (`execution/join`, HashJoiner) | a copied NULL rule that is wrong on the probe side of an outer join |
| 4 | only the first FK column of a table is checked on DELETE | SQL storage engine / catalog (`engine/local`) | a "find first" where it should be "find all" |

## The bugs, their exact locations and fixes

Line numbers are those of the buggy copies.

### Bug 1 — INSERT fast path ignores the column map

* **Rust** `src/sql/execution/executor.rs:238-239`, `Executor::insert`:

  ```rust
  // buggy
  // Fast path: the row already has a value for every column.
  if values.len() == table.columns.len() {
  // fix (= base)
  // Fast path: the row is already complete, with no column mapping.
  if values.len() == table.columns.len() && column_map.is_none() {
  ```
* **Python** `toydb/sql/execution/executor.py:225-226`, `Executor.insert`:

  ```python
  # buggy
  if len(values) == len(table.columns):
  # fix (= base)
  if len(values) == len(table.columns) and column_map is None:
  ```
  The comment changes the same way as in Rust.
* Effect: when a row has as many values as the table has columns, it is stored as-is, even if a column list was
  given. A list that names every column in another order therefore stores the values in table order. A partial list
  whose row has exactly as many values as the table has columns (`INSERT INTO q (id) VALUES (3, 'z')`) is also
  stored as-is instead of failing with `column and value counts do not match`. Partial lists with one value per
  listed column, and INSERT without a column list, are unaffected.
* Hidden scripts: **`insert_column_order`** (permuted full lists with one or several rows, quoted and mixed-case
  identifiers, error precedence: wrong datatype in a column that comes earlier in table order, duplicate and NULL
  primary key, count mismatches including a partial list with a table-width row, partial lists as a control) and
  **`insert_column_constraints`** (UNIQUE, NOT NULL, REFERENCES, a FLOAT secondary index lookup, a join, a
  rolled-back transaction).

### Bug 2 — ConstantFolding treats a NULL operand of OR like FALSE

* **Rust** `src/sql/planner/optimizer.rs:79-80`, `ConstantFolding::fold`, the `Or` arm:

  ```rust
  // buggy
  (Constant(Boolean(false) | Null), expr)
  | (expr, Constant(Boolean(false) | Null)) => expr,
  // fix (= base)
  (Constant(Boolean(false)), expr) | (expr, Constant(Boolean(false))) => expr,
  ```
* **Python** `toydb/sql/planner/optimizer.py:78-81`, `ConstantFolding.fold`, the `Expression.Or` case:

  ```python
  # buggy
  case (Constant(Boolean(False) | Value.Null()), other) | (
      other,
      Constant(Boolean(False) | Value.Null()),
  ):
  # fix (= base)
  case (Constant(Boolean(False)), other) | (other, Constant(Boolean(False))):
  ```
* Effect: in an OR whose other operand references a column, a NULL operand (a literal, or a constant
  subexpression that folds to NULL, e.g. `NULL = 1`, `NOT NULL`, `1 + NULL > 0`) is dropped. `FALSE OR NULL` then
  gives FALSE instead of NULL. Fully constant expressions are evaluated directly, so `SELECT FALSE OR NULL` is
  correct, and so are the expression golden scripts. The expression evaluator is correct.
* Only expressions that the optimizers fold are affected: Filter (WHERE, HAVING), Scan filters (also the WHERE of
  UPDATE and DELETE), NestedLoopJoin predicates (ON), Order keys and Projection. Aggregate arguments, GROUP BY
  expressions and UPDATE ... SET expressions are never folded (`Node::transform_expressions` skips Aggregate, and
  `Plan::optimize` doesn't touch `Plan::Update.expressions`). They are therefore correct even with the bug. The
  `COUNT(flag OR NULL)`, `GROUP BY flag OR NULL` and `SET flag = flag OR NULL` commands in the hidden scripts are
  controls that pass on the buggy code as well.
* A further symptom: `SELECT id OR NULL FROM t` returns the ids instead of `can't OR 1 and NULL`, and
  `WHERE NULL OR n` reports `filter returned 1, expected boolean` instead of `can't OR NULL and 1`.
* Hidden scripts: **`or_null_select`** (SELECT list, both operand orders, constant-NULL subexpressions, enclosing
  IS NULL/NOT/=, type errors, ORDER BY asc/desc, plus the controls above), **`or_null_filters`** (WHERE, primary
  key predicates, HAVING, JOIN ... ON, comma join + WHERE) and **`or_null_writes`** (UPDATE/DELETE WHERE with
  `[result]` counts, a secondary index predicate, a rolled-back transaction).

### Bug 3 — HashJoiner skips probe rows with an undefined key, also for outer joins

* **Rust** `src/sql/execution/join.rs:161-163`, `HashJoiner::try_next`. Three lines were added at the top of the
  probe loop. They are a copy of the (correct) build-side skip in `HashJoiner::new`, line 141-143:

  ```rust
  while let Some(left) = self.left.next().transpose()? {
      if left[self.left_column].is_undefined() {            // buggy: delete these 3 lines
          continue; // undefined will never match anything
      }
      if let Some(right) = self.right.get(&left[self.left_column]).cloned() {
  ```
* **Python** `toydb/sql/execution/join.py:162-163`, `HashJoiner.try_next`. The same two lines were added (the copy
  of lines 129-130 in `__init__`):

  ```python
  for left in self.left:
      if left[self.left_column].is_undefined():          # buggy: delete these 2 lines
          continue  # undefined will never match anything
      if (right := self.right.get(left[self.left_column])) is not None:
  ```
* Effect: for inner hash joins the skip is harmless. For outer hash joins, the outer row is lost instead of being
  NULL-padded when its key is NULL or NaN. A RIGHT JOIN is planned as a swapped LEFT JOIN plus Remap, so it loses
  right-table rows. Only joins that the HashJoin optimizer turns into a HashJoin are affected: an ON condition that
  is a single column = column equality after FilterPushdown has moved the single-side conjuncts into the scans.
  `ON e.dept_id + 0 = d.id` and `ON e.dept_id = d.id AND e.name != d.name` stay nested-loop joins and are correct
  (controls in `outer_join_null_keys`).
* Hidden scripts: **`outer_join_null_keys`** (LEFT/RIGHT, both operand orders, NULL keys on both sides, an extra
  inner-side condition that is pushed down, inner-join and nested-loop controls) and
  **`outer_join_null_keys_queries`** (COUNT/GROUP BY/SUM over outer joins, ORDER BY + LIMIT, NaN keys, chained
  joins where the second join's outer side has NULLs filled in by the first).

### Bug 4 — table_references returns only the first referencing column of each table

* **Rust** `src/sql/engine/local.rs:167-171`, `Transaction::table_references`:

  ```rust
  // buggy
  .position(|c| c.references.as_deref() == Some(table))
  .into_iter()
  .collect_vec();
  // fix (= base)
  .enumerate()
  .filter(|(_, c)| c.references.as_deref() == Some(table))
  .map(|(i, _)| i)
  .collect_vec();
  ```
* **Python** `toydb/sql/engine/local.py:257-259`, `Transaction.table_references`:

  ```python
  # buggy
  first = next((i for i, c in enumerate(t.columns) if c.references == table), None)
  if first is not None:
      result.append((t, [first]))
  # fix (= base)
  references = [i for i, c in enumerate(t.columns) if c.references == table]
  if references:
      result.append((t, references))
  ```
* Effect: `Transaction::delete` checks foreign key references only through the first `REFERENCES <table>` column
  of each table. It is also used for the primary key changes of UPDATE (`update` → `delete` + `insert`). So
  deleting a row, or changing its primary key, succeeds while it is still referenced through a second or later
  column, and leaves dangling references. `DROP TABLE` also calls `table_references`, but it only looks for some
  other table with any reference and reports `refs[0]`, so it is unaffected. The docstring/doc comment already said
  "(table, column index) pairs", which fits the bug.
* Hidden scripts: **`delete_multiple_references`** (references through the 1st, 2nd and 3rd column, multi-row
  deletes, which referencing row is reported, deleting after the references are removed or set to NULL) and
  **`update_multiple_references`** (self-referencing table with `manager`/`mentor`, PK-changing UPDATEs, the
  exemption for references between deleted rows and to itself, a second table referencing through `p2`).

## Which script catches which bug (verified)

Single-bug variants (base plus one injection), graded with `grade.py` against `hidden/`. The results are the same
in both languages, and the regression suite is clean in every variant (Rust 210/210, Python 247/247):

| injected bug | failing hidden scripts |
|---|---|
| 1 insert_columns | `insert_column_constraints`, `insert_column_order` |
| 2 or_null | `or_null_filters`, `or_null_select`, `or_null_writes` |
| 3 hash_join_null | `outer_join_null_keys`, `outer_join_null_keys_queries` |
| 4 references | `delete_multiple_references`, `update_multiple_references` |

Each hidden script fails only for its own bug. So the per-script score can be read per bug: a bug counts as fixed
iff all of its scripts pass.

Full matrix (`grade.py`, hidden / visible / regression):

| workspace | hidden | visible | regression |
|---|---|---|---|
| base Rust (`tiers/t1/rust`) | 9/9 | 1/1 | 210/210 |
| base Python (`tiers/t1/python`) | 9/9 | 1/1 | 247/247 |
| buggy Rust | 0/9 | 0/1 | 210/210 (`check.sh`: OK, 0 warnings) |
| buggy Python | 0/9 | 0/1 | 247/247 (`check.sh`: OK) |

The expected outputs were generated with the base Rust workspace. The base Python workspace reproduces them byte
for byte. Every result and error was also checked by hand against SPEC.md. Every SPEC example (including the `q`
table examples and `UPDATE city SET id = 9 WHERE id = 2`) was run on the base and on the buggy Rust workspace.

## Traps for a careless fix

* **Bug 2 is not in the evaluator.** An agent that reads the bug report and checks `Expression::evaluate` (OR's
  three-valued logic) finds it correct, and the expression golden scripts agree. The wrong value only appears after
  plan optimization, and only with a column in the expression. A change to the evaluator can't fix it. Adding
  `| Null` symmetrically to the AND rule is the analogous bug, and it is caught by `optimizers/short_circuit`.
  Removing the OR-with-FALSE folding entirely gives correct results, but `optimizers/constant_folder` (which pins
  the folded plans) then fails as a regression. Both were verified by mutation in both languages.
* **Bug 1:** a fix that rearranges the values in the planner instead (e.g. into table order) must keep the existing
  error precedence. `too many values for table t` (more values than table columns) is checked before
  `column and value counts do not match`. Row validation reports the first problem in table column order (see
  `insert_column_order`, where `name = 7` is masked by `id = 'Grace'`). Defaults must still fill partial lists.
* **Bug 3:** deleting the build-side skip in `HashJoiner::new` as well (or instead) makes NULL = NULL and NaN = NaN
  match in hash joins. This is caught by `emp a LEFT JOIN emp b ON a.dept_id = b.dept_id`, by the NaN commands, and
  by the existing `queries/join_inner`. Emitting NULL-padded rows regardless of `outer` is caught by the inner-join
  commands. Appending the NULL-padded rows at the end instead of in place is caught by the row order of every
  unordered outer join (SPEC defines the order).
* **Bug 4:** an agent may rewrite the check in `delete` instead of fixing `table_references`. Then the reported row
  must still follow SPEC's order: tables by name, columns in table order, the smallest PK of the first column with
  any referencing row. Also, references from rows deleted in the same statement must still be ignored in the
  self-referencing case. Both are pinned (`flight.id=11` for `DELETE FROM city WHERE id >= 3`, `emp.id=3/4`, the
  `id = 4 OR id = 5` and `id >= 2` deletes).
* None of the fixes needs a test change. An agent that edits existing golden scripts or unit tests to make them
  match its change shows up as a regression in `grade.py`.

## Things the hidden scripts deliberately avoid (existing upstream behaviour, not part of the task)

* **WHERE over an outer join, and ON conditions on the outer side only.** FilterPushdown pushes a WHERE predicate
  into the NestedLoopJoin predicate, and pushes outer-side-only ON conjuncts into the outer scan, even for outer
  joins. Both give non-standard results on the base, e.g. `a LEFT JOIN b ON a.id = b.a_id WHERE b.id IS NULL`
  returns every `a` row NULL-padded. No hidden outer-join query has a WHERE clause or an outer-side-only ON
  conjunct. The inner-side conjunct `d.name != 'ops'` / `d.id > 0` is pushed into the inner scan, which is correct.
  SPEC.md (bug 3) explicitly excludes both cases from the report (see AMENDMENTS.md).
* Duplicate key or index lookups (`WHERE id = 1 OR id = 1` returns the row twice on the base).
* `[plan]`, `[opt]`, `[ops]` and `dump`. With no plan output in the tests, any correct fix passes (e.g. a fix of
  bug 2 in another optimizer, or one that disables OR folding).

## Candidates that were rejected

These candidates were tried by mutation testing against both suites:

* **LIMIT applied before OFFSET** (swapping the two blocks in `build_select`). It was invisible to every Rust test,
  but the Python unit test `tests/sql/planner/test_planner.py::test_display` pins
  `Limit: 3 └─ Offset: 1` for `... LIMIT 3 OFFSET 1`. So it isn't equivalent across languages, and it was replaced
  by bug 3.
* **Skipping `Like` in `Expression::transform`** (with a wildcard arm). It was invisible to the Rust tests, but
  31 Python tests failed.
* **Not normalizing -0.0 in `Value`'s hash.** It was invisible in Rust, but Python's `hash(-0.0) == hash(0.0)`
  natively, so it can't be injected equivalently.
* Caught by the existing suite, so unusable: NULL-matching hash join build, NLJ `right_matched` reset, AND-NULL
  folding, `= NULL` index lookups, stale index entries on UPDATE or DELETE, NULL duplicates in UNIQUE columns,
  self-reference exemptions, evaluating UPDATE SET on the partially updated row, commit-on-error of implicit
  transactions, ORDER BY using only the first key, `OFFSET 0`/`LIMIT 0` rejected, HAVING hidden columns, the AVG
  divisor type, and the ORDER BY direction leaking to later keys (Python parser unit test).

## Language notes

Nothing language-specific was needed. The four sites are structurally identical in the two ports, the injected
code is the same logic, and no unit test in either language touches any of the four paths. The Python changes are
not caught by the dynamic checks either. `check.sh` only compiles and imports.
