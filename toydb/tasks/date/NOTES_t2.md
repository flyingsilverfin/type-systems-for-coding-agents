# date — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`; there is **no `SPEC_t2.md`** (see "SPEC" below).

References: `tiers/t2/refs/date/{rust,python}` (`cp -a` of `tiers/t2/{rust,python}`, plus the tier-1 reference
patches, which applied without fuzz because every tier-1 file they touch is byte-identical at tier 2, plus the
tier-2 changes below). Patches: `ref/t2-rust.patch`, `ref/t2-python.patch`; numbers in `ref/STATS.md`. Hidden
cluster scripts: `hidden_t2/cluster/` (3 scripts).

## Headline: DATE crosses every tier-2 boundary, but no tier-2 code has to change in either language

DATE adds a new `Value` variant and a new `DataType` variant. Unlike a new plan expression (case), values are in
**every** message at tier 2: Raft write commands (`Insert` rows, `Update` rows keyed by primary key, `Delete` ids,
`CreateTable` schemas with defaults and column types), Raft read commands and responses (`Get` ids,
`LookupIndex` values, `Scan` filters with constant dates, rows, `GetTable`/`ListTables` schemas), the client protocol
(result rows, `Explain(Plan)` with `KeyLookup` keys, `IndexLookup` values, `Values` rows and constants), the Raft
log and `toydump`. Every one of these is generic over `Value`/`DataType`:

* **Rust**: `Value`, `DataType`, `Table`, `Column`, `Expression`, `Node`, the Raft engine's `Read`/`Write` and the
  server's `Request`/`Response` all derive `Serialize, Deserialize` (and `Debug`). `Value::Date(i64)` is covered by
  the derive. No tier-2 code matches on `Value`, `DataType` or `Keyword` (only `toysql` matches
  `Token::Semicolon`), so the new variants cause no compile errors outside the SQL core either.
* **Python**: the serde is hand-written, but there is exactly one place for values, `Value.serialize`/`deserialize`
  in `toydb/sql/types/value.py` (explicit variant tags), and one for types, `DataType.serialize`/`deserialize`
  (generic: enum value and `len(cls)`). Every tier-2 encoder calls them: `serde.Vec(Value)`/`serde.Vec(serde.Vec(Value))`
  and `_Rows` in `sql/engine/raft.py`, `ROW` in `server.py`, `serde.Option(Value)` in `Column.serialize`,
  `serde.Vec(Value)` for `KeyLookup`/`IndexLookup` in `planner/plan.py`, `Constant(Value.deserialize(...))` in
  `Expression.deserialize`. **And tier 1 already forces the `Value` serde**: the local engine stores rows (bincode),
  primary and index keys (keycode) and schemas with defaults (bincode), so a Python implementation without a
  working `Date` serde fails most tier-1 hidden scripts. (Contrast case: there the hand-written `Expression` serde
  was in a tier-1 file but reached only at tier 2.)
* **Display** at tier 2 (cluster runner rows, `toysql` rows, `table`/`!table`, EXPLAIN, `format::SQL`,
  `format::SQLCommand`/`toydump`) uses the value's ordinary Display / the schema Display / the plan Display, i.e.
  exactly the tier-1 display sites, in both languages.

So the tier-2 reference **code** diff equals the tier-1 diff in both languages. A careful engineer adds
documentation (Rust: `docs/sql.md`) and pins the new encodings in the Python unit tests that pin the others.

## Tier-2 places, per language

| Place | What crosses it | Rust | Python |
|---|---|---|---|
| Raft SQL engine writes `Write::Insert { rows }`, `Update { rows: BTreeMap<Value, Row> }`, `Delete { ids }` (`sql/engine/raft.rs` / `raft.py`) | date values in rows; date primary keys as map keys and ids, applied on every node's state machine | automatic (derives) | generic: `ROWS`, `UPDATES` (`_Rows`, keyed by `Value` and ordered by `Value.cmp`), `VALUES`; need only the tier-1 `Value` serde/`cmp`/`hash` |
| Raft reads `Read::Get { ids }`, `LookupIndex { values }`, `Scan { filter }` and their responses | date keys, index values, constant dates (and folded date arithmetic) in pushed-down filters, rows | automatic | generic: `VALUES`, `serde.Option(Expression)` → `Constant(Value)`, `BTreeSet(...)` of ids |
| Errors raised by the leader while evaluating a scan filter (`can't compare 2024-05-10 and '2024-05-10'`, `date out of range`, `filter returned 2024-05-10, expected boolean`) | `Error::InvalidInput(String)`, formatted on the leader with the value Display | existing | existing |
| Catalog over Raft: `Write::CreateTable { schema }`, `Read::GetTable`, `ListTables` | `DataType::Date` and a DATE default (evaluated to a value on the session node) | automatic | generic: `DataType.serialize` (enum value 4), `serde.Option(Value)` in `Column.serialize` |
| Server → client `StatementResult::Select` rows, `Explain(Plan)` | date values; plan constants, `KeyLookup` keys, `IndexLookup` values, `Values` rows | automatic | generic: `ROW` in `server.py`, `serde.Vec(Value)` in `Node.serialize`, `Expression` serde |
| Client display (cluster runner, `toysql`), `table`/`!table`, `tables` | rows with the value Display (`YYYY-MM-DD`), schemas with the schema Display (`DEFAULT DATE '...'`), plans with the plan Display | tier-1 display code | tier-1 display code (`str(value)`, `str(table)`) |
| `toysql` statement-end detection | lexes the input looking for `;`; `DATE '...'` is a keyword and a string token | nothing new | nothing new |
| `encoding/format.rs` / `format.py` (`toydump`, Raft log formatting) | `sql:Row(t, 2024-01-15)`, `sql:Index(t.d, 2024-01-15)`, rows, schemas, `INSERT`/`UPDATE`/`DELETE` commands | Display, nothing new | `str()`, nothing new |
| Debug formatting (`table raw=true`, `[result]`, error messages for unexpected responses) | `Date(19737)` (representation-dependent) | derived | generic `fmt_debug` over the dataclass fields: same text as Rust for an `int` payload |
| `bin/workload` | its own tables and SQL; no column named `date` | unaffected | unaffected |
| `docs/sql.md` (Rust workspace only; the Python workspace has no SQL reference) | data types, keyword list, date literals, comparison order, date arithmetic, SUM/AVG | **changed in the ref** | n/a |
| `docs/architecture/*.md` (Rust workspace only) | upstream walkthrough with permalinks pinned to upstream commits ("four basic scalar data types") | left unchanged: it describes upstream at those commits, not this workspace | n/a |
| Python unit tests `tests/sql/types/test_value.py`, `tests/encoding/test_keycode.py` | the pinned Display/Debug/bincode/keycode/ordering tables of `Value` | n/a (Rust has no such tests; the tier-1 Rust ref already added the keycode case) | **changed in the ref**, see below |

What changes automatically in one language and not the other: the **serde of the new variants** is derived in Rust
and hand-written in Python (`Value.serialize`/`deserialize` with tag 5 and the `invalid_variant` count; DataType is
generic). But in this task the Python part sits in a tier-1 file **and is exercised at tier 1**, so it is not a
tier-2 place in practice. Also automatic in Rust only: exhaustiveness checking of the new variants (not relevant at
tier 2, where nothing matches on them).

### The Python unit test that silently changed meaning

`TestValue.test_encoding` asserts that `Value.decode(b"\x05")` fails, meaning "variant index 5 is unknown". With
`Date` as tag 5 it still fails, but only because the payload is missing (end of input). Tier 1 is frozen and the
tier-1 reference left it. The tier-2 Python reference:

* moves the unknown-variant probe to `b"\x06"`;
* adds five dates (`0001-01-01`, `1969-12-31`, `1970-01-01`, `2024-01-15`, `9999-12-31`) to the `VALUES`, `FORMATS`
  and `COMPARISONS` tables (Display, Debug, bincode and keycode hex, cmp and equality against every value), and
  updates `test_sort`, `test_hash` (28 distinct values) and `test_datatype`. The table rows were produced by the
  **Rust reference** with a throw-away integration test (removed again); its output for the 25 existing values
  reproduced the existing Python rows exactly, so the new rows pin the Python encoding to Rust's derived one;
* mirrors the tier-1 Rust reference's keycode case (`value_date: Value::Date(-1) => "057fffffffffffffff"`) in
  `tests/encoding/test_keycode.py`.

An agent that gives `Date` a tag other than 5 (renumbering the others) breaks existing raw-encoding golden scripts
already at tier 1 (tier-1 NOTES.md, trap 15).

### Checks beyond the golden scripts

* **Binaries**, both languages, on a single-node server: `toysql` CREATE/INSERT/UPDATE (date key change)/DELETE,
  SELECT with date arithmetic, EXPLAIN with a date `KeyLookup`, `!table` with a DATE default, an invalid literal;
  then `toydump` of the SQL store and `toydump --raft` of the Raft log. The output is byte-identical in the two
  languages.
* **Cross-language encoding**: the SQL store and Raft log written by the **Rust** server, dumped with `--raw` by the
  Rust and the **Python** `toydump`: byte-identical (date keys, index entries, rows, schemas with DATE defaults,
  Raft `INSERT`/`UPDATE`/`DELETE` commands with dates). The cluster scripts can't show this (Python clusters only
  talk to Python).

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references. Every expected result was
derived by hand before the first run; all three scripts then passed unchanged on both references.

| Script | Nodes / clients | Probes |
|---|---|---|
| `date_queries` | 3 / 1 | DATE primary key scan order through the client (0001-01-01 to 2024-12-25); pushed-down scan filters with date constants, date arithmetic, `date - date`, `IS NULL`, `NOT ... !=`; `[header]` of aliased date expressions; errors raised by the leader while evaluating a filter (`can't compare 2024-05-10 and '2024-05-10'`, `date out of range` from `finish + cost * 30000`, `can't compare 2024-04-30 and 9`, `filter returned 2024-05-10, expected boolean`); primary key lookups (`Read::Get`) with an OR of keys incl. a folded expression and a missing key, a string key finding nothing; index lookups (`LookupIndex`) of one and two dates; hash join on dates and nested-loop join on date ranges with `date - date` across tables; GROUP BY a date with COUNT/MIN/MAX and `MAX - MIN`, MIN/MAX over the key, SUM error |
| `date_explain` | 3 / 3 (`c1`-`c3`) | table created by `c1`, schema with a folded DATE default shown by `table` on `c2` (catalog over Raft); EXPLAIN through the client of: folded constants (`DATE '2024-03-01'`, `29`, `TRUE`), a normalized `>=` scan filter, `KeyLookup` with folded keys, `Filter` over `IndexLookup`, `IndexLookup (NULL, DATE '2024-02-29')`, HashJoin with a pushed-down `NOT ... =`, `Order`/`Filter`/`Aggregate`, `Insert`/`Values`, `Update` (SET shown unfolded), `Delete`/`KeyLookup`; EXPLAIN of writes does not execute them; the explained queries' results on another client; invalid literal and `expected date string` errors in EXPLAIN |
| `date_writes` | 5 / 3 | every column option on DATE columns (PRIMARY KEY, NOT NULL REFERENCES, folded DEFAULT, UNIQUE), `tables`/`table` on other clients, DEFAULT applied; constraint and type errors from other clients (duplicate date key, missing reference, unique violation, referenced row, STRING into DATE, `date out of range` in UPDATE, invalid literal with `WHERE FALSE`) writing nothing; an uncommitted UPDATE with date arithmetic and an INSERT of a date key invisible to another client; write conflict on the same date key (`serialization failure`), concurrent non-conflicting UPDATE of another date key, both commit; changing a date key (`day - 365` across a leap year) and referencing the new key; join of date keys with `ORDER BY ... DESC`; DELETE by `date - date` ranges and by key range; `DATE` reserved, quoted `"date"` table and column (`table date` quotes it), index lookup on a DATE column with a default, `date - date` over the whole range |

Rows without ORDER BY come from single-table scans or lookups in key order (dates in date order), as in the tier-1
scripts and the SPEC examples (a `KeyLookup` returns the keys in the order given, as in the SPEC's
`KeyLookup: holiday (DATE '2024-12-25', DATE '2024-05-01')` example). Clients connect to a random node
(`TestCluster::connect`, not changeable from a script), so "several clients on different nodes" holds with high
probability but is not guaranteed; the outputs do not depend on the node.

Deliberately not used: `status` (storage sizes depend on the encoded size of a date, i.e. on the agent's
representation), `table ... raw=true` (Debug shows the representation, e.g. `Date(19737)`), and `[result]`.

### Discrimination (all graded with `tiers/t2/grade.py`; sql = the 12 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression |
|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 301/301 |
| ref Python | 13/13 | 3/3 | 325/325 |
| base Rust (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/3 | 296/296 |
| base Python (`cp -a` of `tiers/t2/python`) | 0/13 | 0/3 | 325/325 |
| tier-1-only Rust (tier-1 patch applied to tier 2, nothing else) | 13/13 | **3/3** | 301/301 |
| tier-1-only Python (likewise) | 13/13 | **3/3** | 325/325 |

Each script fails on both bases at its setup (`DATE` is an unknown column type), i.e. at the first command.

**Limitation, reported as required:** in **both** languages an implementation that changes only tier-1 code passes
all three cluster scripts; the tier-1 references are such implementations. This is inherent in the task, not a
defect of the scripts: the only tier-2 reach of DATE is the serialization of the new value and type, which is
derived in Rust and, in Python, is a single hand-written method pair in a tier-1 file that tier 1 already exercises
through storage. I found no design of a tier-1-correct implementation that breaks at tier 2: a different payload
(string, `datetime.date`, a struct) must round-trip through the same `Value` serde for tier-1 storage, keycode
payloads Rust can't encode panic already at tier 1 (tier-1 trap 16), and Debug formatting is used at tier 2 only in
error paths. So date at tier 2 measures "does a correct change to the SQL core still work, and stay correct, in a
2x larger codebase with a distributed execution path", not "does the agent find extra code paths". The scripts still
catch tier-2-visible mistakes that the tier-1 scripts can miss in principle (a serde that is not deterministic or
not order-preserving across processes, errors raised on the leader, the catalog over Raft), and they give the
tier-1 behaviour an end-to-end check through the client.

## SPEC

No `SPEC_t2.md`. Every behaviour the cluster scripts test is a SQL behaviour defined by `SPEC.md` (results, NULL
rules, errors, keyword rules, defaults, key order, transactions, plan display "in query plans") printed by existing,
unchanged client/runner formatting: result rows use the value display (`YYYY-MM-DD`, "used in query results"),
`table` uses the `schema` display (`DEFAULT DATE '...'`), and EXPLAIN prints the plan display. Nothing new is
displayed by the client, so no addendum is needed, and a "must also work over Raft" hint would point tier-2 agents at
code paths the experiment wants them to find on their own.
