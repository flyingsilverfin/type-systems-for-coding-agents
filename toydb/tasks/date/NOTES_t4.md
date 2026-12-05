# date — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation; there is **no `SPEC_t4.md`** (see "SPEC" below).

References: `tiers/t4/refs/date/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference
patches, adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-4 scripts: `hidden_t4/sql/` (6) and `hidden_t4/cluster/` (1).

## Headline

DATE is a new `Value` / `DataType` variant and a new AST literal. The tier-4 base consumes the literal and the value
in three exhaustive matches, and date arithmetic in one table with a default arm:

* **Rust**: the tier-3-only solution **does not compile** — three E0004 errors that name exactly three of the four
  tier-4 sites: the formatter's literal writer (`format::literal`, `ast::Literal`), lint's literal type
  (`lint::literal_datatype`, `ast::Literal`) and prepared's value → literal (`prepared::literal`, `Value`). The
  fourth, **describe's arithmetic types** (`date ± int` is DATE, `date - date` INTEGER), is **not flagged**: the
  arithmetic arm is `(Some(Integer), Some(Integer)) => Integer, _ => float_datatype(..)`, so once the three arms
  exist the code compiles and DESCRIBE silently reports an unknown (NULL) type for every date expression — and,
  through describe, lint silently gives no `type_mismatch` for view columns computed by date arithmetic. No existing
  test notices (mutant R-D1: regression green).
* **Python**: **nothing is caught by an existing test** (the tier-3-only ref passes the tier-4 regression suite,
  551/551, and all 22 tier-1..3 task scripts). Two of the sites are loud (`case _: panic` in `format_literal` and in
  prepared's `literal`) at the first FORMAT / CREATE VIEW / SHOW PREPARED / lint message containing a date literal,
  and at the first EXECUTE with a date argument; in a cluster the server session dies at CREATE VIEW. Lint's literal
  type is automatic in Python (`literal_type` goes through the planner's constant builder, a core site). Describe's
  arithmetic is silent, as in Rust.

So the type system again tells the agent *where* (three of four sites) but not *what*: the one site that needs
real thought — the describe types of date arithmetic, by EXT4_SPEC 4.1's principle — is silent in both languages,
and its absence also silently weakens lint.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`; everything else applied with offsets/fuzz (Rust `parser.rs` hunk 2, `parse_datatype`,
with fuzz 2; checked), except these hunks, re-placed by hand with the same content:

* Rust `src/sql/parser/lexer.rs`: all 3 hunks (keyword enum, `try_from`, `Display`): tier 4 added
  `Deallocate` right after `Csv`, so `Date` now goes between `Csv` and `Deallocate`.
* Rust `src/sql/json.rs`: the module-doc hunk (tier 4 re-wrapped the doc comment); same text, re-wrapped (3 / 2).
* `README.md` (both): tier 4 merged the two READMEs' extension sections into one text (EXT4_AMENDMENTS §9), so the
  JSON paragraph is now the same in both languages; the date sentence was re-placed in it identically in both
  (4 / 3 each; tier 3: Rust 7 / 7, Python 2 / 1).
* Python `toydb/sql/parser/lexer.py`: 1 hunk (`Date` between `Csv` and `Deallocate`); `tests/sql/parser/
  test_lexer.py`: keyword count 87 → 88 (tier 3: 75 → 76).
* Python `toydb/sql/parser/parser.py`: the column type hunk. Tier 4 moved the type keywords out of `parse_column`
  into `parse_datatype` (shared with PREPARE's type list), so `case Token.Keyword(Keyword.Date): return
  DataType.Date` went there. Rust already had `parse_datatype` at tier 3 (the hunk applied with fuzz). This is a
  core site whose code moved; it makes `PREPARE p (DATE)` automatic in both languages (EXT4_AMENDMENTS: P1).

This adapted state is the **tier-3-only** reference; it was saved as a patch before any tier-4 change and
re-created from it in a scratch copy for step 3 (checked: it differs from the final ref in exactly the tier-4
files).

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` on all 29 task scripts (13 tier-1 sql, 3 hidden_t2 cluster, 5 + 1 hidden_t3,
6 + 1 hidden_t4), before any tier-4 change.

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**: 3 × E0004 non-exhaustive patterns, in the lib and lib-test targets: `&Literal::Date(_)` not covered at `sql/execution/lint.rs:441` (`literal_datatype`) and `sql/parser/format.rs:384` (`literal`); `Value::Date(_)` not covered at `sql/execution/prepared.rs:241` (`literal`) | ok (compile and import) |
| regression (280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (0/0: build failed) | **551/551 pass**: no existing test contains a date |
| tier-1 (13), hidden_t2 (3), hidden_t3 (6) | 0/22 (build) | 22/22 pass |
| hidden_t4 (7) | 0/7 (build) | **0/7**: 6 **runtime error**, 1 **silently wrong output** |

No script fails by an existing test failing in either language. How each hidden_t4 script fails on the Python
tier-3-only ref (the SQL runner aborts the script at the panic; in the cluster the server-side session panics and
the client gets `invalid data: Io { inner: Error { kind: UnexpectedEof, message: "failed to fill whole buffer" },
additional: 1 }`):

| Script | First failing statement | How |
|---|---|---|
| `sql/date_format` | the first `FORMAT` (date literals) | runtime error: `format_literal`: `Panic: unknown literal Date(19737)` |
| `sql/date_views` | `CREATE VIEW after_may ...` (the first view with a date literal; `long_trip`, with date arithmetic on columns only, is created) | runtime error: `format_literal`, via `views.create_view` → `format_one_line` |
| `sql/date_lint` | the second `LINT` (the first, `d = '2024-01-01'`, is right: lint's type logic is automatic) | runtime error: `format_literal`, writing the warning's literal `DATE '2024-01-15'` |
| `sql/date_prepared` | `EXECUTE starting (DATE '2024-05-01')` (the setup and the PREPARE are right) | runtime error: prepared `literal`: `Panic: unknown value Date(19844)` |
| `sql/date_changes` | `CREATE VIEW soon ...` (the first block — create_table data, date keys, typed JSON rows, key change as delete + insert — is right) | runtime error: `format_literal` |
| `sql/date_describe` | runs to the end | **silently wrong output**: 27 DESCRIBE lines give a NULL type (every date arithmetic result; `SUM(d - e)`, `MAX(d) - MIN(d)`, `AVG` of a date difference; the GROUP BY `d + 1`; outer-join and unevaluated constants) or BOOLEAN where the comparison is of incomparable types (`d + 1 = 5`, `d - e = DATE '...'`); the ESTIMATE half is right |
| `cluster/date_ext4_cluster` | `c1:[json]> CREATE VIEW stay ...` | runtime error on the server (`format_literal`); client: `invalid data: ... UnexpectedEof` |

On the unmodified tier-4 base all 7 hidden_t4 scripts fail in both languages at their first statement
(`unexpected token date` for `CREATE TABLE ... DATE`, `unexpected token 2024-01-15` for the first FORMAT), with the
regression suite green (810/810, 551/551).

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`); "loud" = Python run-time exception at the first use;
"silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-3-only solution** (the tier-3 reference design ported to the tier-4 codebase) is caught at that site.
"Existing test" means the tier-4 regression suite (unit tests and the golden scripts of tiers 2-4, including the 45
ext4 scripts); the task's visible script `date_basics` is part of tier 1.

### Core (tier 1) and tier 2 (unchanged; see `NOTES.md`, `NOTES_t2.md`, `NOTES_t3.md` sites 1-10)

| # | Tier | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | `Value::Date` / `DataType::Date`: display (`YYYY-MM-DD`, `display_sql` `DATE '...'`), order, equality, hash, arithmetic, `datatype()`; calendar code | `sql/types/{value,date}.rs` | `sql/types/value.py` | done | done |
| 2 | core | lexer keyword `DATE`; parser: the type name and the literal with its two errors | `parser/{lexer,parser}.rs` | `parser/{lexer,parser}.py`; keyword count 87 → 88 | done (lexer hunks re-placed before `Deallocate`) | done (lexer re-placed; the type keyword moved into tier 4's `parse_datatype`, step 1) |
| 3 | core | AST literal `Literal::Date`, planner (literal → constant; also EXECUTE arguments and lint's literal type in Python) | `parser/ast.rs`, `planner/planner.rs` | `parser/ast.py`, `planner/planner.py` | done | done |
| 4 | core | plan display of date constants, `KeyLookup` / `IndexLookup` values (also ESTIMATE lines and the plans below `View` nodes) | `types/expression.rs`, `planner/plan.rs` | `types/expression.py`, `planner/plan.py` | done | done |
| 5 | core | schema display of DATE defaults (also the change log's `create_table` data) | `types/schema.rs` | `types/schema.py` | done | done |
| 6 | core | SUM/AVG errors | `execution/aggregator.rs` | `execution/aggregator.py` | done | done |
| 7 | core / t2 | keycode/bincode of the new variant; Raft commands, client protocol (automatic) | derived; keycode test case | `Value.serialize`/`deserialize` tag 5; `test_value.py`, `test_keycode.py` | done | done |
| 8 | core | docs | `docs/sql.md` | none | done | n/a |

### Tier 3 (unchanged; see `NOTES_t3.md` sites 11-21)

| # | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|
| 9 | A: value → JSON (typed form; also SHOW CHANGES `data`, `[json]` of every tier-4 result) | `sql/json.rs` `value()`, forced | `formats.py` `to_json`, automatic | done | automatic |
| 10 | D: SQL literal of a value (EXPORT AS SQL) | `export.rs` `sql_literal()`, forced | `formats.py` `to_sql_literal`, automatic | done | automatic |
| 11 | D: text → value, JSON value per column type (IMPORT) | `import.rs` `parse_value()`, `json_value()`, forced | `formats.py` `from_text`, loud | done | done |
| 12 | statistics, digests, CSV export, docs | automatic / README | automatic / README | done (README re-placed) | done (README re-placed) |

### Tier 4: extension sites

| # | Ext. | Site | Why (EXT4_SPEC rule) | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|---|
| 13 | **format** | **F1 the DATE literal**: `DATE 'YYYY-MM-DD'` however spelled | 1.4: a literal of a kind added later is written as the SQL literal of its value (EXT_SPEC 1.3), i.e. as the plan display shows the constant | `parser/format.rs` `literal`, exhaustive over `ast::Literal`; arm `Value::Date(*days).display_sql().to_string()` | `parser/format.py` `format_literal`, `case _: panic`; arm `value = Value.Date(days)`, then the tier-3 `to_sql_literal` (whose `case _` writes the plan display) | **compiler** (E0004 at `format.rs:384`); content not checked (mutant R-F) | **not by an existing test**; loud at the first FORMAT, CREATE VIEW, SHOW PREPARED, lint message or `create_view` change with a date literal (5 of 7 hidden_t4 scripts fail here first) |
| 14 | views | stored one-line text, SHOW VIEWS, EXPORT AS SQL view lines, `create_view` change data; re-planning the stored text | 3.1/3.4/3.5/8.1, via 13 | via 13 | via 13 | (13) | (13): loud at CREATE VIEW, before anything is stored or recorded |
| 15 | views | DATE view columns, a date column without a name (`column 2 of view unnamed has no name`), a failing date constant that fails only at use | 3.1-3.2 | automatic (a view stores no types) | automatic | automatic | automatic |
| 16 | format | type names (`DATE` in CREATE TABLE and PREPARE), the keyword `date` as a name (`"date"`) | 2.1, 1.3 | automatic (`DataType` `Display`; `ident` asks the lexer) | automatic | automatic | automatic |
| 17 | **describe** | **D1 arithmetic types**: `date ± int`, `int + date` DATE, `date - date` INTEGER, everything else unknown; with an operand of unknown type: `date + x` and `x + date` DATE, `x - date` INTEGER, `date - x` unknown | 4.1: "the data type of the values it returns when its evaluation succeeds" + "an arithmetic operator defined for a data type added later has the type its definition gives"; unknown operands "may return values of any type" | `planner/describe.rs` `datatype`: the arithmetic arm ends in `_ => float_datatype(..)` → new arm `(Some(Date), _) \| (_, Some(Date)) => date_datatype(expr, node)` + `date_datatype` | `planner/describe.py` `expression_type` (`case _: return float_type(...)`) → `date_type` | **not at all: silent** (no compile error; no existing test; mutant R-D1) | **not at all: silent** (the step-3 `date_describe` result; mutant P-D1) |
| 18 | describe | D2 DATE columns and constants, MIN/MAX, comparisons (DATE vs DATE BOOLEAN, DATE vs another type unknown), SUM/AVG unknown, nullability, `DATE` in DESCRIBE `<table>` | 4.1/4.2 generic rules | automatic | automatic | automatic | automatic |
| 19 | **lint** | **L1 the literal side of `type_mismatch`**: the type of `DATE '...'` (also with a sign: `-DATE '...'`) | 7.1 | `execution/lint.rs` `literal_datatype`, exhaustive over `ast::Literal`; arm `Some(DataType::Date)` | `execution/lint.py` `literal_type`: the type of the planner's constant (site 3) | **compiler** (E0004 at `lint.rs:441`) | automatic given the core |
| 20 | lint | the column side (`d = '2024-01-01'`), parameters of DATE type, DATE compared with DATE, the type name in messages; the message text via 13 | 7.1 | automatic (`DataType` from the catalog, generic `comparable`) | automatic | automatic; text via 13 | automatic; text via 13 (loud) |
| 21 | lint | view columns computed by date arithmetic have the DESCRIBE type (`DATE column next compared with INTEGER value 5`) | 7.1 ("only the tables and views ... whose columns DESCRIBE can describe"; "a view column of unknown type is not checked") | via 17 | via 17 | **silent via 17** (warnings missing) | **silent via 17** |
| 22 | **prepared** | **P2 value → literal for substitution** (`EXECUTE p (DATE '2024-01-15')`) | 6.3: "exactly like the statement written with that value in place of the parameter" | `execution/prepared.rs` `literal`, exhaustive over `Value`; arm `Value::Date(days) => ast::Literal::Date(days)` | `execution/prepared.py` `literal`, `case _: panic` | **compiler** (E0004 at `prepared.rs:241`); content not checked | **not by an existing test**; loud at the first EXECUTE / EXPLAIN / DESCRIBE / ESTIMATE EXECUTE with a non-NULL date argument |
| 23 | prepared | P1 `PREPARE p (DATE)`; argument type check (`invalid datatype STRING for DATE parameter $1`), cache identity of equal dates, `DATE` in SHOW PREPARED | 6.2-6.5 | automatic (PREPARE reuses `parse_datatype`, site 2; `identical`'s `(a, b)` arm; `DataType` `Display`) | automatic (same, given the moved hunk) | automatic | automatic |
| 24 | estimate | `d = DATE '...'` and IndexLookups of dates use the statistics; ranges of dates use 1/3 ("not numbers"); GROUP BY a DATE column (`d + 1` groups with NULLs) or a date expression (10); date join selectivity | 5.1-5.3 | automatic (`number`: `_ => None`) | automatic | automatic | automatic |
| 25 | changes | DATE keys in `key`, DATE values in `data` (tier-3 typed JSON form), DATE defaults in `create_table` data, a changed DATE key as delete + insert, DATE KeyLookup order | 8.1 | automatic (sites 5, 9) | automatic (sites 5, 9) | automatic | automatic |
| 26 | digests, JSON | digests of the tier-4 statements with dates (`?` for date literals, `PREPARE due (DATE) AS ...`, `EXECUTE due (?)`); `[json]` FORMAT / DESCRIBE / SHOW CHANGES / EXECUTE results with dates | 9.2 | automatic | automatic | automatic | automatic |

Summary for a tier-3-only solution: **Rust — three sites caught by the compiler (13, 19, 22), one silent (17, and
through it 21), and the contents of 13 and 22 unchecked; Python — nothing caught by the compiler or by an existing
test; 13 and 22 loud at first use, 19 automatic, 17/21 silent.** The three forced arms are one line each and
mechanical (the right text for 13 is the value's existing SQL display); the silent site is the one that needs the
spec (4.1's principle applied to a type the base has never seen, including the unknown-operand cases). An agent who
fixes the compile errors and stops has wrong DESCRIBE types and missing lint warnings.

## Hidden tier-4 scripts (`hidden_t4/`)

Names are unique across the task's 29 scripts. Every script creates a DATE column or uses a date literal in its
first command, so all fail on the base.

| Script | Commands | Probes |
|---|---|---|
| `sql/date_format` | 20 | FORMAT of date literals in every letter case and position (select list, prefix `-`, out-of-range constant not evaluated, JOIN ON, WHERE with `NOT (...)`, GROUP BY, HAVING with aggregates, ORDER BY DESC, LIMIT/OFFSET of date differences); parentheses around date arithmetic exactly where needed; CREATE TABLE with DATE columns and constraints, DEFAULT written unfolded, the quoted `"date"` / `"Prev"` names; INSERT rows, UPDATE (assignment order, `<>` → `!=`), DELETE (`<=` as written); PREPARE with `(DATE, INTEGER)` and `$n` date arithmetic, EXECUTE with a date argument, CREATE VIEW, EXPLAIN / DESCRIBE / ESTIMATE / LINT / FORMAT of statements with dates; `[json]` and the same text read back; parse errors (invalid date, `DATE 20240115`, unknown type `dates`, `date` as an identifier) |
| `sql/date_views` | 32 | views with date arithmetic, a date literal folded only at planning (`>= DATE '2024-04-30' + 1`), a `"date"` column; SHOW VIEWS text (literals as written); rows, joins of views on dates and on date ranges, MIN/MAX/difference, GROUP BY; `[plan]` of a view (the folded date below the `View` node, the condition above it); DESCRIBE of views and over view columns (date arithmetic types); writes seen through the views; a date out of range only at use, an invalid literal, an unnamed date column, the DROP TABLE dependency error; EXPORT AS SQL with the view lines after the tables and a re-creation from an exported line |
| `sql/date_describe` | 23 | DESCRIBE of a table with DATE columns; the four date operations with columns and constants (nullability); 16 failing operations unknown (incl. `+ NULL`, `NULL -`); unknown-typed operands (`d + (NULL + 1)` DATE, `(NULL + 1) - d` INTEGER, `d - (NULL + 1)` unknown); comparisons of date expressions; MIN/MAX/COUNT/SUM/AVG of dates and of date differences, aggregate arithmetic; GROUP BY a date expression (`[header]`), an outer join, unevaluated out-of-range constants; SHOW STATISTICS of DATE columns; ESTIMATE of DATE IndexLookups (one and two keys, folded), equality with statistics, ranges (1/3, and `>=` as `> OR =`), `IS NULL OR` a date difference (0.25), a hash join on dates, GROUP BY a DATE column with NULLs and a date expression |
| `sql/date_prepared` | 41 | `PREPARE (date)`; EXECUTE with dates, equal dates using the cached plan; argument errors (STRING/INTEGER for DATE, invalid literal, out of range, column, count); date arithmetic on parameters, a DATE argument for an INTEGER parameter, an out-of-range folded constant (planning error); `[json] EXPLAIN EXECUTE` (KeyLookup keys as typed dates), DESCRIBE EXECUTE (types of `finish - $1`, `$1 + $2`; with a NULL argument unknown); INSERT/UPDATE with date parameters (negative days, out of range at execution, duplicate DATE key error); SHOW PREPARED (types, date literals, executions/plans) |
| `sql/date_lint` | 15 | `type_mismatch` DATE column vs STRING/INTEGER/FLOAT literal (signed), INTEGER/STRING/FLOAT column vs a DATE literal (left or right, `-DATE '...'`), DATE vs DATE silent, non-literal operands not checked; DATE parameters both ways; `division_by_zero`, `constant_condition`, `order_by_constant`, `null_comparison` with date literals in messages; UPDATE/DELETE/CREATE TABLE DEFAULT/INSERT/EXECUTE arguments; view columns typed by date arithmetic (DATE, INTEGER, unknown not checked), qualified join columns |
| `sql/date_changes` | 24 | `create_table` data with the folded DATE default; inserts with DATE keys and typed JSON rows; an update; a DATE key changed by arithmetic (delete + insert); delete; `[json] SHOW CHANGES` (the key as a typed date); `create_view` data with date literals; a prepared INSERT with date arguments; IMPORT of dates; a committed transaction, a rolled-back one, a failing date update (version used, nothing recorded); DROP VIEW; a DATE KeyLookup delete in the order of the lookup's keys |
| `cluster/date_ext4_cluster` | 25 | 3 nodes, 3 clients: a view with a date literal and date arithmetic created through one client, used and listed through the others; DESCRIBE of it (plain and `[json]`); per-client prepared statements with a DATE parameter (missing on another client, argument error, `[json]` EXECUTE, SHOW PREPARED); FORMAT (text and `[json]`) and LINT with dates; writes changing the view's rows; SHOW CHANGES through two nodes (plain and `[json]`); ESTIMATE after ANALYZE through another node (a DATE IndexLookup; a View with a non-numeric range); per-client digests |

`[plan]` is used once, for a plan whose display SPEC.md defines (the folded `>=` scan filter of its plan examples)
under a `View` node (EXT4_SPEC 3.2). ESTIMATE lines are plan display lines of SPEC.md's kinds (IndexLookup of dates,
`>=` as `> OR =`, a hash join) plus existing displays (`count(TRUE)`, `as` aliases in projections, both pinned by
ext4 scripts). The scripts keep the bugfix constraints of `EXT4_DESIGN_NOTES` §4: column lists are proper subsets in
table order, no `OR` with a constant NULL operand (the `= NULL` comparisons are in LINT and DESCRIBE only), the
only outer join is in a DESCRIBE (not executed), no table has two references to the same table.

Expected outputs were derived by hand from SPEC.md, EXT_SPEC and EXT4_SPEC (date arithmetic checked with Python's
`datetime`, estimates by the 5.2/5.3 formulas), then run. First run (Python ref): 4/7. All differences were my own
mistakes against existing behaviour: `top_count` of an all-NULL column is NULL, not 0 (EXT_SPEC 5: "NULL if there is
none"); the Aggregate display of `COUNT(*)` is `count(TRUE)`; result strings show `"` as `\"`; the projection of a
view's query displays its aliases (`... as nights`). After that both refs passed all 7, byte-identically.

### Mutants (each a plausible way to fill the sites; graded on the 7 hidden_t4 scripts)

| Mutant | Change (on top of the reference) | Compiles / regression | hidden_t4 |
|---|---|---|---|
| Rust R-D1 "fix the compile errors and stop" | ref without the describe change (= the tier-3-only ref plus the three forced arms) | yes / 831/831 | **2/7**: fails `date_describe` (27 lines), `date_views` (5 DESCRIBE lines), `date_lint` (3 missing warnings on view columns), `date_prepared` (2 DESCRIBE EXECUTE lines), the cluster script (DESCRIBE 3 lines, 2 missing lint warnings); passes `date_format`, `date_changes` |
| Python P-D1 | the same in Python | yes / 552/552 | **2/7**, the same five scripts |
| Rust R-D1k "known types only" | describe's date arithmetic only for known operand types (`date + unknown` and `unknown - date` unknown) | yes / 841/841 (the two unit cases about unknown operands removed) | **6/7**: fails `date_describe` only (3 lines) |
| Rust R-F "plain display" | `format::literal`: `Value::Date(*days).to_string()` (`2024-01-15`; the two format unit cases removed) | yes / 839/841 (the ref's own lint and prepared date unit cases fail) | **1/7**: only `date_describe` passes. Views **change meaning silently**: the stored `day - 2024-01-01` re-plans as integer arithmetic (`day - 2023`), so `cal` fails with `can't compare 2024-05-01 and 2023` and lint types `a.age` as DATE |
| Python P-S "dates as strings" | prepared `literal`: `Value.Date` → `ast.Literal.String(str(value))` | yes / 551/552 (the ref's `test_bind`) | **4/7**: fails `date_prepared` (`EXECUTE starting` silently finds no rows — an IndexLookup of a string — then `can't add '2024-05-01' and 30`), `date_changes` (`can't subtract '2025-05-01' and 1`), the cluster script (`can't compare 2024-05-11 and '2024-06-01'`) |

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (7) | regression |
|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 7/7 | 843/843 (280 golden + 563 unit: 530 + 5 tier-1 + 12 tier-3 + 16 tier-4) |
| ref Python | 13/13 | 3/3 | 6/6 | 7/7 | 552/552 (280 golden + 272 unit: `test_type_mismatch_dates`; the other new cases are sub-tests) |
| tier-3-only Rust | build fails (3 × E0004) | | | 0/7 | – |
| tier-3-only Python | 13/13 | 3/3 | 6/6 | **0/7** (6 loud, 1 silent) | 551/551 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/7 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/7 | 551/551 |

Both references pass the same expected files, i.e. produce byte-identical output. The silent site 17 is caught by
five of the seven scripts (`date_describe` most thoroughly), and site 21 by `date_lint` and the cluster script.

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md and the extension specs:

* Canonical text: a DATE literal is "a literal of any other kind", written as the SQL literal of its value, i.e.
  as the plan display shows the constant (EXT4_SPEC 1.4; SPEC.md: "In plans, a date constant is displayed as SQL
  text, `DATE 'YYYY-MM-DD'`"); the data type as the schema display names it (`DATE`); `DATE` is a keyword, so
  `"date"` is quoted (1.3). Views, SHOW PREPARED, lint messages and the change log use the one-line form (2.2).
* Describe: the four defined operations have the types SPEC.md's arithmetic table gives ("the date that many days
  later", "an integer"), by 4.1's "an arithmetic operator defined for a data type added later has the type its
  definition gives for those operand types"; every other operation on a date always fails, so it is unknown ("if it
  can't return any non-NULL value"). With an operand of unknown type (which "may return values of any type"):
  `date + x` can only succeed for an integer `x` → DATE, as `FLOAT + unknown` is FLOAT in 4.1's table;
  `x - date` only for a date `x` → INTEGER; `date - x` returns a DATE or an INTEGER depending on `x` → unknown, as
  `INTEGER + unknown` is unknown in the table. These three cases are in one block of `date_describe` (3 lines).
* Lint: the literal and column sides of `type_mismatch` with the types above; view columns typed by DESCRIBE (7.1).
* Prepared: EXECUTE "behaves exactly like the statement written with that value in place of the parameter" (6.3),
  so a date argument is a DATE literal; the type check and cache identity by the existing rules.
* Estimate: dates are not numbers (5.2 "a range comparison of a column of another type ... a data type added later
  uses 1/3"); equality and IndexLookups use the statistics for any constant.
* Change log: rows as EXPORT AS JSON lines (the tier-3 typed form), keys "the type of the table's primary key",
  `create_table` data the schema display (8.1).

As at tiers 2 and 3, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the adapted tier-3 patch)

* Rust: `format.rs` `literal` arm (1 + comment) ; `lint.rs` `literal_datatype` arm (1); `prepared.rs` `literal`
  arm (1); `describe.rs`: the arithmetic arm routes DATE operands to a new `date_datatype` (1 + 24 with doc and
  comment). Unit tests: 1 round-trip and 1 expression case in `format.rs`, 12 expression cases in `describe.rs`, 1
  rule case in `lint.rs`, 1 bind case in `prepared.rs` (16 new tests).
* Python: the same in `format.py` (`format_literal`, 2), `prepared.py` (`literal`, 2) and `describe.py`
  (`expression_type` + `date_type`, 32). Lint needs no change (`literal_type` goes through the planner). Unit tests:
  2 literal cases in `test_format.py`, 12 type cases in `test_describe.py`, `test_type_mismatch_dates` in
  `test_lint.py`, a date case in `test_prepared.py`'s `test_bind`.
* Docs: no change (no README or `docs/` text describes the formatter, describe, lint or prepared per type).
