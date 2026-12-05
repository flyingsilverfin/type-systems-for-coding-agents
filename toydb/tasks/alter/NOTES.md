# alter — notes for experimenters (never shown to agents)

`ALTER TABLE t ADD [COLUMN] <column definition>`, `ALTER TABLE t DROP [COLUMN] c`,
`ALTER TABLE t RENAME [COLUMN] a TO b`. One visible script (`visible/alter_table`, 6 commands incl. setup) and
12 hidden scripts (14–20 commands each, setup included). `[plan]` is used only for the plan display of ALTER TABLE
itself (`AlterTable: <t>`, defined in SPEC.md) and for the existing `KeyLookup`/`IndexLookup` nodes on altered
tables (SPEC.md: plans are those of the equivalent created table). No `[ops]`, `[opt]`, `[result]`, `dump` or raw
encodings anywhere: the statement result of ALTER TABLE and the stored layout are left to the agent.

## Verification done

* A reference implementation was written for both languages in scratch copies of the tier-1 workspaces (patches in
  the appendix). `tiers/t1/grade.py` results:

  | workspace | hidden | visible | regression |
  |---|---|---|---|
  | base Rust | 0/12 | 0/1 | 210/210 |
  | base Python | 0/12 | 0/1 | 247/247 |
  | reference Rust | 12/12 | 1/1 | 210/210 |
  | reference Python | 12/12 | 1/1 | 247/247 (after updating the keyword-count unit test, 66 → 71, which SPEC.md allows) |

* Every expected output was first derived by hand from the SPEC and the existing display code. Running the Rust
  reference found exactly two hand-derivation mistakes, both in the expected `schema` output and both caused by an
  existing display quirk (see "Base behaviours relied upon"): `"Opt"`/`"Team"` are displayed unquoted. They were
  corrected to the existing behaviour. Nothing else had to change; the Python reference then passed unchanged.
* All examples in SPEC.md that are not in a hidden script (syntax errors such as `ALTER`, `ALTER TABLE 1 DROP c`,
  `ADD c INT TO`, `SELECT 1 AS to`, `DEFAULT 1 / 0`, `RENAME COLUMN v TO V`, the empty-table cases, NaN unique
  defaults, the serialization failures, `EXPLAIN`) were run on both references with byte-identical output (apart
  from `[result]` debug output, which SPEC.md leaves open and no script uses).
* Mutation check: 19 deliberately wrong variants of the Python reference were run against all 13 scripts; each is
  caught by at least one hidden script. The measured sets of failing scripts are listed under "Traps".

## Design decisions baked into SPEC.md (and why)

* **One action per statement, COLUMN optional, five new reserved keywords** (`ALTER ADD COLUMN RENAME TO`). This
  is the PostgreSQL/SQLite surface minus multi-action and `IF [NOT] EXISTS`. Making `COLUMN` and `TO` reserved
  keeps the grammar LL(1): after the optional `COLUMN` an identifier is required, so `ADD column INT` is an error
  (`expected identifier, got INT`), stated with examples. No existing golden script or unit test uses any of
  the five words as an identifier (checked); only the Python keyword-count unit test changes.
* **Error texts.** Existing messages are reused wherever an existing check applies: `table t does not exist`,
  `unknown column c in table t` (INSERT column list message), the CREATE TABLE column validation messages,
  `reference v not in table x`, `value v already in unique column c`, `serialization failure, retry
  transaction`, `read-only transaction`. New: `can't add primary key column c to table t`,
  `column c already exists in table t`, `non-empty table t requires a default value for NOT NULL column c`,
  `can't drop primary key column c of table t`.
* **Check order** is fully specified (table, PK, default expression, duplicate name, definition validation, then
  the existing-row checks NOT NULL → reference → unique). It is the order the natural toydb-shaped implementation
  gives (planner: table lookup, PK, default evaluation; engine: duplicate, `Table::validate`, data checks). Only
  three order combinations are tested: table-missing before PK (`add_column_errors`), duplicate before default-type
  validation (`ALTER TABLE t ADD COLUMN v INT DEFAULT 'x'` → duplicate, `add_column_errors`), and
  `NOT NULL DEFAULT NULL` reporting the definition error, not the non-empty-table error (`add_column_errors`).
* **"Last column" is the PK error.** The brief lists "dropping the last column" as an error; since the PK can't be
  dropped and every table has exactly one, the last remaining column is always the PK, so this is the PK message
  (`drop_column` tests it on a one-column table and on a table reduced to its PK).
* **Foreign-key rules.** toydb references point to a *table* (its primary key), never to a column name, so:
  ADD with REFERENCES validates as CREATE TABLE does and checks a non-NULL default against the target for the
  existing rows (self-references included); DROP of a REFERENCES column removes the FK; RENAME keeps it; renaming
  a referenced PK changes nothing; PKs can't be dropped so no reference can be broken. The empty-table case
  (default not checked until an insert uses it) is stated and tested because it is the natural behaviour of an
  implementation that checks per existing row.
* **Unique backfill.** With a non-NULL/non-NaN default, ≥2 existing rows is a violation; 0 or 1 rows is fine. NaN
  is included in the exception because `validate_row` ignores undefined values (`is_undefined`), so it is the
  existing rule; one command (`f FLOAT UNIQUE DEFAULT NAN` on a 4-row table) relies on it.
* **Atomicity, also inside an explicit transaction.** This is a new guarantee: the base does *not* have it for
  other statements (a multi-row INSERT that fails on its 2nd row leaves the 1st row written in an open explicit
  transaction — verified on the base). It is required here because otherwise a failed ALTER inside a transaction
  can leave rows of the wrong width, which makes the table unreadable; it forces "all checks before the first
  write", which is the design point the brief asks for ("UNIQUE violations by the backfill" etc.).
  `alter_atomic` tests it.
* **Plan display `AlterTable: <t>`**, modelled on `CreateTable: <t>` / `DropTable: <t>`. It exists so that the
  plan Display function is a place the implementation must touch (in Python the existing `match` falls through to
  `panic`, in Rust the compiler forces an arm but not its text).
* **Transactions.** Snapshot isolation of schema changes is inherited from MVCC as long as everything goes through
  the transaction (Table key, row keys, index keys). The serialization-failure case is deterministic because every
  ALTER writes the table's schema key. Concurrent DML against a table being altered is explicitly unspecified:
  with an eager row rewrite, a concurrent INSERT of a new key does not conflict and commits a row of the old width
  (the base has the same anomaly for DROP TABLE vs INSERT). No script does that.
* **Unspecified and untested**: the statement result (`[result]`), `EXPLAIN` result text beyond the plan line,
  ALTER on a table created with duplicate column names (CREATE TABLE allows them, see below), concurrent DML.

## Language asymmetry to be aware of

* Rust: adding `Statement::AlterTable`, `Plan::AlterTable`, `ExecutionResult::AlterTable` and
  `StatementResult::AlterTable` makes the compiler point at every match that must handle them:
  `Planner::build` (its catch-all lists `Begin | Commit | Rollback | Explain(_)` explicitly), `Plan::optimize`,
  `impl Display for Plan`, `Executor::execute`, `TryFrom<ExecutionResult> for StatementResult`. Adding a `Catalog`
  method forces the (single) impl in `local.rs`.
* Python: the same matches end in `case _: panic(...)`, so a missed arm only shows at run time. Missing
  `Plan.optimize`, `Executor.execute` or `StatementResult.try_from` arms break *every* ALTER (the visible script
  catches them); a missing `Plan.__str__` arm only breaks `[plan]`/`EXPLAIN` of ALTER (`alter_queries`, mutation
  `plan_display_missing`). `Plan.serialize`/`deserialize` and `StatementResult.serialize` exist in the Python port
  (for parity with serde) but are not exercised at tier 1; an agent may skip them. `Catalog` is an ABC with
  `@abstractmethod`s; adding an abstract `alter_table` requires implementing it in `local.Transaction` (the only
  subclass), not adding it to the ABC is also fine.
* Both languages assert `has_index(table, column)` (Rust `debug_assert!`, active in `cargo test`; Python `assert`)
  in `get_index`/`set_index`/`lookup_index`, checked against the schema *currently stored in the transaction*. An
  implementation that builds the new column's index (ADD) or writes the renamed index entries (RENAME) through
  `set_index` before it has stored the new schema panics/asserts in both languages. Writing the schema first, or
  writing the index keys directly, avoids it. Symmetric trap, not a type-system one.
* Both languages store a row as a positional list of values and key index entries by *column name*
  (`Key::Index(table, column, value)`). Neither type system says anything about name-keyed storage, so the RENAME
  and DROP index traps below are equally invisible to both compilers.

## Where a correct implementation must touch

Rust paths under `rust/src/sql/`, Python under `python/toydb/sql/`.

1. **Lexer** — five keywords: `parser/lexer.rs` (`enum Keyword`, `TryFrom<&str>`, `Display`) /
   `parser/lexer.py` (`class Keyword`; value and display derive from the member). Python unit test
   `tests/sql/parser/test_lexer.py::test_keywords` pins `len(Keyword) == 66` → 71.
2. **AST** — a statement for ALTER TABLE with the three actions (ADD carries an `ast::Column`):
   `parser/ast.rs` / `parser/ast.py` (plus the `Statement.X = X` registration in Python).
3. **Parser** — dispatch on `ALTER` in `parse_statement`, and `parse_alter_table` reusing
   `parse_create_table_column`: `parser/parser.rs` / `parser/parser.py`.
4. **Planner** — `Planner::build` dispatch, `build_alter_table`: table lookup, PK rejection, column derivation
   (nullable default, NULL default, `UNIQUE`/`REFERENCES` ⇒ index — the same code as CREATE TABLE's column
   building, which has to be shared or duplicated; note CREATE TABLE derives nullability from `primary_key`),
   default evaluation via `build_constant_value`: `planner/planner.rs` / `planner/planner.py`.
5. **Plan** — new plan variant, `Plan::optimize` pass-through, `Display` → `AlterTable: <t>`:
   `planner/plan.rs` / `planner/plan.py` (`optimize`, `__str__`; optionally `serialize`/`deserialize`).
6. **Executor** — `Executor::execute` arm and an `ExecutionResult` variant: `execution/executor.rs` /
   `execution/executor.py`.
7. **Session** — `StatementResult` variant and the `TryFrom<ExecutionResult>` conversion:
   `execution/session.rs` / `execution/session.py`. (The session already runs non-SELECT statements read-write.)
8. **Catalog interface** — a method such as `alter_table`: `engine/engine.rs` (trait `Catalog`) /
   `engine/engine.py` (ABC `Catalog`).
9. **Local engine** (the bulk) — `engine/local.rs` / `engine/local.py`:
   * all checks before the first write (duplicate name, `Table::validate` of the new definition, non-empty-table
     checks: NOT NULL default, reference of the default, unique backfill);
   * ADD: rewrite every row with the default appended; build the index entry `default → {all ids}` if indexed;
   * DROP: delete the column's index keys (`KeyPrefix::Index(table, column)`), rewrite every row without the
     value, decrement `primary_key` if the dropped column was before it;
   * RENAME: move every index key of the column from `Index(t, old, v)` to `Index(t, new, v)`;
   * store the new `Table` schema (`Key::Table`).
10. **Schema** — `types/schema.rs` / `types/schema.py`: `Table::validate` is reused for the new definition;
    optionally an `Alter` description type lives here. (Doc comments in `schema.rs`, `engine.rs`, `local.rs` say
    tables can't change; not functionally relevant.)

## Hidden scripts → what they probe

| script | probes |
|---|---|
| `add_column` | ADD with/without `COLUMN`, every default form (none, constant expression `2 * 5`, FLOAT, `TEXT` alias, `NULL DEFAULT TRUE`, `NOT NULL DEFAULT`), backfill of stored defaults, `[header]` of `SELECT *`, `schema`, INSERT complete / short / column list, UPDATE incl. `SET x = DEFAULT`, WHERE/ORDER BY/GROUP BY on new columns, NOT NULL and type checks on new columns (planner 4, engine 9 ADD) |
| `add_column_errors` | every ADD error: missing table, PK, non-constant default, duplicate (and its order before type validation), default type, NULL default for NOT NULL, NOT NULL without default on a non-empty table, UNIQUE backfill (INT and STRING value display); nothing changed afterwards; empty-table exceptions (NOT NULL without default, unique with default, then the existing insert errors) |
| `add_column_index` | backfilled index for a default and for NULL (`[plan]` IndexLookup), index maintained by UPDATE/DELETE/INSERT afterwards, UNIQUE with NULL/NaN default on a multi-row table, UNIQUE with default on a 1-row table enforced against the backfilled row, `> 1` vs `>= 1` rows |
| `add_column_reference` | REFERENCES type mismatch, default not in target, self-reference default not in own table, valid defaults, `schema`, enforcement afterwards (INSERT, DELETE of referenced row via the backfilled index, DROP TABLE target, self-reference DELETE), LEFT JOIN + GROUP BY over the new FK, empty-table default not checked |
| `drop_column` | DROP errors (PK, unknown column, missing table), DROP of a column *before* the PK (PK position shift: `schema`, `KeyLookup`, duplicate-PK error), DROP of a NOT NULL column, `SELECT *`/INSERT width afterwards, re-ADD of a dropped name gets the new default, a table reduced to its PK, one-column table |
| `drop_column_index` | DROP before an indexed column (other index still correct), DROP of a REFERENCES column frees the target, DROP of INDEX and UNIQUE columns deletes their index keys (re-added columns with the same names: a stale UNIQUE entry would reject the INSERT, stale INDEX entries would return extra rows) |
| `rename_column` | RENAME errors (unknown, exists, same name, case-folded name), rename of PK and of a column to a mixed-case quoted name, `schema`, old names rejected in SELECT / qualified / INSERT list / UPDATE, INSERT column list with the renamed PK (missing NOT NULL value error, then success), UPDATE/WHERE/GROUP BY/ORDER BY/header with new names, join on the renamed PK |
| `rename_column_index` | index lookups via the renamed column (`[plan]`), UPDATE/DELETE maintaining it, a new column with the old name has a clean index, UNIQUE enforced under the new name, renamed FK column still found by DELETE of the referenced row, error messages naming renamed PK/FK columns, `KeyLookup` on a renamed PK |
| `alter_transactions` | uncommitted ALTER invisible to another session (`SELECT`, `schema`), ROLLBACK restores schema, rows and index (`[plan]` lookup on the old name), snapshot of a transaction begun before the commit (old rows through the old index), serialization failure for an ALTER after a newer committed ALTER and against an uncommitted one |
| `alter_atomic` | failed ADD (UNIQUE backfill, REFERENCES default, NOT NULL) and RENAME inside an explicit transaction leave rows, schema and indexes unchanged, transaction stays usable and commits later ALTERs; READ ONLY transaction: valid ALTER → `read-only transaction`, invalid → its check error |
| `alter_syntax` | lower/mixed-case keywords, optional `COLUMN`, `;`, quoted keyword as a new name, reserved `ADD`, every parser error path (missing TABLE, end of input, unknown action, `ADD column INT`, column-definition errors, parse error before table existence, second action, `DROP COLUMN column`, `IF EXISTS`, missing `TO`, `RENAME TO`) |
| `alter_queries` | `[plan]` display `AlterTable: <t>` of all three actions on two tables, `EXPLAIN ALTER` changes nothing, then joins, GROUP BY/HAVING/AVG, IndexLookup on an added UNIQUE column, LEFT JOIN + ORDER BY + LIMIT, DELETE on altered tables |

## Traps a careless implementation falls into

Measured with mutations of the Python reference (failing scripts in brackets; `v:` = visible):

* **RENAME leaves the index entries under the old column name** (index keys contain the column name). Lookups by
  the new name find nothing; a later column with the old name inherits stale entries.
  [`rename_column_index`]
* **DROP leaves the index entries behind.** Invisible until a column of the same name is added again (or the table
  is dropped and re-created); then stale entries return extra rows and stale UNIQUE entries reject valid inserts.
  [`drop_column_index`]
* **DROP does not adjust the primary-key position** when the dropped column is before the PK (`a STRING, id INT
  PRIMARY KEY, ...`). [`drop_column`]
* **ADD does not build the index for the existing rows** (e.g. relying on the INSERT path, which isn't used for the
  backfill). [`add_column_index`, `add_column_reference`, `alter_atomic`, `drop_column_index`,
  `rename_column_index`]
* **No UNIQUE check on the backfill** — e.g. validating each backfilled row with `validate_row(.., update=true)`
  while the new index is still empty passes silently. [`add_column_errors`, `alter_atomic`]; checking `>= 1` row
  instead of `> 1` [`add_column_index`].
* **No reference check of the default** [`add_column_reference`, `alter_atomic`]; checking it even on an empty
  table [`add_column_reference`].
* **NOT NULL without default on a non-empty table backfills NULL** instead of failing.
  [`add_column_errors`, `alter_atomic`]
* **Backfilling NULL instead of the default.** [`add_column`, `add_column_index`, `add_column_reference`,
  `alter_atomic`, `alter_queries`, `drop_column`, `v:alter_table`]
* **No duplicate-name check.** `Table::validate` has none (CREATE TABLE accepts duplicate names!), so an
  implementation that only re-validates the new definition accepts `ADD v ...`. [`add_column_errors`]; checking it
  after validation reports the wrong error for `ADD v INT DEFAULT 'x'` [`add_column_errors`]; treating
  `RENAME v TO v` as a no-op [`rename_column`].
* **ADD accepts PRIMARY KEY** (the column is just added as unique). [`add_column_errors`]
* **Writing before checking** (rows/index written one by one, check fails half-way): harmless in an implicit
  transaction (rolled back), visible in an explicit one — partially rewritten rows show an extra value, stale
  index entries remain. Measured for both the UNIQUE and the REFERENCES check. [`alter_atomic`]
* **Rows not rewritten on DROP** (schema-only change). [`alter_queries`, `alter_transactions`, `drop_column`,
  `drop_column_index`, `v:alter_table`]
* **No plan display arm** (Python panics in `Plan.__str__`). [`alter_queries`]
* **`COLUMN` required instead of optional.** [`add_column`, `alter_syntax`]
* Not mutation-tested but covered: altering at plan time instead of execution time (the `[plan]` tag and `EXPLAIN`
  build the plan in a separate read-only transaction, so `alter_queries` fails with `read-only transaction`);
  bypassing MVCC for any of the writes (`alter_transactions`); the `has_index` assertion ordering trap (see
  above; any test that adds an indexed column or renames one).
* Harmless deviation: adding a duplicate-name check to `Table::validate` also makes CREATE TABLE reject duplicate
  column names. No existing golden script or unit test creates such a table, so this is not a regression by the
  grader's measure; SPEC.md's "nothing else changes" technically forbids it.

## Base behaviours deliberately avoided or relied upon

* **Schema display of mixed-case names**: `is_ident` accepts upper-case letters, so a quoted `"Team"` is displayed
  as `Team` (unquoted) by `schema`, although reading that back would give `team`. Existing behaviour
  (`create_table_names` shows `CREATE TABLE mIxEd_cAsE`); `add_column_errors` and `rename_column` show it, and
  SPEC.md only says the column is shown "exactly as a CREATE TABLE column with this definition is shown".
* **CREATE TABLE accepts duplicate column names** (no check anywhere). ALTER on such a table is left unspecified.
* **Failed statements in explicit transactions keep partial writes** in the base (INSERT). SPEC.md requires ALTER
  to be atomic regardless.
* `[header]` labels: `SELECT *` gives qualified labels (`t.id`), expression columns an empty label (`emp.Team, ,
  top`).
* Index lookups return rows in primary-key order (BTreeSet of ids), which makes `[plan]` lookups deterministic.
* Float values were chosen so that no rounding is displayed (`0.3 * 2` = `0.6`, averages `6.0`/`8.5`).

## Appendix: reference patches (tier 1)

Reference solutions used for verification; not the only valid design (e.g. a separate `Alter` description type,
where the checks live, and whether ADD's column building is shared with CREATE TABLE are free choices). The
Python reference does not add the new method to the `Catalog` ABC and does not extend `Plan.serialize`.

### Rust

```diff
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/engine/engine.rs rust/src/sql/engine/engine.rs
--- rust/src/sql/engine/engine.rs
+++ rust/src/sql/engine/engine.rs
@@ -3,7 +3,7 @@
 use crate::errinput;
 use crate::error::Result;
 use crate::sql::execution::Session;
-use crate::sql::types::{Expression, Row, Rows, Table, Value};
+use crate::sql::types::{Alter, Expression, Row, Rows, Table, Value};
 use crate::storage::mvcc;
 
 /// A SQL engine. This provides low-level CRUD (create, read, update, delete)
@@ -64,6 +64,8 @@
 pub trait Catalog {
     /// Creates a new table. Errors if it already exists.
     fn create_table(&self, table: Table) -> Result<()>;
+    /// Alters a table.
+    fn alter_table(&self, table: &str, alter: Alter) -> Result<()>;
     /// Drops a table. Errors if it does not exist, unless if_exists is true.
     /// Returns true if the table existed and was deleted.
     fn drop_table(&self, table: &str, if_exists: bool) -> Result<bool>;
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/engine/local.rs rust/src/sql/engine/local.rs
--- rust/src/sql/engine/local.rs
+++ rust/src/sql/engine/local.rs
@@ -9,7 +9,7 @@
 use crate::encoding::{self, Key as _, Value as _};
 use crate::errinput;
 use crate::error::Result;
-use crate::sql::types::{Expression, Row, Rows, Table, Value};
+use crate::sql::types::{Alter, Expression, Row, Rows, Table, Value};
 use crate::storage::{self, mvcc};
 
 /// SQL engine keys, using the Keycode order-preserving encoding. For
@@ -346,6 +346,114 @@
         self.txn.set(&Key::Table((&table.name).into()).encode(), table.encode())
     }
 
+    fn alter_table(&self, table: &str, alter: Alter) -> Result<()> {
+        let mut table = self.must_get_table(table)?;
+        let tname = table.name.clone();
+        let scan_rows = || -> Result<Vec<Row>> {
+            self.txn
+                .scan_prefix(&KeyPrefix::Row((&tname).into()).encode())
+                .map(|r| r.and_then(|(_, v)| Row::decode(&v)))
+                .collect()
+        };
+        let index_entries = |column: &str| -> Result<Vec<(Vec<u8>, Vec<u8>)>> {
+            self.txn.scan_prefix(&KeyPrefix::Index((&tname).into(), column.into()).encode()).collect()
+        };
+        match alter {
+            Alter::AddColumn(column) => {
+                if table.columns.iter().any(|c| c.name == column.name) {
+                    return errinput!("column {} already exists in table {tname}", column.name);
+                }
+                table.columns.push(column.clone());
+                table.validate(self)?;
+                let rows = scan_rows()?;
+                if !rows.is_empty() {
+                    let Some(default) = column.default.clone() else {
+                        return errinput!(
+                            "non-empty table {tname} requires a default value for NOT NULL column {}",
+                            column.name
+                        );
+                    };
+                    if let Some(target) = &column.references
+                        && default != Value::Null
+                        && super::Transaction::get(self, target, slice::from_ref(&default))?.is_empty()
+                    {
+                        return errinput!("reference {default} not in table {target}");
+                    }
+                    if column.unique && !default.is_undefined() && rows.len() > 1 {
+                        return errinput!(
+                            "value {default} already in unique column {}",
+                            column.name
+                        );
+                    }
+                    let mut ids = BTreeSet::new();
+                    for mut row in rows {
+                        let id = row[table.primary_key].clone();
+                        row.push(default.clone());
+                        self.txn.set(&Key::Row((&tname).into(), (&id).into()).encode(), row.encode())?;
+                        ids.insert(id);
+                    }
+                    if column.index {
+                        self.txn.set(
+                            &Key::Index((&tname).into(), (&column.name).into(), (&default).into())
+                                .encode(),
+                            ids.encode(),
+                        )?;
+                    }
+                }
+                self.txn.set(&Key::Table((&tname).into()).encode(), table.encode())?;
+            }
+            Alter::DropColumn(name) => {
+                let Some(index) = table.columns.iter().position(|c| c.name == name) else {
+                    return errinput!("unknown column {name} in table {tname}");
+                };
+                if index == table.primary_key {
+                    return errinput!("can't drop primary key column {name} of table {tname}");
+                }
+                let rows = scan_rows()?;
+                if table.columns[index].index {
+                    for (key, _) in index_entries(&name)? {
+                        self.txn.delete(&key)?;
+                    }
+                }
+                for mut row in rows {
+                    let id = row[table.primary_key].clone();
+                    row.remove(index);
+                    self.txn.set(&Key::Row((&tname).into(), (&id).into()).encode(), row.encode())?;
+                }
+                table.columns.remove(index);
+                if index < table.primary_key {
+                    table.primary_key -= 1;
+                }
+                table.validate(self)?;
+                self.txn.set(&Key::Table((&tname).into()).encode(), table.encode())?;
+            }
+            Alter::RenameColumn { from, to } => {
+                let Some(index) = table.columns.iter().position(|c| c.name == from) else {
+                    return errinput!("unknown column {from} in table {tname}");
+                };
+                if table.columns.iter().any(|c| c.name == to) {
+                    return errinput!("column {to} already exists in table {tname}");
+                }
+                if table.columns[index].index {
+                    for (key, value) in index_entries(&from)? {
+                        let Key::Index(_, _, v) = Key::decode(&key)? else {
+                            return errinput!("unexpected key");
+                        };
+                        self.txn.delete(&key)?;
+                        self.txn.set(
+                            &Key::Index((&tname).into(), (&to).into(), v).encode(),
+                            value,
+                        )?;
+                    }
+                }
+                table.columns[index].name = to;
+                table.validate(self)?;
+                self.txn.set(&Key::Table((&tname).into()).encode(), table.encode())?;
+            }
+        }
+        Ok(())
+    }
+
     fn drop_table(&self, table: &str, if_exists: bool) -> Result<bool> {
         let Some(table) = self.get_table(table)? else {
             if if_exists {
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/execution/executor.rs rust/src/sql/execution/executor.rs
--- rust/src/sql/execution/executor.rs
+++ rust/src/sql/execution/executor.rs
@@ -64,6 +64,12 @@
                 ExecutionResult::CreateTable { name }
             }
 
+            // ALTER TABLE
+            Plan::AlterTable { name, alter } => {
+                self.txn.alter_table(&name, alter)?;
+                ExecutionResult::AlterTable { name }
+            }
+
             // DROP TABLE
             Plan::DropTable { name, if_exists } => {
                 let existed = self.txn.drop_table(&name, if_exists)?;
@@ -330,6 +336,7 @@
 
 /// A plan execution result.
 pub enum ExecutionResult {
+    AlterTable { name: String },
     CreateTable { name: String },
     DropTable { name: String, existed: bool },
     Delete { count: u64 },
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/execution/session.rs rust/src/sql/execution/session.rs
--- rust/src/sql/execution/session.rs
+++ rust/src/sql/execution/session.rs
@@ -130,6 +130,7 @@
     Rollback { version: mvcc::Version },
     Explain(Plan),
     CreateTable { name: String },
+    AlterTable { name: String },
     DropTable { name: String, existed: bool },
     Delete { count: u64 },
     Insert { count: u64 },
@@ -147,6 +148,7 @@
     fn try_from(result: ExecutionResult) -> Result<Self> {
         Ok(match result {
             ExecutionResult::CreateTable { name } => Self::CreateTable { name },
+            ExecutionResult::AlterTable { name } => Self::AlterTable { name },
             ExecutionResult::DropTable { name, existed } => Self::DropTable { name, existed },
             ExecutionResult::Delete { count } => Self::Delete { count },
             ExecutionResult::Insert { count } => Self::Insert { count },
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/parser/ast.rs rust/src/sql/parser/ast.rs
--- rust/src/sql/parser/ast.rs
+++ rust/src/sql/parser/ast.rs
@@ -30,6 +30,11 @@
         /// Column specifications.
         columns: Vec<Column>,
     },
+    /// ALTER TABLE: alters a table.
+    AlterTable {
+        name: String,
+        action: AlterAction,
+    },
     /// DROP TABLE: drops a table.
     DropTable {
         /// The table to drop.
@@ -337,3 +342,11 @@
         Box::new(value.into())
     }
 }
+
+/// An ALTER TABLE action.
+#[derive(Debug)]
+pub enum AlterAction {
+    AddColumn(Column),
+    DropColumn(String),
+    RenameColumn { from: String, to: String },
+}
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/parser/lexer.rs rust/src/sql/parser/lexer.rs
--- rust/src/sql/parser/lexer.rs
+++ rust/src/sql/parser/lexer.rs
@@ -86,6 +86,11 @@
 /// Reserved SQL keywords.
 #[derive(Clone, Copy, Debug, PartialEq)]
 pub enum Keyword {
+    Add,
+    Alter,
+    Column,
+    Rename,
+    To,
     And,
     As,
     Asc,
@@ -163,6 +168,11 @@
         // allocating a string to change the case. Assert this.
         debug_assert!(value.chars().all(|c| !c.is_uppercase()), "keyword must be lowercase");
         Ok(match value {
+            "add" => Self::Add,
+            "alter" => Self::Alter,
+            "column" => Self::Column,
+            "rename" => Self::Rename,
+            "to" => Self::To,
             "as" => Self::As,
             "asc" => Self::Asc,
             "and" => Self::And,
@@ -238,6 +248,11 @@
     fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
         // Display keywords as uppercase.
         f.write_str(match self {
+            Self::Add => "ADD",
+            Self::Alter => "ALTER",
+            Self::Column => "COLUMN",
+            Self::Rename => "RENAME",
+            Self::To => "TO",
             Self::As => "AS",
             Self::Asc => "ASC",
             Self::And => "AND",
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/parser/parser.rs rust/src/sql/parser/parser.rs
--- rust/src/sql/parser/parser.rs
+++ rust/src/sql/parser/parser.rs
@@ -117,6 +117,7 @@
             Token::Keyword(Keyword::Rollback) => self.parse_rollback(),
             Token::Keyword(Keyword::Explain) => self.parse_explain(),
 
+            Token::Keyword(Keyword::Alter) => self.parse_alter_table(),
             Token::Keyword(Keyword::Create) => self.parse_create_table(),
             Token::Keyword(Keyword::Drop) => self.parse_drop_table(),
 
@@ -243,6 +244,32 @@
         Ok(column)
     }
 
+    /// Parses an ALTER TABLE statement.
+    fn parse_alter_table(&mut self) -> Result<ast::Statement> {
+        self.expect(Keyword::Alter.into())?;
+        self.expect(Keyword::Table.into())?;
+        let name = self.next_ident()?;
+        let action = match self.next()? {
+            Token::Keyword(Keyword::Add) => {
+                self.skip(Keyword::Column.into());
+                ast::AlterAction::AddColumn(self.parse_create_table_column()?)
+            }
+            Token::Keyword(Keyword::Drop) => {
+                self.skip(Keyword::Column.into());
+                ast::AlterAction::DropColumn(self.next_ident()?)
+            }
+            Token::Keyword(Keyword::Rename) => {
+                self.skip(Keyword::Column.into());
+                let from = self.next_ident()?;
+                self.expect(Keyword::To.into())?;
+                let to = self.next_ident()?;
+                ast::AlterAction::RenameColumn { from, to }
+            }
+            token => return errinput!("unexpected token {token}"),
+        };
+        Ok(ast::Statement::AlterTable { name, action })
+    }
+
     /// Parses a DROP TABLE statement.
     fn parse_drop_table(&mut self) -> Result<ast::Statement> {
         self.expect(Token::Keyword(Keyword::Drop))?;
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/planner/plan.rs rust/src/sql/planner/plan.rs
--- rust/src/sql/planner/plan.rs
+++ rust/src/sql/planner/plan.rs
@@ -10,7 +10,7 @@
 use crate::sql::engine::{Catalog, Transaction};
 use crate::sql::execution::{ExecutionResult, Executor};
 use crate::sql::parser::ast;
-use crate::sql::types::{Expression, Label, Table, Value};
+use crate::sql::types::{Alter, Expression, Label, Table, Value};
 
 /// A statement execution plan.
 ///
@@ -46,6 +46,9 @@
     /// if the table already exists or the schema is invalid.
     CreateTable { schema: Table },
 
+    /// An ALTER TABLE plan.
+    AlterTable { name: String, alter: Alter },
+
     /// A DROP TABLE plan. Drops the given table. Errors if the table does not
     /// exist, unless if_exists is true.
     DropTable { name: String, if_exists: bool },
@@ -88,7 +91,7 @@
     pub fn optimize(self) -> Result<Self> {
         let optimize = |node| OPTIMIZERS.iter().try_fold(node, |node, opt| opt.optimize(node));
         Ok(match self {
-            Self::CreateTable { .. } | Self::DropTable { .. } => self,
+            Self::CreateTable { .. } | Self::DropTable { .. } | Self::AlterTable { .. } => self,
             Self::Delete { table, primary_key, source } => {
                 Self::Delete { table, primary_key, source: optimize(source)? }
             }
@@ -434,6 +437,7 @@
     fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
         match self {
             Self::CreateTable { schema } => write!(f, "CreateTable: {}", schema.name),
+            Self::AlterTable { name: table, .. } => write!(f, "AlterTable: {table}"),
             Self::DropTable { name: table, .. } => write!(f, "DropTable: {table}"),
             Self::Delete { table, source, .. } => {
                 write!(f, "Delete: {table}")?;
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/planner/planner.rs rust/src/sql/planner/planner.rs
--- rust/src/sql/planner/planner.rs
+++ rust/src/sql/planner/planner.rs
@@ -7,7 +7,7 @@
 use crate::error::Result;
 use crate::sql::engine::Catalog;
 use crate::sql::parser::ast;
-use crate::sql::types::{Column, Expression, Label, Table, Value};
+use crate::sql::types::{Alter, Column, Expression, Label, Table, Value};
 
 /// The planner builds an execution plan from a parsed Abstract Syntax Tree,
 /// using the catalog for schema information.
@@ -31,6 +31,7 @@
         match statement {
             CreateTable { name, columns } => self.build_create_table(name, columns),
             DropTable { name, if_exists } => self.build_drop_table(name, if_exists),
+            AlterTable { name, action } => self.build_alter_table(name, action),
 
             Delete { table, r#where } => self.build_delete(table, r#where),
             Insert { table, columns, values } => self.build_insert(table, columns, values),
@@ -55,28 +56,43 @@
         if columns.iter().filter(|c| c.primary_key).count() > 1 {
             return errinput!("multiple primary keys for table {name}");
         }
-        let columns = columns
-            .into_iter()
-            .map(|c| {
-                let nullable = c.nullable.unwrap_or(!c.primary_key);
-                Ok(Column {
-                    name: c.name,
-                    datatype: c.datatype,
-                    nullable,
-                    default: match c.default {
-                        Some(expr) => Some(Self::build_constant_value(expr)?),
-                        None if nullable => Some(Value::Null),
-                        None => None,
-                    },
-                    unique: c.unique || c.primary_key,
-                    index: (c.index || c.unique || c.references.is_some()) && !c.primary_key,
-                    references: c.references,
-                })
-            })
-            .collect::<Result<_>>()?;
+        let columns = columns.into_iter().map(Self::build_column).collect::<Result<_>>()?;
         Ok(Plan::CreateTable { schema: Table { name, primary_key, columns } })
     }
 
+    fn build_column(c: ast::Column) -> Result<Column> {
+        let nullable = c.nullable.unwrap_or(!c.primary_key);
+        Ok(Column {
+            name: c.name,
+            datatype: c.datatype,
+            nullable,
+            default: match c.default {
+                Some(expr) => Some(Self::build_constant_value(expr)?),
+                None if nullable => Some(Value::Null),
+                None => None,
+            },
+            unique: c.unique || c.primary_key,
+            index: (c.index || c.unique || c.references.is_some()) && !c.primary_key,
+            references: c.references,
+        })
+    }
+
+    /// Builds an ALTER TABLE plan.
+    fn build_alter_table(&self, name: String, action: ast::AlterAction) -> Result<Plan> {
+        self.catalog.must_get_table(&name)?;
+        let alter = match action {
+            ast::AlterAction::AddColumn(c) => {
+                if c.primary_key {
+                    return errinput!("can't add primary key column {} to table {name}", c.name);
+                }
+                Alter::AddColumn(Self::build_column(c)?)
+            }
+            ast::AlterAction::DropColumn(c) => Alter::DropColumn(c),
+            ast::AlterAction::RenameColumn { from, to } => Alter::RenameColumn { from, to },
+        };
+        Ok(Plan::AlterTable { name, alter })
+    }
+
     /// Builds a DROP TABLE plan.
     fn build_drop_table(&self, name: String, if_exists: bool) -> Result<Plan> {
         Ok(Plan::DropTable { name, if_exists })
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/types/mod.rs rust/src/sql/types/mod.rs
--- rust/src/sql/types/mod.rs
+++ rust/src/sql/types/mod.rs
@@ -5,5 +5,5 @@
 mod value;
 
 pub use expression::Expression;
-pub use schema::{Column, Table};
+pub use schema::{Alter, Column, Table};
 pub use value::{DataType, Label, Row, Rows, Value};
diff -ruN -x target -x __pycache__ -x task -x '*.json' rust/src/sql/types/schema.rs rust/src/sql/types/schema.rs
--- rust/src/sql/types/schema.rs
+++ rust/src/sql/types/schema.rs
@@ -235,3 +235,11 @@
         Ok(())
     }
 }
+
+/// An ALTER TABLE operation.
+#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
+pub enum Alter {
+    AddColumn(Column),
+    DropColumn(String),
+    RenameColumn { from: String, to: String },
+}
```

### Python

```diff
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/engine/local.py python/toydb/sql/engine/local.py
--- python/toydb/sql/engine/local.py
+++ python/toydb/sql/engine/local.py
@@ -394,6 +394,92 @@
         table.validate(self)
         self.txn.set(Key.Table(table.name).encode(), table.encode())
 
+    def alter_table(self, name: str, action: tuple) -> None:
+        schema = self.must_get_table(name)
+        tname = schema.name
+
+        def rows() -> list[Row]:
+            return [
+                bincode.deserialize(ROW, v)
+                for _, v in list(self.txn.scan_prefix(KeyPrefix.Row(tname).encode()))
+            ]
+
+        def index_entries(column: str) -> list[tuple[bytes, bytes]]:
+            return list(self.txn.scan_prefix(KeyPrefix.Index(tname, column).encode()))
+
+        def write_row(row: Row) -> None:
+            id = row[schema.primary_key]
+            self.txn.set(Key.Row(tname, id).encode(), bincode.serialize(row, ROW))
+
+        match action:
+            case ("add", column):
+                if any(c.name == column.name for c in schema.columns):
+                    raise errinput(f"column {column.name} already exists in table {tname}")
+                schema.columns.append(column)
+                schema.validate(self)
+                existing = rows()
+                if existing:
+                    default = column.default
+                    if default is None:
+                        raise errinput(
+                            f"non-empty table {tname} requires a default value "
+                            f"for NOT NULL column {column.name}"
+                        )
+                    if (
+                        column.references is not None
+                        and default != Value.Null()
+                        and not self.get(column.references, [default])
+                    ):
+                        raise errinput(f"reference {default} not in table {column.references}")
+                    if column.unique and not default.is_undefined() and len(existing) > 1:
+                        raise errinput(f"value {default} already in unique column {column.name}")
+                    ids: BTreeSet[Value] = BTreeSet()
+                    for row in existing:
+                        row.append(default)
+                        write_row(row)
+                        ids.insert(row[schema.primary_key])
+                    if column.index:
+                        self.txn.set(
+                            Key.Index(tname, column.name, default).encode(),
+                            bincode.serialize(list(ids), INDEX),
+                        )
+                self.txn.set(Key.Table(tname).encode(), schema.encode())
+            case ("drop", cname):
+                index = next((i for i, c in enumerate(schema.columns) if c.name == cname), None)
+                if index is None:
+                    raise errinput(f"unknown column {cname} in table {tname}")
+                if index == schema.primary_key:
+                    raise errinput(f"can't drop primary key column {cname} of table {tname}")
+                existing = rows()
+                if schema.columns[index].index:
+                    for key, _ in index_entries(cname):
+                        self.txn.delete(key)
+                for row in existing:
+                    del row[index]
+                    id = row[schema.primary_key - (1 if index < schema.primary_key else 0)]
+                    self.txn.set(Key.Row(tname, id).encode(), bincode.serialize(row, ROW))
+                del schema.columns[index]
+                if index < schema.primary_key:
+                    schema.primary_key -= 1
+                schema.validate(self)
+                self.txn.set(Key.Table(tname).encode(), schema.encode())
+            case ("rename", old, new):
+                index = next((i for i, c in enumerate(schema.columns) if c.name == old), None)
+                if index is None:
+                    raise errinput(f"unknown column {old} in table {tname}")
+                if any(c.name == new for c in schema.columns):
+                    raise errinput(f"column {new} already exists in table {tname}")
+                if schema.columns[index].index:
+                    for key, value in index_entries(old):
+                        decoded = Key.decode(key)
+                        self.txn.delete(key)
+                        self.txn.set(Key.Index(tname, new, decoded.value).encode(), value)
+                schema.columns[index].name = new
+                schema.validate(self)
+                self.txn.set(Key.Table(tname).encode(), schema.encode())
+            case _:
+                panic(f"unknown alter action {action!r}")
+
     def drop_table(self, table: str, if_exists: bool) -> bool:
         schema = self.get_table(table)
         if schema is None:
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/execution/executor.py python/toydb/sql/execution/executor.py
--- python/toydb/sql/execution/executor.py
+++ python/toydb/sql/execution/executor.py
@@ -67,6 +67,11 @@
                 self.txn.create_table(schema)
                 return ExecutionResult.CreateTable(name)
 
+            # ALTER TABLE
+            case Plan.AlterTable(name, action):
+                self.txn.alter_table(name, action)
+                return ExecutionResult.AlterTable(name)
+
             # DROP TABLE
             case Plan.DropTable(name, if_exists):
                 existed = self.txn.drop_table(name, if_exists)
@@ -299,6 +304,7 @@
 
     CreateTable: ClassVar[type["CreateTable"]]
     DropTable: ClassVar[type["DropTable"]]
+    AlterTable: ClassVar[type["AlterTable"]]
     Delete: ClassVar[type["Delete"]]
     Insert: ClassVar[type["Insert"]]
     Update: ClassVar[type["Update"]]
@@ -311,6 +317,11 @@
 
 
 @dataclass
+class AlterTable(ExecutionResult):
+    name: str
+
+
+@dataclass
 class DropTable(ExecutionResult):
     name: str
     existed: bool
@@ -339,6 +350,7 @@
 
 ExecutionResult.CreateTable = CreateTable
 ExecutionResult.DropTable = DropTable
+ExecutionResult.AlterTable = AlterTable
 ExecutionResult.Delete = Delete
 ExecutionResult.Insert = Insert
 ExecutionResult.Update = Update
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/execution/session.py python/toydb/sql/execution/session.py
--- python/toydb/sql/execution/session.py
+++ python/toydb/sql/execution/session.py
@@ -138,6 +138,7 @@
     Explain: ClassVar[type["Explain"]]
     CreateTable: ClassVar[type["CreateTable"]]
     DropTable: ClassVar[type["DropTable"]]
+    AlterTable: ClassVar[type["AlterTable"]]
     Delete: ClassVar[type["Delete"]]
     Insert: ClassVar[type["Insert"]]
     Update: ClassVar[type["Update"]]
@@ -151,6 +152,8 @@
                 return CreateTable(name)
             case ExecutionResult.DropTable(name, existed):
                 return DropTable(name, existed)
+            case ExecutionResult.AlterTable(name):
+                return AlterTable(name)
             case ExecutionResult.Delete(count):
                 return Delete(count)
             case ExecutionResult.Insert(count):
@@ -298,6 +301,11 @@
 
 
 @dataclass
+class AlterTable(StatementResult):
+    name: str
+
+
+@dataclass
 class DropTable(StatementResult):
     name: str
     existed: bool
@@ -334,6 +342,7 @@
 StatementResult.Explain = Explain
 StatementResult.CreateTable = CreateTable
 StatementResult.DropTable = DropTable
+StatementResult.AlterTable = AlterTable
 StatementResult.Delete = Delete
 StatementResult.Insert = Insert
 StatementResult.Update = Update
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/parser/ast.py python/toydb/sql/parser/ast.py
--- python/toydb/sql/parser/ast.py
+++ python/toydb/sql/parser/ast.py
@@ -27,6 +27,7 @@
     Explain: ClassVar[type["Explain"]]
     CreateTable: ClassVar[type["CreateTable"]]
     DropTable: ClassVar[type["DropTable"]]
+    AlterTable: ClassVar[type["AlterTable"]]
     Delete: ClassVar[type["Delete"]]
     Insert: ClassVar[type["Insert"]]
     Update: ClassVar[type["Update"]]
@@ -77,6 +78,15 @@
 
 
 @dataclass(repr=False)
+class AlterTable(Statement):
+    """ALTER TABLE: alters a table. action is ("add", Column),
+    ("drop", name) or ("rename", from, to)."""
+
+    name: str
+    action: tuple
+
+
+@dataclass(repr=False)
 class DropTable(Statement):
     """DROP TABLE: drops a table."""
 
@@ -172,6 +182,7 @@
 Statement.Explain = Explain
 Statement.CreateTable = CreateTable
 Statement.DropTable = DropTable
+Statement.AlterTable = AlterTable
 Statement.Delete = Delete
 Statement.Insert = Insert
 Statement.Update = Update
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/parser/lexer.py python/toydb/sql/parser/lexer.py
--- python/toydb/sql/parser/lexer.py
+++ python/toydb/sql/parser/lexer.py
@@ -278,6 +278,11 @@
     The Rust `Keyword::True` and `Keyword::False` are named `True_` and
     `False_`, since they are reserved words in Python."""
 
+    Add = "add"
+    Alter = "alter"
+    Column = "column"
+    Rename = "rename"
+    To = "to"
     And = "and"
     As = "as"
     Asc = "asc"
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/parser/parser.py python/toydb/sql/parser/parser.py
--- python/toydb/sql/parser/parser.py
+++ python/toydb/sql/parser/parser.py
@@ -176,6 +176,8 @@
             case Token.Keyword(Keyword.Explain):
                 return self.parse_explain()
 
+            case Token.Keyword(Keyword.Alter):
+                return self.parse_alter_table()
             case Token.Keyword(Keyword.Create):
                 return self.parse_create_table()
             case Token.Keyword(Keyword.Drop):
@@ -301,6 +303,27 @@
                     raise errinput(f"unexpected keyword {keyword}")
         return column
 
+    def parse_alter_table(self) -> ast.Statement:
+        """Parses an ALTER TABLE statement."""
+        self.expect(Keyword.Alter)
+        self.expect(Keyword.Table)
+        name = self.next_ident()
+        match self.next():
+            case Token.Keyword(Keyword.Add):
+                self.next_is(Keyword.Column)
+                action: tuple = ("add", self.parse_create_table_column())
+            case Token.Keyword(Keyword.Drop):
+                self.next_is(Keyword.Column)
+                action = ("drop", self.next_ident())
+            case Token.Keyword(Keyword.Rename):
+                self.next_is(Keyword.Column)
+                old = self.next_ident()
+                self.expect(Keyword.To)
+                action = ("rename", old, self.next_ident())
+            case token:
+                raise errinput(f"unexpected token {token}")
+        return ast.Statement.AlterTable(name=name, action=action)
+
     def parse_drop_table(self) -> ast.Statement:
         """Parses a DROP TABLE statement."""
         self.expect(Keyword.Drop)
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/planner/plan.py python/toydb/sql/planner/plan.py
--- python/toydb/sql/planner/plan.py
+++ python/toydb/sql/planner/plan.py
@@ -55,6 +55,7 @@
 
     CreateTable: ClassVar[type["CreateTable"]]
     DropTable: ClassVar[type["DropTable"]]
+    AlterTable: ClassVar[type["AlterTable"]]
     Delete: ClassVar[type["Delete"]]
     Insert: ClassVar[type["Insert"]]
     Update: ClassVar[type["Update"]]
@@ -83,7 +84,7 @@
             return node
 
         match self:
-            case CreateTable() | DropTable():
+            case CreateTable() | DropTable() | AlterTable():
                 return self
             case Delete(source=source) | Insert(source=source) | Update(source=source):
                 return replace(self, source=optimize(source))
@@ -99,6 +100,8 @@
                 return f"CreateTable: {schema.name}"
             case DropTable(name=table):
                 return f"DropTable: {table}"
+            case AlterTable(name=table):
+                return f"AlterTable: {table}"
             case Delete(table=table, source=source):
                 return f"Delete: {table}" + source.format("", False, True)
             case Insert(table=table, source=source):
@@ -190,6 +193,14 @@
 
 
 @dataclass(frozen=True)
+class AlterTable(Plan):
+    """An ALTER TABLE plan."""
+
+    name: str
+    action: tuple
+
+
+@dataclass(frozen=True)
 class DropTable(Plan):
     """A DROP TABLE plan. Drops the given table. Errors if the table does not
     exist, unless if_exists is true."""
@@ -244,6 +255,7 @@
 
 Plan.CreateTable = CreateTable
 Plan.DropTable = DropTable
+Plan.AlterTable = AlterTable
 Plan.Delete = Delete
 Plan.Insert = Insert
 Plan.Update = Update
diff -ruN -x target -x __pycache__ -x task -x '*.json' python/toydb/sql/planner/planner.py python/toydb/sql/planner/planner.py
--- python/toydb/sql/planner/planner.py
+++ python/toydb/sql/planner/planner.py
@@ -37,6 +37,8 @@
                 return self.build_create_table(name, columns)
             case ast.Statement.DropTable(name, if_exists):
                 return self.build_drop_table(name, if_exists)
+            case ast.Statement.AlterTable(name, action):
+                return self.build_alter_table(name, action)
 
             case ast.Statement.Delete(table, where):
                 return self.build_delete(table, where)
@@ -88,6 +90,32 @@
         )
         return Plan.CreateTable(schema=schema)
 
+    def build_alter_table(self, name: str, action: tuple) -> Plan:
+        """Builds an ALTER TABLE plan."""
+        self.catalog.must_get_table(name)
+        if action[0] == "add":
+            c = action[1]
+            if c.primary_key:
+                raise errinput(f"can't add primary key column {c.name} to table {name}")
+            nullable = c.nullable if c.nullable is not None else True
+            if c.default is not None:
+                default = self.build_constant_value(c.default)
+            elif nullable:
+                default = Value.Null()
+            else:
+                default = None
+            column = Column(
+                name=c.name,
+                datatype=c.datatype,
+                nullable=nullable,
+                default=default,
+                unique=c.unique,
+                index=c.index or c.unique or c.references is not None,
+                references=c.references,
+            )
+            action = ("add", column)
+        return Plan.AlterTable(name=name, action=action)
+
     def build_drop_table(self, name: str, if_exists: bool) -> Plan:
         """Builds a DROP TABLE plan."""
         return Plan.DropTable(name=name, if_exists=if_exists)
diff -ruN -x __pycache__ -x task python/tests/sql/parser/test_lexer.py python/tests/sql/parser/test_lexer.py
--- python/tests/sql/parser/test_lexer.py
+++ python/tests/sql/parser/test_lexer.py
@@ -254,7 +254,7 @@
     def test_keywords(self) -> None:
         """All keywords are lexed case-insensitively, display as uppercase,
         and can't be used as identifiers unless quoted."""
-        self.assertEqual(len(Keyword), 66)
+        self.assertEqual(len(Keyword), 71)
         for keyword in Keyword:
             with self.subTest(keyword=keyword):
                 self.assertEqual(Keyword.try_from(keyword.value), keyword)
```
