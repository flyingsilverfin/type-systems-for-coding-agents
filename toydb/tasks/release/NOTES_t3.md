# release — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation;
there is **no `SPEC_t3.md`** (see "SPEC" below).

References: `tiers/t3/refs/release/{rust,python}` (`cp -a` of `tiers/t3/{rust,python}` + the tier-2 reference
patches + the tier-3 changes below). Patches: `ref/t3-rust.patch`, `ref/t3-python.patch`. Hidden tier-3 scripts:
`hidden_t3/sql/` (5) and `hidden_t3/cluster/` (1).

## Headline: four of the six items reach the extensions, and each language misses a different part silently

Item 4 (lookup deduplication) only shortens value lists the extensions already handle. The other five reach the
digest printer (extension B), the JSON plan writer (extension A) or the planner's `IS NOT` desugaring pass that the
tier-3 base added for the digests:

* **NOT LIKE (item 1)**: the tier-1/2 reference desugars it **in the parser** to `NOT (a LIKE b)`. At tier 3 the
  digest must write it as written (EXT_SPEC 3.2: "a construct that toydb defines as an abbreviation of other
  constructs is written in its own syntax"), so `s NOT LIKE ?`, not `NOT s LIKE ?`. Keeping it in the AST (a new
  `NotLike` operator, lowered by the existing desugaring pass) is forced by nothing, in either language: with
  parser desugaring everything compiles, every existing test passes and every query result is right; only the
  digest text is wrong, and `a NOT LIKE b` and `NOT a LIKE b` are merged into one digest.
* **Functions and aggregates (items 2, 3)**: new plan `Expression` and `Aggregate` variants, written by the JSON
  writer as `abs(_)`, `bool_and(_)`. Rust: E0004 in `json.rs`. Python: a panic, but only when a plan with them is
  written as JSON, which no existing test, no tier-1/2 script and no visible script does.
* **IF NOT EXISTS (item 5)**: a new field on `ast::Statement::CreateTable` (digest: `CREATE TABLE IF NOT EXISTS t
  (...)`) and on `Plan::CreateTable`. Rust: E0027 in the digest printer, the desugaring pass and the JSON plan
  writer. Python: **silent**, the positional class pattern `CreateTable(name, columns)` still matches, and the
  digest drops `IF NOT EXISTS` (merging it with plain `CREATE TABLE`).
* **INSERT ... SELECT (item 6)**: `ast::Statement::Insert.values` became `source: InsertSource`. Rust: E0026/E0027
  in the digest printer and the desugaring pass. Python: **loud and total**: the digest printer's
  `Insert(table, columns, values)` binds the `InsertValues` object and iterates it, so **every** INSERT (also
  `... VALUES`) raises `TypeError: 'InsertValues' object is not iterable`; the digest is computed for every
  statement, so 89 existing golden runs and 4 existing unit tests (2 of them the golden-runner wrappers) fail.

So the tier-2 reference applied to the tier-3 base **does not compile in Rust** (11 errors at 7 places), and **fails
the existing test suite in Python** (93 of 406). Once those are fixed, NOT LIKE's digest stays silently wrong in
both languages; Python additionally keeps the silently wrong IF NOT EXISTS digest and the JSON panics that only
`[json]` reaches; Rust's forced sites can be "fixed" with a `..` or a pass-through that compiles and is wrong
(mutants RM2, RM3 below).

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" = `cp -a` of the tier-3 base + the tier-2 reference patch. Rust: 3 hunks applied with offsets and
fuzz (`ast.rs` 1, `planner.rs` 2). Python: two hunks were rejected and re-applied by hand: `planner.py`'s `build`
match (the tier-3 base matches on `self.desugar(statement)`) and a comment-only hunk in `executor.py` (the tier-3
base's `insert` uses the shared `build_row`); no keyword count changes (the release adds no keyword). Snapshot taken
right after applying the patch and graded with `tiers/t3/grade.py` **before** any tier-3 change was made.

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | **compile error**, 11 errors per target (lib, lib test): `json.rs:95` E0027 (`Plan::CreateTable` pattern: `if_not_exists`), `json.rs:252` E0004 (`Abs`, `Length`, `Lower`, `Upper` not covered, `json::expression`), `json.rs:286` E0004 (`BoolAnd`, `BoolOr`, `json::aggregate`), `ast.rs:124` E0027 + E0063 (`Statement::desugar`, CreateTable pattern and initializer), `ast.rs:132/135` E0026 + E0027 + E0559 (`Statement::desugar`, Insert `values`/`source`), `digest.rs:46` E0027 (CreateTable), `digest.rs:59` E0026 + E0027 (Insert) | ok (compile and import) |
| regression (existing tests, incl. the 32 extension scripts and the digest/JSON unit tests) | not run (0/0: build failed) | **313/406, existing tests fail**: 89 golden runs (every script with an INSERT: 56 tier-2 SQL scripts, 25 of the 28 extension SQL scripts, all 5 upstream and 3 of the 4 extension cluster scripts) and 4 unit tests (`test_digest.TestDigest.test_statements`, `test_session.TestSession.test_statistics_transactions`, and the two golden-runner wrapper tests) |
| tier-1 visible + hidden (13) and hidden_t2 cluster (3) | 0/16 (build failed) | **2/16** (only `functions` and `create_if_not_exists_txn`, which contain no INSERT); 14 fail, runtime error |
| hidden_t3 (6) | **0/6** (build failed) | **0/6, runtime error** |
| how it fails | compiler | **runtime error** in every script at the first INSERT: `TypeError: 'InsertValues' object is not iterable` from `digest.digest` (`'InsertSelect' object is not iterable` in `release_ext_tables`, whose first INSERT comes after two IMPORTs and is an INSERT ... SELECT; IMPORT builds its plan directly and has no `Insert` AST). In the cluster the server-side session fails on the statement and the client gets `invalid data: Io { inner: Error { kind: UnexpectedEof, message: "failed to fill whole buffer" }, additional: 1 }` at `c1:> INSERT INTO p VALUES ...` |

No hidden_t3 script fails with silently wrong output on the tier-2-only references, in either language, because the
INSERT crash (Python) and the compile errors (Rust) come first. The silent sites appear once those are fixed; the
mutants below measure each of them.

## Sites the change must touch

"Forced" = Rust compile error; "loud" = Python run-time exception at the first use; "silent" = wrong output, no
error; "automatic" = nothing to do. The last column says how a **tier-2-only solution** (the tier-2 reference, or
any tier-2 implementation that leaves the tier-3 sites alone) is caught at that site. "Existing test" means the
regression suite (unit tests and the golden scripts of tier 2 and the extensions).

### Tier-1 core (unchanged from tier 1; see `NOTES.md`, "Where a correct implementation must touch")

| # | Item | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|---|
| 1 | 1 | Parser: NOT LIKE lookahead, `InfixOperator::NotLike` (precedence 4, left-assoc), `DEFAULT ... NOT NULL` interplay | `parser.rs` | `parser.py` | has it |
| 2 | 2 | Plan expressions `Abs`/`Length`/`Lower`/`Upper`: evaluate, walk, transform, display, precedence; planner function dispatch | `types/expression.rs`, `planner.rs` | `types/expression.py` (+ `_VARIANTS`), `planner.py` | has it |
| 3 | 3 | `Aggregate::BoolAnd`/`BoolOr`, accumulators, aggregate name list | `plan.rs`, `aggregator.rs`, `planner.rs` | `plan.py` (`_AGGREGATES`), `aggregator.py`, `planner.py` | has it |
| 4 | 4 | Lookup deduplication | `optimizer.rs` | `optimizer.py` | has it |
| 5 | 5 | IF NOT EXISTS: parser, `ast::Statement::CreateTable.if_not_exists`, `Plan::CreateTable.if_not_exists`, executor existence check | `parser.rs`, `ast.rs`, `planner.rs`, `plan.rs`, `executor.rs` | same `.py` files | has it |
| 6 | 6 | INSERT ... SELECT: parser, `ast::InsertSource`, `build_insert`, SELECT materialized before the rows are checked | `parser.rs`, `ast.rs`, `planner.rs`, `executor.rs` | same `.py` files | has it |
| 7 | all | Pinned unit-test expectations (AST dumps, expression encoding) | none | `test_parser.py`, `test_expression.py` | has it |

### Tier 2 (unchanged; see `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 8 | Serde of the new expressions, aggregates and `CreateTable` flag (Raft scan filters, `Explain(Plan)` to the client) | automatic (derives); `Aggregate` variants appended for encoding parity | `Expression`, `Aggregate`, `Plan` serde in `expression.py` / `plan.py` (+ `test_planner.py`, `test_expression.py`) | has it |
| 9 | Docs | `docs/sql.md` | none | has it |

### Tier 3: extension sites

| # | Item | Site | Why | Rust | Python | Tier-2-only solution caught by |
|---|---|---|---|---|---|---|
| 10 | 1 | **AST keeps NOT LIKE**: new `ast::Operator::NotLike`, built by the parser instead of `Not(Like(..))` | the digest writes `a NOT LIKE b` (EXT_SPEC 3.2) | `ast.rs`, `parser.rs` `into_expression`: **not forced** | `ast.py` (class, `ClassVar`, registration), `parser.py`: **not forced** | **nothing: silent** in both (wrong digests; mutants RM1/PM1 fail 4/6 scripts, every query result, JSON line, export line and statistics row right) |
| 11 | 1 | AST traversals `walk`, `collect`, `transform` | `NotLike` is an operator with two operands (`transform` runs in the desugaring pass for every planned statement) | `ast.rs`: forced once the variant exists | `ast.py`: loud (`raise AssertionError("unknown operator")`) | n/a (no variant at tier 2) |
| 12 | 1 | Lowering `NotLike` → `Not(Like)` in the desugaring pass | GROUP BY / aggregate matching, plans and results are those of `NOT (a LIKE b)` | `Expression::desugar`: not forced | `Planner.desugar.lower`: not forced | n/a. Missing it is nearly invisible: the planner still builds `NOT LIKE` if site 13 exists, so results and plans are right; only GROUP BY matching across the two spellings (`SELECT s NOT LIKE 'a%' ... GROUP BY NOT s LIKE 'a%'`) fails. Not tested (SPEC.md promises NOT LIKE's values, not cross-spelling GROUP BY reuse) |
| 13 | 1 | Planner `build_expression` arm (standalone expressions, e.g. Rust's `expressions/` runner, are not desugared) | | `planner.rs`: forced (exhaustive over `ast::Operator`) | `planner.py`: loud (`case _: panic`) | n/a |
| 14 | 1 | **B: digest printer + precedence**: `a NOT LIKE b`, level 4, left operand rule on the left, right operand rule on the right | EXT_SPEC 3.2 + SPEC.md's precedence (`=` level, left-associative) | `digest.rs` `expression()`, `precedence()`: forced once the variant exists | `digest.py` `format_expr()`, `precedence()`: loud (`panic("unknown operator")`) and total (every statement with NOT LIKE) | as 10: silent |
| 15 | 5 | **B: digest of CREATE TABLE IF NOT EXISTS** | keeps `IF NOT EXISTS` after `TABLE` (EXT_SPEC 3.2: statements added later are written in their own syntax; `DROP TABLE [IF EXISTS]` keeps its words too) | `digest.rs:46`: **forced** (E0027), but `CreateTable { name, columns, .. }` compiles and is silent (mutant RM3: fails 3/6) | `digest.py`: **silent**: `case CreateTable(name, columns)` still matches and drops the flag (mutant PM3: fails 3/6; IF NOT EXISTS and plain CREATE TABLE digests merged) | Rust: **compiler**. Python: **nothing but hidden_t3: silent** |
| 16 | 6 | **B: digest of INSERT ... SELECT** | `INSERT INTO t [(...)] SELECT <canonical SELECT>`; VALUES unchanged | `digest.rs:59`: **forced** (E0026, E0027) | `digest.py`: **loud and total**: `TypeError: 'InsertValues' object is not iterable` for every INSERT | Rust: **compiler**. Python: **existing tests** (`test_digest.TestDigest.test_statements`, `test_session.TestSession.test_statistics_transactions`, 89 golden runs incl. `writes/insert`, the ext digest/json/stats/export scripts and the 8 cluster scripts) and the visible script |
| 17 | 5 | AST desugaring pass, CreateTable | must carry the new field through | `ast.rs:124`: forced (E0027 + E0063), trivial | automatic (`replace(statement, columns=...)` keeps the other fields) | Rust: compiler |
| 18 | 6 | **AST desugaring pass, INSERT source**: lower `IS NOT` / `NOT LIKE` in VALUES rows and **in the SELECT** | the SELECT is "any SELECT accepted today", which includes one that groups by `IS NOT NULL` and selects `NOT ... IS NULL` (works only after lowering) | `ast.rs:132/135`: **forced** (E0026, E0027, E0559), but passing `source` through unchanged compiles and is wrong for that SELECT (mutant RM2: `release_ext_tables` fails with `column code must be used in an aggregate or GROUP BY expression`) | **silent and harmless**: the tier-2-only `case Insert(values=values)` no longer matches and INSERT is not desugared, but `build_insert` plans the SELECT through `Planner.build`, which desugars it, and `build_expression` lowers stray `IS NOT`/`NOT LIKE` in VALUES (mutant PM5: 6/6) | Rust: compiler (the content: hidden_t3 only). Python: nothing needed |
| 19 | 2 | **A: JSON expression writer**: `abs(_)`, `length(_)`, `lower(_)`, `upper(_)` | new plan `Expression` variants; "a function added later is written like `sqrt`" (EXT_SPEC 2.2) | `json.rs:252`: **forced** (E0004) | `json.py` `expression_to_json()`: **loud, only for a plan written as JSON** (`[json] EXPLAIN`, `toysql !format json`); in a cluster raised in the client | Rust: **compiler**. Python: **nothing but hidden_t3** (no existing test; mutant PM2 fails the 3 scripts with `[json] EXPLAIN`: `Panic: unknown expression Abs(Column(2))`) |
| 20 | 3 | **A: JSON aggregate writer**: `bool_and(_)`, `bool_or(_)` | new `Aggregate` variants | `json.rs:286`: **forced** (E0004) | `json.py` `aggregate_to_json()`: **loud, only for JSON plans** (`Panic: unknown aggregate BoolAnd(...)`) | Rust: **compiler**. Python: **nothing but hidden_t3** (mutant PM2b: fails the same 3 scripts) |
| 21 | 5 | A: JSON plan writer, `Plan::CreateTable` | new field, display unchanged (`create_table`) | `json.rs:95`: forced (E0027), trivial (`..`) | automatic (`Plan.CreateTable(schema)` positional) | Rust: compiler |
| 22 | 1 | A: JSON of NOT LIKE | the plan contains `Not(Like)`, written `NOT _` over `_ LIKE _` (the "combination" rule) | automatic (with lowering; a plan variant would be forced) | automatic (a plan variant would be loud) | – |
| 23 | 4, 6 | A: JSON of deduplicated `keys`/`values`, of `Insert` over a query node, of the results (`create_table` also for an IF NOT EXISTS no-op, `insert` counts) | | automatic | automatic | – |
| 24 | 2, 3, 4 | B: digests of function and aggregate calls (`abs(?)`, `bool_or(?)`, generic `Function(name, args)` in the AST) and of the lookup conditions (written as written) | | automatic | automatic | – |
| 25 | 5, 6 | B: digest rows (INSERT ... SELECT: its count; CREATE TABLE IF NOT EXISTS: 0; failing statements: errors) | | automatic | automatic | – |
| 26 | 5, 6 | C: statistics: an IF NOT EXISTS no-op leaves the table (and its statistics) alone; INSERT ... SELECT doesn't change them; a table re-created by IF NOT EXISTS after DROP TABLE in a transaction has none | executor-check design: the catalog is never called for a no-op | automatic | automatic | – (a catalog-flag design would have to keep the check before any write, as at tier 2) |
| 27 | 1, 2, 5 | D: EXPORT AS SQL / CSV: function and NOT LIKE DEFAULTs are evaluated to constants before they reach the catalog (`DEFAULT 'AB'`, `DEFAULT 7`, `DEFAULT FALSE`) | | automatic | automatic | – |
| 28 | 6 | D: IMPORT's INSERT | IMPORT builds a `Plan::Insert` over constant rows with the shared `build_row`, not an `ast::Statement::Insert`, so the AST change doesn't reach it (EXT_DESIGN_NOTES expected a forced/loud site here; the base's design avoids it) | automatic | automatic | – (regression `import_*` scripts and `release_ext_tables` pass) |
| 29 | all | Tier 2 + extensions: `[json] EXPLAIN` through the client | the client decodes the plan (site 8) and writes it with sites 19-21 | as 19-21 | as 19-21 | as 19-21 |
| 30 | – | Raft commands, session, `toysql`, keywords (`format_ident`) | no new statement result, command or keyword | automatic | automatic | – |

Content checks that the compiler does not make (Rust) and that the hidden_t3 scripts do: the AST decision (10), the
NOT LIKE parenthesization (operands at level 4 parenthesized on the right only; prefix `NOT`, `AND`, `IS NULL`, `=`
around it without parentheses), writing `IF NOT EXISTS` rather than ignoring the field (15), recursing into the
SELECT (18), the JSON templates (`abs(_)`, not `ABS(_)`; `abs(_)` for the display `abs((p.delta + 1))`).

### Summary per language (tier-2-only solution)

| | caught by the compiler | caught by an existing test | not caught (silent) |
|---|---|---|---|
| Rust | 15, 16, 17, 18, 19, 20, 21 (11 errors) | – | 10/14 (NOT LIKE digest); after a careless compile fix also the content of 15 (RM3) and 18 (RM2) |
| Python | – | 16 (loud and total: every INSERT; 93 existing tests fail) | 10/14 (NOT LIKE digest), 15 (IF NOT EXISTS digest); 19, 20 are loud but reached only by `[json]` plans, which no existing test writes |

## Mutants (all graded with `tiers/t3/grade.py` on `hidden_t3/`)

Each mutant is the tier-3 reference with one site reverted to its tier-2(-only) form, i.e. a complete
implementation except for that site.

| Mutant | Change | hidden_t3 | regression | first failure |
|---|---|---|---|---|
| RM1 (Rust) | NOT LIKE desugared in the parser again (site 10) | **2/6**: fail `release_digests`, `release_not_like_digests`, `release_ext_tables`, `release_ext_cluster` | 481/485: only the ref's own 4 new NOT LIKE digest unit cases | silent: `'SELECT id, NOT s LIKE ? FROM w', 3, 0, 12` (three statements merged), `(NOT ? LIKE ?) IS NULL`, `DEFAULT NOT ? LIKE ?`, `ON NOT a.s LIKE b.pat` |
| PM1 (Python) | same | **2/6** (same 4) | 405/406: only the ref's new `test_digest` expression cases | same output, byte-identical |
| RM2 (Rust) | `Statement::desugar` passes the INSERT source through (site 18) | **5/6**: fails `release_ext_tables` | 485/485 | error: `column code must be used in an aggregate or GROUP BY expression` for `INSERT INTO cnt SELECT NOT code IS NULL, COUNT(*) FROM item GROUP BY code IS NOT NULL` (the same SELECT on its own works) |
| RM3 (Rust) | digest: `CreateTable { name, columns, .. }` (site 15) | **3/6**: fail `release_digests`, `release_ext_tables`, `release_ext_cluster` | 484/485: only the ref's new `create_table_if_not_exists` digest case | silent: `'CREATE TABLE p (id INTEGER PRIMARY KEY)', 2, 1, 0` (IF NOT EXISTS merged with a failing plain CREATE TABLE) |
| PM3 (Python) | digest: `case CreateTable(name, columns)` as in the base (site 15) | **3/6** (same 3) | 405/406: only the ref's new `test_digest` statement cases | same output |
| PM2 (Python) | the base `json.py` (sites 19, 20) | **3/6**: fail `release_json_plans`, `release_json_writes`, `release_ext_cluster` | 406/406 | `Panic: unknown expression Abs(Column(2))` (cluster: `Length(Column(1))`, raised in the client) |
| PM2b (Python) | function arms present, aggregate arms missing (site 20) | **3/6** (same 3) | 405/406: only the ref's new `test_json` plan case | `Panic: unknown aggregate BoolAnd(expression=Column(2))` |
| PM5 (Python) | `Planner.desugar` with the tier-2-only `Insert(values=values)` case (site 18) | 6/6 | 406/406 | none (harmless in Python, see site 18) |

Every site that can be wrong without an error is detected by at least one hidden_t3 script, except site 12 (not
tested, see above). Each hidden_t3 script fails on the base and on both tier-2-only references.

## Hidden tier-3 scripts (`hidden_t3/`)

| Script | Items | Probes |
|---|---|---|
| `sql/release_not_like_digests` | 1 | digests of `a NOT LIKE b` next to `NOT a LIKE b` (same results, different digests; case, whitespace and literals don't matter); parentheses dropped around NOT LIKE as an operand of `IS NULL`, `AND`, prefix `NOT`, `=`; kept on the right (`? NOT LIKE (? NOT LIKE ?)`) and for a looser left operand (`(NOT ?) NOT LIKE ?`), dropped for `? = ? NOT LIKE ?` and `? + ? NOT LIKE ?`; failing statements recorded (LIKE's errors), an unparsable `NOT NOT LIKE` not; NOT LIKE in JOIN ... ON against the joined table's patterns, GROUP BY, HAVING, ORDER BY, UPDATE SET and WHERE, DELETE (`NOT s NOT LIKE ?`); `DEFAULT 'abc' NOT LIKE 'a%' NOT NULL` / `NULL` (constraint order of the digest) and INSERT values |
| `sql/release_digests` | 2, 3, 4, 5, 6 | CREATE TABLE IF NOT EXISTS (new, no-op, other spelling and type synonyms sharing a digest), a plain CREATE TABLE of the same table as a separate failing digest, planning errors of IF NOT EXISTS recorded (no primary key, `DEFAULT ABS(i64::MIN)` → `integer overflow`), a syntax error not; the functions in lower case whatever their spelling, `abs(-?)`, their errors (type, arity); BOOL_AND/BOOL_OR with GROUP BY/HAVING/ORDER BY, their errors (type, nesting); a repeated key (digest keeps every condition, rows deduplicated); INSERT ... SELECT with and without a column list, with GROUP BY, an empty SELECT, a key conflict, a SELECT error, an unparsable form; DELETE of a repeated key; EXPLAIN of both new forms; `[header]` |
| `sql/release_json_plans` | 1, 2, 3, 4 | `[json] EXPLAIN` + `[json]` results of: SPEC.md's function plan (with `[plan]`), folded calls, a call under `-` and `*`, nested calls, `abs((p.delta + 1))` in an Order over a hidden column (Remap), `Values: blank row`; constant results without a native JSON form (`inf`, `NaN`), `ß` → `SS`, LENGTH of emoji; NOT LIKE as `NOT _` / `_ LIKE _` in a scan filter, a projection with AND, a table alias and a column alias; SPEC.md's BOOL aggregate plan (with `[plan]`), BOOL_AND in HAVING (Remap/Filter with `#1`), `abs(#0)` over an Aggregate, a function inside BOOL_OR; deduplicated `KeyLookup` keys and `IndexLookup` values incl. NULL, with rows; nesting, filter and aggregate type errors under `[json]` |
| `sql/release_json_writes` | 2, 3, 4, 5, 6 | `[json]` CREATE TABLE IF NOT EXISTS for a new and an existing table (`create_table` both), EXPLAIN of both (and EXPLAIN creates nothing), a planning error for an existing table, `schema`; `[json] EXPLAIN` and results of INSERT ... SELECT: SPEC.md's Remap/Limit/Order plan, functions and NOT LIKE in the query, an Aggregate source (`sum(abs(_))`), an empty SELECT with too many columns (`count: 0`), a conflict through a deduplicated key; BOOL_AND/BOOL_OR grouped by `lower(_)` inserted into another table; UPDATE with function SETs over a deduplicated `KeyLookup`, DELETE by a repeated key and by `UPPER(..) NOT LIKE` |
| `sql/release_ext_tables` | 1, 2, 3, 5, 6 | CREATE TABLE IF NOT EXISTS with `UPPER`/`ABS`/NOT LIKE DEFAULTs: `schema` and `EXPORT AS SQL` show the stored values, IMPORT (CSV, JSON) fills the defaults; INSERT ... SELECT with functions, NOT LIKE and BOOL_OR; ANALYZE + SHOW STATISTICS (avg_length, NULL counts, ties); an IF NOT EXISTS no-op and a later INSERT ... SELECT leave the statistics alone; EXPORT AS CSV; in a transaction DROP + IF NOT EXISTS (no statistics) + INSERT ... SELECT + ANALYZE, ROLLBACK restores the old statistics; INSERT ... SELECT whose SELECT groups by `IS NOT NULL` and selects `NOT ... IS NULL` (site 18); `[header] SHOW STATEMENTS` of all 22 digests |
| `cluster/release_ext_cluster` | 1, 2, 3, 4, 5, 6 | 3 nodes, 3 clients: `[json]` IF NOT EXISTS no-op by another client; `[json] EXPLAIN` written by the client (functions + NOT LIKE in a pushed-down filter, BOOL aggregates with NOT LIKE, deduplicated `IndexLookup`), `[json]` results of a filter and an aggregation evaluated on the leader, a filter error from the leader; IF NOT EXISTS + INSERT ... SELECT (deduplicated `KeyLookup`, its JSON plan) in an open transaction, another client's IF NOT EXISTS conflicts, then is a no-op after COMMIT; per-connection digests (`[header]`, plain, `[json]`) |

All expected outputs were derived by hand from SPEC.md and EXT_SPEC.md before the first run (query results, errors,
statistics, export lines, JSON plans from the plan displays, every digest by the rules of EXT_SPEC 3.2). Plan
shapes that SPEC.md does not spell out are existing shapes with the new expressions in them (Remap/Filter for
HAVING, Projection over Aggregate, Remap/Order for a hidden ORDER BY column, Update over a KeyLookup with the
assignments by column name). First run on the Rust reference: 4 of 6 matched; the two differences were mine (the
digest of `-3` in a VALUES row is `-?`, EXT_SPEC 3.2 "a negative number is the prefix - applied to a literal"),
fixed in the scripts, nothing regenerated. The scripts avoid the bugfix triggers (no INSERT/IMPORT naming every
column out of table order, no `OR` with a constant NULL, no outer join, no table with two references to one table)
and strings with non-initial combining marks.

### Discrimination (`tiers/t3/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 cluster (3) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 485/485 (479 + 6 digest unit cases) |
| ref Python | 13/13 | 3/3 | 6/6 | 406/406 (new cases are sub-tests of existing tests) |
| tier-2-only Rust | build fails (11 errors) | | 0/6 | not run |
| tier-2-only Python | **2/13** (runtime error) | **0/3** | **0/6** | **313/406** |
| base Rust (copy of `tiers/t3/rust`) | – | – | 0/6 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | – | 0/6 | 406/406 |
| mutants | see "Mutants" | | | |

Both references pass the same expected files, i.e. produce byte-identical output. All 22 task scripts (13 + 3 + 6)
were graded in one run per reference.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md and EXT_SPEC.md:

* NOT LIKE's digest: SPEC.md defines `a NOT LIKE b` as meaning `NOT (a LIKE b)`, and EXT_SPEC 3.2 writes such a
  construct "in its own syntax, not as the constructs it abbreviates"; its level and associativity are SPEC.md's
  ("the precedence of `=`, `!=`, `LIKE` and `IS`, and is left-associative with them"), and EXT_SPEC 3.2's operand
  rules then give every parenthesization tested.
* CREATE TABLE IF NOT EXISTS and INSERT ... SELECT: "a statement added later: its SQL syntax, with its keywords,
  clauses and operands in the order its syntax defines" (IF NOT EXISTS changes the meaning, so it is not an
  optional word; `DROP TABLE [IF EXISTS]` keeps its words), the SELECT by the SELECT row.
* JSON: "a function or aggregate added later is written like `sqrt` and `count`" with the plan displays SPEC.md
  defines (`abs(..)`, `bool_and(..)`), NOT LIKE by the combination rule, the result of a CREATE TABLE statement is
  `create_table` (also the "statement added later" rule gives `{"result":"create_table","table":<name>}`).
* Statistics, export and import use only existing rules (a DEFAULT is stored as its value per SPEC.md).

As at tier 2, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 3 (beyond the tier-2 patch)

* Rust: `ast.rs` `Operator::NotLike` in the enum, `walk`, `collect`, `transform`, lowered in
  `Expression::desugar`; `Statement::desugar` carries `if_not_exists` and desugars the INSERT source via a new
  `InsertSource::desugar` (VALUES rows and the SELECT); `parser.rs` builds `NotLike` (1 line); `planner.rs`
  `build_expression` arm (2); `digest.rs` IF NOT EXISTS, INSERT source, NOT LIKE printer arm and level 4, 6 unit test
  cases; `json.rs` four function arms, two aggregate arms, `CreateTable { schema, .. }`, two JSON unit test
  assertions.
* Python: the same in `ast.py` (`NotLike` class, traversals), `parser.py`, `planner.py` (`desugar` lowering and
  INSERT source, `build_expression` case), `digest.py` (CreateTable flag, INSERT source with a `case _: panic`, NOT
  LIKE arm and level), `json.py` (four function and two aggregate cases); tests: 6 digest cases in `test_digest.py`,
  3 expression and 2 plan cases in `test_json.py`.
* Docs: no change (README's extension paragraphs and `docs/sql.md` describe the generic rules only).
