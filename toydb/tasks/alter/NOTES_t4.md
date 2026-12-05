# alter — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation. There is no `SPEC_t2.md` or `SPEC_t3.md` for this task, and there is **no `SPEC_t4.md`** either
(see "SPEC" below).

References: `tiers/t4/refs/alter/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference patches,
adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (`diff -ruN -x target -x
__pycache__ -x task`, run in `tiers/t4/`; they reproduce both refs exactly from the base, checked). Hidden tier-4
scripts: `hidden_t4/sql/` (6) and `hidden_t4/cluster/` (1). Line counts: `ref/STATS.md`, section "Tier 4".

## Headline: the compiler names eight sites, and nothing names the two that need new logic

ALTER TABLE is a new statement, plan, statement result, Raft command and catalog operation. The tier-4 base consumes
statements and plans in exhaustive places (formatter, statement traversal, statement classification, describe,
estimate, lint) and the catalog trait in the prepared-statement plan cache's recording catalog. It also has two places
that **nothing connects to ALTER**: the views' dependency check ("every other statement that changes the definition
of a table fails with `table t is used by view v`", EXT4_SPEC 3.3), and the change log ("a table's definition changed
by a statement added later" is one change `alter_table` with the new schema, EXT4_SPEC 8.1).

* **Rust**: the tier-3-only solution **does not compile**: 8 errors (6 × E0004, E0046, E0277), one per forced site,
  each naming its function. Fixing them (39 application lines, all mechanical except the lint and formatter arms)
  makes every tier-1..3 script pass and, by the mutants below, 4 of the 7 hidden_t4 scripts. The view check and the change-log record are **not forced**:
  without them ALTER silently succeeds on a table a view depends on (the view then breaks or changes shape) and SHOW
  CHANGES silently omits every ALTER. Only hidden_t4 catches them (mutants R-V1, R-C1). The compiler also doesn't
  check the content of the arms it forces: an empty lint arm compiles and is silently wrong (R-L1).
* **Python**: the tier-3-only solution imports, but fails **loudly and early**: the session's tier-4 parameter check
  walks every statement's expressions and raises `AssertionError: unknown statement AlterTable` at **every** ALTER (and
  `EXPLAIN`/`DESCRIBE`/`ESTIMATE` of one), so the visible script and all 23 tier-1..3 task scripts fail, like tier 3's
  digest panic. It also breaks **existing tests**: the recording catalog of the plan cache no longer implements the
  abstract `Catalog` methods the tier-1 patch added (`add_column`, `drop_column`, `rename_column`), so every planning
  EXECUTE raises `TypeError: Can't instantiate abstract class RecordingCatalog` (regression 538/552: the 6 `prep_*`
  scripts, `chg_misc`, `prep_cluster`, 5 unit tests and the 2 aggregate runner tests). After the agent fixes what the
  tier-1..3 scripts and the regression suite show (three sites), the formatter, describe, estimate and lint sites are
  loud at first use, and the view check and change log are silent exactly as in Rust (state P-T3G below: 23/30,
  regression green, hidden_t4 0/7).

So the type system again says *where*: 8 of the 10 tier-4 sites that need code are compile errors in Rust, and the
two that need real logic are invisible to it in both languages. In Python, three sites are forced by the visible or
tier-1 scripts or the existing tests; four more are loud only under the tier-4 statements; two are silent.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`. Hunks that applied with offsets or fuzz were inspected; the rejected hunks were re-placed by
hand with the same content, except where the tier-4 base forced a different position:

* Rust `src/sql/engine/raft.rs`: the import hunk was rejected, and the `Write::AlterTable` variant hunk applied with
  fuzz 2 **into the `Read` enum** (after tier 4's `Read::Changes`, the only enum ending in a similar context). It was
  moved to the end of `Write`, after tier 4's `DropView` (wire index 11; tier 3: 9). The state-machine arm applied
  with fuzz 2 at the right place (after `DropView`).
* Rust `src/encoding/format.rs` (2 hunks: the `txn` match and the `ALTER TABLE ...` display), next to `DropView`.
* Rust `src/sql/execution/session.rs`: `StatementResult::AlterTable` appended after tier 4's `Deallocate` (index 17;
  tier 3: 12). `src/sql/json.rs`: the result arm after `Deallocate`, the result `test_case` and the plan test.
* Rust imports and doc comments: `engine.rs`, `local.rs` (also the `Key` doc), `planner.rs`, `digest.rs` (tier 4
  added `Describe` to the import list), `ast.rs` (column doc comment), `parser.rs` (the dispatch arm next to tier 4's
  `parse_drop`), `lexer.rs` (`Column` after tier 4's `Changes`, 3 hunks).
* Rust `src/sql/parser/ast.rs`: the tier-3 desugar hunk (the ADD default) applied with fuzz into
  `Statement::transform_expressions`, which tier 4 made the body of `desugar` and also uses for prepared-statement
  substitution. Correct as is: the tier-3 site now also covers parameter substitution (site 23).
* Python `toydb/sql/engine/raft.py` (5 hunks): `Write.AlterTable` is variant **11**. Tier 4's `Write.deserialize` again
  decodes its last variant (`DropView`) in `case _:`, so `case 10:` was made explicit and `AlterTable` takes over
  `case _:` (the same trap as at tiers 2 and 3). The import hunk applied with fuzz 2 and is correct.
* Python `toydb/sql/execution/session.py` (4 hunks): `StatementResult.AlterTable` is variant **17**, the bound of
  `invalid_variant` 18. `json.py`, `encoding/format.py` (2), `engine.py`, `planner.py`, `parser.py`, `lexer.py`
  (`Column` after `Changes`): re-placed. Tests: `test_json.py` (1), `test_planner.py` (2 hunks: error cases, the plan
  encoding `\x06...`, unchanged: tier 4 added no `Plan` variant), `test_lexer.py`: keyword count 87 → 92.
* Both READMEs: the statistics sentence re-wrapped into tier 4's merged "Extensions" text.

This adapted state is the **tier-3-only** reference. It was saved as a patch before any tier-4 change (it is the
"tier-3-only" column of STATS.md) and re-created from it in scratch copies for step 3.

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` on all 30 task scripts: visible + 12 hidden (sql), 4 hidden_t2 (cluster), 5 + 1
hidden_t3, 6 + 1 hidden_t4.

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**, 8 errors in lib (the same 8 in lib test): `sql/execution/prepared.rs:262` E0046 `alter_table` missing in `impl Catalog for RecordingCatalog`; `sql/parser/ast.rs:47` E0277 `AlterAction: Clone` (tier 4 derives `Clone` on `Statement`); `sql/parser/ast.rs:270` E0004 `Statement::AlterTable` (`collect_expressions`, the parameter check); `sql/parser/format.rs:119` E0004 (`write_statement`); `sql/execution/session.rs:338` E0004 (`unplanned_keyword`); `sql/execution/lint.rs:156` E0004 (`Linter::statement`); `sql/planner/describe.rs:39` E0004 `Plan::AlterTable` (`describe`); `sql/planner/estimate.rs:35` E0004 (`estimate`) | ok (compile and import) |
| regression (280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (0/0: build failed) | **538/552, existing tests fail** (runtime error): `TypeError: Can't instantiate abstract class RecordingCatalog without an implementation for abstract methods 'add_column', 'drop_column', 'rename_column'` at the first planning EXECUTE of `ext4/prep_basics`, `prep_arguments`, `prep_cache`, `prep_errors`, `prep_statements`, `chg_misc`, `e2e/ext4/prep_cluster` (the server session dies: `invalid data: Io { ... UnexpectedEof ... }`), the unit tests `test_prepared` (`test_cache`, `test_cache_views`, `test_recording_catalog`, `test_rows`) and `test_session.test_prepared`, and the two aggregate runner tests |
| tier-1 visible + 12 hidden (13 sql) | 0/13 (build) | **0/13, runtime error**: `AssertionError: unknown statement AlterTable { ... }` from `ast.Statement.expressions` (via `parameters()`, the parameter check the session makes for every statement) at the first ALTER of each script; `!>` lines print the exception text instead of the expected error |
| hidden_t2 (4 cluster) | 0/4 (build) | **0/4, runtime error**: the server's session thread dies at the first ALTER (the same `AssertionError`); the client sees `invalid data: Io { ... UnexpectedEof ... }` (`alter_cluster_errors`: `BrokenPipeError`) |
| hidden_t3 (5 sql + 1 cluster) | 0/6 (build) | **0/6, runtime error**: the same `AssertionError` at the first ALTER (cluster: server session dies) |
| hidden_t4 (6 sql + 1 cluster) | 0/7 (build) | **0/7, runtime error** (below) |

How each hidden_t4 script fails on the Python tier-3-only ref:

| Script | How | First failure |
|---|---|---|
| `sql/alter_format` | **runtime error** | `Panic: unknown statement AlterTable` in `format.format_statement` at the first `FORMAT alter table ...` (FORMAT is exempt from the parameter check) |
| `sql/alter_prepared` | **runtime error** | `Panic: unknown statement AlterTable` in `Session.unplanned_keyword` at the first `PREPARE ... AS ALTER TABLE` (PREPARE is exempt from the parameter check, not from the "not supported" check) |
| `sql/alter_views` | **runtime error** | `AssertionError` (parameter check) at every ALTER: the expected `table emp is used by view all_emp` lines print the exception instead; the script stops at the first non-failing ALTER (`ALTER TABLE other RENAME ...`) |
| `sql/alter_changes` | **runtime error** | `AssertionError` at the first ALTER |
| `sql/alter_describe` | **runtime error** | `AssertionError` at the first `DESCRIBE ALTER TABLE ...` |
| `sql/alter_estimate_lint` | **runtime error** | `AssertionError` at the first `ESTIMATE ALTER TABLE ...` |
| `cluster/alter_ext4_cluster` | **runtime error** | the server sessions die at the first ALTER (c3) and at `FORMAT alter table ...` (c1, the formatter panic); client: `invalid data: Io { ... UnexpectedEof ... }` |

So a tier-3-only solution fails at tier 4:
* in Rust, by **compile error** only (8 errors at 8 of the tier-4 sites);
* in Python, by **existing tests failing** (the plan cache's recording catalog, 14 regression failures) and by
  **runtime errors** in every task script, the visible one included, at the first ALTER;
* in neither language by silently wrong output at first contact. The silent sites (view check, change log) sit behind
  the loud ones; see P-T3G and the mutants.

### P-T3G: a Python solution that makes the tier-1..3 scripts and the regression suite green

The tier-3-only Python ref plus exactly the three sites that the visible/tier-1..3 scripts and the existing tests
expose: `Statement.expressions` (site 21), `RecordingCatalog` (site 25) and `unplanned_keyword` (site 24; exposed by
`EXPLAIN ALTER` in hidden `alter_queries`, hidden_t2 `alter_cluster_explain` and three hidden_t3 scripts). Graded on
all 30 scripts: **23/30, regression 552/552, hidden_t4 0/7**:

| Script | How (first failure) |
|---|---|
| `alter_format` | loud: `Panic: unknown statement` in `format_statement` (site 22) |
| `alter_prepared` | loud: the same formatter panic at `SHOW PREPARED` (statement text, site 22) |
| `alter_describe` | loud: `Panic: unknown plan AlterTable` in `describe.describe` (site 26) |
| `alter_estimate_lint` | loud: `Panic: unknown plan` in `Estimator.estimate` (site 27); lint's `case _: panic` (site 28) next |
| `alter_changes` | reported as loud: `Panic: unknown plan` at `DESCRIBE ALTER TABLE t DROP COLUMN tag` (site 26, line 71); before it, every `alter_table` row is **silently** missing from the four SHOW CHANGES (site 30), which the runner doesn't show because the script aborts |
| `alter_views` | **silent**: `ALTER TABLE emp ADD COLUMN bonus ...` succeeds on a table a view depends on (site 29) |
| `alter_ext4_cluster` | **silent**: `ALTER TABLE t DROP COLUMN n` succeeds while view `vt` depends on `t` |

## Sites the change must touch

"Forced" = Rust compile error; "loud" = Python run-time exception at the first use; "silent" = wrong output, no
error; "automatic" = correct without a change. The last two columns say how a **tier-3-only solution** (the tier-3
reference ported to the tier-4 codebase, or any solution that leaves the tier-4 sites alone) is caught at that site.
"Existing test" means the tier-4 regression suite (unit tests and the golden scripts of tiers 2–4, 280 runs);
"visible/tier-1..3" means the task's own visible and hidden scripts of the earlier tiers (which an agent may only
partly see: the visible one).

### Core (tier 1, unchanged; `NOTES.md`)

| # | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|
| 1 | Lexer: ADD, ALTER, COLUMN, RENAME, TO | `parser/lexer.rs` | `parser/lexer.py`; keyword-count unit test 87 → 92 | done (3 hunks re-placed) | done (re-placed) |
| 2 | AST: `Statement::AlterTable` + actions | `parser/ast.rs` | `parser/ast.py` | done | done |
| 3 | Parser: `parse_alter_table`, the syntax errors | `parser/parser.rs` | `parser/parser.py` | done (dispatch re-placed) | done (re-placed) |
| 4 | Planner: `build_alter_table`, shared column building | `planner/planner.rs` | `planner/planner.py` | done | done |
| 5 | Plan: `Plan::AlterTable`, display `AlterTable: <t>` | `planner/plan.rs` | `planner/plan.py`, `planner/__init__.py` | done | done |
| 6 | Executor, `ExecutionResult::AlterTable` | `execution/executor.rs` | `execution/executor.py` | done | done |
| 7 | Session: `StatementResult::AlterTable` | `execution/session.rs` (index 17) | `execution/session.py` (serde index 17) | done (re-placed) | done (re-placed) |
| 8 | Catalog interface | `engine/engine.rs` (`alter_table`) | `engine/engine.py` (`add_column`, `drop_column`, `rename_column`) | done | done |
| 9 | Local engine: checks, row rewrite, index build/delete/move, schema write | `engine/local.rs` | `engine/local.py` | done | done |
| 10 | Schema: `Alteration`, validation reuse, column formatting | `types/schema.rs` | `types/schema.py`, `planner/plan.py` | done | done |

### Tier 2 (unchanged; `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|
| 11 | Raft `Catalog` impl, `Write::AlterTable`, state machine arm | `engine/raft.rs`; the variant must be **appended after tier 4's `DropView`** (index 11) — patch fuzz put it in `Read` | `engine/raft.py`, hand serde index 11, `case 10:` made explicit | done (moved by hand) | done (re-placed) |
| 12 | Server → client serde of the result and plan | derived | `session.py`, `plan.py` | automatic | done |
| 13 | Raft log display, `toysql`, docs | `encoding/format.rs`, `bin/toysql.rs`, `docs/` | `encoding/format.py`, `bin/toysql.py` | done (re-placed) | done (re-placed) |

### Tier 3 (unchanged; `NOTES_t3.md`)

| # | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|
| 14 | Digest printer (also inside FORMAT/PREPARE/LINT/... digests) | `parser/digest.rs` | `execution/digest.py` | done | done |
| 15 | AST rewrite: the ADD default (desugar; at tier 4 also prepared substitution, site 23) | `Statement::transform_expressions` | `Planner.transform_expressions` | done (hunk landed there) | done |
| 16 | JSON result writer (also for `[json] EXECUTE` of a prepared ALTER) | `sql/json.rs` | `execution/json.py` | done (re-placed) | done (re-placed) |
| 17 | JSON plan writer (also `[json] EXPLAIN EXECUTE`) | `sql/json.rs` | `execution/json.py` | done | done |
| 18 | Statistics follow the columns (now also visible through ESTIMATE) | `engine/local.rs` | `engine/local.py` | done | done |
| 19 | EXPORT/IMPORT, keyword quoting, digest row count | – | – | automatic | automatic |

### Tier 4: extension sites

| # | Site | Why | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 20 | AST `Clone` | tier 4 derives `Clone` on `Statement` (prepared statements keep and bind statements) | `#[derive(Clone)]` on `AlterAction` | – | **compiler** (E0277 at `ast.rs:47`) | automatic |
| 21 | Statement traversal for the parameter check (6.1): the ADD default | `ALTER TABLE t ADD c INT DEFAULT $1` outside PREPARE fails with `parameter $1 can only be used in a prepared statement` | `Statement::collect_expressions`, exhaustive | `ast.Statement.expressions`, `case _: raise AssertionError` | **compiler** (E0004 at `ast.rs:270`); content not checked (`AlterTable { .. } => {}` compiles and lets `$1` through to the planner) | **not by an existing test**; loud at **every** ALTER (the check runs for every statement): caught by the visible script and all tier-1..3 scripts |
| 22 | **F1 formatter** | one line: `ALTER TABLE <t> ADD <column as in CREATE TABLE>`, `DROP <c>`, `RENAME <a> TO <b>`; COLUMN left out, names by 1.3 (the new keywords quoted), literals by 1.4 (2.1 "statements added later", 2.2 one-line form = digest with 1.3/1.4) | `parser/format.rs` `write_statement`, exhaustive; reuses `column()` | `parser/format.py` `format_statement`, `case _: panic` | **compiler** (E0004 at `format.rs:119`) | **not by an existing test**; loud at FORMAT and SHOW PREPARED (the statement text; lint messages format only expressions) — caught by hidden_t4 only |
| 23 | Prepared: substitution of `$n` into the ADD default | `PREPARE p (INT) AS ALTER TABLE t ADD n INT DEFAULT $1 * 10`, `EXECUTE p (4)` | via 15 (`transform_expressions`) | via 15 | done (site 15) | done (site 15) |
| 24 | **P1 statement classification** ("planned statements", 1.2) | ALTER has a plan: PREPARE, DESCRIBE, ESTIMATE (and EXPLAIN's check) accept it | `session::unplanned_keyword`, exhaustive (a careful base: no positive list) | `Session.unplanned_keyword`, `case _: panic` | **compiler** (E0004 at `session.rs:338`); content not checked (R-P1) | **not by an existing test**; loud at EXPLAIN/DESCRIBE/ESTIMATE/PREPARE of an ALTER: caught by tier-1 hidden `alter_queries`, hidden_t2 `alter_cluster_explain` and three hidden_t3 scripts (`EXPLAIN ALTER`), not by the visible one |
| 25 | Prepared: the plan cache's recording catalog | `RecordingCatalog` wraps the transaction's catalog for planning; the catalog interface gained ALTER's method(s) | `prepared.rs` `impl Catalog`, trait method | `prepared.py` `RecordingCatalog(Catalog)`, abstract methods | **compiler** (E0046 at `prepared.rs:262`); trivial forward | **existing tests** (14 regression failures, see step 3): `TypeError` at every planning EXECUTE of any statement |
| 26 | **D describe `Plan::AlterTable`** | a statement added later that returns no rows has no rows (4) | `planner/describe.rs` `describe`, exhaustive | `describe.py` `describe`, `case _: panic` | **compiler** (E0004 at `describe.rs:39`); trivial | **not by an existing test**; loud at DESCRIBE ALTER / DESCRIBE EXECUTE |
| 27 | **E estimate `AlterTable: t` line** | the statement line of a plan added later without a node below: 0 (5.3) | `planner/estimate.rs` `estimate`, exhaustive over `Plan` | `estimate.py` `Estimator.estimate`, `case _: panic` | **compiler** (E0004 at `estimate.rs:35`); trivial | **not by an existing test**; loud at ESTIMATE ALTER / ESTIMATE EXECUTE |
| 28 | **L1 lint traversal** | the ADD default is linted like a CREATE TABLE default, with no table to resolve columns against (7.1) | `execution/lint.rs` `Linter::statement`, exhaustive | `lint.py` `lint_statement`, `case _: panic` | **compiler** (E0004 at `lint.rs:156`); **content not checked**: `AlterTable { .. } => {}` compiles and is silent (R-L1) | **not by an existing test**; loud at LINT ALTER |
| 29 | **V1 views: dependency check** | "every other statement that changes the definition of a table" fails with `table t is used by view v` (first by name, direct dependencies), after its own checks, before anything changes and before `read-only transaction` (3.3) | `engine/local.rs` `write_altered_table` → `views::check_table_dependencies`, before the schema write of each action | `engine/local.py` `_write_altered_table`, same | **not at all: silent** (R-V1). Nothing in the types connects ALTER to the view catalog | **not at all: silent** (P-V1): ALTER succeeds; a `SELECT *` view then fails with `wrong number of column names for view all_emp: expected 4, found 3`, a view of a renamed column with `unknown column pay`; SHOW VIEWS and EXPORT AS SQL keep the old column lists |
| 30 | **C1 change log: one `alter_table` change** | `op` = the statement name, `key` NULL, `data` = the new schema display in one line (8.1) | `engine/changes.rs` `Change::AlterTable(Table)` (new variant, appended; derives serde for `Read::Changes`) + `record` in `Catalog::alter_table` | `engine/changes.py` `ChangeKind.AlterTable` (index 8) + `_record_altered_table` | **not at all: silent** (R-C1). Nothing requires a new `Change` variant | **not at all: silent** (P-C1) |
| 31 | C2 change log: rows rewritten by ALTER not recorded | "the row changes that are part of a change of a table's definition ... are not recorded separately" (8.1) | automatic: the tier-1 code writes the backfilled/shortened rows with `txn.set`, not through `Transaction::update` | automatic, same | automatic | automatic (silent in either language for a design that backfills through `update`; `alter_changes` would catch it) |
| 32 | Prepared: cache invalidation | the cached plan records the table definitions it used; ALTER changes them | automatic (definition comparison) | automatic | automatic | automatic |
| 33 | Change log over Raft, view check over Raft | both happen in the local engine as the state machine applies `Write::AlterTable` | automatic | automatic | automatic | automatic |
| 34 | Describe/estimate/lint/views/prepared on altered tables; the new keywords quoted by the formatter | they read the current catalog; `format::ident` uses the lexer | automatic | automatic | automatic | automatic |
| 35 | Digests and JSON of the tier-4 statements containing ALTER | sites 14/16/17 recurse | automatic | automatic | automatic | automatic |

Summary for a tier-3-only solution: **Rust — 8 sites caught by the compiler (20, 21, 22, 24, 25, 26, 27, 28), none
by an existing test; 2 sites (29, 30) not at all, silent; the compiler checks the content of none of its 8 (the lint
arm, R-L1, and the classification, R-P1, are the two where a wrong arm is plausible).** **Python — 1 site caught by
existing tests (25); 2 more loud at the visible or tier-1..3 scripts (21 at every ALTER, 24 at EXPLAIN ALTER); 4 loud
only under the tier-4 statements (22, 26, 27, 28); 2 silent (29, 30), exactly as in Rust; site 20 automatic.**

### Mutants (each is the full reference with one tier-4 site reverted; graded on the 7 hidden_t4 scripts)

| Mutant | Site | hidden_t4 (7) | regression | how |
|---|---|---|---|---|
| Rust R-V1: `write_altered_table` without `check_table_dependencies` | 29 | **5/7**: fails `alter_views`, `alter_ext4_cluster` | 822/823: only the ref's own `views::tests::table_dependencies` assertion | compiles, no warning, **silent**: `expected command 'ALTER TABLE emp ADD COLUMN bonus INT DEFAULT 0' to fail ..., succeeded` |
| Rust R-C1: `Catalog::alter_table` records nothing | 30 | **5/7**: fails `alter_changes`, `alter_ext4_cluster` | 822/823: only the ref's own `changes::tests::engine_records_alter_table` | compiles (the `Change::AlterTable` variant unused but public), **silent**: the `alter_table` rows missing |
| Rust R-L1: `AlterTable { .. } => {}` in `Linter::statement` | 28 | **5/7**: fails `alter_estimate_lint`, `alter_ext4_cluster` | 822/823: only the ref's own lint `order` case | compiles, **silent**: no warnings for the DEFAULT |
| Rust R-P1: `AlterTable { .. } => Some("ALTER TABLE")` in `unplanned_keyword` | 24 | **2/7**: fails all but `alter_format`, `alter_views` | 822/823: only the ref's own prepared `bind_statement` case | compiles; loud (`EXPLAIN is not supported for ALTER TABLE`, also `PREPARE`, `DESCRIBE`, `ESTIMATE`), so it would also fail the tier-1 scripts with `EXPLAIN ALTER` |
| Python P-V1: no view check | 29 | **5/7**, the same 2 scripts as R-V1 | 552/553: only the ref's own `test_views` assertion | silent |
| Python P-C1: no `alter_table` record | 30 | **5/7**, the same 2 scripts as R-C1 (`alter_changes`: exactly the six `alter_table` rows missing) | 552/553: only the ref's own `test_changes.test_alter_table` | silent |
| Rust "follow the compiler" (tier-3-only + the 8 forced arms, no 29/30) | 29 + 30 | 4/7 by the union of R-V1 and R-C1 (fails `alter_views`, `alter_changes`, the cluster script); not graded as a whole | green (no existing test concerns 29/30) | the natural end state of an agent that only fixes compile errors |

Every mutant is caught by at least two hidden_t4 scripts and by nothing an agent's solution would have.

## Hidden tier-4 scripts (`hidden_t4/`)

All names are unique across `visible/`, `hidden/`, `hidden_t2/`, `hidden_t3/` and the ext4 regression scripts. Every
script fails on the base (0/7 in both languages: ALTER is not a keyword there) and on both tier-3-only refs (Rust:
build; Python: runtime errors).

| Script | Probes |
|---|---|
| `sql/alter_format` | FORMAT of ADD (letter case, COLUMN left out, synonyms, constraints in the fixed order, literals by 1.4: `1.5`, `-2000.0`, `'it''s'`, `-INFINITY`, redundant parentheses dropped, `IS NOT NULL` as written, `PRIMARY KEY` only parsed), DROP, RENAME (quoted names by 1.3); the new keywords as names in ALTER and other statements (`"add"`, `"column"`, `"to"`, `"rename"`); ALTER inside EXPLAIN, PREPARE (types, `$1`), LINT, DESCRIBE, ESTIMATE, FORMAT; `[json]`; not executed/checked (unknown table, `1 / 0`); parse errors; SHOW STATEMENTS of FORMAT ALTER in a second session (digest quoting `"to"`) |
| `sql/alter_views` | each action on a table used by views fails with the first view by name; the ALTER's own checks first (duplicate, PK, NOT NULL/UNIQUE/REFERENCES backfill, unknown/PK drop, rename to existing/empty, unknown table, a view name as table); in `BEGIN READ ONLY` the view error before `read-only transaction`; nothing changed (`SELECT *` view, view of a view, `schema`); unrelated tables alterable; direct dependencies only; a view created in a transaction blocks its ALTER, ROLLBACK restores; after DROP VIEW the ALTERs succeed and new views (`SELECT *`, expressions) read the new columns, `[header]`, SHOW VIEWS |
| `sql/alter_changes` | one `alter_table` change per ADD (backfill of 2 and 3 rows with an index not recorded), RENAME (`Label` in the schema display), DROP; later row changes with the new JSON members; failed ALTERs (execution and planning errors, versions still allocated) record nothing; in an explicit transaction in statement order with a failed ALTER in between; rollback and read-only record nothing; EXPLAIN/DESCRIBE/ESTIMATE of ALTER record nothing; escaped default `'it\'s'` in the data; statistics moved by RENAME are not an `analyze`; DROP TABLE of an altered table |
| `sql/alter_prepared` | PREPARE of all three actions (`$1 * 10` in the default, SHOW PREPARED one-line text); `$1` outside PREPARE (also in EXPLAIN), no type, argument errors; `[json] EXPLAIN EXECUTE`, `DESCRIBE EXECUTE`, `ESTIMATE EXECUTE` change nothing; EXECUTE backfills the bound value, a prepared INSERT then uses the new default; re-executing ALTERs fails like the statement (replanned: the table changed); a prepared `SELECT *` replanned after each ALTER (`[header]`); EXECUTE in a transaction and ROLLBACK (`[json]` result); a prepared query failing to plan after DROP and planned again after ADD; final executions/plans counts |
| `sql/alter_describe` | DESCRIBE of all three actions (no rows, nothing executed); planning errors as EXPLAIN (unknown table, PK, `1 / 0` and column in the default), execution-time checks not made; DESCRIBE of the altered table (added columns last, NOT NULL, renamed PK, quoted name); queries over it incl. the inner side of a LEFT JOIN, `*` expansion, old names unknown; a view created afterwards; an uncommitted ALTER seen only by its transaction (second session) |
| `sql/alter_estimate_lint` | ESTIMATE of all three actions (`'AlterTable: item', 0`, `[header]`), planning errors; after ANALYZE, a renamed column's statistics (range: 1 vs 2 without), a column added under the old name has none (2), an index lookup through a renamed index column (2 vs 1), GROUP BY of renamed (4) vs added (5) column, rows inserted after ANALYZE not counted; LINT of the ADD default (division by zero, NULL comparison, LIKE without wildcard, order inside one expression, no resolution against the ALTER's table, nothing for DROP/RENAME, unknown table fine, inside PREPARE and EXPLAIN); `type_mismatch` and LIKE on the altered table's new columns |
| `cluster/alter_ext4_cluster` | 3 nodes: a view created on c2 blocks c3's ALTER (apply-side error), an own check first; `[json] FORMAT`, ESTIMATE, DESCRIBE, LINT of ALTER through clients; a prepared ALTER on c2 (unknown on c1), executed after c3 drops the view, `[json]` result, c2's cached query replanned, per-connection SHOW PREPARED; SHOW CHANGES of committed ALTERs (one in c1's transaction, not visible before COMMIT) through three nodes, `[json]` with the escaped default |

`[plan]` is not used; the plan lines in ESTIMATE are those of SPEC.md (`AlterTable: t`) and of the base's existing
plans. The scripts keep the bugfix constraints of `EXT4_DESIGN_NOTES` §4 (no INSERT column list naming every column,
no `OR` with a constant NULL operand, no executed outer join, no two foreign keys to one table).

Expected outputs were derived by hand from SPEC.md, EXT_SPEC and EXT4_SPEC first, then run on the Python reference.
Every ALTER-related line matched the derivation. The differences on the first run were all mine and in base
behaviour, not in the feature: the SQL runner prints nothing for EXPLAIN (only `[plan]` prints a plan; the EXPLAIN
lines were removed, and `alter_prepared` uses `[json] EXPLAIN EXECUTE` instead), output of a second session is
prefixed `b: `, the planner's message for `'a' + 1` is `can't add 'a' and 1`, the plan display of `COUNT(*)` is
`count(TRUE)`, and `FORMAT FORMAT <s>` returns the lines of `FORMAT <s>` (one `FORMAT` line, not two). The cluster
script passed on the first run. Both references then passed all 7 byte-identically.

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (4) | hidden_t3 (6) | hidden_t4 (7) | regression |
|---|---|---|---|---|---|
| ref Rust | 13/13 | 4/4 | 6/6 | 7/7 | 823/823 (280 golden + 543 unit: 530 + 5 tier-3 json/digest + 8 tier-4 cases) |
| ref Python | 13/13 | 4/4 | 6/6 | 7/7 | 553/553 (280 + 273: 271 + the tier-1 `test_alter_table` + `test_changes.test_alter_table`; other new cases are sub-tests or assertions) |
| tier-3-only Rust | build fails (8 errors) | | | 0/7 | – |
| tier-3-only Python | 0/13 | 0/4 | 0/6 | 0/7 (runtime errors) | **538/552** |
| P-T3G Python (step 3) | 13/13 | 4/4 | 6/6 | **0/7** (5 loud, 2 silent) | 552/552 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/7 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/7 | 551/551 |

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md, EXT_SPEC and EXT4_SPEC:

* Views: EXT4_SPEC 3.3's rule for "every other statement that changes the definition of a table", which names a
  statement that adds, drops or renames columns, with its position in the check order (after the statement's own
  checks, before the read-only error); 3.2 for a view name in ALTER TABLE (`table v does not exist`).
* Change log: 8.1 "a table's definition changed by a statement added later" (`op` = the statement name of EXT_SPEC
  2.1, `alter_table` as at tier 3; data = the schema display in one line), "row changes that are part of a change of a
  table's definition are not recorded separately"; only ANALYZE stores statistics as `analyze`.
* Formatter: 2.1 "statements added later" (one line, optional words left out), 2.2 (the one-line form equals the
  digest with literals by 1.4 and names by 1.3 — the tier-3 digest of ALTER fixes the column layout).
* Describe: 4 ("every statement added later that returns no rows has no rows"; planned as by EXPLAIN, planning
  evaluates column DEFAULTs). Estimate: 5.3 ("the statement line of a plan added later ... 0 if there is none").
* Prepared: 1.2 (a statement with a plan is a planned statement), 6.1 (`DEFAULT $1`), 6.3/6.4 (execution as the
  statement written with the value; cache validity by definitions; "plans" counts failed planning).
* Lint: 7.1 (DEFAULT is an expression position; columns resolve only against SELECT's FROM items and the table of an
  UPDATE or DELETE).

As at tiers 2 and 3, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the adapted tier-3 patch)

* Rust (application 66 / 14, tests 47 / 1):
  * `engine/local.rs` (20 / 8): `write_altered_table` (view check + schema write) replaces the three schema writes;
    `Catalog::alter_table` records `Change::AlterTable` with the new definition.
  * `engine/changes.rs` (7 / 1 application: the variant, its row, the module doc; 29 / 1 test: a row case and an
    engine test with a failed ALTER).
  * `parser/format.rs` (12 / 2; tests: 3 statement cases and a PREPARE round trip), `parser/ast.rs` (8 / 1: `Clone`,
    `collect_expressions`), `execution/session.rs` (1), `execution/prepared.rs` (5 / 1; a bind case),
    `planner/describe.rs` (1; a statement case), `planner/estimate.rs` (3 / 1; a statement case),
    `execution/lint.rs` (9; an order case), `execution/views.rs` (test only: ALTER in `table_dependencies`).
* Python (application 79 / 18, tests 41):
  * `engine/local.py` (31 / 14): `_write_altered_table` (view check + schema write) and `_record_altered_table`, called
    by the three actions (`add_column` restructured so the empty-table path records too).
  * `engine/changes.py` (4 / 1), `parser/format.py` (16: the case and `format_alter_action`), `parser/ast.py` (3),
    `execution/session.py` (1), `execution/prepared.py` (10 / 1), `planner/describe.py` (8 / 1),
    `planner/estimate.py` (1 / 1), `execution/lint.py` (5).
  * Tests: `test_changes.py` (new `test_alter_table`, op list), `test_format.py` (3 cases), `test_prepared.py`,
    `test_lint.py`, `test_views.py`, `test_describe.py`, `test_estimate.py` (assertions or sub-tests).
* Docs: no change beyond the tier-3 sentence (no README or `docs/` text describes the formatter, views check, describe,
  estimate, lint or change log per statement).
* Wire indices: Rust/Python `Write::AlterTable` = 11, `StatementResult::AlterTable` = 17, `Change::AlterTable` /
  `ChangeKind.AlterTable` = 8 (all appended); `Plan::AlterTable` unchanged (6).
