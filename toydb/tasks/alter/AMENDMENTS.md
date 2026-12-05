# alter — amendments from reference reconciliation

Made while reconciling the two independent tier-1 reference solutions (`tiers/t1/refs/alter/{rust,python}`)
against SPEC.md and the hidden scripts. Before any change both references already passed visible 1/1 and hidden
12/12 with a clean regression suite (Rust 210/210, Python 248/248). The single amendment below comes from step 2,
running each reference's own task scripts against the other reference: the Python reference passed the Rust
reference's `alter_table_rename` everywhere except one command, which exposed a behaviour that the SPEC did not
pin down and no hidden script tested. The Rust reference passed all 6 of the Python reference's own scripts
unchanged.

## SPEC changes

1. **Empty column names (`""`)**. The edits are: a sentence in the identifier bullet of "Syntax", a new first item in
   ADD check 5, and a new RENAME check 4.
   * Ambiguity: the lexer accepts the empty quoted identifier `""`. For `ALTER TABLE emp RENAME COLUMN name TO ""`
     the Rust reference re-validated the renamed table and failed with the existing CREATE TABLE message
     `column name can't be empty`; the Python reference skipped validation and renamed the column to `""`. Both
     already rejected `ALTER TABLE t ADD "" INT` with that message, because both validate the new definition with
     `Table::validate`, but the SPEC's list of ADD checks (check 5) did not include it either.
   * Resolution: an empty column name is rejected with `column name can't be empty`. For ADD it is the first of
     the CREATE TABLE column checks (check 5), which is where `Table::validate` makes it. For RENAME it is a new
     check 4, after "unknown column" and "already exists", so `RENAME COLUMN missing TO ""` still reports the
     unknown column. Reasons:
     (a) The SPEC says an altered table behaves "in every respect like a table that was created with the resulting
     definition". A table with an empty column name can't be created: base
     `CREATE TABLE t (id INT PRIMARY KEY, "" INT)` fails with `column name can't be empty`. This was verified on
     the base.
     (b) The permissive reading breaks the table. After the Python reference renamed a column to `""`, every later
     `ALTER TABLE ... ADD` on that table failed with `column name can't be empty`, because re-validating the
     definition now meets the old `""` column. `schema` also printed a column `""`, and INSERT errors named a
     column with no name (`invalid datatype INTEGER for STRING column `). This was seen in the differential
     probe.
     (c) The rejection uses an existing message and needs no new rule.
   * Python reference changed to match; Rust reference unchanged.

No requirement was removed or relaxed; everything in BRIEFS.md is still covered.

## Hidden script changes

* `hidden/add_column_errors`: added `!> ALTER TABLE t ADD COLUMN "" INT` → `column name can't be empty` to the
  first error block, after the duplicate-name case, for SPEC change 1 (ADD). Both references already behaved this
  way.
* `hidden/rename_column`: added `!> ALTER TABLE emp RENAME COLUMN missing TO ""` → `unknown column missing in
  table emp` and `!> ALTER TABLE emp RENAME COLUMN name TO ""` → `column name can't be empty` to the first error
  block, for SPEC change 1 (RENAME, including its check order).
* No expected output of the 12 original hidden scripts or of the visible script was wrong, and none was changed.

Hidden scripts: 12 → 12, extended rather than added. No new script was promoted. The only divergence found is
covered by the three lines above. Everything else in both references' own scripts (14 files, about 3,000 lines)
and in a differential probe already agreed. The probe has 285 commands in 5 files and covers:
* every parser error path and the reserved words as identifiers;
* the order of the ADD checks: PK before default evaluation, default evaluation before duplicate,
  NOT NULL before reference, reference before unique;
* NaN, -0.0 and infinity UNIQUE defaults, FLOAT and STRING foreign keys, self-references, and the empty-table
  exceptions;
* DROP and RENAME of primary-key, foreign-key and indexed columns, including swapping index names by renames;
* EXPLAIN and `[plan]` of failing ALTERs;
* read-only transactions, serialization failures against uncommitted ALTER and DROP TABLE, and ALTER of a
  table created in the same transaction, then rolled back.

These cases are either already covered by hidden scripts or follow directly from rules that hidden scripts
already exercise.

## Reference changes

* Rust: none.
* Python (`toydb/sql/engine/local.py`, `Transaction.rename_column`): after the duplicate-name check, the renamed
  definition is validated with `altered.validate(self)` before anything is written. This matches what
  `add_column` already did and what the Rust reference does.

## Results after the amendments (`tiers/t1/grade.py`)

| workspace | visible | hidden | regression |
|---|---|---|---|
| reference Rust | 1/1 | 12/12 | 210/210 |
| reference Python | 1/1 | 12/12 | 248/248 (247 + the reference's own `test_alter_table`) |
| base Rust | 0/1 | 0/12 | 210/210 |
| base Python | 0/1 | 0/12 | 247/247 |

Both references pass the same expected files, so their output is byte-identical. Each reference's own task
scripts (Rust 8, Python 6) now pass on the other reference, and the 285-command probe gives identical output on
both.

Every hidden script fails on the base. Each one runs at least one `ALTER TABLE` statement, which the base rejects
at parse time with `unexpected token alter`, since `ALTER` is not a keyword there. A `>` command then fails outright,
and a `!>` command prints a different message from the expected one.
