# alter — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation.
There is no `SPEC_t2.md`, and there is **no `SPEC_t3.md`** either (see "SPEC" below).

References: `tiers/t3/refs/alter/{rust,python}`. Each is a `cp -a` of `tiers/t3/{rust,python}`, plus the tier-2
reference patch (adapted, see below), plus the tier-3 changes below. Patches: `ref/t3-rust.patch` and
`ref/t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task`, run in `tiers/t3/`, applied with `patch -p1`
inside a base copy; verified to reproduce both refs exactly). Line counts: `ref/STATS.md`. Hidden tier-3 scripts:
`hidden_t3/sql/` (5) and `hidden_t3/cluster/` (1).

## Headline: the compiler finds four sites, and nothing finds the statistics in either language

ALTER TABLE adds a new statement, a new plan, a new statement result and a new Raft command. The tier-3 base
consumes all of them in **exhaustive** places: the JSON result writer, the JSON plan writer, the digest printer and
the `IS NOT` desugaring pass. It also has one place that nothing connects to ALTER: column statistics are stored
per table, keyed by **column name**, in a separate catalog key. EXT_SPEC 5.2 says they follow the columns: a
renamed column keeps them, a dropped column loses them, and an added column has none.

* **Rust**: the tier-2 reference does not compile on the tier-3 base. It fails with exactly 4 × E0004, one per
  exhaustive site, and each error names its site. Once those four arms exist, everything compiles, and the 12
  tier-1, 4 tier-2 and 3 of the 6 tier-3 scripts pass. The statistics maintenance is **not forced**. Without it, a
  renamed column shows as never analyzed, and a column added later under its old name (or a dropped and re-added
  column) shows the stale statistics of the old column. The output is silently wrong, the regression suite stays
  green, and only hidden_t3 catches it (mutant R1).
* **Python**: the tier-2 reference imports, and the whole tier-3 regression suite passes (407/407). But **every**
  ALTER TABLE, and every `EXPLAIN ALTER TABLE`, then fails: the session computes a digest for every statement
  before it executes it, and the digest printer ends in `case _: panic("unknown statement ...")`. On a cluster the
  server's session thread dies, and the client sees `invalid data: Io { ... UnexpectedEof ... }`. That is loud, and
  the task's **visible script** shows it. So in Python one site is effectively forced by the visible test. The two
  JSON sites are loud only through `[json]` output, and nothing but hidden_t3 reaches them. The statistics are
  silent, exactly as in Rust (mutant P1).

alter is the task where Python's tier-2-only failure is the most visible: 0/17 on the tier-1/2 scripts (every
ALTER panics), compared with 5/12 for distinct. It is also the task with the one non-forced Rust site that is
not a wildcard: R1 is what an agent that only follows the compiler produces.

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" means a `cp -a` of the tier-3 base with the tier-2 reference patch applied. Neither patch applied
cleanly, because the tier-3 base changed the context of the same lines. The rejected hunks were re-applied by hand
with the same content, and no tier-3 logic was added:

* **Rust**: 13 rejected hunks:
  * `format.rs` (2): the new arm goes next to `SetTableStatistics`.
  * `engine.rs` (2), `local.rs` (1), `raft.rs` (1), `types/mod.rs` (1): imports and doc comments.
  * `raft.rs` (1): `Write::AlterTable` is appended **after** `SetTableStatistics`.
  * `session.rs` (1): `StatementResult::AlterTable` is appended after `Export`.
  * `lexer.rs` (3): `Add`/`Alter` go before `Analyze`.
  * `schema.rs` (1): the base already has `Table::write_create_table` with a value-format closure, and
    `format_ident` already lives in the lexer. So the factored-out column formatter became
    `Column::write_definition(f, primary_key, format_value)`.
* **Python**: 17 rejected hunks:
  * `format.py` (2) and `engine.py` (2).
  * `raft.py` (6): `Write.AlterTable` becomes variant **9**, after `SetStatistics`. The trailing `case _:` of
    `Write.deserialize` now decodes `SetStatistics`, so `case 8:` is made explicit and the new variant takes over
    `case _:`. This is the same trap as at tier 2.
  * `session.py` (4): `StatementResult.AlterTable` becomes variant **12** (tier 2: 10, which is now `Analyze`).
  * `lexer.py` (1).
  * `schema.py` (1): the duplicated `format_ident` was dropped, and `Column.format` takes `format_value`.
  * `test_lexer.py` (1): the keyword count goes 75 → 80.

The snapshots were taken right after this, before any tier-3 change, and graded with `tiers/t3/grade.py`.
"tier-1/2 (17)" means the visible script, the 12 hidden scripts and the 4 hidden_t2 cluster scripts.

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | **compile error**: 4 × E0004 in lib (the same 4 again in lib test): `sql/json.rs:48` `StatementResult::AlterTable` not covered (`json::result`); `sql/json.rs:94` `Plan::AlterTable` (`json::plan`); `sql/parser/ast.rs:127` `Statement::AlterTable` (`Statement::desugar`); `sql/parser/digest.rs:31` `Statement::AlterTable` (`digest::digest`) | ok (compile and import) |
| regression | not run (build failed) | **407/407**: no existing test catches anything |
| tier-1/2 (17) | 0/17 (build failed) | **0/17**, **runtime error**: `Panic: unknown statement AlterTable { ... }` from `digest.digest`'s `case _:` at the first ALTER, or the first `EXPLAIN ALTER`, of every script (26 panics in the log). In the 4 cluster scripts the server session dies and the client gets `invalid data: Io { ... UnexpectedEof ... }` (`alter_cluster_errors`: `BrokenPipeError`) |
| hidden_t3 (6) | **0/6** (build failed) | **0/6**, all **runtime errors** |
| `sql/alter_ext_stats` | compiler | runtime error: digest panic at the first `ALTER TABLE emp RENAME COLUMN salary TO pay` |
| `sql/alter_ext_stats_txn` | compiler | runtime error: digest panic at `a:> ALTER TABLE t RENAME COLUMN v TO w` |
| `sql/alter_ext_json` | compiler | runtime error: digest panic at the first `[json]> ALTER TABLE item ADD COLUMN ...` |
| `sql/alter_ext_export` | compiler | runtime error: digest panic at the first ALTER of the setup |
| `sql/alter_ext_digests` | compiler | runtime error: digest panic at `alter table EMP add column Bonus ...` |
| `cluster/alter_ext_cluster` | compiler | runtime error: the server session thread dies at `c2:[json]> ALTER TABLE t RENAME COLUMN v TO label`, and the client gets `invalid data: Io { ... UnexpectedEof ... }` |

So a tier-2-only solution fails at tier 3:
* in Rust, by **compile error** only;
* in Python, by **runtime error** in every script (tier 1, 2 and 3), at the first ALTER;
* by **no existing test** in either language (Python regression 407/407).

Behind those first failures sit the sites that are only caught once the first one is fixed. They are measured by
the mutants below, which are the references with one tier-3 site reverted: the statistics are silent in both
languages, and the JSON sites are loud in Python only under `[json]`.

## Sites the change must touch

"Forced" = Rust compile error. "Loud" = Python run-time exception at the first use. "Silent" = wrong output with no
error. "Automatic" = nothing to do. The last column says how a **tier-2-only solution** is caught at that site.
"Existing test" means the tier-3 regression suite: unit tests plus the tier-2 and extension golden scripts.

### Tier-1 core (unchanged from tier 1; see `NOTES.md`, "Where a correct implementation must touch")

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 1 | Lexer: ADD, ALTER, COLUMN, RENAME, TO | `parser/lexer.rs` | `parser/lexer.py`; `test_lexer.py` keyword count 75 → 80 | has it |
| 2 | AST: `Statement::AlterTable` + three actions | `parser/ast.rs` | `parser/ast.py` | has it |
| 3 | Parser: `parse_alter_table`, the syntax errors | `parser/parser.rs` | `parser/parser.py` | has it |
| 4 | Planner: `build_alter_table` (table lookup, PK rejection, shared column building, default evaluation) | `planner/planner.rs` | `planner/planner.py` | has it |
| 5 | Plan: `Plan::AlterTable`, optimize pass-through, display `AlterTable: <t>` | `planner/plan.rs` | `planner/plan.py` | has it |
| 6 | Executor + `ExecutionResult::AlterTable` | `execution/executor.rs` | `execution/executor.py` | has it |
| 7 | Session: `StatementResult::AlterTable`, `TryFrom<ExecutionResult>` | `execution/session.rs` | `execution/session.py` | has it |
| 8 | Catalog interface (`alter_table` / `add_column`, `drop_column`, `rename_column`) | `engine/engine.rs` | `engine/engine.py` | has it |
| 9 | Local engine: checks, row rewrite, index build/delete/move, schema write | `engine/local.rs` | `engine/local.py` | has it |
| 10 | Schema: `Alteration`, `Table::validate` reuse, column formatting | `types/schema.rs` | `types/schema.py`, `planner/plan.py` (`AlterTableAction`) | has it |

### Tier 2 (unchanged; see `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 11 | Raft `Catalog` impl, `Write::AlterTable` command, state machine arm | `engine/raft.rs` (forced) | `engine/raft.py` (hand serde; variant 9 at tier 3) | has it |
| 12 | Server → client serde of `StatementResult::AlterTable` and `Plan::AlterTable` | derived | `session.py` (variant 12 at tier 3), `plan.py` | has it |
| 13 | Raft log formatter, `toysql` message, docs | `encoding/format.rs`, `bin/toysql.rs`, `docs/` | `encoding/format.py`, `bin/toysql.py` | has it |

### Tier 3: extension sites

| # | Site | Why | Rust | Python | Tier-2-only solution caught by |
|---|---|---|---|---|---|
| 14 | **B: digest printer** (`digest::digest` / `digest.digest`) | `ALTER TABLE <t> ADD <column as in CREATE TABLE>` (types by schema name, constraints in the fixed order, literals `?`), `ALTER TABLE <t> DROP <c>`, `ALTER TABLE <t> RENAME <a> TO <b>`; the optional `COLUMN` is left out, names are quoted by 1.6 (also the new keywords: `"to"`, `"column"`); EXT_SPEC 3.2 "a statement added later" | `sql/parser/digest.rs`: **forced** (E0004 at 31). The content is not checked, e.g. keeping `COLUMN` compiles | `sql/execution/digest.py`: **loud and total**. The digest is taken for **every** statement, so every ALTER and every `EXPLAIN ALTER` panics | Rust: **compiler**. Python: no existing test; caught by the task's **visible script**, all 12 tier-1 hidden scripts, all 4 hidden_t2 scripts and all 6 hidden_t3 scripts |
| 15 | AST desugaring (`Statement::desugar` / `Planner.desugar`, the `IS NOT` lowering) | the ADD column's `DEFAULT` expression is lowered like CREATE TABLE's | `sql/parser/ast.rs`: **forced** (E0004 at 127). A pass-through arm is also correct, because the planner lowers a standalone `IS NOT` itself (`planner.rs` `build_expression`); the ref desugars the default, like CREATE TABLE | `sql/planner/planner.py`: **automatic** (`case _: return statement`, and the planner lowers standalone `IS NOT`); the ref adds the same case as Rust | Rust: compiler. Python: nothing to catch. `alter_ext_digests` runs `DEFAULT NULL IS NOT NULL` |
| 16 | **A: JSON result writer** (`json::result` / `result_to_json`) | `{"result":"alter_table","table":<stored name>}`: the statement-name rule (leading keywords `ALTER TABLE`) plus `"table"` because it acts on one table (EXT_SPEC 2.1) | `sql/json.rs`: **forced** (E0004 at 48) | `sql/execution/json.py`: **loud**, but only when an ALTER result is written as JSON (`[json]`, `toysql !format json`); in a cluster it is raised in the client | Rust: **compiler**. Python: **nothing but hidden_t3** (mutant P2 fails 2/6) |
| 17 | **A: JSON plan writer** (`json::plan` / `plan_to_json`) | `{"statement":"alter_table","table":<t>}`: snake case of the display name `AlterTable: t`, no node tree below it (EXT_SPEC 2.2, "a plan added later") | `sql/json.rs`: **forced** (E0004 at 94) | `json.py`: **loud**, only for `[json] EXPLAIN ALTER ...` | Rust: **compiler**. Python: **nothing but hidden_t3** (mutant P3 fails 2/6) |
| 18 | **C: statistics maintenance** (the local engine's DROP/RENAME COLUMN) | statistics follow the columns (EXT_SPEC 5.2): RENAME moves the column's entry to the new name, DROP removes it, ADD has none. The entry is keyed by column name inside the table's `Key::Statistics`, which ALTER never touched before | `sql/engine/local.rs` (`alter_column_statistics`): **not forced**, nothing in the types connects ALTER to the statistics key | `sql/engine/local.py` (`_alter_column_statistics`): **silent** | **nothing but hidden_t3** in either language: R1 and P1 fail 3/6 (`alter_ext_stats`, `alter_ext_stats_txn`, `alter_ext_cluster`) with silently wrong statistics; no existing test, no tier-1/2 or visible script runs ANALYZE |
| 19 | C over Raft | the statistics change is part of the ALTER's apply on every node | automatic once 18 is in the local engine | automatic | – |
| 20 | B: digest row count | ALTER counts 0 rows, also when it rewrites them | automatic (`result_rows` `_ => 0`) | automatic (`row_count` `case _: return 0`) | – |
| 21 | A: JSON of results and plans of altered tables | labels and values of the new definition, `index_lookup` on renamed/added columns, `update` `set` names | automatic | automatic | – |
| 22 | D: EXPORT (CSV header, JSON members, AS SQL schema display with SQL-literal defaults, dump order with reference cycles that only ALTER can create) | generic over `Table`/`Value` | automatic | automatic | – |
| 23 | D: IMPORT | goes through the INSERT path with the current schema and defaults | automatic | automatic | – |
| 24 | The new keywords as names | `format_ident` uses the lexer's keyword table (digests, schema display, EXPORT AS SQL) | automatic | automatic | – |
| 25 | `toysql !format json`, cluster runner `[json]` | the same writers as 16/17, after the tier-2 serde (12) | covered by 16/17 | covered by 16/17 | as 16/17 |

So Rust's compiler names four tier-3 sites (14–17) and stays silent about the one that needs real logic (18). In
Python, the visible script forces 14 (every ALTER panics without it), 16/17 are loud only under `[json]`, and 18 is
silent. Sites 19–25 need nothing in either language.

### Mutants (each is the full reference with one site reverted; graded on all 23 scripts)

| Mutant | Site | tier-1/2 (17) | hidden_t3 (6) | regression | how |
|---|---|---|---|---|---|
| Rust R1: no statistics maintenance (the "follow the compiler" solution: tier-2 patch + the four forced arms) | 18 | 17/17 | **3/6**: fails `alter_ext_stats`, `alter_ext_stats_txn`, `alter_ext_cluster` | 484/484 | compiles, no warning, **silent**: `'pay', NULL, ...` for the renamed column, `'salary', 4, 1, 2, 100, 200, 100, 2, NULL` (the stale statistics of the old column) for the column added under the old name |
| Python P1: no statistics maintenance | 18 | 17/17 | **3/6**: the same three | 407/407 | **silent**, byte-identical to R1 |
| Python P2: no `AlterTable` arm in `result_to_json` | 16 | 17/17 | **4/6**: fails `alter_ext_json`, `alter_ext_cluster` | 406/407 (only the ref's own `test_json` result case) | loud: `Panic: unknown statement result AlterTable(name='item')`; in the cluster raised in the client |
| Python P3: no `AlterTable` arm in `plan_to_json` | 17 | 17/17 | **4/6**: fails `alter_ext_json`, `alter_ext_cluster` | 406/407 (only the ref's own `test_json` plan case) | loud: `Panic: unknown plan AlterTable(...)` at the first `[json]> EXPLAIN ALTER` |
| Python tier-2-only (= no digest arm) | 14 | 0/17 | 0/6 | 407/407 | loud everywhere, see step 3 |

R1 is the mutant that matters for the experiment. It is the natural end state of a Rust agent that ports its
tier-2 solution by fixing compile errors, and it fails only the three hidden_t3 scripts that ANALYZE before an ALTER.

## Hidden tier-3 scripts (`hidden_t3/`)

Every script runs ALTER TABLE through an extension. Each one fails on the base (0/6 in both languages: `ALTER` is
not a keyword there), on the Rust tier-2-only reference (build) and on the Python tier-2-only reference (digest
panic). The names are prefixed `alter_ext_` and are unique across `visible/`, `hidden/`, `hidden_t2/` and the
extension scripts.

| Script | Probes |
|---|---|
| `sql/alter_ext_stats` | ANALYZE, then `[header] SHOW STATISTICS` after each kind of change: RENAME (statistics under the new name, same position); ADD under the old name (none; backfill and INSERT change nothing); DROP + ADD of the same name (none); DROP, then RENAME of another column to the dropped name; a three-step swap of two names; RENAME of the primary key; failing ALTERs (duplicate name, PK drop, UNIQUE backfill) change nothing; a re-ANALYZE covers the added column's backfilled values; DROP TABLE of an altered table removes its statistics |
| `sql/alter_ext_stats_txn` | uncommitted RENAME + DROP seen only by their transaction; a transaction that began before the COMMIT keeps the old columns and statistics; ROLLBACK of DROP + ADD of the same name restores the dropped column's statistics; ANALYZE inside a transaction after an ADD (NaN backfill) and its own INSERT, then a RENAME in the same transaction, invisible to another session until COMMIT; `[json] SHOW STATISTICS` (typed NaN as max and top, `avg_length` 4/3); a read-only transaction's ALTER fails with `read-only transaction` and leaves the statistics |
| `sql/alter_ext_json` | `[json]` results of ADD/RENAME/DROP (`alter_table`, table name as stored for `Item`, `ITEM`, `"Stock"`); errors under `[json]` (unknown column, unknown table, NOT NULL backfill on `Stock`); `[json] EXPLAIN` of all three actions (`{"statement":"alter_table","table":...}`, the table unchanged); `[plan,json]` (plan display first); `[json]` SELECT with renamed/added columns and backfilled values (incl. the quoted keyword `Stock.column`); `[json] EXPLAIN` of index lookups through the renamed and the added column, an UPDATE of a renamed column (`"set":[{"column":"label",...}]`), a filter on a renamed quoted column; ALTER in a transaction and its ROLLBACK |
| `sql/alter_ext_export` | EXPORT AS CSV / JSON / SQL of a table with a renamed, a dropped and three added columns (reference default, `NOT NULL DEFAULT NAN`, quoted keyword `"to"` with `'it''s'`): header and members by stored name, backfilled values, `schema` vs `AS SQL` defaults (`NaN` vs `NAN`, `'it\'s'` vs `'it''s'`); IMPORT CSV/JSON by the new names (the old names are unknown columns), defaults of the added columns filled in, the added reference column's check (`reference 9 not in table dept`) and its index (`row referenced by emp.id=6`); `EXPORT AS SQL` of a reference cycle `a ↔ b` that only ALTER can create (broken by name: `a` first) |
| `sql/alter_ext_digests` | digests of ADD (letter case, `COLUMN` left out, `INT`/`VARCHAR`/`DOUBLE`/`BOOL`/`TEXT` by schema name, constraints reordered, `-?`, `(? + ?) * -?`, `? IS NOT NULL`, `NULL` only if written, `REFERENCES`), DROP, RENAME (mixed case, quoted new keywords `"column"`, `"to"`); same digest for different literals and spellings; errors counted (duplicate column, UNIQUE backfill, PK, unknown column, unknown table, duplicate rename target); parse errors not recorded; `EXPLAIN ALTER`, `[plan]` ALTER (recorded once); ALTER rows are 0, also for a backfill of 3 rows; a rolled-back ALTER stays counted; `[header] SHOW STATEMENTS` of all 23 digests |
| `cluster/alter_ext_cluster` | 3 nodes, 3 clients: ANALYZE on c1, `[json]` RENAME on c2, statistics under the new name on c3; EXPLAIN and `[json] EXPLAIN` of an ALTER through the client (plan received from the server), `[json] EXPLAIN` of an index lookup on the renamed column; DROP + ADD of the same name in a transaction on c3 (none in it, the old ones on c1 until COMMIT, none on c2 after it); a failing ALTER (apply-side error) and a rolled-back ALTER change nothing; ANALYZE on c2 covers the added column; per-connection digests with the ALTERs each client executed |

Expected outputs were derived by hand first: statistics from the data, digests by EXT_SPEC 3.2, JSON from 2.1/2.2,
and export lines by 1.2–1.4 and 6.1. The plan displays behind the JSON plans of `alter_ext_json` were
cross-checked against an equivalent **created** table on a copy of the tier-3 Python base. They matched the
derivation. In the first run, 5/6 passed on the Rust reference. The one mismatch was my own error in the script, not
in the expected output: I had written the second (failing) ADD of `alter_ext_digests` with `DEFAULT 5`, which is a
different digest from `DEFAULT -1` (`?` vs `-?`). I changed it to `DEFAULT -5`, which is what that block is meant
to show, and regenerated nothing. After that, 6/6 passed on both references. Two version-dependent JSON lines
(`begin`/`rollback`) were taken out of `alter_ext_json` before the first run. They depend on how many failed
statements allocated versions, which is existing behaviour and not about ALTER. The scripts respect the bugfix
task's regression constraints: no INSERT/IMPORT naming all columns out of order, no `OR` with a constant NULL,
no outer joins, no table with two foreign keys to the same table.

### Discrimination (`tiers/t3/grade.py`; tier-1/2 = visible + 12 hidden + 4 hidden_t2)

| workspace | tier-1/2 (17) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|
| ref Rust | 17/17 | 6/6 | 484/484 (479 + 3 digest cases + 2 JSON tests) |
| ref Python | 17/17 | 6/6 | 407/407 (406 + the tier-1 ref's `test_alter_table`; the new cases are sub-tests) |
| tier-2-only Rust | build fails (4 × E0004) | 0/6 | not run |
| tier-2-only Python | 0/17 (runtime error) | 0/6 (runtime error) | 407/407 |
| base Rust (copy of `tiers/t3/rust`) | – | 0/6 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | 0/6 | 406/406 |
| R1, P1, P2, P3 | see "Mutants" | | |

Both references pass the same expected files, so their output is byte-identical.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md and EXT_SPEC.md:

* The JSON result is the rule for "a statement added later": the statement name is its leading keywords `ALTER
  TABLE` → `alter_table`, without the table name and the operands after it, plus `"table"` because it acts on
  one named table.
* The JSON plan is the rule for "a plan added later, displayed `Name: t`": SPEC.md defines the display
  `AlterTable: <t>`, so the JSON is `{"statement":"alter_table","table":"t"}` with no `source`.
* The digest is the rule for "a statement added later": its syntax with optional words left out (SPEC.md: `COLUMN`
  is optional), literals as `?`, and column definitions written as in CREATE TABLE.
* The statistics are covered by EXT_SPEC 5.2's explicit rule for definition changes ("they follow the columns"),
  with the transactional behaviour of 5.2 ("part of the catalog and transactional, exactly like table schemas").
  The design notes list this rule as written for this task.
* Export, import, the quoting of the new keywords and the row count of 0 use only existing rules.

The one interplay the specs leave open, ANALYZE concurrent with an uncommitted ALTER of the same table, is not
tested. As at tier 2, an addendum that points at the extensions would point agents at exactly what the experiment
measures.

## Reference changes at tier 3 (beyond the adapted tier-2 patch)

* Rust (app 52 / 4, tests 13 / 1, docs 2):
  * `json.rs`: the `AlterTable` result and plan arms (4), plus a result `test_case` and an `alter_table` plan
    test.
  * `digest.rs`: the `AlterTable` arm, reusing the CREATE TABLE `column()` printer (11 + an import re-wrap), plus
    3 digest test cases.
  * `ast.rs`: `Statement::desugar` desugars the ADD column's default (11).
  * `local.rs`: `alter_column_statistics`, called at the end of `drop_column` and `rename_column` (24 / 2).
* Python (app 44 / 0, tests 8, docs 3 / 1):
  * `json.py`: the two arms (4).
  * `digest.py`: the `AlterTable` case and `format_alter_action`, reusing `format_column` (17).
  * `planner.py`: the desugar case for ADD (3).
  * `local.py`: `_alter_column_statistics` and its two calls (20).
  * Tests: 3 cases in `test_digest.py`, 1 plan case and 1 result case in `test_json.py`.
* Both READMEs, in the statistics paragraph: "They belong to the columns: `ALTER TABLE` keeps a renamed column's
  statistics under its new name and removes those of a dropped column."
* The wire indices of the new variants are the ones the tier-3 base leaves free: Rust/Python `Write::AlterTable` =
  9 and `StatementResult::AlterTable` = 12. `Plan::AlterTable` is unchanged from tier 2, because the tier-3 base
  added no plan variant.
