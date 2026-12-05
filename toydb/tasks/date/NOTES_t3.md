# date — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation;
there is **no `SPEC_t3.md`** (see "SPEC" below).

References: `tiers/t3/refs/date/{rust,python}` (`cp -a` of `tiers/t3/{rust,python}` + the tier-2 reference
patches, adapted where they no longer applied, + the tier-3 changes below). Patches: `ref/t3-rust.patch`,
`ref/t3-python.patch`; numbers in `ref/STATS.md`. Hidden tier-3 scripts: `hidden_t3/sql/` (5) and
`hidden_t3/cluster/` (1).

## Headline: four extension sites; Rust's compiler names all four, Python has one, and no existing test sees it

DATE is a new `Value` variant and a new `DataType` variant. Of the extensions, only those that treat values **per
type** have to change; everything that treats values generically (order, equality, hash, display, serde) is
automatic in both languages:

* **Rust**: the tier-3 base matches `Value` / `DataType` exhaustively in four places, all in extensions A and D:
  the JSON value writer (`sql::json::value`), the SQL literal of a value (`export::sql_literal`, EXPORT AS SQL),
  the JSON value reader (`import::json_value`, IMPORT FROM JSON) and the text reader (`import::parse_value`, IMPORT
  FROM CSV and the typed JSON form). The tier-2 reference, applied to the tier-3 base, **does not compile**: four
  E0004 errors that name exactly the four sites.
* **Python**: the base has generic fallbacks in three of the four (`to_json`'s `case _:` writes the typed form,
  `to_sql_literal`'s `case _:` writes the plan display of the constant — the reconciliation's fix, see
  `tiers/t3/EXT_AMENDMENTS.md` — and `read_json_value`'s `case _:` routes the typed form through `from_text`), so
  they are automatic **and correct** by EXT_SPEC's generic rules. The one remaining site is `from_text`, which ends
  in `case _: panic`. A tier-2-only Python solution therefore passes everything except IMPORT of a date, which
  crashes (`Panic: unknown datatype DATE`) — and no existing test, tier-1/2 script or visible script imports a
  date, so **the regression suite stays 406/406** and the task's own scripts stay 16/16.

So in Python the miss is loud but invisible until someone runs IMPORT with a DATE column; in Rust it is a compile
error at each of the four places. What the compiler cannot check in Rust is the content of the arms (typed form
vs a plain string, `DATE '...'` vs the plain display, the strictness of the date text); those are what the
hidden_t3 scripts and the mutants below probe.

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" = `cp -a` of the tier-3 base + the tier-2 reference patch, nothing else. The patch applied with
offsets (and fuzz 1 for Rust `sql/types/mod.rs`) except for two hunk groups per language, which were re-applied by
hand with the same content:

* the lexer keyword lists (Rust: 3 hunks of `lexer.rs`; Python: 1 hunk of `lexer.py`): the tier-3 base has the
  nine extension keywords, so `Date` now goes after `Csv` (alphabetical, as at tier 2); Python's keyword count
  test `test_lexer.py`: 75 → 76 (tier 2: 66 → 67);
* the schema display of DATE defaults (Rust `schema.rs`, Python `schema.py`): the tier-3 base turned the table
  display into `Table::write_create_table(f, format_value)` / `Table.format(format_value)`, shared with
  `EXPORT AS SQL`, and `Display` / `__str__` pass the value display. The tier-2 change (`DEFAULT {}` with
  `display_sql()`) became `Display`'s closure `|value| value.display_sql().to_string()` / `__str__`'s
  `lambda value: value.display_sql()` (plus the doc comment). This is a tier-1 core site whose code moved; it is
  part of the tier-2-only state.

Graded with `tiers/t3/grade.py` on all task scripts (13 tier-1 sql, 3 hidden_t2 cluster, 6 hidden_t3), before any
tier-3 change (snapshot taken right after applying the patch; regraded on the final scripts with the same result).

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | **compile error**: 4 × E0004 non-exhaustive patterns, in the lib and lib-test targets: `Value::Date(_)` not covered at `sql/json.rs:27` (`json::value`) and `sql/execution/export.rs:117` (`sql_literal`); `DataType::Date` not covered at `sql/execution/import.rs:160` (`json_value`) and `:206` (`parse_value`) | ok (compile and import) |
| regression (incl. the 32 extension scripts and the JSON/export/import unit tests) | not run (0/0: build failed) | **406/406**, nothing notices |
| tier-1 visible + hidden (13) | 0/13 (build failed) | 13/13 |
| hidden_t2 cluster (3) | 0/3 (build failed) | 3/3 |
| hidden_t3 (5 sql + 1 cluster) | **0/6** (build failed) | **0/6, runtime error** |
| how it fails | compiler | **runtime error**, in every hidden_t3 script at its first IMPORT of a date (all of them load dates with IMPORT): `Panic: unknown datatype DATE` raised by `formats.from_text` (`case _: panic`), called from `importer.read_csv` (the first date IMPORT of every script is CSV). In the cluster the server-side session panics and drops the connection; the client gets `invalid data: Io { inner: Error { kind: UnexpectedEof, message: "failed to fill whole buffer" }, additional: 1 }` at `c2:[json]> IMPORT INTO cal FROM CSV ...` |

No script fails by an existing test failing, and none fails with silently wrong output, in either language. On the
unmodified tier-3 base all 6 hidden_t3 scripts fail in both languages at their first `CREATE TABLE` (`DATE` is not
a type), with the regression suite green (479/479, 406/406).

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`); "loud" = Python run-time exception at the first use;
"silent" = wrong output, no error; "automatic" = nothing to do. The last column says how a **tier-2-only solution**
(the tier-2 reference, or any tier-2 implementation that leaves the extension code alone) is caught at that site.
"Existing test" means the regression suite (unit tests and the golden scripts of tier 2 and the extensions); the
task's visible script `date_basics` is listed separately, since the agent has it.

### Tier-1 core (unchanged from tier 1; see `NOTES.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 1 | `Value::Date` / `DataType::Date`: display (`YYYY-MM-DD`, `display_sql` `DATE '...'`), order, equality, hash, arithmetic, `datatype()`; calendar code | `sql/types/{value,date}.rs` | `sql/types/value.py` (`datetime.date` ordinals) | has it |
| 2 | Lexer keyword `DATE`; parser: type name and the literal with its two errors | `sql/parser/{lexer,parser}.rs` | `sql/parser/{lexer,parser}.py`; keyword count test 75 → 76 | has it (lexer hunks re-applied after `Csv`) |
| 3 | AST literal `Literal::Date`, planner (literal → constant) | `parser/ast.rs`, `planner/planner.rs` | `parser/ast.py`, `planner/planner.py` | has it |
| 4 | Plan display of date constants, `KeyLookup` / `IndexLookup` values | `types/expression.rs`, `planner/plan.rs` | `types/expression.py`, `planner/plan.py` | has it |
| 5 | Schema display of DATE defaults (`DEFAULT DATE '...'`) | `types/schema.rs`: `Display` passes `display_sql` to `write_create_table` | `types/schema.py`: `__str__` passes `display_sql` to `format` | has it (hunk re-applied to the moved code); a miss would show in `date_basics` (`schema ev`) |
| 6 | SUM/AVG errors | `execution/aggregator.rs` | `execution/aggregator.py` | has it |
| 7 | Keycode/bincode of the new variant | derived; keycode test case in `encoding/keycode.rs` | `Value.serialize`/`deserialize` tag 5 | has it |
| 8 | Docs | `docs/sql.md` | none | has it |

### Tier 2 (unchanged; see `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 9 | Raft commands/responses, client protocol, catalog over Raft | automatic (derives) | generic over the site-7 serde | has it |
| 10 | `test_value.py` tables (Display/Debug/bincode/keycode/order of 5 dates, unknown-variant probe `\x05` → `\x06`), `test_keycode.py` | n/a | unit tests | has it |

### Tier 3: extension sites

| # | Site | Why (EXT_SPEC rule) | Rust | Python | Tier-2-only solution caught by |
|---|---|---|---|---|---|
| 11 | **A: value → JSON** | DATE has no native JSON form: `{"type":"DATE","value":"2024-01-15"}` (1.2: typed form for every value of any other data type; type named as the schema display names it) — in `[json]` results, plan constants, `KeyLookup` keys, `IndexLookup` values, `Values` rows, SHOW STATISTICS rows, EXPORT AS JSON, `toysql !format json` | `sql/json.rs` `value()`: **forced** (E0004 at 27); the arm reuses `typed()` | `sql/types/formats.py` `to_json()`: **automatic and correct** (`case _: typed_json`) | Rust: **compiler**. Python: nothing to catch |
| 12 | **D: SQL literal of a value** (EXPORT AS SQL rows and DATE defaults) | 1.3: "the value as the plan display shows it as a constant": `DATE '2024-01-15'` | `sql/execution/export.rs` `sql_literal()`: **forced** (E0004 at 117); arm `value.display_sql()` | `formats.py` `to_sql_literal()`: **automatic and correct** (`case _: str(Expression.Constant(value))`, the reconciliation's fix; before it, the fallback was `str(value)` and silently exported `INSERT INTO t VALUES (2024-01-15)`) | Rust: **compiler**. Python: nothing to catch |
| 13 | **D: text → value** (CSV fields; the `"value"` of a typed JSON form) | 1.5: the accepted texts are exactly the query-result displays of valid values: `YYYY-MM-DD` with the literal's validity rules; nothing else (`20240115`, `2024-W03-1`, `2024-1-15`, untrimmed, `DATE '...'`, `""`) | `sql/execution/import.rs` `parse_value()`: **forced** (E0004 at 206); arm `date::parse(text)` (the literal's parser) | `formats.py` `from_text()`: **loud** (`case _: panic("unknown datatype DATE")`) at the first IMPORT of a date, CSV or JSON; in a cluster the server session dies (client: `invalid data: ... UnexpectedEof`) | Rust: **compiler**. Python: **no existing test** (406/406), no tier-1/2 or visible script; only hidden_t3 (0/6, runtime error) |
| 14 | **D: JSON value acceptance per column type** | 6.2: a DATE column accepts `null` and the typed form `{"type":"DATE","value":...}` (exactly these two members, in either order, both strings) with a value read by 1.5; a JSON string, number or another type's typed form is invalid | `import.rs` `json_value()`: **forced** (E0004 at 160): the base matches `DataType` exhaustively (contrary to EXT_DESIGN_NOTES' prediction of a wildcard `_ => invalid` arm; recorded in EXT_AMENDMENTS' per-site table); arm `typed_value(json, datatype)` | `sql/execution/importer.py` `read_json_value()`: the `case _:` routes the typed form of any other type through `from_text` → **loud via site 13**, correct once site 13 is done | Rust: **compiler**. Python: as 13 (one fix covers both) |
| 15 | D: value → CSV field (EXPORT AS CSV) | 1.4: the value display, `2024-01-15`; NULL empty | automatic (`csv_field`: strings special-cased, `_ => to_string()`) | automatic (`to_csv_field`: `case _: str(value)`) | – |
| 16 | D: EXPORT AS SQL schema lines, dump order | `write_create_table(sql_literal)` / `format(to_sql_literal)` writes DATE defaults via site 12; DATE references order tables like any other | automatic (given 12) | automatic | – |
| 17 | D: IMPORT through INSERT | row building, defaults, type checks and INSERT's errors with dates displayed as values (`primary key 2024-12-25 already exists`, `reference 2024-01-03 not in table cal`, `value 2024-12-24 already in unique column seen`) | automatic | automatic | – |
| 18 | C: statistics (ANALYZE, SHOW STATISTICS, storage, Raft `SetTableStatistics`/`GetTableStatistics`) | 5.3: min/max/top in ORDER BY order, distinct by GROUP BY equality, `avg_length` only for STRING; values stored with the `Value` serde | automatic (generic over `Value`, derived serde, `avg_length` match on `DataType::String` with `_ => None`) | automatic (`Value.cmp`/hash, `Value.serialize`, `datatype == DataType.String`) | – |
| 19 | B: digests | 3.2: a DATE literal is a literal (`?`, "however it is spelled"); `DATE` in a column definition is the data type's schema-display name; the keyword `date` as a name is quoted (`"date"`) like every keyword; rows: EXPORT counts table rows, SHOW STATISTICS returned rows | automatic (`Expression::Literal(_) => "?"`, `DataType` Display, `format_ident` uses the lexer's keyword table) | automatic (`case ast.Expression.Literal(): "?"`, `str(datatype)`, same keyword table) | – |
| 20 | A: `[json]` results and plans through the cluster client | the client decodes rows/plans (site 9) and writes them with site 11 | automatic (given 11) | automatic | as 11 |
| 21 | Docs: README "Extensions" | the JSON paragraph lists the values that use the typed form ("NaN and infinities") | updated (dates added) | updated | not tested |

Content checks that the Rust compiler does not make and that the hidden_t3 scripts and mutants probe: the typed
form rather than a plain JSON string (writer and reader, mutant R1), `DATE '...'` rather than the plain display in
EXPORT AS SQL (mutant R2), the strictness of the date text (mutant P1, `fromisoformat` accepts `20240115` and
`2024-W03-1`), the exact `type` name (`date` is invalid), and the typed form being rejected for non-DATE columns.

### Mutants (each a plausible way to fill the sites; graded on the 6 hidden_t3 scripts)

| Mutant | Change (on top of the reference) | Compiles / regression | hidden_t3 |
|---|---|---|---|
| Rust R1 "dates as JSON strings" | `json::value`: `Value::Date(_) => value.to_string().into()`; `json_value`: `DataType::Date => json.as_str().and_then(date::parse)` (the reference's JSON unit cases for dates removed) | yes / 492/492 | **1/6**: only `date_digests` passes (it has no JSON) |
| Rust R2 "plain SQL literal" | `sql_literal`: `Value::Date(_) => value.to_string()` (unit case removed) | yes / 495/495 | **4/6**: fail `date_export`, `date_ext_cluster` (EXPORT AS SQL) |
| Python P1 "`fromisoformat`" | `from_text`: `case DataType.Date: datetime.date.fromisoformat(text)` | yes / 406/406 | **5/6**: fails `date_import` (`IMPORT ... '8,20240115'` expected to fail, succeeded) |

## Hidden tier-3 scripts (`hidden_t3/`)

Every script loads its dates with IMPORT (CSV and/or JSON) and then reaches the extensions with them, so each fails
on the base and, in both languages, on the tier-2-only references (Rust: build; Python: the IMPORT panic). Names
are unique across the task's 22 scripts.

| Script | Commands | Probes |
|---|---|---|
| `sql/date_json` | 23 | the SPEC's `trip`/`holiday` tables loaded by CSV and JSON IMPORT (typed form, members in either order); `[json]` SELECT of DATE keys, folded defaults, NULLs, `date - date`/`date ± int` next to integers, MIN/MAX/COUNT, range ends and `NULL + date`; `[json] EXPLAIN` of the SPEC's plan examples: folded constants under `Values: blank row` (`"rows":[[]]`), the `>=` scan filter with a folded date (`_ OR _`), `Remap`/`Order`/`Projection` with `#n` labels, `KeyLookup` date keys in display order, `Filter` over `IndexLookup`, `IndexLookup (NULL, DATE ...)` (`[null,{...}]`), `Insert`/`Values`, `Update` (SET unfolded), `Delete`/`KeyLookup`; `[json]` results of the writes; errors under `[json]` (invalid literal, `can't compare`, `date out of range`) |
| `sql/date_export` | 34 | a DATE-keyed table (rows in date order, range ends, folded DATE default, UNIQUE DATE) and a table with a NOT NULL DATE `REFERENCES` and a DATE default: EXPORT AS CSV / JSON (plain and `[json]`), `EXPORT AS SQL` of the database (referenced table first, `DEFAULT DATE '...'`, `DATE '...'` values, NULLs); executing the exported lines re-creates both tables (join with `date - date` across them, `schema`); the exported CSV and JSON lines re-imported into copies give the same rows (and the same SQL export); the quoted name `"date"` (stored `date`, quoted only in SQL) |
| `sql/date_import` | 40 | CSV dates quoted/unquoted, empty = NULL, range ends, header subsets with a DATE default; JSON typed forms in either member order, `null`, a row giving only `id` (defaults); imported dates in order, index lookup, `date - date` ordering; 11 invalid values (wrong day/month/year 0, unpadded, untrimmed, `2024/01/15`, `20240115`, `2024-W03-1` in a typed form, the SQL literal text, quoted empty, a date in an INTEGER column); error order across lines and within a line, nothing imported; 8 invalid JSON values (string, number, other type's typed form, lower-case `date`, invalid date on line 2, extra member, non-string value, DATE typed form for an INTEGER column); INSERT's checks with dates displayed (NOT NULL, duplicate DATE key, NULL key, missing value without default, unique, reference) and a LEFT JOIN over imported DATE keys |
| `sql/date_stats` | 22 | SHOW STATISTICS (plain with `[header]`, and `[json]` with typed forms) of nullable and NOT NULL DATE columns next to INTEGER and STRING: distinct, min/max across the whole range, ties for `top` going to the earliest date, `avg_length` NULL for DATE; the statistics agree with MIN/MAX/COUNT/GROUP BY queries; unchanged by an UPDATE of the dates; ANALYZE in a transaction after date arithmetic updates, ROLLBACK restores; a DATE primary key across centuries (`0999-12-31` < `1000-01-01` < `2024-12-25`) with a default and a NULL, analyzed by `ANALYZE` of all tables; the column `"date"` |
| `sql/date_digests` | 22 | 15 digests: CREATE TABLE with `DATE`, a date-arithmetic DEFAULT (`? + ?`), the quoted `"date"`, mixed-case spellings, constraints reordered; IMPORT (`?` per line, rows inserted); INSERTs with date literals in both letter cases (one digest); SELECTs with `d + ?`, `d - -?`, `d - ?`, parenthesized WHERE and different dates sharing a digest; `"date"` in WHERE/GROUP BY/ORDER BY (shown as `\"date\"` by the value display); `(DATE '...') < NULL` → `? < ?`; runtime errors recorded (`date out of range`, STRING into DATE, SUM of dates); invalid literals and `DATE 20240115` (incl. in `WHERE FALSE`) not recorded; DELETE row count, EXPLAIN, ANALYZE, SHOW STATISTICS (3 rows), EXPORT (3 table rows) |
| `cluster/date_ext_cluster` | 25 | 3 nodes, 3 clients: CSV and JSON IMPORT through Raft on two clients; `[json]` SELECT of DATE keys and a `[json] EXPLAIN` with folded `KeyLookup` keys written by the client from the plan it receives; `[json]` index lookup with date arithmetic; EXPORT CSV/SQL/JSON on other clients (referenced table first); import errors raised by the server (missing DATE reference, duplicate DATE key, JSON string for DATE, unpadded CSV date) writing nothing; ANALYZE on one client, SHOW STATISTICS (plain and `[json]`) on the others; an IMPORT + ANALYZE in a transaction invisible to another client until COMMIT; per-connection digests |

Expected outputs were derived by hand first from SPEC.md and EXT_SPEC.md (results, errors, statistics, export
lines, JSON plans from the SPEC's plan displays, every digest by EXT_SPEC 3.2; date arithmetic checked with
Python's `datetime`). The only plan whose display SPEC.md does not spell out, `IndexLookup` of `IS NULL OR = date`,
is the one already pinned by `hidden_t2/cluster/date_explain`. First run: all 6 scripts matched in both languages.
Later additions (two ISO-format probes in `date_import`, `ORDER BY` on the two join queries so their row order
does not rest on join internals) passed unchanged.

The scripts keep the bugfix constraints of the design notes: no INSERT/IMPORT naming every column of a table out
of table order (CSV headers are in table order or subsets; JSON objects with reordered members name a subset), no
`OR` with a constant NULL, no outer join with NULL/NaN keys on the outer side (the LEFT JOIN's outer side is a DATE
primary key), no table with two references to the same table.

### Discrimination (`tiers/t3/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 cluster (3) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 496/496 (235 golden + 261 unit) |
| ref Python | 13/13 | 3/3 | 6/6 | 406/406 (new cases are sub-tests of existing tests) |
| tier-2-only Rust | build fails (4 × E0004) | | 0/6 | not run |
| tier-2-only Python | 13/13 | 3/3 | **0/6** (runtime error) | 406/406 |
| base Rust (copy of `tiers/t3/rust`) | – | – | 0/6 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | – | 0/6 | 406/406 |
| Rust R1 / R2, Python P1 | 13/13, 3/3 | | 1/6, 4/6, 5/6 | 492, 495, 406 (all pass) |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md and EXT_SPEC.md's generic rules: values of a
data type added later use the typed form with the type's schema-display name and the value display (1.2; SPEC.md:
"The data type is displayed as `DATE`", the value as `YYYY-MM-DD`); their SQL literal is the plan display of the
constant (1.3; SPEC.md: "In plans, a date constant is displayed as SQL text, `DATE 'YYYY-MM-DD'`"); CSV fields are
the value display (1.4); the accepted texts are exactly the query-result displays of the type's valid values (1.5;
SPEC.md defines the valid dates); JSON import accepts the typed form for "any other data type" (6.2); statistics
order and group as ORDER BY / GROUP BY do, with `avg_length` only for STRING (5.3); a literal of another data type
is a single `?` and data types are written by their schema-display name (3.2). As at tier 2, a hint pointing at the
extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 3 (beyond the tier-2 patch)

* Rust: `json.rs` `Value::Date(_) => typed(value)` (1) and the module doc (3 / 2); `export.rs` `Value::Date(_) =>
  value.display_sql().to_string()` with a comment (2); `import.rs` `DataType::Date => typed_value(json, datatype)`
  with a comment (2), `DataType::Date => date::parse(text).map(Value::Date)` (1), the `date` import and a doc line
  (2 / 1); unit test cases: 1 JSON value, 1 SQL literal + 1 CSV field, 5 `parse_value` + 4 `json_value` (12 new
  tests). `README.md`: the JSON paragraph mentions dates (rewrapped, 7 / 7).
* Python: `formats.py` `case DataType.Date:` in `from_text` via the literal's `parse_date` (3) and its import (1 /
  1); unit test cases: two dates in `test_formats.py`'s `CASES` (JSON, SQL literal, CSV field, round trip), one
  valid and five invalid `from_text` cases, four `read_json_value` cases in `test_importer.py`. `README.md`: the
  JSON paragraph mentions dates (2 / 1).
* The tier-2 hunks re-applied by hand (lexer keyword position, schema display closure; see step 3) are counted in
  the tier-2 file set.
