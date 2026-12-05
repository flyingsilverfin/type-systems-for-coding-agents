# date — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get `SPEC.md`, the one-paragraph addendum `SPEC_t5.md` (see "SPEC" below) and the
tier-2 README; the tier-5 rules reach them only through the code and its doc comments (`EXT5_DOCS.md`).

References: `tiers/t5/refs/date/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference patches,
adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (reproduce the refs
exactly from the base, checked). Hidden tier-5 scripts: `hidden_t5/sql/` (16) and `hidden_t5/cluster/` (1). The
refs' Rust `target/` was deleted afterwards.

## Headline

DATE is a new `DataType` and `Value` variant, and the tier-5 layers that move values across a boundary — the
PostgreSQL protocol (types, text and binary formats, COPY) and the backup format (type and value tags, both
directions) — each dispatch on the data type or the value. Every one of their rules for a type "added later" is
mechanical (text OID 25; the display; its UTF-8; IMPORT's reader; the next unused tag 5; the display as a string).
The catalog's two lists (`toydb_keywords`, `toydb_types`) are data. So date is the tier-5 task with the most sites
(eleven, in four modules), and the two languages split them very differently:

* **Rust**: the tier-4-only build **does not compile** — seven E0004 errors that name seven sites exactly:
  `pgwire/types.rs` `of_datatype` (W1), `encode_text` (W2), `encode_binary` (W3), `pgwire/connection.rs`
  `read_field` (W5), `backup/format.rs` `type_tag` (B1), `write_value` (B2), `read_value` (B4). Their content is not
  checked (a PostgreSQL-native `date(1082,4)` type and 4-byte binary compile: mutant R-W). Three sites are **not
  flagged**: the reverse tag table `tag_type` (B3, `_ => None`), and the two lists `Keyword::ALL` (S1) and
  `DataType::ALL` (S4). With only the seven compile errors fixed (mutant R-M1) the regression is green and **every
  backup of a table with a DATE column can be written but not listed, verified or restored**
  (`invalid backup: unknown type tag 5`), `toydb_keywords` has no `DATE` row and `toydb_types` no `DATE` row —
  six of the 17 hidden_t5 scripts fail, silently as far as the test suite is concerned.
* **Python**: nothing fails to import. The four pgwire sites are **automatic** (`case _:` fallbacks that implement
  the documented default rules literally: `text`, `str(value)`, `from_text`), B3 is automatic (the reverse table is
  derived from `TYPE_TAGS`), S1 is automatic (`for keyword in Keyword`). The backup sites are **loud**: `TYPE_TAGS`
  raises KeyError at the first backup of a table with a DATE column and at every read of `toydb_types`; the
  encoder's and decoder's `case _: panic`. And B1 is the one tier-5 date site an **existing test** notices:
  `tests/backup/test_format.py` `test_datatypes` iterates `DataType`, and `test_system.py` `test_types` and the
  golden `ext5/sys_language` read `toydb_types` (KeyError) — while `ext5/sys_queries`/`sys_cluster` fail because
  S1 is automatic and their pinned keyword count is outdated.

So for date the type system again tells the agent *where* (seven of ten sites) and the content is mechanical; what
the compiler leaves out is exactly the "list" kind of site (two arrays) and the decode-by-number direction of a
table whose encode direction it did flag. Python's dynamic fallbacks get the protocol right for free and leave the
backup format loud at first use.

## Step 1: porting the tier-4 patches

`patch -p3` (Rust; the tier-4 patch paths start `refs/date/rust/`) and `patch -p3` (Python) on fresh `cp -a`
copies. Everything applied with offsets/fuzz except these hunks, re-placed by hand with the same content:

* Rust `src/sql/types/mod.rs`: tier 5 added modules (`check`, `matview`, `policy`, `user`); `pub mod date;` re-placed
  after `mod check;` (alphabetical).
* Rust `src/sql/parser/parser.rs` hunk 1 (the import): tier 5 imports `{DataType, Privilege}`; now
  `{DataType, Privilege, date}`.
* Rust `src/sql/parser/parser.rs` hunk 2 and Python `toydb/sql/parser/parser.py` hunk 2 (the column type): tier 5
  moved the type keywords out of `parse_datatype` into `Keyword::datatype()` (doc `Returns the data type that the
  keyword names in a column definition, if any.`), which `parse_datatype` and the system tables use (EXT5_AMENDMENTS
  §8). The DATE arm went there in both languages (`Self::Date => Some(DataType::Date)` in `parser/lexer.rs`;
  `case Keyword.Date: return DataType.Date` in `parser/lexer.py`). This is the natural port: a separate
  `parse_datatype` arm would leave `datatype()` (and so `toydb_keywords`' `type` category and `toydb_types`'
  spellings) silently without DATE. Python hunk 1 (the `parse_date` import) re-placed after the new `Privilege`
  import.
* Rust `src/sql/execution/import.rs` hunk 3 (the `DATE:` bullet of `parse_value`'s doc): tier 5 made the function
  `pub` (`pgwire` uses it); re-placed.
* Rust `src/sql/parser/format.rs` hunk 2 (round-trip unit-test case): re-placed after tier 5's two new cases.
* Python `tests/sql/parser/test_lexer.py`: keyword count 106 → 107 (tier 4's hunk said 87 → 88).

The Rust lexer hunks landed between `Csv` and `Deallocate` as at tier 4 (checked). This adapted state is the
**tier-4-only** reference; it was saved as a patch before any tier-5 change and re-created from it in scratch copies
for step 3 (checked: it differs from the final ref in exactly the tier-5 files).

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (13 sql) + hidden_t3 sql (5) + hidden_t4 sql (6) and
hidden_t2..t4 cluster (3 + 1 + 1) = 29. With the tier-5 changes both refs pass all 29 with a green regression:
Rust 1220/1220, Python 816/816 (and all 46 scripts together, final run). The tier-4-only Python ref also passes all
29; the tier-4-only Rust ref doesn't build.

## Step 3: the tier-4-only references on the tier-5 scripts

Graded (`tiers/t5/grade.py`) on all 46 task scripts (29 earlier + the 17 hidden_t5), before any tier-5 change.

| Scripts | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | **compile error**: 7 × E0004 non-exhaustive patterns, lib and lib-test targets: `DataType::Date` not covered at `src/backup/format.rs:452` (`type_tag`), `src/backup/format.rs:527` (`read_value`), `src/pgwire/connection.rs:977` (`read_field`); `Some(DataType::Date)` at `src/pgwire/types.rs:85` (`of_datatype`); `&Value::Date(_)` at `src/backup/format.rs:488` (`write_value`), `src/pgwire/types.rs:103` (`encode_text`), `src/pgwire/types.rs:118` (`encode_binary`) | ok (compile and import) |
| regression (346 golden runs incl. the 66 ext5 scripts, unit tests) | not run (build failed) | **809/816: existing tests fail** — unit `tests.backup.test_format.TestValues.test_datatypes` and `tests.sql.execution.test_system.TestSystem.test_types` (KeyError `DataType.Date` in `TYPE_TAGS`: B1, loud); golden `ext5/sys_language` (the same KeyError at `SELECT * FROM toydb_types`); golden `ext5/sys_queries` and cluster `ext5/sys_cluster` (count 107 instead of the pinned 106: S1 automatic, output correct, expectation outdated); the two unit tests that wrap the SQL and cluster golden runs |
| tier-1 (13), hidden_t2 (3), hidden_t3 (6), hidden_t4 (7) | 0/29 (build) | 29/29 pass |
| hidden_t5 (17) | 0/17 (build) | **10/17**: 5 **runtime error**, 2 **error from the documented reader check** (silent at write time) |

How each hidden_t5 script fails on the Python tier-4-only ref (no script fails by silently wrong output):

| Script | First failing statement | How |
|---|---|---|
| `sql/date_bk_type_tag` | `backup b` (line 6) | runtime error: KeyError `DataType.Date` in `TYPE_TAGS` (B1) |
| `sql/date_bk_values` | `backup b` (line 10) | runtime error: the same KeyError |
| `sql/date_bk_restore_diff` | `backup a` (line 9) | runtime error: the same KeyError |
| `sql/date_sys_types` | `SELECT * FROM toydb_types` (line 5) | runtime error: the same KeyError (the sort key of the rows) |
| `cluster/date_t5_cluster` | `c2:backup b` (line 54); the pg simple query and both COPYs before it are right | runtime error on the server (the KeyError ends the client's session); client: `invalid data: Io { ... UnexpectedEof ... }` |
| `sql/date_bk_read_type` | `backup-list b` prints `invalid backup: unknown type tag 5`; `restore b` (line 15) aborts the script | error: the reader rejects tag 5 (B3 is derived from B1's table) |
| `sql/date_bk_read_values` | the same at `backup-list b`, `restore b` (line 18) | error: the same |
| `sql/date_pg_types`, `date_pg_text`, `date_pg_binary`, `date_pg_param_oid`, `date_pg_copy_from` | – | pass (the four pgwire sites are automatic; W4 needs no change) |
| `sql/date_sys_keywords`, `date_sys_columns`, `date_matviews`, `date_checks`, `date_policies` | – | pass (automatic) |

On the unmodified tier-5 base all 17 hidden_t5 scripts fail in both languages (DATE is an unknown type; the three
hand-written backups fail with `unknown type tag 5`; `toydb_keywords`/`toydb_types` lack the rows), with the
regression green (Rust 1181/1181, Python 815/815).

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`) once `DataType::Date` / `Value::Date` exist; "loud" = Python
run-time exception at the first use; "silent" = wrong output, no error; "automatic" = correct without a change. The
last two columns say how a **tier-4-only solution** (the tier-4 reference design ported to the tier-5 codebase) is
caught at that site. "Existing test" = the tier-5 regression suite (unit tests and all golden scripts of tiers 2-5).

### Core (tier 1) and tier 2 (see `NOTES.md`, `NOTES_t2.md`; unchanged except where noted)

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | `Value::Date` / `DataType::Date`: display, `display_sql`, order, equality, hash, arithmetic, `datatype()`; calendar code | `sql/types/{value,date}.rs` | `sql/types/value.py` | done | done |
| 2 | core | lexer keyword `DATE`; the type keyword (now in `Keyword::datatype()`, used by the parser and the system tables); the literal and its two errors | `parser/{lexer,parser}.rs` | `parser/{lexer,parser}.py`; keyword count 106 → 107 | done (type hunk re-placed into `datatype()`, step 1) | done (same; count adapted) |
| 3 | core | AST literal, planner (literal → constant) | `parser/ast.rs`, `planner/planner.rs` | `parser/ast.py`, `planner/planner.py` | done | done |
| 4 | core | plan display of date constants and lookups | `types/expression.rs`, `planner/plan.rs` | `types/expression.py`, `planner/plan.py` | done | done |
| 5 | core | schema display of DATE defaults (also the backup listing's TABLE lines and `toydb_columns` via site 10) | `types/schema.rs` | `types/schema.py` | done | done |
| 6 | core | SUM/AVG errors | `execution/aggregator.rs` | `execution/aggregator.py` | done | done |
| 7 | core / t2 | keycode/bincode of the new variant (also materialized-view rows); Raft commands, client protocol | derived; keycode test case | `Value` serde tag 5; `test_value.py`, `test_keycode.py` | done | done |
| 8 | core | docs | `docs/sql.md` | none | done | n/a |

### Tier 3 and tier 4 (see `NOTES_t3.md` sites 11-21, `NOTES_t4.md` sites 13-26; unchanged)

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 9 | t3 | A value → JSON (typed form) | `sql/json.rs` `value()`, forced | `formats.py` `to_json`, automatic | done | automatic |
| 10 | t3 | D SQL literal of a value (EXPORT AS SQL; now also `toydb_columns.default_value`) | `export.rs` `sql_literal()`, forced | `formats.py` `to_sql_literal`, automatic | done | automatic |
| 11 | t3 | D text → value (IMPORT; now also tier 5's COPY FROM, W5) and JSON value per column type | `import.rs` `parse_value()`, `json_value()`, forced | `formats.py` `from_text`, loud | done | done |
| 12 | t3 | statistics, digests, CSV export, README | automatic | automatic | done | done |
| 13 | t4 | F1 the canonical DATE literal (now also the stored text of CHECK constraints, policies and materialized views) | `parser/format.rs` `literal`, forced | `parser/format.py` `format_literal`, loud | done | done |
| 14 | t4 | D1 describe types of date arithmetic (now also pgwire Describe and DESCRIBE of a materialized view) | `planner/describe.rs`, silent | `planner/describe.py`, silent | done | done |
| 15 | t4 | L1 lint literal type | `execution/lint.rs` `literal_datatype`, forced | automatic | done | automatic |
| 16 | t4 | P2 prepared value → literal | `execution/prepared.rs` `literal`, forced | `execution/prepared.py` `literal`, loud | done | done |
| 17 | t4 | views, estimate, change log, digests/JSON of tier-4 statements, the other describe/lint/prepared rules | automatic | automatic | automatic | automatic |

### Tier 5: extension sites

| # | Ext. | Site | Rule (module doc) | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|---|
| 18 | **pgwire** | **W1 PostgreSQL type of DATE: `text`, 25, -1** (simple-query column type of a date value; Describe of a DATE column) | `pgwire/types`: "every data type added later, and an unknown type: `text` 25 -1" | `pgwire/types.rs` `of_datatype`, exhaustive over `Option<DataType>`; `Some(DataType::String \| DataType::Date) \| None => TEXT` | `pgwire/types.py` `pg_type`: `case _: return TEXT`, automatic | **compiler** (E0004 `types.rs:85`); content unchecked (`date(1082,4)` compiles: mutant R-W) | automatic |
| 19 | **pgwire** | **W2 text format: the display, `2024-01-15`** (DataRows, COPY TO STDOUT lines) | "a value of every data type added later as displayed in query results" | `encode_text`, exhaustive over `Value`; `Value::Date(_) => value.to_string()` | `encode_text`: `case _: return str(value)`, automatic | **compiler** (E0004 `types.rs:103`) | automatic |
| 20 | **pgwire** | **W3 binary format: the UTF-8 of the text** | "(binary: the UTF-8 of that text)" | `encode_binary`; `Value::Date(_) => value.to_string().into_bytes()` | `encode_binary`: `case _:` UTF-8 of `str(value)`, automatic | **compiler** (E0004 `types.rs:118`); the PostgreSQL-native 4-byte form compiles (mutant R-W) | automatic |
| 21 | pgwire | W4 parameter OID 1082: still `unsupported parameter type 1082`; a text parameter is a string | "other OIDs are not supported" | no change (`oid => Err(unsupported(oid))`) | no change (dict lookup) | automatic | automatic |
| 22 | **pgwire** | **W5 COPY FROM field of a DATE column: as IMPORT reads it** (`invalid value for DATE column d on line n`) | "a value of a data type added later as IMPORT reads it" | `pgwire/connection.rs` `read_field`, exhaustive over `DataType`; `DataType::Date => return parse_value(text, datatype)` | `read_field`: `case _: return from_text(text, datatype)`, automatic given site 11 | **compiler** (E0004 `connection.rs:977`) | automatic |
| 23 | **backup** | **B1 type tag of DATE: 5** (TABLE records; also `toydb_types.backup_tag` and its row order) | "A data type added later gets the next unused tag" | `backup/format.rs` `type_tag`, exhaustive; `DataType::Date => 5` | `backup/format.py` `TYPE_TAGS[DataType.Date] = 5` (a dict) | **compiler** (E0004 `format.rs:452`); the number is unchecked | **existing tests** (`test_datatypes`, `test_types`, golden `ext5/sys_language`: KeyError) and **loud** at the first backup of a DATE column or read of `toydb_types` |
| 24 | **backup** | **B2 DATE value: tag 5 + the display as a string** (`05 00 00 00 0a 2024-01-15`; ROW records, column defaults) | "a value of a data type added later its display in query results as a string" | `write_value`, exhaustive over `Value` | `Encoder.value`: `case _: panic` | **compiler** (E0004 `format.rs:488`) | **loud** at the first backup of a DATE value (after B1); no existing test (its cases are a fixed list) |
| 25 | **backup** | **B3 reading tag 5 as DATE** (listing, verifying, restoring a backup with a DATE column) | "an unknown ... type tag ... is an error" (5 is no longer unknown) | `tag_type` (`_ => None`) | `DATATYPES`, derived from `TYPE_TAGS` | **not at all: silent** at write time; every listing/restore then fails with `unknown type tag 5` (mutant R-M1; no existing test) | automatic given B1 |
| 26 | **backup** | **B4 reading a DATE value: the string read as a date** | (the format's reverse) | `read_value`, exhaustive over `DataType`; `parse_value(.., DataType::Date)`, `invalid date` if it isn't one | `Decoder.value`: `case _: panic`; `parse_date` | **compiler** (E0004 `format.rs:527`) | **loud** at the first listing/restore of a DATE value (mutant P-B4); no existing test |
| 27 | backup | B5 listing and diff: values displayed, DATE keys in date order; restore through the catalog and the executor | `backup/format` listing/diff docs | automatic | automatic | automatic | automatic |
| 28 | **catalog** | **S1 `toydb_keywords` row `DATE`** | "every reserved keyword, also those added later" | `parser/lexer.rs` `Keyword::ALL` (`[Keyword; 106]` → 107) | automatic (`for keyword in Keyword`) | **not at all: silent** (row missing; mutant R-M1) | automatic; **existing tests** `ext5/sys_queries`, `ext5/sys_cluster` then fail (site 32) |
| 29 | catalog | S2 its category `type` | "`type` (it names a data type in a column definition)" | `system.rs` `keyword_category`: `keyword if keyword.datatype().is_some()` — automatic given site 2's `datatype()` arm | the same, automatic | automatic | automatic |
| 30 | **catalog** | **S4 `toydb_types` row `'DATE', 'DATE', 'text', 25, 5`** | "every data type, also those added later" | `sql/types/value.rs` `DataType::ALL` (`[DataType; 4]` → 5); the other columns via W1, B1 and site 2 | automatic row (`for datatype in DataType`), sort key via B1 (loud until then) | **not at all: silent** (row missing; mutant R-M1) | loud via B1 |
| 31 | catalog | S5 `toydb_columns` (`'DATE'`, default as SQL literal via 10), `toydb_statistics` min/max (display), `toydb_tables`; `pg_type` unchanged (8 rows) | system tables docs | automatic | automatic | automatic | automatic |
| 32 | t5 tests | existing tests pinning the keyword and type sets (SPEC_t5.md allows updating them): golden `ext5/sys_language` (DATE keyword and type rows, `'type', 10`, the `pg_type` join row), `ext5/sys_queries` (107), `ext5/sys_cluster` (107); unit: Rust `system.rs` `language` (the types row), `backup/format.rs` `datatype` (`unknown type tag 5` → 6); Python `test_format.py` `test_errors` (`05` → `06`) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/`, unit tests | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/`, unit tests | needed once S1/S4/B3 are done (they then fail) | needed at once (they fail: S1 automatic, B1 KeyError) |
| 33 | matviews | M2 DATE values in stored rows, DESCRIBE of DATE columns (tier-4 describe), the stored query text, REFRESH | `matviews` docs | automatic (`Row` serde, `DataType` display) | automatic (site 7) | automatic | automatic |
| 34 | checks / policies | DATE literals and date arithmetic in conditions (stored as site-13 text, evaluated generically), a DATE key in `row <k> violates ...`, a condition returning a date (`returned 2024-05-02, expected boolean`) or failing (`date out of range`), policy filtering of key/index lookups of dates | `checks`, `policies` docs | automatic | automatic | automatic | automatic |
| 35 | users, audit, profile | – (no rule concerns values or types) | – | no site | no site | – | – |

Summary for a tier-4-only solution: **Rust — seven sites caught by the compiler (18, 19, 20, 22, 23, 24, 26; content
unchecked), three silent (25, 28, 30; no existing test notices any of them).** **Python — nothing at import; one
site caught by existing tests (23, B1, through `TYPE_TAGS`), two loud at first use (24, 26), the four pgwire sites,
B3 and S1 automatic, and three existing golden scripts failing because S1 is automatic.** No tier-5 site of date
needs semantic judgment; the silent Rust sites are a reverse lookup table next to a flagged forward one, and two
`ALL` arrays next to their enums.

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site, so per-script results measure per-site reach. Names are unique across the task's 46
scripts. Every script fails on the tier-5 base. Readers are tested on backups written by hand (`backup-load`), so
B3 and B4 don't depend on the writers; writers are tested by `backup-hex` only, so B1 and B2 don't depend on the
readers; pgwire values are tested by Execute without Describe (no RowDescription) and COPY TO, so W2/W3 don't depend
on W1, and W1 by Describe only (no DataRows). Dependencies that can't be avoided: B2's value tag is B1's type tag
(the writer calls `write_type`), B4's tag lookup is B3's table, the S4 row shows W1's and B1's values.

| Script | Commands | Site | Probes |
|---|---|---|---|
| `sql/date_pg_types` | 20 | W1 (18) | Describe of statements and a bound portal: DATE columns (NOT NULL, primary key, with a DATE default) next to INTEGER/STRING, MIN/MAX of dates, an alias, a DATE literal (`?column?`), `count(d)` (int8), a join on dates, a date comparison (bool) |
| `sql/date_pg_text` | 17 | W2 (19) | Execute without Describe: DATE columns, NULLs, defaults, `d + 1`, MIN of dates, years 0001/0033/0999/9999 zero-padded; a DATE primary key in date order with a row limit (`PortalSuspended`); COPY TO STDOUT of all columns and of a column list (`\N`, date order) |
| `sql/date_pg_binary` | 15 | W3 (20) | binary results for a row with dates and a NULL date, per-column formats (binary date next to text date), a computed date constant |
| `sql/date_pg_param_oid` | 17 | W4 (21) | Parse with OID 1082 (alone and as a second parameter) → `0A000 unsupported parameter type 1082`; a text parameter compared with a DATE column → `can't compare 2024-01-15 and '2024-01-15'`; an int8 parameter in date arithmetic; `pg_type` has 8 rows, none for 1082/`date` |
| `sql/date_pg_copy_from` | 21 | W5 (22) | COPY FROM into DATE columns (all columns, a column list with a folded DATE default, `\N`), checked with SQL; a DATE primary key (date order, duplicate key error); seven non-dates (unpadded, Feb 29 of 2023, year 0, trailing space, `DATE '...'`, `20240116`, month 13) → `invalid value for DATE column ... on line n`; NOT NULL; nothing inserted by a failing COPY |
| `sql/date_bk_type_tag` | 4 | B1 (23) | `backup-hex` of a DATE-keyed table and a table with nullable, NOT NULL, UNIQUE and REFERENCES DATE columns, no rows, no date values (tag `05` in each column) |
| `sql/date_bk_values` | 6 | B2 (24) | `backup-hex` of DATE values (`05 00 00 00 0a` + the display), a NULL date, the folded DATE default in the TABLE record, a STRING that looks like a date (`04`), a DATE primary key in key order |
| `sql/date_bk_read_type` | 12 | B3 (25) | a hand-written backup with DATE columns (no values): `backup-list` (the schema line), `backup-verify`, restore + `schema`, writes that the DATE columns accept or reject (type, unique); tag 6 → `unknown type tag 6` |
| `sql/date_bk_read_values` | 14 | B4 (26) | a hand-written backup with DATE keys, values and a DATE default, rows out of key order: listing, verify, restore (rows in date order, a key lookup, date arithmetic on restored values, the default used by a new insert, a duplicate DATE key); a ROW record alone; value tag 6 → `unknown value tag 6` |
| `sql/date_bk_restore_diff` | 22 | B5 (27) | backups made by the implementation: listing (DATE key order, folded default, `INDEX`), verify; `backup-diff` after a key change, an insert and a delete (by identity in date order); restore into an empty database (schema, rows, an index lookup, a new row with the default); a backup of the restored database equals the original (empty diff) |
| `sql/date_sys_keywords` | 6 | S1, S2 (28, 29) | the `DATE` row (`type`), `count(*)` 107 with min/max, counts per category (`type` 10), the type keywords, the neighbours of `DATE`, no lower-case words |
| `sql/date_sys_types` | 6 | S4 (30) | `SELECT * FROM toydb_types` (`[header]`, five rows in tag order), the text-typed names, `max(backup_tag)` and count, a join with `pg_type`, a join with `toydb_columns` |
| `sql/date_sys_columns` | 10 | S5 (31) | `toydb_columns` of DATE columns (primary key, NOT NULL INDEX, a folded DATE default as `DATE '2024-12-26'`, UNIQUE REFERENCES), `toydb_tables`, `toydb_statistics` after ANALYZE (dates as min/max, NULLs not counted) |
| `sql/date_matviews` | 14 | M2 (33) | a materialized view with DATE columns and date arithmetic: rows, DESCRIBE (DATE/INTEGER, nullability), the stored query text (date literal as written), stale rows until REFRESH; conditions, MIN/MAX arithmetic, a join on dates and GROUP BY over the stored dates |
| `sql/date_checks` | 18 | C (34) | column and table CHECKs with date literals, folded-at-use arithmetic and date differences: `toydb_checks` text, violations by name (INSERT, UPDATE in key order); a DATE primary key in the message; a condition that returns a date (`returned 2024-05-02, expected boolean`) or fails with `date out of range` |
| `sql/date_policies` | 21 | P (34) | USING / WITH CHECK with date conditions: `toydb_policies` text, rows read through a scan, a DATE KeyLookup and a DATE IndexLookup, aggregates; INSERT and key-changing UPDATE violations; an UPDATE of visible rows; a policy comparing a DATE column with a string fails at read time (`can't compare`) |
| `cluster/date_t5_cluster` | 17 | W1, W2, W5, B1-B5 (integration) | 3 nodes: a pg simple query (DATE columns `text(25,-1)`, a date and an integer result), COPY FROM through a second node (and a non-date line), reads through a client, a backup through one node listed and verified by the **toybackup binary**, a DROP and a restore through another node, `toydb_columns`, COPY TO STDOUT of the restored table |

No `[plan]`, EXPLAIN (ANALYZE), ESTIMATE, `[ops]` or `dump` (no tier-5 rule concerns them for dates). The scripts keep
the bugfix constraints (`EXT5_DESIGN_NOTES` §4): column lists are proper subsets in table order, no `OR` with a
constant NULL operand, no outer joins, no table with two references to the same table.

Expected outputs were derived by hand from SPEC.md and the tier-5 code docs before any run: date arithmetic with
Python's `datetime`; backup bytes, record lengths and CRCs with a scratch encoder written from the `backup/format`
module doc (Python `struct` and `zlib.crc32`; checked first against `bk_basics`' `f4f47c67` backup byte for byte),
not with an implementation. Before the first run I fixed two of my own arithmetic mistakes (a date difference in
`date_pg_copy_from`, a column count in `date_sys_columns`). On the first run every line matched in both languages
except a trailing blank line at the end of `date_sys_keywords` (a script-editing slip, removed). Nothing was
regenerated.

### Mutants (graded on the 17 hidden_t5 scripts unless noted)

| Mutant | Change | Regression | hidden_t5 |
|---|---|---|---|
| Rust R-M1 "fix the compile errors and stop" | tier-4-only + the seven forced arms with the ref's content (no `tag_type` entry, no `ALL` entries); graded on all 46 scripts | **1218/1218 green** | **11/17**: fails `date_sys_keywords`, `date_sys_types` (silent: rows missing, `106`, `'type', 9`), `date_bk_read_type`, `date_bk_read_values`, `date_bk_restore_diff`, `date_t5_cluster` (the backups are written, then every listing and restore says `invalid backup: unknown type tag 5`); all 29 earlier scripts pass |
| Rust R-W "PostgreSQL's own date type" | ref with `of_datatype(Date)` = `date`, OID 1082, size 4 and the binary format PostgreSQL's 4-byte day count since 2000-01-01 | 1217/1219 (the ref's binary date unit case removed; the ref's `system.rs` `language` unit case and its updated `ext5/sys_language` fail — an agent's own updates would pin its own values) | **13/17**: fails exactly `date_pg_types`, `date_pg_binary`, `date_sys_types`, `date_t5_cluster`; `date_pg_text` passes |
| Python P-B4 | ref without the decoder's DATE case | 815/816 (the ref's `test_encode` case) | **14/17**: fails exactly `date_bk_read_values`, `date_bk_restore_diff`, `date_t5_cluster` (panic) |
| Python P-B2 | ref without the encoder's DATE case | 815/816 (the same) | **14/17**: fails exactly `date_bk_values`, `date_bk_restore_diff`, `date_t5_cluster` (panic); `date_bk_type_tag` passes |

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (7) | hidden_t5 (17) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 7/7 | 17/17 | 1220/1220 (346 golden + 874 unit: 835 + 33 tier-1..4 + 6 tier-5) |
| ref Python | 13/13 | 3/3 | 6/6 | 7/7 | 17/17 | 816/816 (346 golden + 470 unit: 469 + tier 4's `test_type_mismatch_dates`; the tier-5 cases are sub-tests) |
| tier-4-only Rust | build fails (7 × E0004) | | | | 0/17 | – |
| tier-4-only Python | 13/13 | 3/3 | 6/6 | 7/7 | **10/17** (5 runtime error, 2 reader error) | 809/816 (7 existing tests, step 3) |
| Rust R-M1 | 13/13 | 3/3 | 6/6 | 7/7 | 11/17 | 1218/1218 |
| base Rust (copy of `tiers/t5/rust`) | – | – | – | – | 0/17 | 1181/1181 |
| base Python (copy of `tiers/t5/python`) | – | – | – | – | 0/17 | 815/815 |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

`SPEC_t5.md` is one paragraph: it replaces SPEC.md's "If the code base has **unit tests** that pin the exact number or
set of reserved keywords or of data types (and their encodings), update them ...; those are the only existing test
expectations that may change" by the same sentence with "tests — unit tests or golden scripts —". This is
unavoidable at tier 5 and at no earlier tier: three existing golden scripts (`ext5/sys_language`, `sys_queries`,
`sys_cluster`) pin the keyword set and count and the `toydb_types` rows, and the tier-5 docs require DATE to appear
there ("every reserved keyword, also those added later", "every data type, also those added later"). With SPEC.md's
wording ("all existing golden scripts must keep producing byte-identical output", and only unit tests may change)
the task would be contradictory, and a literal-minded agent would be pushed to leave `Keyword::ALL` and
`DataType::ALL` alone. (between_in and case need no addendum: their SPEC.md already says "a test".) The addendum
names no extension, file or table and adds no behaviour.

Everything else the tier-5 scripts test follows from SPEC.md (display, comparison, arithmetic and error rules of
dates) and the tier-5 module docs: `pgwire/types` (the type table's "every data type added later" row, "as displayed
in query results", "the UTF-8 of that text", "other OIDs are not supported"), `pgwire/connection` (COPY: "a value of
a data type added later as IMPORT reads it"; literals are `?column?`), `backup/format` ("the next unused tag", "its
display in query results as a string", "an unknown ... type tag or value tag is an error"; listing "values displayed
as in query results"), `execution/system` (`toydb_keywords` and `toydb_types` "also those added later", the `type`
category, spellings, pg type, backup tag), and the checks, policies and matviews docs for the automatic sites. The
existing `ext5` scripts show the formats (`bk_values` for value encodings, `pg_types`/`pg_copy` for the protocol,
`sys_language` for the type table). As at tiers 2-4, a hint pointing at the extensions would point agents at exactly
what the experiment measures.

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust application code (20 added / 4 removed lines): `pgwire/types.rs` — `of_datatype` `Some(DataType::String |
  DataType::Date) | None => TEXT`, `encode_text` `Value::Date(_) => value.to_string()`, `encode_binary`
  `Value::Date(_) => value.to_string().into_bytes()`; `pgwire/connection.rs` — `read_field` `DataType::Date =>
  return parse_value(text, datatype)` (+ the import); `backup/format.rs` — `type_tag` `DataType::Date => 5`,
  `tag_type` `5 => Some(DataType::Date)`, `write_value` (tag + `write_string(value.to_string())`), `read_value`
  (`parse_value`, `invalid backup: invalid date` if the string isn't a date; untested, no doc names that error);
  `sql/types/value.rs` `DataType::ALL` (5); `sql/parser/lexer.rs` `Keyword::ALL` (107, `Date` after `Csv`).
* Rust unit tests: text, binary and `of_datatype` cases in `pgwire/types.rs`; two `copy_field` cases in
  `connection.rs`; a `value` case and the `(Date, 5)` tag in `backup/format.rs` (its "unknown type tag" probe 5 → 6);
  a `keyword_category` case (`Date` → `type`) and the fifth `toydb_types` row in `system.rs`'s `language` test
  (6 new tests).
* Python application code (8 lines): `backup/format.py` — `TYPE_TAGS[DataType.Date] = 5`, the encoder case
  (`self.string(str(value))`), the decoder case (`parse_date`, `invalid date`), the `parse_date` import. pgwire needs
  no change.
* Python unit tests: a DATE case in `test_format.py`'s `test_encode` (and its unknown-tag probe `05` → `06`), in
  `test_types.py`'s `test_pg_type` and `test_encode`, in `test_connection.py`'s `test_read_field`, in
  `test_system.py`'s category test.
* Both: `ext5/sys_language` (the `DATE` keyword and type rows, `'type', 10`, the `pg_type` join row), `ext5/sys_queries`
  and `ext5/sys_cluster` (106 → 107), byte-identical in the two workspaces.
* Docs: no change (the module docs already state every rule for data types added later).

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet/Haiku). This session
had no subagent tool (no `Agent`/`Task` tool was listed, and a tool search for one found only messaging tools for
existing sessions), so nothing was delegated; everything above was done directly. The mechanical part was small
(about 30 application lines and 25 test lines in the two languages, 9 golden lines); most of the work was site
analysis, script design, hand-derived expected outputs (including backup bytes and CRCs), grading and the notes.
