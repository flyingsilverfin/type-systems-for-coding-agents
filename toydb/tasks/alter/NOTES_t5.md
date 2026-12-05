# alter — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get the unchanged `SPEC.md` and the tier-2 README; the tier-5 rules reach them only
through the code and its doc comments (`EXT5_DOCS.md`). There is **no `SPEC_t5.md`** (see "SPEC" below).

References: `tiers/t5/refs/alter/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference patches,
adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (`diff -ruN -x target -x
__pycache__ -x task`, run in `tiers/t5/`; they reproduce both refs exactly from the base, checked). Hidden tier-5
scripts: `hidden_t5/sql/` (21) and `hidden_t5/cluster/` (1), one per tier-5 site. Per-site data: `sites_t5.json`.
Line counts: `ref/STATS.md`, section "Tier 5". The refs' Rust `target/` was deleted afterwards.

## Headline: four forced sites, eight silent ones, and the silent ones are mechanical rejections and copies

ALTER TABLE is a new statement, statement result, access and catalog operation, and at tier 5 its ADD action
inherits a new column constraint (`CHECK`) from the shared CREATE TABLE column parser. The tier-5 layers touch it in
three ways:

* **Exhaustive matches over `ast::Statement` / `StatementResult`** (privileges, audit, pgwire): the Rust
  tier-4-only build **does not compile**: exactly 4 × E0004 (`privileges.rs:126` `collect_accesses`,
  `privileges.rs:238` `requirement`, `audit.rs:85` `statement_name`, `pgwire/connection.rs:759` `command_tag`), lib and
  lib test. In Python the same four are `case _: panic`, and two of them (the privilege requirement, before
  anything is executed; the accesses and statement name, when the audit log records the statement) are reached by
  **every** ALTER, also by `admin`: every earlier-tier script fails with `Panic: unknown statement AlterTable` at its
  first ALTER, the visible script included. The content of the arms is not checked in either language.
* **Rules about "a statement added later that changes a table's definition / drops / renames / adds columns"**
  stated only in module docs, with no code at base (EXT5_DESIGN_NOTES §3): the materialized-view dependency check
  (M1), the CHECK-constraint column dependency (C2), the policy column dependency (P3), and the CHECK constraints of an
  added column (C3). Nothing connects ALTER to them: **silent in both languages** (the ALTER succeeds). C3 has three
  satellite sites in the tier-4 traversals that only matter once C3 is done (the parameter check and the prepared
  substitution over the added column's CHECK conditions: loud panics when missed; LINT of them: silent).
* **Lists and classifications**: the `toydb_keywords` rows (S1: Rust `Keyword::ALL`, silent; Python automatic, and
  then three existing golden scripts and one unit test that pin the keyword set fail) and `ALTER`'s category
  `statement` (S2: silent in both).

Everything else (owner/grants/constraints/policies kept, profiles, backups, system tables, digests and FORMAT of
the CHECK constraints) is automatic in both languages for the reference design (an in-place rewrite of the table
definition), and has one hidden script each to catch designs that break it.

So the tier-5 picture repeats tier 4's, with more sites: the compiler finds 4 of the 12 tier-5 sites that need code,
Python's run-time errors find the same 4 (two of them at the first ALTER of any script), and the other 8 — all of
them mechanical once found (a rejection with a given message and order, a copy of CREATE TABLE's constraint
handling, a list entry, a set entry) — are found by neither.

## Step 1: porting the tier-4 patches

`patch -p3` on fresh `cp -a` copies. Many hunks applied with offsets or fuzz (inspected); fuzzed or rejected hunks
were re-placed by hand with unchanged content, except where the tier-5 base forced a different position:

* Rust `src/sql/engine/raft.rs`: `Write::AlterTable` applied with fuzz 2 **into the `Read` enum** again (after tier 5's
  `ListMaterializedViews`); moved to the end of `Write`, after tier 5's `DropMaterializedView` (derived index 22; tier
  4: 11). The import hunk was rejected (tier 5 rewrote the import list). The state-machine arm landed correctly
  after `DropMaterializedView`.
* Rust `src/encoding/format.rs` (2 hunks, the Raft write display), `engine/engine.rs`, `engine/local.rs`,
  `execution/prepared.rs`, `sql/types/mod.rs`, `planner/plan.rs`, `parser/digest.rs`, `parser/format.rs`: import
  hunks re-placed into tier 5's import lists; the `Key` doc comment of `local.rs`.
* Rust `src/sql/execution/session.rs`: `StatementResult::AlterTable` appended after tier 5's `DropMaterializedView`
  (index 28; tier 4: 17). `src/sql/json.rs`: the result arm, the result `test_case` and the plan test re-placed after
  tier 5's materialized-view results. `src/sql/parser/format.rs`: the round-trip case after tier 5's two.
* Rust `src/sql/parser/lexer.rs`: `Column` (after tier 5's `Check`) and `Rename` (after `Refresh`) re-placed; tier 5
  already has `To` (GRANT ... TO), so the tier-4 `To` hunks were dropped: the task adds **four** keywords at tier 5.
  `Keyword::ALL` was **not** touched in this step (it is tier-5 site S1).
* Rust `src/sql/planner/planner.rs`: the tier-4 `build_column` refactor re-done on tier 5's `build_create_table`
  (which now returns `checks` and desugars the column default itself); `build_alter_table` added unchanged.
* Rust `src/sql/execution/lint.rs`: the "alter table default" test case re-placed after tier 5's "create table checks".
* Python `toydb/sql/engine/raft.py`: `Write.AlterTable` is variant **22** (tier 5 appended `CreateUser` 11 ...
  `DropMatView` 21); tier 5's `Write.deserialize` again decodes its last variant in `case _:`, so `case 21:` was made
  explicit and `AlterTable` takes over `case _:` (the trap of tiers 2-4); bound `invalid_variant(index, 23)`.
* Python `toydb/sql/execution/session.py`: `StatementResult.AlterTable` is variant **28**, bound 29.
* Python `format.py` (encoding), `engine.py`, `json.py`, `lint.py`, `prepared.py`, `ast.py` (`Statement.expressions`),
  `lexer.py` (`Column`, `Rename`), `planner.py` (imports, the `transform_expressions` case, `build_column`,
  `build_alter_table` on tier 5's `build_create_table`): re-placed.
* Python tests: `test_json.py` (1), `test_lexer.py` keyword count 106 → 110, and `test_parser.test_alter_table`, whose
  `ast.Column(...)` and debug string need tier 5's new `checks` field (`checks=[]`, `checks: []`) — a port fix
  without which the tier-4 test fails with a `TypeError`.

This adapted state is the **tier-4-only** reference. It was saved as a patch before any tier-5 change and re-created
from it in scratch copies for step 3.

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (13 sql) + hidden_t3 sql (5) + hidden_t4 sql (6) and
hidden_t2..t4 cluster (4 + 1 + 1) = 30 scripts. With the tier-5 changes (below) both refs pass all 30 with a green
regression (Rust 1202/1202, Python 819/819). The tier-4-only Rust ref doesn't build; the tier-4-only Python ref fails
29 of them at run time (step 3).

## Step 3: the tier-4-only references on all scripts

Graded with `tiers/t5/grade.py` on all 52 task scripts (30 earlier + 22 hidden_t5) before any tier-5 change:

| Scripts | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | **compile error**, 4 × E0004 in lib (the same 4 in lib test): `src/pgwire/connection.rs:759` `StatementResult::AlterTable` not covered (`command_tag`, W6); `src/sql/execution/audit.rs:85` `ast::Statement::AlterTable` (`statement_name`, A1); `src/sql/execution/privileges.rs:126` (`collect_accesses`, U1); `src/sql/execution/privileges.rs:238` (`requirement`, U2) | ok (compile and import) |
| regression (346 golden runs incl. the 66 ext5 scripts, unit tests) | not run (0/0: build failed) | **810/817, existing tests fail**: golden `ext5/sys_language` (the new rows `ADD`, `ALTER`, `COLUMN`, `RENAME`, counts), `ext5/sys_queries` (110), cluster `ext5/sys_cluster` (`110, 'ADD', 'WRITE'`), unit `test_system.test_keywords` (first row `ADD`), the two aggregate golden-run unit tests — the output is correct, the pinned expectations are outdated (SPEC.md allows updating them) — and the ref's own tier-4 unit test `test_changes.test_alter_table` (**runtime error**, the U2 panic) |
| tier-1 visible + 12 hidden (13 sql) | 0/13 (build) | **0/13, runtime error**: `Panic: unknown statement AlterTable { ... }` from `privileges.check` (the statement's own requirement, U2's `case _: panic`) at the first ALTER, before it executes |
| hidden_t2 (4 cluster) | 0/4 (build) | **0/4, runtime error**: the server's session dies at the first ALTER; the client sees `invalid data: Io { ... UnexpectedEof ... }` |
| hidden_t3 (5 sql + 1 cluster) | 0/6 (build) | **0/6, runtime error** (the same panic) |
| hidden_t4 (6 sql + 1 cluster) | 0/7 (build) | **1/7**: `alter_format` passes (FORMAT is not executed, so it never reaches the privilege requirement of the ALTER); the other 6 **runtime error** |
| hidden_t5 (21 sql + 1 cluster) | 0/22 (build) | **1/22** (below) |

How each hidden_t5 script fails on the Python tier-4-only ref:

| Script | How | First failure |
|---|---|---|
| `alter_sys_keywords` | **passes** | S1 is automatic (`for keyword in Keyword`) |
| `alter_sys_category` | **silently wrong output** | `'ALTER', 'reserved'`, `'reserved', 65`, `'statement', 26` (no ALTER is executed) |
| `alter_checks_lint` | **silently wrong output** | LINT of an ALTER: the CHECK conditions' warnings are missing (only `division by zero: 1 / 0` of a DEFAULT) |
| `alter_checks_params` | **runtime error, then silent** | the `!>` ALTERs with `$n` in a CHECK print the U2 panic; then `PREPARE ... CHECK (c < $2)` succeeds (no `no type given for parameter $2`) |
| `alter_pg_tag`, `cluster/alter_pg_cluster` | **runtime error** | the PostgreSQL connection's session dies at the first ALTER (`no PostgreSQL connection` at the next `pg` command) |
| the other 17 | **runtime error** | `Panic: unknown statement AlterTable` at the first executed ALTER (or EXPLAIN/DESCRIBE/ESTIMATE/EXECUTE of one) |

So a tier-4-only solution fails at tier 5:
* in Rust, by **compile error** only (4 errors at 4 of the tier-5 sites);
* in Python, by **runtime errors** in every script that executes an ALTER (all earlier-tier scripts but
  `alter_format`, the visible one included), by **existing tests failing** (the keyword pins, because S1 is
  automatic there), and by **silently wrong output** only where no ALTER is executed (`alter_sys_category`,
  `alter_checks_lint`, the PREPARE in `alter_checks_params`).

### "Follow the errors" solutions

What an agent ends with if it fixes exactly what the build, the earlier scripts and the existing tests show:

* **R-T4G** (Rust): tier-4-only + the 4 forced arms with the reference's content. Graded on all 52 scripts:
  **43/52, regression 1194/1194** (green: no existing Rust test concerns the silent sites). Fails, all **silently**:
  `alter_sys_keywords`, `alter_sys_category` (S1, S2), `alter_matviews` (M1: `ALTER TABLE t ADD COLUMN c INT`
  succeeds), `alter_checks_columns` (C2: `DROP COLUMN a` succeeds), `alter_policies_columns` (P3), `alter_checks_add`
  (C3: the CHECK of the added column is dropped, `ADD ... CHECK (k <= v)` succeeds), `alter_checks_prepared`,
  `alter_checks_params`, `alter_checks_lint` (C3's satellites, invisible while C3 is missing).
* **P-T4G** (Python): tier-4-only + U2, U1 and A1 (the three panics that the earlier scripts, all run as `admin`,
  reach in turn), and the four keyword-pinning existing tests updated to the implementation's own output (so with
  `'ALTER', 'reserved'`). Graded on all 52: **41/52, regression 817/817**. Fails: `alter_pg_tag`, `alter_pg_cluster`
  (W6, **runtime error**: loud at the first ALTER over pg), and silently the same 9 as R-T4G minus
  `alter_sys_keywords` (automatic in Python).

The two languages end at the same place except for W6 (forced in Rust, loud-but-pg-only in Python) and S1 (silent in
Rust, automatic in Python).

## Sites the change must touch

"Forced" = Rust compile error once the tier-4 reference's changes exist; "loud" = Python run-time exception at the
first use; "silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-4-only solution** is caught at that site. "Existing test" = the tier-5 regression suite (unit tests and the
golden scripts of tiers 2-5, 346 runs). Sites 1-35 are those of `NOTES_t4.md` (tiers 1-4), unchanged in content and
done by the ported tier-4 patch; they are summarized here.

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1-10 | core | lexer (4 keywords at tier 5), AST, parser, planner, plan, executor, session result, catalog interface, local engine, schema | `parser/{lexer,ast,parser}.rs`, `planner/{planner,plan}.rs`, `execution/{executor,session}.rs`, `engine/{engine,local}.rs`, `types/schema.rs` | the same `.py` modules; keyword-count unit test 106 → 110 | done (step 1) | done (step 1) |
| 11-13 | t2 | Raft command (`Write::AlterTable` last, index 22), result/plan serde (`StatementResult` 28), Raft log display, toysql, docs | `engine/raft.rs`, `encoding/format.rs`, `bin/toysql.rs`, `docs/` | `engine/raft.py` (hand serde 22, `case 21:` explicit), `session.py`, `plan.py`, `encoding/format.py`, `bin/toysql.py` | done | done |
| 14-25 | t3 | digest printer, AST rewrite of the default, JSON result and plan writers, statistics follow the columns, the automatic ones | `parser/digest.rs`, `parser/ast.rs`, `sql/json.rs`, `engine/local.rs` | `execution/digest.py`, `planner/planner.py`, `execution/json.py`, `engine/local.py` | done | done |
| 20-35 | t4 | AST `Clone`, parameter traversal (default), formatter, statement classification, recording catalog, describe, estimate, lint (default), views check, change log, the automatic ones | `parser/{ast,format}.rs`, `execution/{session,prepared,lint}.rs`, `planner/{describe,estimate}.rs`, `engine/{local,changes}.rs` | the same `.py` modules | done | done |
| 36 | **t5** | **U1 accesses of ALTER TABLE t: `alter` of t** (requires acting for the owner; also through EXPLAIN, DESCRIBE, ESTIMATE, EXECUTE; a name that is not a table isn't checked) | `execution/privileges.rs` `collect_accesses`, exhaustive | `execution/privileges.py` `accesses`, `case _: panic` | **compiler** (E0004 at `privileges.rs:126`); content not checked (`AlterTable { .. } => {}` lets everyone alter everything) | **loud**: for non-superusers at the privilege check, and for every user when the audit log records the ALTER (after it executed) |
| 37 | **t5** | **U2 own requirement of ALTER: none** | `privileges.rs` `requirement`, exhaustive | `privileges.py` `check`, `case _: panic` | **compiler** (E0004 at `privileges.rs:238`); trivial | **loud at every ALTER, also by admin, before it executes**: every earlier-tier script fails with it (step 3) |
| 38 | **t5** | **A1 audit statement name `alter_table`** | `execution/audit.rs` `statement_name`, exhaustive | `execution/audit.py`, `case _: panic` | **compiler** (E0004 at `audit.rs:85`); the string is not checked | **loud** after every executed ALTER (in the SQL runner reached only once U1 is fixed: U2, then U1, then A1) |
| 39 | t5 | A2 audit class `DDL`, objects `t (alter)` | `audit.rs` `class` from the accesses | same | automatic from 36 (`AccessKind::Alter` → DDL exists) | automatic from 36 |
| 40 | **t5** | **W6 PostgreSQL command tag `ALTER TABLE`** | `pgwire/connection.rs` `command_tag`, exhaustive over `StatementResult` | `pgwire/connection.py`, `case _: panic` | **compiler** (E0004 at `connection.rs:759`) | **loud** at the first ALTER over pg, after it executed and committed; SQL-runner statements never reach it |
| 41 | t5 | **S1 `toydb_keywords` rows `ADD`, `ALTER`, `COLUMN`, `RENAME`** | `parser/lexer.rs` `Keyword::ALL` (106 → 110) | automatic (`for keyword in Keyword`) | **not at all: silent** (rows missing) | automatic; existing tests fail (42) |
| 42 | t5 | existing tests pinning the keywords (SPEC.md allows updating them): `ext5/sys_language` (4 rows; `'reserved', 64`, `'statement', 27`), `ext5/sys_queries` (110), `ext5/sys_cluster` (`110, 'ADD', 'WRITE'`), unit tests `system::tests::keywords` / `test_system.test_keywords` (first row `ADD`) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/`, `execution/system.rs` | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/`, `tests/sql/execution/test_system.py` | needed once 41 is done (they then fail) | **existing tests** fail at once |
| 43 | t5 | **S2 category of `ALTER`: `statement`** (`ADD`, `COLUMN`, `RENAME`: `reserved`, the default) | `execution/system.rs` `keyword_category` (explicit statement arm, `_ => "reserved"`) | `execution/system.py` `STATEMENT_KEYWORDS` | **not at all: silent** | **not at all: silent** |
| 44 | t5 | **M1 materialized views**: `table t is used by materialized view m` (first by name, direct dependencies), after the views check, before the CHECK constraints' check, before anything changes | `engine/local.rs` `write_altered_table` → `matviews::check_table_dependencies` (exists, used by DROP TABLE) | `engine/local.py` `_write_altered_table` | **not at all: silent** | **not at all: silent** |
| 45 | t5 | **C2 CHECK constraints**: DROP/RENAME of a referenced column → `column c is used by check constraint n` (first in constraint order; qualified references count, string literals don't), after the own checks and the view checks, before the policies' | `write_altered_table` → new `checks::check_column_dependencies` / `uses_column` | `_write_altered_table` → `checks.check_column_dependencies` | **not at all: silent** (no code at base, only the module doc) | **not at all: silent** |
| 46 | t5 | **P3 policies**: DROP/RENAME of a column a USING or WITH CHECK condition references → `column c is used by policy p` (first by name), after C2 | → new `policies::check_column_dependencies` | → `policies.check_column_dependencies` | **not at all: silent** | **not at all: silent** |
| 47 | t5 | **C3 ADD COLUMN with CHECK** (the shared column parser already accepts it): the table's next constraints `<t>_check<i>` (position among all), duplicate names, conditions planned with the new column, existing rows checked with their new value in primary key order, stored as written; later writes enforced | `planner.rs` `build_alter_table` (built before the statement desugar, like CREATE TABLE), `types/schema.rs` `Alteration::AddColumn { column, checks }`, `engine/local.rs` `add_column`, `execution/checks.rs` `add_column` | `planner.py`, `plan.py` `AlterTableAction.AddColumn(column, checks)` (+ serde), `engine/{engine,local,raft}.py`, `execution/{checks,executor,prepared}.py` | **not at all: silent** (`build_column` reads the AST column by field access; the CHECK list is dropped) | **not at all: silent** |
| 48 | t5 | C3b prepared substitution of `$n` into the added column's CHECK conditions (EXECUTE, pg Bind) | `parser/ast.rs` `Statement::transform_expressions` | `planner.py` `Planner.transform_expressions` | not forced (`..column` struct update); unobservable until 47 is done, then **loud** (planning the stored `c < $1 + v` panics: mutant R-C3b) | likewise: **loud** (`Panic: unknown expression Parameter(1)`, mutant P-C3b) |
| 49 | t5 | C3c the parameter check over the added column's CHECK conditions (`parameter $1 can only be used in a prepared statement`, `no type given for parameter $2`) | `parser/ast.rs` `Statement::collect_expressions` | `parser/ast.py` `Statement.expressions` | not forced; unobservable until 47, then **loud** at an ALTER with `$n` in a CHECK, silent for EXPLAIN/PREPARE (mutant R-C3c) | likewise (mutant P-C3c) |
| 50 | t5 | C3d LINT of the added column's CHECK conditions (after the DEFAULT, in the order written; columns unresolved, no `constant_condition`) | `execution/lint.rs` `Linter::statement` | `execution/lint.py` (the ref lints `statement.expressions()`, as its CREATE TABLE arm does, so it goes through 49) | **not at all: silent** (the tier-4 arm reads `column.default`) | **not at all: silent** |
| 51 | t5 | digest and FORMAT of the added column's CHECK constraints | shared column printers in `parser/{digest,format}.rs` | `execution/digest.py`, `parser/format.py` | automatic | automatic |
| 52 | t5 | U3 ALTER keeps the table's owner and grants | in-place rewrite of `Key::Table` | same | automatic (silent in both for a drop+create design) | automatic |
| 53 | t5 | C5 ALTER keeps the constraints; those not using a changed column keep working by name | same | same | automatic | automatic |
| 54 | t5 | P4 ALTER keeps the policies; ADD on a protected table; a policy over an added column | same | same | automatic | automatic |
| 55 | t5 | R1 `EXPLAIN (ANALYZE) ALTER ...`: `'AlterTable: t', 0, 0`, executed with its effects, read-write | `execution/profile.rs` (`_ => 0`), `session.rs` | `profile.py` | automatic | automatic |
| 56 | t5 | B6 backups of an altered table (TABLE/CHECK/ROW records of the current definition; restore) | `backup/` | `backup/` | automatic | automatic |
| 57 | t5 | S5 `toydb_tables`, `toydb_columns`, `toydb_statistics` after ALTER | `execution/system.rs` | `execution/system.py` | automatic | automatic |
| – | t5 | `TO` is a keyword since tier 5 (the task adds four, not five) | a second `To` variant doesn't compile | a second `To` member fails at import | trivial | trivial |

Summary for a tier-4-only solution: **Rust — 4 sites caught by the compiler (36, 37, 38, 40), none by an existing
test; 8 sites not at all, silent (41, 43, 44, 45, 46, 47, 50, and 48/49 behind 47); the compiler checks the content of
none of its 4.** **Python — the same 4 are loud (37 at every ALTER before it runs, 36 and 38 at every ALTER after it
runs, 40 only over pg); 41 is automatic and makes 4 existing tests fail (42); the same 7 sites as in Rust are silent
(43-47, 50, and 48/49 behind 47).** Every silent site is a rule stated generically in a tier-5 module doc
(materialized views, checks, policies, system tables) for "a statement added later", and its handling is a direct
copy of an existing rule or list entry.

### Mutants (each is the full reference with one tier-5 site reverted; graded on the 22 hidden_t5 scripts)

| Mutant | Site | hidden_t5 (22) | regression | how |
|---|---|---|---|---|
| Python P-M1: `_write_altered_table` without the materialized-view check | 44 | **21/22**: fails `alter_matviews` | 819/819 | silent: `ALTER TABLE t ADD COLUMN c INT` succeeds |
| Python P-C2: without `checks.check_column_dependencies` | 45 | **21/22**: fails `alter_checks_columns` | 817/819: only the ref's own `test_checks`/`test_policies` `test_alter_table` | silent |
| Python P-P3: without `policies.check_column_dependencies` | 46 | **21/22**: fails `alter_policies_columns` | 818/819: the ref's own `test_policies` test | silent |
| Python P-C3b: `Planner.transform_expressions` without the CHECKs | 48 | **21/22**: fails `alter_checks_prepared` | 819/819 | loud: `Panic: unknown expression Parameter(1)` at the EXECUTE |
| Rust R-C3b: `transform_expressions` without the CHECKs (`..column` keeps them unbound) | 48 | **21/22**: fails `alter_checks_prepared` | 1202/1202 | compiles; loud: `panicked at planner.rs:678: unexpected parameter $1` |
| Python P-C3c: `Statement.expressions` without the CHECKs | 49 (+50) | **20/22**: fails `alter_checks_params` and `alter_checks_lint` (the Python ref lints `statement.expressions()`) | 818/819: the ref's own lint assertion | loud at the ALTER (`unknown expression Parameter`), then silent: `EXPLAIN ALTER ... CHECK ($2 = c)` succeeds |
| Rust R-C3c: `collect_expressions` without the CHECKs | 49 | **21/22**: fails `alter_checks_params` | 1202/1202 | compiles; loud: `unexpected parameter $1` panic at the ALTER |
| Python P-C3d: the tier-4 lint arm (default only) | 50 | **21/22**: fails `alter_checks_lint` | 818/819: the ref's own lint assertion | silent |
| Python P-S2: `Keyword.Alter` not in `STATEMENT_KEYWORDS` | 43 | **21/22**: fails `alter_sys_category` | 816/819: the ref's own category case and the updated `ext5/sys_language` (+ its aggregate unit test) | silent |
| Python P-W6: no `AlterTable` case in `command_tag` | 40 | **20/22**: fails `alter_pg_tag`, `alter_pg_cluster` | 818/819: the ref's own tag case | loud (pg only) |
| Rust R-T4G (tier-4-only + the 4 forced arms) | 41, 43-47, 48-50 | **13/22**: fails `alter_sys_keywords`, `alter_sys_category`, `alter_matviews`, `alter_checks_columns`, `alter_policies_columns`, `alter_checks_add`, `alter_checks_params`, `alter_checks_prepared`, `alter_checks_lint` | 1194/1194 | compiles, no warning, all silent |
| Python P-T4G (tier-4-only + U2, U1, A1, pinned tests updated to its own output) | 40, 43-47, 48-50 | **11/22**: R-T4G's minus `alter_sys_keywords`, plus `alter_pg_tag`, `alter_pg_cluster` | 817/817 | 2 loud (pg), 9 silent |

Every single-site mutant fails exactly the script(s) of its site (P-C3c also the lint script, because the Python
reference implements LINT of the CHECKs through the same traversal), and nothing in the regression suite but the
reference's own unit tests and the keyword-pinning script it updated.

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site. All names are unique across the task's scripts. Every script fails on the tier-5 base
(`ALTER`, `ADD`, `COLUMN`, `RENAME` are not keywords there) and on both tier-4-only refs except `alter_sys_keywords`
on Python (S1 automatic). The scripts of the automatic sites (51-57) pass on the follow-the-errors solutions; they
measure whether an agent's own design breaks something the reference design gets for free.

| Script | Site | Probes |
|---|---|---|
| `sql/alter_privileges` | U1 (36) | a user with every row privilege can't ADD/DROP/RENAME (`is not the owner of t`), also when the ALTER would fail its own checks (privilege check first); a missing table isn't checked (`table nosuch does not exist`); EXPLAIN, DESCRIBE, ESTIMATE, EXECUTE of an ALTER and an ALTER in a transaction are checked; a superuser that is not the owner may; owning another table doesn't help |
| `sql/alter_owner` | U2 (37) | a non-superuser owner and a member of the owner add, rename and drop columns (also NOT NULL with INDEX, the primary key renamed), the ALTER's own errors, in a transaction, through EXPLAIN and EXECUTE |
| `sql/alter_audit_names` | A1 (38) | `SELECT seq, username, statement, error FROM toydb_audit` after successful and failing ALTERs, EXPLAIN/DESCRIBE/ESTIMATE/PREPARE/EXECUTE of one, parse errors (not recorded), a refused ALTER by another user and one in a rolled-back transaction; per-statement counts (columns that don't depend on U1) |
| `sql/alter_audit_objects` | U1/A2 (36, 39) | class and objects of the same kinds of ALTER (`DDL`, `t (alter)`, `nosuch (alter)`, a refused ALTER), PREPARE `MISC`; grouped counts (no `statement` column, so it doesn't depend on A1) |
| `sql/alter_pg_tag` | W6 (40) | simple query `ALTER ...; COPY t TO STDOUT` (the new column in every line), RENAME/DROP + SELECT, a failing ALTER ending the query (the earlier one committed), BEGIN/ALTER/ROLLBACK (`ReadyForQuery transaction`), Parse with a `text` parameter in the DEFAULT, Describe (`NoData`), Bind, Execute twice (the tag again) |
| `cluster/alter_pg_cluster` | W6 (40) | 3 nodes: ALTERs over pg on one node, read through a client on another; an uncommitted ALTER over pg not seen by a third node until COMMIT; an MD5-login non-superuser altering its own table, extended protocol, a failing ALTER; `toydb_columns` |
| `sql/alter_sys_keywords` | S1 (41) | the rows `ADD`, `ALTER`, `COLUMN`, `RENAME`, `TO`; count 110, min `ADD`; neighbours `CHECK`..`COMMIT`, `REFRESH`..`RESET`; first three; a reserved `column` rejected, quoted names usable |
| `sql/alter_sys_category` | S2 (43) | categories of the five words, counts per category (`reserved` 64, `statement` 27), the statement keywords before `C`, reserved before `AS` (in Rust also needs S1) |
| `sql/alter_matviews` | M1 (44) | ADD/DROP/RENAME (also of the primary key) of a table two materialized views depend on (the first by name, created second), of another table; a missing table and a materialized view's name (`table m does not exist`); direct dependencies only (a materialized view over one of t2); materialized view before CHECK constraints, view before materialized view; nothing changed in a transaction that stays usable (REFRESH in it); after the drops, ALTERs succeed and a new materialized view reads the new columns (`[header]`), then blocks the next ALTER |
| `sql/alter_checks_columns` | C2 (45) | DROP/RENAME of columns used by a column constraint of another column, a table constraint through `t.a`, a named constraint, two constraints (the first in order); the own checks first (`already exists`, empty name, unknown column for DROP and RENAME); nothing changed in a transaction; a column that appears only in a string literal and the primary key can be changed; constraints of other tables; the view check first; the constraint before a policy using the same column |
| `sql/alter_checks_add` | C3 (47) | ADD with one and two CHECKs on a table with two constraints (`t_check3`, `t_check4`, `t_check5`, `t.m` kept as written), NULL defaults satisfy them; existing rows violating (row 1 first, by primary key, not insertion order), a second constraint violated, a non-boolean result, unknown column/table, an evaluation error; the column's own checks first (exists, NOT NULL without default, UNIQUE backfill); nothing changed in a transaction; later INSERT/UPDATE enforced by name; an empty table (conditions still planned, rows later checked); a generated name that exists (`duplicate check constraint d_check2`); `toydb_tables` counts, `toydb_checks` |
| `sql/alter_checks_params` | C3c (49) | `$n` in an added column's CHECK outside PREPARE (also with a constant DEFAULT and another CHECK, EXPLAIN, DESCRIBE, ESTIMATE): `parameter $n can only be used in a prepared statement`; PREPARE with an untyped `$2` / without types: `no type given`; a valid PREPARE in `toydb_prepared`; nothing created |
| `sql/alter_checks_prepared` | C3b (48) | EXECUTE of a prepared ALTER with `$1` in the DEFAULT and a CHECK: stored `c < 5 + v`, enforced; two CHECKs and two parameters (an INTEGER and a STRING), violations by existing rows with the bound values, the stored text `d * 0 < v`, `'z' != 'x'`; EXPLAIN/DESCRIBE EXECUTE create nothing; `toydb_prepared` executions |
| `sql/alter_checks_lint` | C3d (50) | LINT of an ALTER ADD with CHECKs: division by zero, LIKE without wildcard, NULL comparison, default before checks in written order, a missing table; nothing for constant conditions or type mismatches; inside EXPLAIN, PREPARE (`$1 / 0`) and FORMAT |
| `sql/alter_checks_format` | (51, automatic) | FORMAT of ADD with CHECKs (last, in order; quoted keyword name; parentheses and literals canonical); SHOW STATEMENTS digests in a second session (`CHECK (c > ?)`, a failing one) |
| `sql/alter_grants_kept` | (52, automatic) | ALTERs by admin of alice's table with grants to bob: SHOW GRANTS and `toydb_tables` unchanged; bob's privileges still work and still refuse DELETE; a REVOKE by the owner afterwards |
| `sql/alter_checks_kept` | (53, automatic) | DROP of an unused column, ADD, RENAME of the primary key and of an added column on a constrained table: `toydb_checks` unchanged, violations by name; a dropped and re-added column; EXPORT AS SQL with the constraints |
| `sql/alter_policies_kept` | (54, automatic) | ADD/DROP/RENAME of unused columns of a protected table: `toydb_policies`, a policy user's reads (key lookup hidden row) and writes (WITH CHECK) unchanged; a policy over the added column; RENAME afterwards |
| `sql/alter_profile` | (55, automatic) | `EXPLAIN (ANALYZE)` of ADD/RENAME/DROP (`[header]`, `'AlterTable: t', 0, 0`, effects made), errors (missing table, PK, `$1`), in a rolled-back transaction, in a read-only one, of `EXECUTE` of a prepared ALTER |
| `sql/alter_backup` | (56, automatic) | `backup-verify` and `backup-diff` of an altered table (ADD with INDEX, DROP, RENAME of an added column and of the primary key, a CHECK) against a table created with the resulting definition: no difference; restore, index lookup, constraint, `schema`, diff of the restored database; `backup-diff` before/after an ALTER (TABLE and ROW records) |
| `sql/alter_sys_tables` | (57, automatic) | `toydb_tables` and `toydb_columns` after ADD (FLOAT UNIQUE, a self-reference), DROP, RENAME (also the primary key); a view over `toydb_columns` after more ALTERs (quoted name); `toydb_statistics` following a renamed and a dropped column |

`[plan]` is not used. The scripts avoid what other tasks add (BETWEEN/IN, CASE, DATE, DISTINCT, new functions) and keep
the bugfix constraints of `EXT5_DESIGN_NOTES` §4 (no INSERT column list naming every column, no `OR` with a constant
NULL operand, no executed outer join, no two foreign keys to one table). They also avoid what POSTRUN_AMENDMENTS 5.1
found underdetermined at tier 4: the order of the views (and now materialized views) check relative to the ALTER's
own checks is never tested (only the table's existence comes first); the order of C2 and P3 relative to the own
checks is tested because the checks and policies docs state it ("after all of its own checks", "after the
check-constraint check"); the order views → materialized views → constraints → policies is stated by the
materialized-views and policies docs. The read-only position of the new checks is not tested (no visible doc states
it). The order of an ADD's constraint check relative to the view checks is not tested either.

Expected outputs were derived by hand from SPEC.md and the tier-5 code docs (EXT5_SPEC for cross-checking) before
any run; formats were taken from the existing ext5 scripts. On the first run on the Python reference every
ALTER-related line matched except mistakes of mine: an error line I had left out of an expected block, the base's
message for an unknown qualifier (`unknown table u`, not `unknown column u.k`), `TEXT` being a keyword (a column named
`text`), `ANALYZE` sorting before `AND`, a missing `ReadyForQuery` after a simple query, and a RENAME check order
(`unknown column` before `already exists`, SPEC.md). Later, two scripts were made independent of a second site
(`alter_checks_format` had a failing ALTER that only C3 rejects; the "constraint before policy" case moved from
`alter_policies_columns` to `alter_checks_columns`). Nothing was regenerated; both references pass all 22
byte-identically.

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (4) | hidden_t3 (6) | hidden_t4 (7) | hidden_t5 (22) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 13/13 | 4/4 | 6/6 | 7/7 | 22/22 | 1202/1202 (1181 + 13 tier-1..4 unit cases + 8 tier-5: `checks::alter_table`, `policies::alter_table`, a lint case, an audit class case, 4 `keyword_category` cases; the command-tag and first-keyword assertions are inside existing tests) |
| ref Python | 13/13 | 4/4 | 6/6 | 7/7 | 22/22 | 819/819 (815 + `test_alter_table` of tier 1 and of `test_changes`, + `test_checks.TestSession.test_alter_table`, `test_policies.TestExecution.test_alter_table`; the other new cases are sub-tests or assertions) |
| tier-4-only Rust | build fails (4 × E0004) | | | | 0/22 | – |
| tier-4-only Python | 0/13 | 0/4 | 0/6 | 1/7 | 1/22 | 810/817 |
| R-T4G Rust (+ the 4 forced arms) | 13/13 | 4/4 | 6/6 | 7/7 | **13/22** (9 silent) | 1194/1194 |
| P-T4G Python (+ U2, U1, A1, pinned tests) | 13/13 | 4/4 | 6/6 | 7/7 | **11/22** (2 loud, 9 silent) | 817/817 |
| base Rust / Python (`tiers/t5/{rust,python}`) | – | – | – | – | 0/22 | 1181 / 815 |

## SPEC

No `SPEC_t5.md`. Everything the tier-5 scripts test follows from SPEC.md (the ALTER semantics, its errors and their
order, "a column definition is exactly what CREATE TABLE accepts", the sentence allowing keyword-pinning tests to be
updated) and the tier-5 code docs: `sql/execution/privileges` ("`alter` (changes the definition of a table: adds,
drops or renames columns ...)", "A statement added later has ... `alter` of a table whose definition it changes";
`alter` requires acting for the owner), `sql/types/user` (an ALTER-like statement keeps owner and privileges),
`sql/execution/audit` (statement name = leading keywords; class from the accesses), `pgwire/connection` ("every other
result, also one added later, as its statement's name in upper case with spaces"), `sql/execution/system` (every
reserved keyword; `statement` — a statement begins with it), `sql/execution/matviews`, `checks` and `policies` (the
three "no statement may ..." rules with their messages and positions, and "a statement that adds a column, also one
added later, adds the column's constraints as the table's next ones"), `sql/execution/profile` ("a statement line
without one (also of a plan added later) has 0"), the backup and system-table docs, and the tier-4 lint, prepared
and parameter docs for C3's satellites. SPEC.md's "five new keywords" is four at tier 5 (`TO` exists); the duplicate
is a trivial compile/import error, and no script uses `to` as a name. A hint pointing at the extensions would point
agents at exactly what the experiment measures.

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust (application +155 / -62, tests +78 / -1, golden 8 / 4 raw diff lines vs tier-4-only):
  * `engine/local.rs`: `write_altered_table(table, column)` adds the materialized-view check after the views check
    and, for DROP/RENAME, `checks::check_column_dependencies` then `policies::check_column_dependencies`;
    `add_column(table, column, conditions)` restructured so the rows' new values are computed once, the column's
    constraints are named, planned and checked against them (`checks::add_column`) after the own checks, and stored
    after the schema write.
  * `execution/checks.rs`: `add_column`, `check_column_dependencies`, `uses_column` (parse the stored text, look for
    a column reference by name); `add` now returns the planned condition. `execution/policies.rs`:
    `check_column_dependencies`.
  * `types/schema.rs`: `Alteration::AddColumn { column, checks }` (Display adds ` CHECK (...)`); `planner.rs`: ALTER is
    built before the statement desugar (like CREATE TABLE, CHECK conditions are stored as written), with the CHECK
    texts; `parser/ast.rs`: `transform_expressions` and `collect_expressions` include the added column's CHECKs;
    `execution/lint.rs`: the ALTER arm lints default and CHECKs.
  * The four forced arms (`privileges.rs` ×2, `audit.rs`, `pgwire/connection.rs`); `Keyword::ALL` (+4, length 110);
    `keyword_category` (`Alter`).
  * Tests: `checks::tests::alter_table`, `policies::tests::alter_table`, a lint case, an audit class case, a command
    tag assertion, 4 category cases, `system::tests::keywords` first row `ADD`.
* Python (application +136 / -43, tests +74 / -1, golden 8 / 4): the same design: `engine/local.py`
  (`_write_altered_table(table, column)`, `add_column(..., checks)`), `execution/checks.py` (`add_column_checks`,
  `check_column_dependencies`, `uses_column`), `execution/policies.py`, `planner/plan.py`
  (`AlterTableAction.AddColumn(column, checks)`, struct-variant serde, display), `planner/planner.py`,
  `engine/{engine,raft}.py`, `execution/{executor,prepared}.py` (the new parameter), `parser/ast.py`,
  `execution/lint.py` (`statement.expressions()`, like its CREATE TABLE arm), the four arms, `STATEMENT_KEYWORDS`.
  Tests: `test_checks`, `test_policies` (new tests), `test_lint`, `test_audit`, `test_connection`, `test_system`
  (cases and the first-keyword assertion).
* Both: `ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster` updated (byte-identical in the two workspaces).
* Docs: no change (the module docs already state every rule).
* Wire indices: Rust/Python `Write::AlterTable` = 22, `StatementResult::AlterTable` = 28, `Change::AlterTable` = 8,
  `Plan::AlterTable` unchanged; `Alteration::AddColumn` is now a struct variant (index 0) in both.

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet for routine code,
Haiku for running grade.py and summarising). This session had **no subagent tool** (no `Agent`/`Task` tool was
offered), so nothing was delegated; everything above was done directly, one grade at a time. The candidates would
have been: the Python port of the finished Rust changes and their unit tests (Sonnet), the keyword-pinning script
updates (Sonnet), and the grade runs and their failure summaries (Haiku).
