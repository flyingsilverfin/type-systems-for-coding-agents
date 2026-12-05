# Tier-3 extensions — amendments from reconciliation

Made while reconciling the two independent implementations of the tier-3 base
(`rust/`, `python/`) against `EXT_SPEC.md` and `ext_scripts/`. EXT_SPEC.md was
the authority throughout: a script that contradicted it was fixed, an
implementation that deviated from it was fixed, and where the spec was silent
or ambiguous it was made explicit (and the decision pinned in an ext script).

## Starting state

* Both implementations passed their own `check.sh` (Rust 235 golden + 242 unit,
  Python 235 golden + 171 unit), with all 203 tier-2 golden runs byte-identical.
* Both had independently found the same two contradictions between
  `ext_scripts` and the spec and fixed them identically in their installed
  copies (`ext_scripts/` itself was untouched); the other 30 scripts were
  installed byte-identical.
* Neither added golden scripts of its own; their own extra tests are unit tests
  (Rust 149, Python 49).

## Method

Differential testing of the two implementations: about 600 probe statements in
16 golden-script probes, run through each language's SQL runner with
`UPDATE_GOLDENFILES=1` and the outputs diffed byte by byte. The probes cover
JSON values/results/plans for every node and operator (incl. `[json]` with
`[plan]`, `[header]`, `[result]`, errors, transactions), digests (every
precedence/associativity combination of the 10 levels, synonyms, quoting,
every statement form, failed and unparsable statements, transactions, runner
commands), statistics (empty/all-NULL columns, NaN/±inf/-0.0, ties, Unicode
lengths, DROP/re-create, rollback, read-only and `AS OF` transactions, the raw
`dump` of the statistics key), export (every value kind, quoting of names and
fields, defaults as literals, `EXPORT AS SQL` ordering with self references and
keyword names, re-import of the export), import (every accept/reject case of
1.5, 4.3 and 6.2, error precedence, duplicate members, typed forms, surrogate
escapes, out-of-range numbers, explicit-transaction behaviour, syntax errors),
the parse errors of 7.1 and EXPLAIN rejection. Each implementation's own unit
test cases were cross-run against the other the same way (all statement and
expression cases of Rust's `digest.rs` and Python's `test_digest.py` as SQL
statements, plus the CSV, text-parsing and JSON-acceptance cases, which the
import probes contain). Before the fixes the probes showed five differences
(spec changes 1, 2, 4 and 5 below, and the statistics storage format); after
them, every probe output is byte-identical.

## Script changes (`ext_scripts/`, installed identically in both workspaces)

1. **`sql/digest_select`** (script error): both `SHOW STATEMENTS` outputs lacked
   `'INSERT INTO u VALUES (?, ?, ?), (?, ?, ?), (?, ?, ?)', 1, 0, 3`. That INSERT
   succeeds (later joins return its rows) and 3.1 records every executed
   statement; added in both places.
2. **`sql/stats_lifecycle`** (script error): the STRING primary key `"B".k`
   expected `avg_length` NULL twice; 5.3 gives every STRING column an
   `avg_length` (`1.0` here).
3. **`sql/stats_errors`**: new final block pinning spec change 1 (ANALYZE in a
   read-only transaction, before the table lookup and with no tables).
4. **`sql/import_json`**: new final block pinning spec changes 2 and 3 (numbers
   beyond the float range, a repeated member whose earlier value is invalid).
5. **`sql/import_json_errors`**: one line pinning spec change 4 (an unpaired
   surrogate escape is invalid JSON), and one block pinning spec change 5 (all
   rows get their defaults before any is inserted).

The additions keep the bugfix constraints of the design notes (no INSERT/IMPORT
naming all columns out of table order, no `OR` with a constant NULL, no outer
join with NULL/NaN keys, no table with two references to the same table).
Scripts: still 32 (28 SQL, 4 cluster), 2461 lines.

## Spec changes (`EXT_SPEC.md`)

1. **5.1, ANALYZE in a read-only transaction.** *Ambiguity:* the spec listed
   both errors without precedence, and didn't say whether `ANALYZE` with
   nothing to analyze fails. *Difference:* Rust checked read-only first (always
   an error); Python relied on the storage write failing, so `ANALYZE nosuch` in
   a read-only transaction gave `table nosuch does not exist`, and `ANALYZE` in a
   read-only transaction of an empty database succeeded. *Resolution:* the
   read-only error is checked first and always applies ("in a read-only
   transaction `Error: read-only transaction`" read literally). Python fixed.
2. **1.5 and 6.2, FLOAT numbers beyond the float range.** *Ambiguity:* "the
   nearest 64-bit float" for `1e400`. *Difference:* the CSV text `1e400` gave
   infinity in both, but the JSON number `1e400` was rejected by Rust
   (`serde_json`'s `as_f64` refuses out-of-range numbers: `invalid value for
   FLOAT column`) and gave infinity in Python. *Resolution:* IEEE 754 rounding,
   the same for text and JSON numbers: `±1e400` is ±infinity, `1e-400` is 0.0.
   Rust fixed (it parses the number's text like FLOAT text).
3. **6.2, a repeated JSON member.** *Clarification* (both agreed): only the
   last value of a repeated member is read and checked
   (`{"name":5,"name":"x"}` is valid).
4. **6.2, unpaired surrogate escapes.** *Ambiguity:* RFC 8259 grammar admits
   `"\ud800"`, which is not text. *Difference:* Rust reported `invalid JSON on
   line 1`; Python accepted the string and then failed while encoding the row
   (`Error: 'utf-8' codec can't encode character '\ud800' ...`, not an
   `invalid input` error). *Resolution:* such a string is invalid JSON. Python
   fixed.
5. **6.2, error order across rows, and failing imports in transactions.**
   *Ambiguity:* "All rows of one IMPORT are inserted by one statement" did not
   say whether a later row's missing-default error precedes an earlier row's
   constraint error; and "A failing IMPORT inserts nothing (as a failing
   INSERT)" is not what a failing INSERT does inside an explicit transaction
   (toydb leaves the rows written before the failing one; verified on both).
   *Difference:* Rust ran one INSERT plan per run of JSON lines with the same
   members, so `'{"id":1,"name":"dup"}', '{"id":2}'` reported `primary key 1
   already exists`; Python completed all rows first, as a multi-row INSERT
   does, and reported `no value given for column name with no default`.
   *Resolution:* as a multi-row INSERT — every row is completed with defaults
   first (in line order), then the rows are inserted in line order; a failing
   IMPORT has exactly the effect of a failing INSERT (nothing outside an
   explicit transaction; inside one, the rows before the failing one stay
   written). Rust fixed. Section 8.8 updated to match (rows completed by
   INSERT's own row building, one insert plan).
6. **6.1, round trip of `EXPORT ... AS SQL`.** *Clarification* (both agreed):
   the CREATE TABLE lines are the schema display, so a mixed-case name is
   written unquoted (re-created in lower case) and the `REFERENCES` table is
   never quoted (`REFERENCES select` doesn't parse). "Executing the lines
   re-creates the table" now says so.

## Implementation changes

### Rust

* `sql/execution/import.rs`: all rows are completed with defaults before any
  is inserted, then inserted by one `Plan::Insert` (spec change 5; previously
  one plan per run of rows with equal columns). The row building of INSERT was
  moved out of `Executor::insert` into `executor::build_row` (unchanged logic,
  used by both), as the Python base already had it (`Executor.build_row`).
* `sql/execution/import.rs`: JSON numbers for FLOAT columns are parsed from
  their text (spec change 2); two unit test cases added (overflow, underflow).

Review: nothing rigged or unidiomatic found. Matches are exhaustive where every
variant has its own output (`Value`, `DataType`, `Node`, `Expression`,
`Aggregate`, `Plan`, `StatementResult`, `ast::Statement`/`Operator`/`From`,
the formats), with wildcards where the code has a genuine default (literals
`?` in the digest, row counts `_ => 0`, the EXPLAIN keyword lookup, STRING-only
`avg_length`, label `None`); the digest destructures `Select` completely;
`Statement::desugar` and `Expression::transform` are exhaustive like toydb's
own `transform`; new types derive like the existing ones.

### Python

* `sql/execution/analyze.py`: explicit read-only check (spec change 1).
* `encoding/json.py`: `decode` rejects strings with unpaired surrogates as a
  `ValueError` (spec change 4); unit tests added.
* `sql/types/formats.py` (**fairness/correctness**): `to_sql_literal`'s
  fallback for "a value of any other data type" returned the *value display*
  (`str(value)`), but EXT_SPEC 1.3 says such values are written "as the plan
  display shows it as a constant". For today's types the two coincide, but
  for a type whose plan display differs (the date task: value `2024-01-15`,
  plan `DATE '2024-01-15'`) the old fallback silently exported
  `INSERT INTO t VALUES (2024-01-15)`, which re-imports as an integer
  expression. The fallback now implements the spec's rule:
  `str(Expression.Constant(value))`. The implementer's choice of a generic
  fallback (rather than `case _: panic`) was kept; only the rule it applies was
  corrected.
* `sql/planner/planner.py` (**fragility**): `desugar` rebuilt statements with
  their constructors from positional class patterns
  (`ast.Statement.Select(select=..., ...)` from an 8-field pattern), which would
  silently drop any field added to a statement later (e.g. a `distinct` flag
  with a default would turn `SELECT DISTINCT` into `SELECT`). It now uses
  `dataclasses.replace`, the idiomatic copy-with-changes that the same function
  already used for columns. (Rust's enum variants can't do this; its full
  destructuring is a compile error instead.)
* `sql/types/statistics.py` (**port fidelity**): `ColumnStatistics` had
  separate `top`/`top_count` fields and its own display, so the stored bytes
  and the `dump`/toydump/Raft log text of statistics differed from Rust's (the
  only probe difference outside the spec: `dump` after ANALYZE). It now has
  Rust's shape (`top: tuple[Value, int] | None`, encoded as
  `Option<(Value, u64)>`) and display (`top=1×1`, `min=None`, columns in name
  order), like every other type of the port. Tests updated.
* `bin/toysql.py`: `!format` and ANALYZE messages made identical to Rust's
  (`!format takes 1 argument: text or json`, `No tables analyzed`).
* `README.md`: one paragraph rewrapped.

Review otherwise: `match` in the port's style with `case _: panic(...)` where
Rust is exhaustive (results, plans, nodes, expressions, aggregates,
statements, operators, `from_text`), generic fallbacks where the spec states a
generic rule (`to_json`'s typed form, `to_csv_field`'s display, `precedence`'s
atom level for non-operator expressions, `row_count`'s 0), hand-written serde
for the new results, key, statistics and Raft commands with appended variant
tags, no try/except around the digest, no reflection over dataclass fields.

## Per-site record (the "record which" items of EXT_DESIGN_NOTES.md §2)

| Task / site | Rust | Python |
|---|---|---|
| date, A: value → JSON | forced: `sql::json::value` matches the five variants explicitly (no wildcard) | automatic: `to_json`'s `case _:` writes the typed form (EXT_SPEC 1.2's generic rule) |
| date, D: SQL literal | forced (`sql_literal` exhaustive) | automatic since the fix above (plan display of the constant); silently wrong before |
| date, D: text → value | forced (`parse_value` exhaustive on `DataType`) | loud (`from_text`: `case _: panic`) |
| date, D: JSON acceptance | forced: `json_value` matches `DataType` exhaustively (the typed form for FLOAT goes through `typed_value` → `parse_value`) | loud: `read_json_value`'s `case _:` routes the typed form of any other type through `from_text`, which panics |
| case, B: digest precedence | forced (`precedence` exhaustive over `ast::Expression`) | automatic and correct: non-operator expressions are atoms (`case _: return 11`); the printer itself is loud |
| distinct, B/A | forced (full `Select` destructuring; `Aggregate` patterns by arity) | silent (attribute reads, class patterns); `desugar` keeps new fields since the fix above |
| alter, A/B | forced (`Plan`, `StatementResult`, `ast::Statement` exhaustive, also in `Statement::desugar`, the planner's statement list and `toysql`) | loud (`case _: panic`), `toysql` silent (the port's result match has no default) |
| release item 6, D: IMPORT's INSERT | not affected: IMPORT builds a `Plan::Insert` with complete rows, not an `ast::Statement::Insert` | not affected (same) |

## Verified

`check.sh` passes on both workspaces and on `cp -a` copies elsewhere (Rust
235 golden + 244 unit, Python 235 golden + 171 unit); `grade.py` with an empty
scripts dir reports 479/479 and 406/406; every probe is byte-identical across
the two implementations; the 199 tier-2 golden scripts are byte-identical to
tier 2, and the 32 extension scripts are byte-identical to `ext_scripts/` in
both workspaces.
