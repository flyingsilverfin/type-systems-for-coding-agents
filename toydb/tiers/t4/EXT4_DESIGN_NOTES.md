# Tier-4 extension layers — design notes for experimenters (never shown to agents)

Companion to `EXT4_SPEC.md` (language-neutral specification; sections 1–9 are the source of the agents' user docs),
`EXT4_DOCS.md` (the doc-comment and README texts both implementations must carry) and `ext4_scripts/<id>/{sql,cluster}/`
(45 golden scripts: 38 SQL-runner scripts, 7 cluster scripts). Nothing is implemented yet. These notes say what the
tier-4 base must contain, where each of the six feature tasks has to reach into the tier-4 extensions, which of those
places the Rust compiler flags, and how Python fails when one is missed.

## 1. The extensions, in build order

| § | id | Extension | Core types consumed | New modules (Rust / Python, same paths) |
|---|---|---|---|---|
| 2 | `format` | SQL formatter (`FORMAT`) | the whole AST (`Statement`, `Expression`, `Operator`, `Literal`, `From`, `JoinType`, `Direction`, `ast::Column`), `DataType` display, the keyword set, `Value` display (floats), tier-3 SQL literals (1.3) for literals of new kinds | `sql/parser/format` |
| 3 | `views` | Views (`CREATE/DROP VIEW`, `SHOW VIEWS`, views in FROM) | planner FROM resolution and `Scope`, `Plan`/`Node` (new `Node::View`), `Label`, `Catalog` (+4 methods), local `Key` (+`View`), Raft `Write`/`Read` (+2 each), `encoding/format`, `Table` (dependency checks in DROP TABLE and future definition changes), EXPORT AS SQL, the formatter's one-line form | `sql/types/view`, `sql/execution/views` |
| 4 | `describe` | Result description (`DESCRIBE`) | unoptimized `Plan`, every `Node`, every plan `Expression`, every `Aggregate`, `DataType`, `Value::datatype`, `Column` nullability, `JoinType`/outer joins, views | `sql/planner/describe` |
| 5 | `estimate` | Row estimates (`ESTIMATE`) | optimized `Plan`, every `Node`, plan `Expression` (selectivity), `Value` (numeric interpolation), tier-3 `TableStatistics`/`ColumnStatistics`, the plan display (lines with tree prefixes) | `sql/planner/estimate` |
| 6 | `prepared` | Prepared statements with a plan cache | lexer (parameter token), AST (`Expression::Parameter`, statement-wide expression traversal), `Value` → AST literal, `DataType` (parameter types), `Plan` (cached), `Table`/view definitions (cache validity), `Session` | `sql/execution/prepared` |
| 7 | `lint` | Statement lint (`LINT`) | the whole AST again (positions in canonical order), `ast::Literal` → `DataType`, the catalog (`Table`, views via `describe`), parameter types from PREPARE, the formatter (messages) | `sql/execution/lint` |
| 8 | `changes` | Change log (`SHOW CHANGES`) | the local engine's transaction methods (`insert`, `update`, `delete`, `create_table`, `drop_table`, `set_table_statistics`, view methods), MVCC commit/rollback and versions, Raft `Read` (+1), `Table` schema display, tier-3 JSON value encoding | `sql/engine/changes` |

Each extension is reachable from SQL, the client and both runners. Together they consume every core type the brief
lists: values and data types (format, describe, estimate, prepared, lint, changes), the AST (format, prepared, lint),
plan expressions, nodes and aggregates (describe, estimate, views), statements and statement results (all: new
statements, digests, JSON), the catalog schema (views, describe, lint, changes, prepared's cache), the Raft commands
(views add write/read commands; changes adds a read command and is recorded as the state machine applies writes).

**Why these.** The first three tier-3 rejections are now avoided by construction: views are a real planner
integration but behind a node of their own (no task's plans change when no view is used); the plan cache's
correctness question is answered by the simplest correct rule (compare the definitions the plan used; it is
observable through `SHOW PREPARED`), and the change log is kept in memory so no existing output changes. Rejected:
a binary backup/restore format (golden outputs would be byte dumps that can't be reasoned by hand reliably; its only
task sites would be date's type tags); column-level access control (toydb has no users or session identity); an
information schema of virtual tables (every task site would be automatic).

## 2. Size

Bottom-up estimate of application code (non-blank, non-comment lines, tests excluded), following the codebase's
style (exhaustive matches, derives in Rust; hand-written serde in Python):

| Part | Rust | Python |
|---|---|---|
| Lexer/parser/AST/desugar for the 13 statements and the parameter | 400 | 400 |
| Session wiring, "not supported" checks, EXPLAIN/DESCRIBE/ESTIMATE of EXECUTE, digests and JSON of the new statements and results, runners' FORMAT lines (test code, excluded), `toysql` | 450 | 500 (+ serde of 5 results) |
| format | 450 | 450 |
| views (type, execution, planner, `Node::View` in every node function and the executor, catalog in local and Raft engines, commands, `encoding/format`, EXPORT) | 700 | 800 (+ serde of view, key, commands) |
| describe | 450 | 400 |
| estimate | 450 | 400 |
| prepared (registry, binding, statement-wide substitution, recording catalog for the cache, SHOW PREPARED) | 450 | 450 |
| lint (positioned traversal, 8 rules, resolution) | 500 | 450 |
| changes (change type and log, local hooks, Raft read, rendering) | 350 | 450 (+ serde of changes) |
| **Total** | **≈ 4,200** | **≈ 4,300** |

**This is below the brief's target** of ~10,000 lines per language (Rust ≥ 20,000 in total; tier 3 has 10,070): a
tier-4 base built from this design will most likely bring Rust to about 14,000–15,000 lines. (Tier 3's estimate
was 3,000 and the result 1,536; the estimate above is bottom-up and should be closer, but it is not 10k.) If the
size threshold matters more than the extra specification and golden-script work, two additions fit the design
without changing it: (a) an information schema (`SELECT * FROM toydb_tables / toydb_columns / toydb_views /
toydb_statistics`, virtual tables computed from the catalog in the transaction; ≈ 600 lines, sites all automatic),
and (b) a backup/restore extension (`BACKUP` returning a versioned binary dump as hex lines, `RESTORE`; ≈ 1,000
lines; forced Rust sites for date's value and type tags; goldens mostly as round trips). Neither is specified here.

## 3. Building the tier-4 base fairly

Write each extension the way a strong engineer would in that language, following the existing code (and the
tier-3 extension code, whose reconciliation record `tiers/t3/EXT_AMENDMENTS.md` lists the accepted idioms):

* **Rust.** Exhaustive `match` where every variant has its own output, as toydb's `walk`/`transform`/`Display` and
  the tier-3 JSON/digest writers do: the formatter over `Statement`/`ast::Expression`/`Operator`/`Literal`; describe's
  type and nullability functions over plan `Expression` and `Aggregate`, its column description over `Node`;
  estimate's node function over `Node` and its line rendering over `Plan`; the change rendering over the change kind;
  lint's statement traversal over `Statement` (it must visit every expression position, in canonical order);
  prepared's value-to-literal function over `Value`; `Node::View` in every exhaustive node function. List `Plan`
  variants explicitly where each has an output (as `Plan::optimize` does). Wildcards where there is a genuine
  default: describe's arithmetic type table over `(DataType, DataType)` pairs (`_ => None`); estimate's selectivity
  over expressions (`_ => 0.25`) and numeric interpolation over value pairs; lint's "is this a comparison / LIKE /
  division" tests (`_ => false`); row counts (`_ => 0`). Full struct destructuring where every field is used (the
  formatter's `Select`, `CreateTable`, `Insert`), `{ .. }` where a few are. Derive `Serialize`/`Deserialize`/`Debug`
  for the view definition, the change type and the new commands like the existing types. No `#[non_exhaustive]`, no
  routing through `Debug` strings.
* **Python.** `match` in the port's style with `case _: panic(...)` where Rust is exhaustive; generic fallbacks
  where Rust has a wildcard; `dataclasses.replace` for copy-with-changes (as the tier-3 desugaring does); hand-written
  serde with appended variant tags for the new results, key, view definition, commands and changes; type hints like
  the port. No try/except around the formatter, describe, estimate or lint (the port doesn't guard its formatters);
  no reflection over dataclass fields to generate output or to substitute parameters.
* **Both.**
  * Store a view's query as the formatter's one-line form; plan views by parsing and desugaring the stored text in
    the planner's FROM resolution. Record dependencies from the FROM names at CREATE VIEW. Check them in the local
    engine's (or executor's) DROP TABLE, after the existing checks.
  * Describe from the unoptimized plan (`Plan::build` without `optimize`) — the spec requires it (Nothing nodes lose
    expressions).
  * Estimate from the optimized plan; produce the lines by walking the plan in display order (pre-order, the
    statement line first) next to the plan display's own lines.
  * Prepared statements: parse at PREPARE, substitute by an AST transform at EXECUTE (the AST already has
    `Expression::transform`; a statement-level traversal like the tier-3 `Statement::desugar` is the natural shape),
    plan the bound statement through a catalog wrapper that records the table/view definitions planning looked up,
    and compare them with the executing transaction's definitions to validate the cached plan.
  * Lint: traverse the AST in canonical order (the formatter's order), with statement-level warnings before the
    statement's expressions; resolve columns against the FROM items' table/view definitions read from the catalog;
    take view column types from describe.
  * Change log: in the local engine, shared by its transactions (`Arc<Mutex<..>>` / an object referenced by the
    engine), pending changes keyed by transaction version, appended at commit, dropped at rollback; recorded in the
    local transaction methods (`update` with a changed key already calls `delete` and `insert`, so the spec's
    delete+insert falls out). SHOW CHANGES through a new Raft read command executed on the leader.

## 4. Per task: the tier-4 sites

"Forced (Rust)" means a careful tier-4 base (section 3) makes the place a compile error once the task's core change
exists: an exhaustive `match` on an enum that gains a variant, a full destructuring of a variant that gains a field
or changes shape, a trait that gains a method. "Loud (Python)" is a run-time exception at the first use
(`case _: panic`), "silent" wrong output without an error. Every site is required for the feature to work end to end
by the tier-4 rules; none exists only to make a task fail. The tier-3 sites (`tiers/t3/EXT_DESIGN_NOTES.md` §2) are
unchanged and come on top.

A general multiplier: the formatter's text is used by **CREATE VIEW** (stored query), **SHOW PREPARED**, **lint
messages** and the **change log** (create_view data). So a formatter site that a task misses in Python fails in
four places: loud at CREATE VIEW if the printer panics (the view can't be created), or silent if it drops a
construct — then the stored view has a **different meaning** (a `SELECT DISTINCT` view that returns duplicates).

### between_in

The tier-3 design decision stands: BETWEEN/IN are AST constructs lowered at the start of planning. After lowering
nothing new exists, so describe and estimate are automatic.

| Site | Why | Rust | Python |
|---|---|---|---|
| F1 formatter: printer | write `x [NOT] BETWEEN a AND b`, `x [NOT] IN (...)` with literals | forced (exhaustive over `Operator`) — unless the base shares one printer with the tier-3 digest, then this and the digest are one site; record which | loud: `case _: panic` at FORMAT, CREATE VIEW of a query using BETWEEN/IN, LINT messages |
| F2 formatter: parentheses | level 4, bounds as right operands of `=`, list elements never | forced if the precedence function is exhaustive (natural, as in digest) | silent with a dict and a default level |
| L1 lint `null_comparison` through the expansion | `x IN (1, NULL)`, `x BETWEEN NULL AND 3`, `x NOT IN (NULL)`: one warning per comparison of the expansion, anchored at the construct | **not forced** (the comparison test is a match with `_ => false`) | silent (no warning) |
| L2 lint `type_mismatch` through the expansion | `id IN ('a', 2)`, `n BETWEEN 'a' AND 'b'` (two warnings, in expansion order) | **not forced** | silent |
| L3 lint traversal | the construct's operands must be visited (order of warnings) | forced if the traversal is lint's own exhaustive match (natural for canonical order); automatic through `walk` | loud / automatic likewise |
| P prepared | `$n` inside BETWEEN/IN: substitution and the parameter check use the AST transform/walk | automatic (core `transform`/`walk`, already forced for desugaring) | automatic |
| D, E | lowered before planning | automatic | automatic |

Probes for hidden_t4: FORMAT and the one-line form (SHOW VIEWS) of BETWEEN/IN with literal values (`IN (1, 'a''b',
NULL)`, negative numbers, nested and parenthesized operands); views using BETWEEN/IN (create, use, SHOW VIEWS,
EXPORT AS SQL round trip); LINT warnings through the expansion and their order; PREPARE with `$1 BETWEEN $2 AND $3`.

### case

| Site | Why | Rust | Python |
|---|---|---|---|
| F1 formatter: printer | `CASE [x] WHEN ... THEN ... [ELSE ...] END`, literals as values | forced | loud (FORMAT, CREATE VIEW with CASE, SHOW PREPARED, lint messages) |
| F2 formatter: CASE is an atom | | forced if exhaustive | silent with a default level |
| D1 describe type | the "choice" rule: common type of THEN/ELSE results ignoring NULL constants, else unknown | forced (exhaustive over plan `Expression`) | loud |
| D2 describe nullability | nullable if a result is nullable or there is no ELSE | forced (same or a sibling exhaustive function) | loud |
| L1 lint `null_comparison` through the expansion | the simple form `CASE x WHEN NULL ...` means `x = NULL` | **not forced** | silent |
| L2 lint `type_mismatch` through the expansion | `CASE id WHEN 'a' ...` | **not forced** | silent |
| L3 lint traversal | CASE's parts must be visited | as for between_in | as for between_in |
| E estimate | a CASE condition is "any other condition" (0.25) | automatic (wildcard) | automatic |

Probes: FORMAT of both forms, nested CASE, CASE as operand; a view with CASE (SHOW VIEWS text, rows); DESCRIBE of
`CASE WHEN .. THEN 1 ELSE 2.5 END` (unknown), `CASE WHEN .. THEN 1 END` (INTEGER, nullable), `CASE .. THEN 'a' ELSE
NULL END` (STRING); LINT of `CASE n WHEN NULL`, `CASE id WHEN 'x'`; ESTIMATE of `WHERE CASE ... END` (0.25).

### date

| Site | Why | Rust | Python |
|---|---|---|---|
| F1 formatter: DATE literal | written `DATE '2024-01-15'` (1.4: the SQL literal of the value) | forced (exhaustive over `ast::Literal`) | loud with `case _: panic`; silent if the port's literal writer falls back to `str()` of the value — record which |
| D1 describe arithmetic types | `date ± int` and `int + date` are DATE, `date - date` INTEGER (from the task SPEC by the 4.1 principle) | **not forced** (type-pair table with `_ => None`) | silent: NULL type |
| D2 describe: DATE columns, constants, MIN/MAX, comparisons | | automatic | automatic |
| P1 prepared: `PREPARE p (DATE)` | the type list | automatic if PREPARE reuses CREATE TABLE's type parsing (natural); silent (`unexpected token date`) if the base duplicated the keyword match — record which | same |
| P2 prepared: value → literal for substitution | `EXECUTE p (DATE '2024-01-15')` | forced (exhaustive over `Value`) | loud with `case _: panic`, silent if it builds a string literal — record which |
| L1 lint: literal type of `DATE '...'` | `type_mismatch` for `d = '2024-01-01'` (column side) and `n = DATE '...'` (literal side) | forced (exhaustive `Literal` → `DataType`) | loud or silent (dict without DATE) — record which |
| E estimate | dates are not numbers: ranges use 1/3; equality uses statistics | automatic | automatic |
| C change log | DATE values in `data` use the tier-3 JSON typed form | automatic (tier-3 site) | automatic |

Probes: FORMAT/SHOW VIEWS/SHOW PREPARED with date literals; DESCRIBE of date arithmetic and `SUM(d)`; PREPARE/EXECUTE
with DATE parameters and arguments (and `invalid datatype STRING for DATE parameter $1`); LINT `type_mismatch` both
ways; SHOW CHANGES of rows with dates; ESTIMATE of `d = DATE '...'` with statistics.

### distinct

| Site | Why | Rust | Python |
|---|---|---|---|
| F1 formatter: `SELECT DISTINCT` | the new field on SELECT | forced (full destructuring) | **silent**: the attribute is never read |
| F2 formatter: `count(DISTINCT x)` | the flag on the call | forced (shape change) | **silent** |
| V view meaning | a view `SELECT DISTINCT ...` is stored and re-planned from F1's text | (F1) | **silent and semantic**: the view returns duplicates; also SHOW VIEWS/EXPORT text |
| D1 describe `Node::Distinct` | passes its input's columns through | forced (exhaustive over `Node`) | loud |
| D2 describe DISTINCT aggregates | same types as without | forced only by the shape change (trivial arm) | automatic |
| E1 estimate `Node::Distinct` | "a node added later: the estimate of its input" | forced | loud |
| L | no rule concerns DISTINCT | – | – |

Probes: views with SELECT DISTINCT and `COUNT(DISTINCT x)` (rows, SHOW VIEWS); FORMAT of both; DESCRIBE and ESTIMATE
of DISTINCT queries; PREPARE of a DISTINCT query (SHOW PREPARED text).

### alter

| Site | Why | Rust | Python |
|---|---|---|---|
| F1 formatter: ALTER TABLE | one line, column definition as in CREATE TABLE, optional COLUMN left out | forced | loud (FORMAT, LINT messages) |
| V1 views: dependency check | "every other statement that changes the definition of a table fails with `table t is used by view v`" | **not forced** in either language: nothing connects ALTER to the view catalog | silent: ALTER succeeds; the view then breaks (renamed/dropped column) or changes (`SELECT *` gains a column) |
| D describe ALTER | no rows | automatic with a `_ => empty` arm; forced but trivial if the plan match is exhaustive | automatic / loud likewise |
| E estimate `AlterTable: t` | 0 (a statement line without a node) | forced if the line renderer lists `Plan` variants (natural) | loud |
| P1 PREPARE of ALTER | ALTER is a planned statement | forced if the classification is an exhaustive match; silent if it is a positive list (`matches!(Select \| Insert \| ...)`, `isinstance` tuple) — then `PREPARE ... AS ALTER` reports "not supported"; record which | same |
| P2 substitution into `ADD c INT DEFAULT $1` | statement-wide parameter substitution | forced (exhaustive statement traversal, like `desugar`) | loud with `case _: panic`, silent if it skips unknown statements |
| P3 cache invalidation | ALTER changes a definition | automatic (definition comparison, as specified) | automatic |
| L1 lint traversal of ALTER | the DEFAULT expression of ADD is checked | forced | loud |
| C1 change log | one change, `op` = `alter_table`, `data` = new schema in one line | **not forced** (local engine code) | silent omission |
| C2 change log: backfill | values filled in for an added column are not recorded separately | **not forced**: if the task's code rewrites rows through the transaction's `update`, they appear as `update` changes | same |

alter now has three non-forced sites in both languages (tier-3 statistics maintenance, V1, C1/C2) and several
forced ones. Probes: ALTER of a table used by a view (each action, inside transactions, with IF EXISTS-free DROP);
SHOW CHANGES after ADD/DROP/RENAME (one change each, no backfill rows); PREPARE of ALTER with `DEFAULT $1`; EXECUTE of
a prepared SELECT after ALTER (replanned: `SHOW PREPARED` plans count); ESTIMATE/DESCRIBE/LINT/FORMAT of ALTER.

### release

| Item | Site | Rust | Python |
|---|---|---|---|
| 1 NOT LIKE | F1 formatter `x NOT LIKE p` | forced for an AST variant; forced for a field on `Like` by full destructuring | loud for a new class, silent for a flag |
| 1 | L1 `like_without_wildcard` through the expansion (`s NOT LIKE 'abc'`) | **not forced** | silent |
| 2 ABS, LENGTH, UPPER, LOWER | D1 describe types (`abs`: the argument's type for INTEGER/FLOAT; `length`: INTEGER for STRING; `upper`/`lower`: STRING for STRING; unknown otherwise) | forced (new plan `Expression` variants) | loud |
| 2 | F functions are generic calls | automatic | automatic |
| 3 BOOL_AND, BOOL_OR | D2 describe: BOOLEAN for BOOLEAN arguments, nullable | forced (new `Aggregate` variants) | loud |
| 3 | E Aggregate estimates don't depend on the functions | automatic | automatic |
| 4 lookup dedup | E KeyLookup/IndexLookup count the deduplicated keys | automatic | automatic |
| 5 IF NOT EXISTS | F1 formatter `CREATE TABLE IF NOT EXISTS t (` | forced (field) | **silent** |
| 5 | C no change when the table exists | automatic | automatic |
| 6 INSERT ... SELECT | F1 formatter: `INSERT INTO t (...)` then the SELECT's lines | forced (shape change) | loud if `values` is replaced, silent if a field is added beside it |
| 6 | L1 `implicit_columns` applies, and lint descends into the SELECT | forced (traversal) | silent (the SELECT is never visited) |
| 6 | P substitution into the SELECT; the cache records the SELECT's tables | forced (traversal); the recording catalog is automatic | silent or loud as for F1 |
| 6 | D no rows; E `Insert` line = the SELECT's estimate; C inserted rows recorded | automatic | automatic |

### bugfix (control)

No tier-4 site is needed. The tier-4 scripts are part of the regression suite and keep the bugfix constraints of
the tier-3 notes: no INSERT/IMPORT naming every column out of table order (all column lists in the scripts are
proper subsets), no `OR` with a constant NULL operand (the scripts' `= NULL` comparisons are in LINT/FORMAT only and
never `x OR NULL`), no executed outer join with NULL/NaN join keys on the outer side (the executed LEFT/RIGHT joins
of `view_queries` have primary keys on the outer side; DESCRIBE/ESTIMATE/LINT don't execute), no table with two
foreign keys to the same table. Hidden_t4 scripts that join the regression suite must keep them too.

## 5. Summary matrix

| Task | format | views | describe | estimate | prepared | lint | changes | Not forced in Rust |
|---|---|---|---|---|---|---|---|---|
| between_in | printer, precedence | (via format) | – | – | – | null/type through expansion, traversal | – | the two lint expansion sites |
| case | printer, precedence | (via format) | type, nullability | (automatic) | – | null/type through expansion, traversal | – | the two lint expansion sites |
| date | literal | – | date arithmetic | (automatic) | type list, value → literal | literal type | (tier-3 JSON) | describe arithmetic; the type list if duplicated |
| distinct | SELECT DISTINCT, count(DISTINCT) | view meaning | Distinct node | Distinct node | (via format) | – | – | – |
| alter | ALTER | dependency check | (automatic) | AlterTable line | classification, substitution | traversal | alter change, no backfill | views check, change log, classification if a positive list |
| release | NOT LIKE, IF NOT EXISTS, INSERT SELECT | (via format) | 4 functions, 2 aggregates | (automatic) | INSERT SELECT | NOT LIKE expansion, INSERT SELECT | – | the NOT LIKE lint site |

Python's characteristic failure modes stay those of tier 3 — loud for new classes (AST nodes, plan expressions,
nodes, aggregates, statements: formatter, describe, estimate, lint traversal), silent for new fields (DISTINCT,
IF NOT EXISTS, INSERT's source) — now with semantic consequences through views, plus the logic that no type connects
(views check, change log, lint expansions, describe's arithmetic table), which is silent in both languages. Every
task has between three and nine tier-4 sites; every task except distinct has at least one that the Rust compiler
does not flag.

## 6. The scripts

| Extension | SQL runner (`ext4_scripts/<id>/sql/`) | Cluster runner (`.../cluster/`) |
|---|---|---|
| format | `fmt_select`, `fmt_expressions`, `fmt_statements`, `fmt_names`, `fmt_nested`, `fmt_errors` | `fmt_cluster` |
| views | `view_basics`, `view_queries`, `view_plans`, `view_errors`, `view_dependencies`, `view_transactions`, `view_export` | `view_cluster` |
| describe | `desc_tables`, `desc_expressions`, `desc_queries`, `desc_statements`, `desc_unknown` | `desc_cluster` |
| estimate | `est_scans`, `est_predicates`, `est_nodes`, `est_joins`, `est_statements` | `est_cluster` |
| prepared | `prep_basics`, `prep_arguments`, `prep_cache`, `prep_statements`, `prep_errors` | `prep_cluster` |
| lint | `lint_rules`, `lint_types`, `lint_order`, `lint_statements`, `lint_conditions` | `lint_cluster` |
| changes | `chg_rows`, `chg_catalog`, `chg_transactions`, `chg_order`, `chg_misc` | `chg_cluster` |

They are regression scripts of the tier-4 base (installed in `ext4/` directories, EXT4_SPEC 10.9); they use no task
feature, and their names don't clash with tier-1..3 script names. Scripts of a later extension use earlier ones
(views in describe/estimate/prepared/lint, FORMAT-free otherwise); `fmt_nested` and the `*_errors`/`*_statements`
scripts also check the statements of later extensions (FORMAT, digests and "not supported" messages of all tier-4
statements), so they pass only on the complete tier-4 base. Cluster scripts use 3 nodes; their outputs don't depend
on which node a client is connected to.

## 7. How the expected outputs were produced, and residual risk

No tier-4 code exists. Every part of a script that doesn't involve a tier-4 extension — plan displays (for
ESTIMATE lines and the plans below `View` nodes), query results, statistics, EXPORT lines, error messages of
existing statements, transaction versions, value display (escapes of `'`, `"`, `\` in strings) — was checked by
running the corresponding base statements on a scratch copy of the tier-3 Python workspace with its SQL runner;
JSON plans of `EXPLAIN EXECUTE` were checked against the base's `[json] EXPLAIN` of the statement with literal
values. The tier-4 outputs were then derived by hand from EXT4_SPEC: canonical text by 2.1/1.3/1.4 and the EXT_SPEC
3.2 rules; view plans from the verified query plans plus the `View` node rules; DESCRIBE by the tables of 4.1/4.2;
ESTIMATE numbers with a scratch calculator of the 5.2/5.3 formulas in IEEE double arithmetic (estimates within
1e-9 of a .5 boundary were avoided, except the exact ties 2.5 and 12.5, which test the rounding rule); prepared
counters, lint orders and change-log orders step by step; digests by EXT_SPEC 3.2 (with its own name quoting).

Residual risk, in decreasing order: hand-derived digests and escapes of long SHOW STATEMENTS/SHOW CHANGES lines;
MVCC versions counted across failing implicit statements (every implicit read-write statement allocates a version,
also when it fails: EXT4_SPEC 1.7); the `View` node's optimizer interplay (filters above it, NLJ predicates that
can't be pushed into it); describe edge cases with unknown types. The first implementation in each language should
be run against the scripts and every disagreement resolved against EXT4_SPEC, not by regenerating; record changes
in an `EXT4_AMENDMENTS.md` as tier 3 did.

## 8. Notes on the specification choices

* **Generic rules that settle future additions.** Canonical text: constructs as written, literals of new kinds via
  tier-3 SQL literals, layout rules for new statements, options and clauses (2.1). Views: "every other statement
  that changes the definition of a table" (3.3). Describe: the type principle ("the data type of the values it
  returns when it succeeds"), the choice rule (CASE), abbreviations as their expansions (4.1). Estimate: "any other
  condition 0.25", "a node added later: its first input", "a statement line added later" (5). Prepared: "planned
  statements" includes statements added later; substitution "anywhere" (6). Lint: abbreviations checked as their
  expansions, anchored at the construct; rules concern exactly the named operators (7.1). Change log: definition
  changes by statements added later, row changes of definition changes not recorded separately (8.1).
* **Deliberately not specified/tested:** EXPLAIN of transaction statements (a pre-existing planner panic, left
  alone); concurrent CREATE VIEW vs DROP TABLE of its dependency, and concurrent CREATE TABLE and CREATE VIEW of
  one name (write skew under snapshot isolation: both succeed in both implementations); `toysql` text output; the
  change log across restarts.
* **Keywords.** Twelve new reserved keywords. Checked against every existing golden script and every task's visible
  and hidden (t1–t3) scripts: none uses them as an identifier (`format`, `describe`, `changes`, `since` occur only in
  comments and JSON strings). None collides with a task keyword.
* **Name quoting.** The formatter quotes so that names read back (`"Item"`), unlike EXT_SPEC 1.6 (digests and the
  schema display write `Item`); this is required for view definitions to round-trip and is stated in both places.
