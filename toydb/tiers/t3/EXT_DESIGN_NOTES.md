# Tier-3 extension layers — design notes for experimenters (never shown to agents)

Companion to `EXT_SPEC.md` (the language-neutral specification; sections 1–7 are the source of the agents' user
docs) and `ext_scripts/{sql,cluster}/` (32 golden scripts: 28 SQL-runner scripts, 4 cluster scripts). Nothing is
implemented yet; these notes say what the tier-3 base must contain, where each of the six feature tasks has to
reach into the extensions, and which of those places the Rust compiler flags.

## 1. The extensions and why these four

| | Extension | Core types consumed | Wiring |
|---|---|---|---|
| A | JSON output | `Value`, `Label`, `Plan`, every `Node`, every plan `Expression`, every `Aggregate`, `Direction`, every `StatementResult`, `mvcc::TransactionState` | `[json]` tag (both runners), `toysql !format json` |
| B | Statement digests | the whole AST (`Statement`, `Expression`, `Operator`, `Literal`, `From`, `JoinType`, `Direction`, `ast::Column`), `DataType` display, the identifier rule (`is_ident`, i.e. the keyword set), `StatementResult` (row counts), `Session` | `SHOW STATEMENTS` |
| C | Column statistics | `Value` (order, equality/hash, display), `DataType`, `Table`/`Column`, `Catalog`, the local engine's `Key` space, Raft `Write`/`Read` commands and state machine, `format.rs` (toydump), `StatementResult` | `ANALYZE`, `SHOW STATISTICS` |
| D | Export / import | `Value` (SQL literals, CSV text, JSON), `DataType` (text parsing per type), `Table`/`Column` (schema display, references for dump order), the INSERT path (`Plan::Insert`, column map, defaults, `validate_row`), `StatementResult` | `EXPORT`, `IMPORT` |

Together they cover the core types the brief lists: values and data types (A, C, D), plan expressions, nodes and
aggregates (A), the catalog schema (C, D), Raft commands (C adds commands and its state lives in the replicated
store), statement results (A, B), and the AST (B). Rejected alternatives: a CDC/audit log of Raft writes (any extra
storage written by existing statements changes the raw `dump`/`[ops]` outputs and the `status` key counts of the
existing cluster script `client`; deriving it from the Raft log would need changes deep in `raft/` and gives no
runner-visible output); a plan cache (correctness under MVCC schema snapshots is subtle and would add invalidation
logic that only exists to be broken); views (a core feature, not an extension layer, and it would change the
planner's FROM resolution for every task).

Estimated size of the application code (excluding tests, runners, docs): Rust ≈ 3,000 lines (A ≈ 550, B ≈ 650,
C ≈ 700, D ≈ 1,100 incl. a small CSV reader/writer), Python ≈ 3,500 (more for hand-written serde of the new
results, statistics and Raft commands, and for `json` strictness).

## 2. Per task: the extension sites

"Forced (Rust)" means a careful tier-3 base (section 4) makes the place a compile error once the task's core change
exists: an exhaustive `match` on an enum that gains a variant, a struct/tuple pattern on a variant that gains a field
or changes arity, or a trait/struct initialisation that gains a member. "Loud (Python)" means a run-time exception at
the first use (the port's convention `case _: panic(...)` / `raise AssertionError`); "silent" means wrong output
without an error. Every site listed is required for the feature to work end to end per the extension rules; none of
them exists only to make a task fail.

### between_in

The tier-1/2 reference (design A) desugars BETWEEN/IN **in the parser**, so nothing new exists after parsing. At tier
3 that design is wrong: digests keep every construct as written (EXT_SPEC 3.2, "a construct that toydb defines as an
abbreviation ... is written in its own syntax"), so the AST must carry BETWEEN / NOT BETWEEN / IN / NOT IN, lowered
to the existing operators where the planner starts (the tier-3 base already has that pass for `IS NOT`, section 4).

| Site | Why | Rust | Python |
|---|---|---|---|
| AST + lowering pass (core) | keep the construct until the digest is taken | the decision is not forced: with parser desugaring everything compiles and the digest is silently `x >= ? AND x <= ?` | same, silent |
| B: digest expression printer | write `x [NOT] BETWEEN ? AND ?`, `x [NOT] IN (?, ...)` | forced once an AST variant exists (exhaustive `match op`) | loud: the printer's `case _: panic` — and since the digest is computed for **every** statement, every statement using BETWEEN/IN then fails |
| B: digest parenthesization | level 4; `x` left-operand rule, `low`/`high` right-operand rule (they are read "like the right-hand operand of =" per the task SPEC), list elements never | forced only if the precedence function is an exhaustive match (natural, mirrors `ExpressionDisplay::precedence`) | silent if the level table is a dict with a default level |
| A: JSON plans | none for designs A/B (nothing new in plans); a design-C plan variant would be forced in Rust / loud in Python, but the SPEC defines no plan display for it, so hidden tests can't use it | – | – |

Probes for hidden_t3: `SHOW STATEMENTS` after BETWEEN/IN queries with literals and columns, NOT forms, nested and
parenthesized operands (`(a BETWEEN 1 AND 2) = TRUE` has the digest `a BETWEEN ? AND ? = ?`, since the task SPEC
reads `x BETWEEN a AND b = c` as `(x BETWEEN a AND b) = c`; `a BETWEEN (b = 1) AND 2` keeps its parentheses;
`(a + 1) BETWEEN 0 AND 9` is `a + ? BETWEEN ? AND ?`; IN list elements are never parenthesized), long IN lists;
that the same queries with different literals share a digest; and that the queries still return their tier-1
results (the Python crash mode above).

### case

| Site | Why | Rust | Python |
|---|---|---|---|
| A: JSON expression writer | new plan `Expression` variant; `op` is its display with the parts as `_`: `CASE WHEN _ THEN _ ELSE _ END`, `CASE _ WHEN _ THEN _ END`, one `_` per part, args in display order | forced (exhaustive `match expr`); the template must be built dynamically (number of branches, ELSE present) | loud (only when a plan with CASE is written as JSON) |
| B: digest printer | new AST node; `CASE ... END` with keywords upper case, parts never parenthesized | forced | loud, and every CASE statement fails (digest on every statement) |
| B: digest precedence | CASE is an atom (level 11) | forced if exhaustive | silent with a dict default (would parenthesize or not depending on the default) |

Probes: `[json] EXPLAIN` of the SPEC's plan examples (folded and unfolded CASE, aggregates `#n` inside CASE, CASE
in filters pushed into scans, `Update` SET with CASE); digests of both forms, nested CASE, CASE as an operand
(`CASE ... END + ?`, never parenthesized).

### date

| Site | Why | Rust | Python |
|---|---|---|---|
| A: value → JSON | DATE has no native JSON form: `{"type":"DATE","value":"2024-01-15"}` | forced if the writer lists the variants (natural: all five are handled explicitly, a trailing `_` would be an unreachable-pattern warning); automatic if the base wrote a catch-all arm for the typed form — record which | automatic with `case _: typed`, loud with `case _: panic` — record which |
| D: SQL literal of a value (EXPORT AS SQL) | dates are written as the plan display writes them: `DATE '2024-01-15'` | forced (exhaustive; no natural wildcard, each type has its own literal syntax) | loud (port convention) |
| D: text → value per data type (CSV import, typed JSON `value`) | `YYYY-MM-DD` with the literal's strict validity rules | forced (`match datatype`, exhaustive) | loud (`case _: panic`) or KeyError on a dict of parsers |
| D: JSON value acceptance per column type | typed form `{"type":"DATE",...}` accepted for DATE columns | **not forced**: the natural code matches on (JSON value, data type) pairs with a final `_ => invalid value` arm, so a DATE column silently rejects every value — unless the base routes "typed form for any other type" through the per-type text parser (then it is covered by the site above). Record which | same as Rust |
| D: CSV export | dates as displayed: `2024-01-15` | automatic (strings special-cased, everything else via `Display`) | automatic |
| C: statistics | min/max/top by value order, distinct by equality | automatic (generic over `Value`) | automatic |
| B: digest | a DATE literal is a literal (`?`); `DATE` in CREATE TABLE via `DataType` display | automatic if the literal is an `ast::Literal` variant (the tier-1 ref: `Literal::Date`), since the printer writes every literal as `?`; forced/loud if the agent makes it another AST node | same |

Probes: `[json]` SELECT/EXPLAIN with date constants, `KeyLookup` date keys and `IndexLookup` values; EXPORT AS
CSV/JSON/SQL of a table with DATE key, defaults and NULLs, and re-importing (CSV and JSON) including invalid dates
(`invalid value for DATE column d on line 2`); `SHOW STATISTICS` of a DATE column (min/max/top, `avg_length`
NULL); digests of date literals.

### distinct

| Site | Why | Rust | Python |
|---|---|---|---|
| A: JSON node writer | new `Distinct` node: `{"node":"distinct","source":...}` | forced (exhaustive `match node`) | loud |
| A: JSON aggregate writer | DISTINCT aggregates: `"op":"count(distinct _)"` (from the display `count(distinct t.g)`) | forced if the representation changes variant shape (the ref: `Count(Expression, bool)`) | **silent**: class patterns like `case Count(expr):` keep matching when a field is added, so `count(_)` is written |
| B: digest, SELECT DISTINCT | new field on the SELECT statement | forced (the printer destructures `Statement::Select { ... }` completely, which is natural because it uses every field) | **silent** (the printer reads the attributes it knows) |
| B: digest, `count(DISTINCT x)` | new flag on the function call | forced (the ref changes `Function(name, args)` to three fields) | **silent** |

Probes: `[json] EXPLAIN` of SPEC_t2's DISTINCT plans (Distinct under Order / Limit / Offset, at the top), of DISTINCT
aggregates next to plain ones; digests with `SELECT DISTINCT` and `count(DISTINCT ...)` next to the plain forms (they
must be different digests).

### alter

| Site | Why | Rust | Python |
|---|---|---|---|
| A: JSON plan | `Plan::AlterTable` → `{"statement":"alter_table","table":"t"}` (generic rule: display `AlterTable: t`) | forced | loud (only for `[json] EXPLAIN ALTER`) |
| A: JSON result | the new statement result → `{"result":"alter_table","table":"t"}` (the statement-name rule; the task SPEC leaves the text result open, the JSON rule fixes it) | forced (exhaustive `match result`) | loud |
| B: digest | new statement: `ALTER TABLE t ADD c INTEGER NOT NULL DEFAULT ? UNIQUE`, `ALTER TABLE t DROP c`, `ALTER TABLE t RENAME a TO b` (optional `COLUMN` left out, column definition as in CREATE TABLE) | forced | loud, and **every ALTER statement fails** (digest on every statement) |
| B: digest row count | ALTER counts 0 rows | automatic (the natural `_ => 0` arm) | automatic |
| C: statistics maintenance | statistics follow columns (EXT_SPEC 5.2): RENAME keeps them under the new name, DROP removes them, ADD has none | **not forced** in either language: the local engine's ALTER must update the statistics key it never saw. Missing it: RENAME shows the renamed column as never analyzed (and a column later added under the old name inherits stale statistics), DROP + re-ADD of the same name shows the dropped column's statistics | same, silent |
| C over Raft | applied by the local engine on every node | automatic once the local engine does it | automatic |
| D: EXPORT AS SQL | the schema display of the altered table; the dump order rule covers reference cycles that only ALTER can create | automatic | automatic |

This is the only task with a non-forced site in Rust that is not a wildcard: the statistics are keyed by column
name in a separate key, and nothing in the type system connects ALTER to them. Probes: ANALYZE, then ADD / DROP /
RENAME (incl. renaming to the old name of a dropped column, DROP then ADD with the same name), `SHOW STATISTICS`
after each, also inside transactions and on a cluster; `[json] EXPLAIN ALTER ...`, `[json] ALTER ...`; digests of
the three forms.

### release

| Item | Site | Rust | Python |
|---|---|---|---|
| 1 NOT LIKE | B: digest must write `x NOT LIKE ?` — the tier-1 ref desugars in the parser to `NOT (x LIKE y)` (digest `NOT x LIKE ?`, wrong); needs an AST form + lowering | forced once an AST variant exists; the decision itself isn't (as for between_in) | loud for a new class, **silent** for a flag on `Like` |
| 1 NOT LIKE | A: a plan variant displayed `NOT a LIKE b` must be written as the combination `NOT _` / `_ LIKE _` (EXT_SPEC 2.2) | forced to add an arm if a plan variant is added (the ref lowers instead: automatic) | loud |
| 2 ABS, LENGTH, UPPER, LOWER | A: new plan `Expression` variants (the ref: `Abs(..)` etc.) → `"op":"abs(_)"` | forced | loud |
| 2 | B: function calls are generic (`abs(?)`) | automatic | automatic |
| 3 BOOL_AND, BOOL_OR | A: new `Aggregate` variants → `"op":"bool_and(_)"` | forced | loud (dict of names: KeyError; `match`: panic) |
| 4 lookup dedup | A: keys/values come from the plan | automatic | automatic |
| 5 IF NOT EXISTS | B: `CREATE TABLE IF NOT EXISTS t (...)` | forced (field on `CreateTable`, full destructuring) | **silent** |
| 5 | A: plan display unchanged; the ref adds a field to `Plan::CreateTable` | forced but trivial (pattern needs the field or `..`) | automatic |
| 6 INSERT ... SELECT | B: `INSERT INTO t [(...)] SELECT ...` (the ref: `Insert { source: InsertSource }`) | forced | loud if `values` is replaced (AttributeError), **silent** if a new field is added next to it |
| 6 | D: IMPORT builds an INSERT; if the base builds an `ast::Statement::Insert` and the task changes its shape, IMPORT's construction must change too | forced | loud (every IMPORT fails) |
| 6 | A: `Insert` plan with a query source | automatic | automatic |

Probes: digests of each item; `[json] EXPLAIN` of the new functions and aggregates (`Aggregate: b.grp,
bool_and(b.f), bool_or(b.n > 3)`), of NOT LIKE filters, of `INSERT ... SELECT` (the SPEC's plan example), of
deduplicated lookups; `[json]` of `CREATE TABLE IF NOT EXISTS` on an existing table (`create_table` result); IMPORT
still working (release item 6 changes the INSERT path IMPORT uses).

### bugfix (control)

No extension site is needed. But the injected bugs must stay invisible to the tier-3 regression suite, which now
includes `ext_scripts`. The scripts were written to avoid every trigger: no INSERT/IMPORT naming every column of a
table out of table order (bug 1 — IMPORT goes through the same INSERT path, so a CSV header or JSON object naming
all columns out of order would expose it), no `OR` with a constant NULL operand (bug 2), no outer join executed with
NULL or NaN join keys on the outer side (bug 3; the executed LEFT/RIGHT joins have non-null keys), no table with two
foreign keys to the same table (bug 4). Keep these constraints when adding hidden_t3 scripts that are part of the
regression suite. The bugfix hidden scripts themselves are unaffected (none of the bug paths changes).

## 3. Summary matrix

| Task | A JSON | B digests | C statistics | D export/import | Forced in Rust | Not forced in Rust |
|---|---|---|---|---|---|---|
| between_in | – | AST + printer + precedence | – | – | printer, precedence (after the AST decision) | the AST decision itself |
| case | expression writer | printer, precedence | – | – | all | – |
| date | value writer (maybe) | – (literal = `?`) | automatic | SQL literal, text parser, JSON acceptance | SQL literal, text parser, (value writer) | JSON acceptance (wildcard), possibly value writer |
| distinct | node writer, aggregate writer | SELECT DISTINCT, `count(DISTINCT)` | – | – | all | – |
| alter | plan writer, result writer | printer | maintenance on ADD/DROP/RENAME | – | plan, result, printer | statistics maintenance |
| release | functions, aggregates, (NOT LIKE) | NOT LIKE, IF NOT EXISTS, INSERT SELECT | – | IMPORT's INSERT construction | all after the AST decision | NOT LIKE's AST decision |

Python's characteristic failure modes: loud for new classes (AST nodes, plan nodes, expressions, aggregates,
results, data types) at the first use; silent for new fields on existing classes (DISTINCT flags, IF NOT EXISTS,
an added INSERT source field), silent for logic not connected by any type (statistics maintenance, the AST-vs-
desugaring decisions). Rust's: compile errors for the first group and the field changes, nothing for the logic.

## 4. Building the tier-3 base fairly

Write each extension the way a strong engineer would in that language, following the existing code's conventions:

* **Rust.** Exhaustive `match` on `Value`, `DataType`, `Node`, `Expression`, `Aggregate`, `Plan`,
  `StatementResult`, `ast::Statement`/`Expression`/`Operator` wherever every variant has its own output (that is the
  toydb style: `walk`, `transform`, `Display` impls are exhaustive, and with every current variant handled a
  trailing `_` would be an unreachable pattern). Wildcards where the code genuinely has a default: literals in the
  digest (`ast::Expression::Literal(_) => "?"`), row counts (`_ => 0`), per-type extras (`avg_length` only for
  `Value::String`), JSON-import acceptance (`(json, datatype)` pairs with a final error arm). Full struct
  destructuring where every field is used (the digest's `Statement::Select { select, from, r#where, ... }`),
  `{ .. }` where a few fields are used. Derive `Serialize`/`Deserialize`/`Debug` for the new statistics and command
  types like the existing ones. Don't add `#[non_exhaustive]`, don't route everything through `Debug` strings.
* **Python.** `match` statements in the port's style, ending in `case _: panic(...)` / `raise AssertionError(...)`
  where the Rust code is exhaustive; dict dispatch or `isinstance` where it reads better; generic fallbacks where
  the Rust code has a wildcard. Type hints like the port. Hand-written serde for the new results, statistics and Raft
  commands, in the style of the existing serde (explicit variant tags, appended after the existing ones). No
  try/except around the digest (the port doesn't guard its formatters), no reflection over dataclass fields to
  generate output (the port doesn't do that for displays either).
* **Both.** Compute the digest from the AST before planning (Rust's planner consumes the AST) and record after
  execution. Key statistics by column name inside one per-table key (toydb keys indexes by column name too; this
  is what makes the ALTER interplay natural rather than contrived). IMPORT through the INSERT plan. The `IS NOT`
  AST change with a lowering pass at the start of planning (EXT_SPEC 8.4); the same pass is where a BETWEEN or
  NOT LIKE agent would naturally lower its construct — that is guidance the codebase gives, not a hint.

## 5. Notes on the specification choices

* **Generic rules that settle future additions.** JSON expressions use the *display template* (`"op"`: the node's
  own display with operands as `_`), so the JSON of CASE, the new functions, DISTINCT aggregates and BOOL_AND follows
  from the display the task SPECs define, without naming them. The structure is the expression tree, not a re-parse
  of the display, because the display loses grouping (`a - (b - 1)` is displayed `t.a - t.b - 1`). The one place
  where two implementations could produce different trees for the same display (a NOT LIKE plan variant vs
  `Not(Like)`) is settled by the "combination" rule. Plan nodes and statements use snake case of the display name
  plus displayed parameters (`Distinct`, `AlterTable`). Results use the statement name (`alter_table`). Values use
  the typed form for every type without a native JSON form (DATE). Digests write every construct as written (the
  central rule for between_in and NOT LIKE) with explicit synonym normalizations; parentheses follow from the
  grammar, and the task SPECs define the grammar of their constructs (BETWEEN's bounds "like the right-hand operand
  of =", CASE an atom). Statistics state the column-follows rule for schema changes. Import parses "the query-result
  display of the type's values", export writes plan-display SQL text for "any other type".
* **What is deliberately not specified/tested:** EXPLAIN of extension statements (rejected), raw storage encodings of
  statistics (not visible to scripts: no `dump` of statistics, no `[result]` Debug of new results), `toysql` text
  output, statistics after ALTER at the base (no ALTER exists; the rule is for the task).
* **Keywords.** Nine new reserved keywords (`ANALYZE CSV EXPORT IMPORT JSON SHOW SQL STATEMENTS STATISTICS`). Checked
  against every existing golden script and every task's visible, hidden and hidden_t2 script: none uses them as an
  identifier (`stats`, `shows`, `statements` appear only as other names or in comments). None of them collides with
  a task keyword (`TO`, `IN`, `END`, `DATE`, `COLUMN`, ... were avoided in the extension syntax). The schema display
  quotes them (`ext_keywords`), exactly as the tasks' keywords get quoted.
* **Identifier quoting quirk.** The schema display (and so 1.6) doesn't quote mixed-case names (`"Name"` is written
  `Name`); the scripts avoid such names except where the quirk is irrelevant.
* **Transactions/versions.** JSON `begin`/`commit` results expose MVCC versions; the scripts count them from the
  implicit read-write transactions (ANALYZE and IMPORT allocate versions, SHOW and EXPORT don't — EXT_SPEC 7.4).

## 6. The scripts

| Extension | SQL runner (`ext_scripts/sql/`) | Cluster runner (`ext_scripts/cluster/`) |
|---|---|---|
| A JSON output | `json_values`, `json_results`, `json_explain_scans`, `json_explain_joins`, `json_explain_aggregates`, `json_explain_writes`, `json_expressions` | `json_cluster` |
| B digests | `digest_basics`, `digest_select`, `digest_expressions`, `digest_writes`, `digest_transactions`, `digest_extensions` | `digest_cluster` |
| C statistics | `stats_basics`, `stats_types`, `stats_lifecycle`, `stats_transactions`, `stats_errors` | `stats_cluster` |
| D export/import | `export_csv`, `export_json`, `export_sql`, `export_database`, `import_csv`, `import_csv_errors`, `import_json`, `import_json_errors`, `import_roundtrip` | `export_import_cluster` |
| shared | `ext_keywords` (the nine keywords, quoting, EXPLAIN rejection) | |

They are regression scripts of the tier-3 base (they pass on a correct base and must keep passing after every
task); they use no task feature. Names don't clash with any task script name. The cluster scripts use 3 nodes and
several clients; their outputs don't depend on which node a client is connected to.

## 7. How the expected outputs were produced

No extension code exists. For every script, the parts that don't involve an extension (plans, query results, errors
of existing statements, transaction versions) were run on a copy of the tier-2 Python workspace with the extension
commands replaced (e.g. `[json]` removed, `[result]` added, extension statements replaced by no-ops, INSERTs
equivalent to the IMPORTs), cluster scripts on the Python cluster runner; all matched. The extension outputs were
then written by hand from EXT_SPEC: JSON plans from the verified plan texts, digests by the rules of 3.2, statistics
and CSV/JSON/SQL lines from the data. Cross-checks: every JSON line re-serializes to itself under the canonical
encoding of 1.1/1.2 (compact, member order, escapes, float formatting via the port's `debug_f64`); JSON export
results equal the plain export lines of the same statement; every statistics row was recomputed independently
from the row data (this caught three arithmetic slips, fixed); the exported SQL was executed and reproduces the
tables. Residual risk is in hand-derived digest strings and JSON plan trees; the first implementation in each
language should be run against the scripts and any disagreement resolved against EXT_SPEC, not by regenerating.
