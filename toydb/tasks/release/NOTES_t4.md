# release — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation. As at tiers 2 and 3 there is **no `SPEC_t4.md`** (see "SPEC" below).

References: `tiers/t4/refs/release/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference
patches, adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (`diff -ruN -x
target -x __pycache__ -x task`, run in `tiers/t4/`; they reproduce both refs exactly from the base, checked).
Hidden tier-4 scripts: `hidden_t4/sql/` (7) and `hidden_t4/cluster/` (1). Line counts: `ref/STATS.md`, section
"Tier 4".

## Headline: of 13 places, Rust's compiler names 11 and its tests one more; Python's tests name 4; nothing names the NOT LIKE lint rule

Five of the six items reach the tier-4 extensions; item 4 (lookup deduplication) only shortens value lists the
extensions already handle (estimates, change log), automatically. The other items reach the formatter (NOT LIKE,
IF NOT EXISTS, INSERT ... SELECT), describe (the four functions, the two aggregates), lint (NOT LIKE, INSERT ...
SELECT) and the shared statement traversals that the parameter check and the prepared-statement substitution use
(INSERT ... SELECT).

* **Rust**: the tier-3-only solution **does not compile**: 13 errors at 11 places (9 functions and one derive), each naming its
  function. One more place compiles but is wrong: the tier-3 desugar hunk, re-placed with its own content into
  `Statement::transform_expressions` (tier 4 made it the body of `desugar` and of the parameter substitution),
  calls `source.desugar()` instead of applying the given function, so EXECUTE of any prepared INSERT reaches the
  planner with its parameters and panics. The **existing tests** catch that (prepared unit test + 5 ext4 scripts).
  With the compiler's 11 places and that one fixed, only **one** site is left, and nothing flags it: lint's
  `like_without_wildcard` rule through NOT LIKE (`s NOT LIKE 'abc'` means `NOT (s LIKE 'abc')`), **silent**, caught
  only by hidden_t4 (mutant RM-L1). The compiler also doesn't check the content of what it forces: `..` in the
  formatter's `CreateTable` arm compiles and silently drops IF NOT EXISTS (RM-F5); a `..` arm for INSERT in lint
  silently skips the query (RM-L6); a SELECT arm that calls `desugar()` panics at EXECUTE (RM-P6); a
  `collect_expressions` that skips the query panics at EXECUTE (RM-C6).
* **Python**: the tier-3-only solution imports, but fails **loudly and totally**: the tier-4 parameter check calls
  `Statement.expressions()` for every statement, whose `Insert(values=values)` case no longer matches, so **every**
  INSERT raises `AssertionError: unknown statement Insert {...}` (162 of 551 existing tests fail, and 20 of the 22
  tier-1..3 scripts, the visible one included). Fixing what the existing tests then show takes three more sites
  (formatter and lint `Insert(table, columns, values)` bind the source object: `TypeError: 'InsertValues' object is
  not iterable`; the VALUES substitution in the shared traversal). After that (state P-T3G: all 22 tier-1..3 scripts
  and the regression suite green) 7 of the 8 hidden_t4 scripts still fail, **loudly**, at the first use of a tier-4
  statement (formatter and lint `panic("unknown operator NotLike")`, describe `panic("unknown expression Abs")`),
  and behind them sit two **silent** sites: the formatter's positional `CreateTable(name, columns)` drops IF NOT
  EXISTS (PM-F5) and lint's NOT LIKE expansion (PM-L1), plus a loud SELECT half of the substitution (PM-P6).

So the type system again says *where*, and this time nearly everywhere: of the 13 places that need code (sites
14–26 below), Rust's compiler names 11 and its existing tests one more (site 16, which compiles only because the
re-placed tier-3 hunk does); the one rule that needs a *meaning* (NOT LIKE is a LIKE for lint, site 21) is invisible
in both languages. Python needs 12 of them (no `Clone`): the existing tests find 4, 6 more are loud only under
tier-4 statements that no existing test combines with the release's constructs, and 2 are silent.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`. Hunks that applied with offsets or fuzz were inspected (all at the right place: Rust
`ast.rs` `InsertSource` with fuzz 2, `digest.rs` INSERT arm fuzz 1, `planner.rs` aggregate names fuzz 2 — tier 4
made `is_aggregate_function` `pub` for lint — and the function dispatch fuzz 1, next to tier 4's
`Parameter` panic; Python `digest.py` CreateTable fuzz 2). The rejected hunks were re-placed by hand with the same
content:

* Rust `src/sql/parser/parser.rs` and Python `toydb/sql/parser/parser.py`: tier 4 split `parse_create_table` into
  `parse_create` (CREATE, then VIEW or TABLE) and `parse_create_table` (after CREATE TABLE); the IF NOT EXISTS
  lookahead went to the start of the latter.
* Rust `src/sql/parser/digest.rs`: the import list (tier 4 added `Describe`).
* Rust `src/sql/parser/ast.rs`: the tier-3 `Statement::desugar` hunk (CreateTable flag, INSERT source). Tier 4
  rewrote `desugar` as `self.transform_expressions(&Expression::desugar)`, a traversal that the prepared-statement
  substitution also uses. Re-placed with the same content into `transform_expressions`: the flag is carried,
  and the INSERT arm is `source: source.desugar()` (the tier-3 `InsertSource::desugar`), which compiles, but
  ignores the function it is given (see site 16).
* Python `toydb/sql/planner/planner.py` (2 hunks): the NOT LIKE lowering went into tier 4's
  `Planner.desugar_expression.lower` (the docstring into `desugar`); the INSERT arm into
  `Planner.transform_expressions` with the same content: VALUES rows lowered by `Planner.desugar_expression` (tier
  3: `expr.transform(lower)`; `lower` is not in scope there) and the SELECT by `Planner.desugar(select)` — again
  ignoring the given function, as in Rust.
* Python `toydb/sql/execution/digest.py`: the precedence hunk (`| ast.Operator.NotLike()` at level 4) went to
  `toydb/sql/parser/format.py`'s `precedence`, where tier 4 moved the digest's precedence function (shared).
* Python `tests/sql/planner/test_planner.py` (4 hunks): imports, plan cases, serialization statements and the
  encoding assertions re-placed next to tier 4's view cases; the encodings are unchanged (tier 4 appended
  `Node::View` but no `Plan` or `Aggregate` variant).

No keyword count changes (the release adds no keyword). This adapted state is the **tier-3-only** reference; it was
saved as a patch before any tier-4 change and re-created from it in a scratch copy for step 3.

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` on all 30 task scripts: visible + 12 hidden (sql), 3 hidden_t2 (cluster), 5 + 1
hidden_t3, 7 + 1 hidden_t4.

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**, 13 errors in lib (the same 13 in lib test): `sql/parser/ast.rs:58` E0277 `InsertSource: Clone` (tier 4 derives `Clone` on `Statement`, for the plan cache); `sql/parser/ast.rs:265` E0026 (`collect_expressions`: `Insert { values, .. }`, used by the parameter check and PREPARE's type check); `sql/parser/format.rs:76` E0004 `NotLike` (`expression`); `format.rs:134` E0027 `if_not_exists` and `format.rs:148` E0026 + E0027 (`write_statement`); `sql/execution/lint.rs:183` E0026 + E0027 (`Linter::statement`, Insert); `lint.rs:455` E0004 `NotLike` (`operands`); `sql/planner/describe.rs:111` E0004 `Abs`, `Length`, `Lower`, `Upper` (`datatype`), `:163` (`nullable`), `:284` E0004 `BoolAnd`, `BoolOr` (`aggregate_datatype`), `:296` (`aggregate_nullable`) | ok (compile and import) |
| regression (280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (0/0: build failed) | **389/551, existing tests fail** (runtime error): 128 golden runs (every script with an INSERT: 22 `writes/`, 14 `queries/`, 11 `transactions/`, 5 `optimizers/`, 4 `schema/`, 25 of the 28 `ext/`, 32 of the 38 `ext4/`, all 5 upstream cluster scripts, 3 `ext/` and all 7 `ext4/` cluster scripts) and 34 unit tests (`test_estimate` 12, `test_prepared` 9, `test_session` 5, `test_lint` 3, `test_format` 3, the two golden-runner wrappers) |
| tier-1 visible + 12 hidden (13 sql) | 0/13 (build) | **2/13** (`functions`, `create_if_not_exists_txn`: no INSERT); 11 fail, runtime error: `AssertionError: unknown statement Insert { ... }` from `ast.Statement.expressions` (via `parameters()`, the parameter check the session makes for every statement) at the first INSERT; `!>` lines print the exception text |
| hidden_t2 (3 cluster) | 0/3 (build) | **0/3, runtime error**: the server's session dies at the first INSERT; the client gets `invalid data: Io { ... UnexpectedEof ... }` |
| hidden_t3 (5 sql + 1 cluster) | 0/6 (build) | **0/6, runtime error**: the same `AssertionError` at the first INSERT (`release_ext_tables`: at its first INSERT ... SELECT, after two IMPORTs); cluster: the server session dies |
| hidden_t4 (7 sql + 1 cluster) | 0/8 (build) | **0/8, runtime error** (below) |

How each hidden_t4 script fails on the Python tier-3-only ref:

| Script | How | First failure |
|---|---|---|
| `sql/release_format` | **runtime error** | `Panic: unknown operator NotLike(...)` in `format.format_expr` at the first FORMAT (FORMAT is exempt from the parameter check) |
| `sql/release_lint` | **runtime error** | `Panic: unknown operator NotLike(...)` in `lint.operands` at the first LINT (LINT is exempt from the parameter check; the setup has no INSERT) |
| `sql/release_describe`, `release_views`, `release_prepared`, `release_estimate`, `release_changes` | **runtime error** | `AssertionError: unknown statement Insert` at the first INSERT |
| `cluster/release_ext4_cluster` | **runtime error** | the server session dies at the first INSERT; client: `invalid data: Io { ... UnexpectedEof ... }` |

So a tier-3-only solution fails at tier 4:
* in Rust, by **compile error** only (13 errors at 11 places);
* in Python, by **existing tests failing** (162 of 551) and by **runtime errors** in every task script that has an
  INSERT, the visible one included;
* in neither language by silently wrong output at first contact. The silent sites sit behind the loud ones; see the
  states below and the mutants.

### R-T3G: a Rust solution that compiles

The tier-3-only Rust ref plus the reference code at exactly the 11 places the compiler names (`describe.rs` taken
whole, so its 14 new unit cases came along). Graded on all 30 scripts: **27/30, regression 824/830**: all 22
tier-1..3 scripts pass; failing are the **existing tests** `sql::execution::prepared::tests::bind_statement::insert`,
`sql::tests::ext4::{chg_misc, prep_basics, prep_cache, prep_statements}` and `tests::ext4::prep_cluster`
(`panicked at src/sql/planner/planner.rs: unexpected parameter $1`: the re-placed tier-3 desugar arm, site 16),
and the hidden_t4 scripts `release_prepared` (the same panic), `release_ext4_cluster` (the server dies at
`EXECUTE cp`) and `release_lint` (**silent**: every `like_without_wildcard` warning for NOT LIKE missing, site 21).
Fixing site 16 as the existing tests demand leaves exactly mutant RM-L1.

### P-T3G: a Python solution that makes the tier-1..3 scripts and the regression suite green

The tier-3-only Python ref plus exactly the sites that the visible/tier-1..3 scripts and the existing tests expose,
found by iterating: `Statement.expressions` (site 14; then 526/551 and 23/30), and then the three that the
regression suite shows next: the formatter's INSERT arm (site 19; `fmt_names`, `fmt_nested`, `fmt_statements`,
`fmt_cluster`, `test_format` ×3, `test_session.test_format`: `TypeError: 'InsertValues' object is not iterable`),
lint's INSERT arm (site 20; `lint_conditions`, `lint_order`, `lint_rules`, `lint_statements`, `lint_types`,
`lint_cluster`, `test_lint` ×3: the same `TypeError`) and the VALUES half of the substitution (site 16; `prep_basics`,
`prep_cache`, `prep_statements`, `chg_misc`, `prep_cluster`, `test_session.test_prepared`: `Panic: unknown expression
Parameter(1)` in `build_expression`). Each was fixed with the reference code (both INSERT sources). Graded on all 30
scripts: **23/30, regression 551/551, hidden_t4 1/8** (`release_estimate` passes: estimate is automatic):

| Script | How (first failure) |
|---|---|
| `release_format` | loud: `Panic: unknown operator NotLike` in `format_expr` (site 17); behind it the silent IF NOT EXISTS (site 18, PM-F5) |
| `release_views` | loud: the same panic at `CREATE VIEW nl` (the stored query text) |
| `release_prepared` | loud: the same panic at `SHOW PREPARED` (the text of `cp`'s `NOT LIKE $2`); every EXECUTE before it is right |
| `release_changes` | loud: the same panic at `CREATE VIEW nb`, the script's first statement that formats a NOT LIKE |
| `release_lint` | loud: `Panic: unknown operator NotLike` in `lint.operands` (site 22); behind it the silent expansion (site 21) |
| `release_describe` | loud: `Panic: unknown expression Abs(Column(3))` in `describe.expression_type` (site 23); `is_nullable`, `aggregate_type`, `aggregate_nullable` next |
| `release_ext4_cluster` | loud: the server session dies at `CREATE VIEW nv` (formatter panic) |

## Sites the change must touch

"Forced" = Rust compile error; "loud" = Python run-time exception at the first use; "silent" = wrong output, no
error; "automatic" = correct without a change. The last two columns say how a **tier-3-only solution** (the tier-3
reference ported to the tier-4 codebase, or any solution that leaves the tier-4 sites alone) is caught at that site.
"Existing test" means the tier-4 regression suite (unit tests and the golden scripts of tiers 2–4, 280 runs);
"tier-1..3" means the task's own visible and hidden scripts of the earlier tiers (which an agent sees only partly:
the visible one).

### Core (tier 1, unchanged; `NOTES.md`) and tier 2 (unchanged; `NOTES_t2.md`)

| # | Item | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 1 | 1 | Parser: NOT LIKE lookahead and precedence, `DEFAULT ... NOT NULL` | `parser/parser.rs` | `parser/parser.py` | done | done |
| 2 | 2 | Plan expressions `Abs`/`Length`/`Lower`/`Upper`; planner function dispatch | `types/expression.rs`, `planner/planner.rs` | `types/expression.py`, `planner/planner.py` | done (dispatch next to tier 4's `Parameter` panic) | done |
| 3 | 3 | `Aggregate::BoolAnd`/`BoolOr`, accumulators, aggregate name list (also lint's `is_constant`) | `planner/plan.rs`, `execution/aggregator.rs`, `planner/planner.rs` | `planner/plan.py`, `execution/aggregator.py`, `planner/planner.py` | done | done |
| 4 | 4 | Lookup deduplication | `planner/optimizer.rs` | `planner/optimizer.py` | done | done |
| 5 | 5 | IF NOT EXISTS: parser, AST and plan flag, executor check | `parser/parser.rs` (re-placed), `parser/ast.rs`, `planner/*.rs`, `execution/executor.rs` | same `.py` (re-placed) | done | done |
| 6 | 6 | INSERT ... SELECT: parser, `ast::InsertSource`, `build_insert`, SELECT materialized first | `parser/parser.rs`, `parser/ast.rs`, `planner/planner.rs`, `execution/executor.rs` | same `.py` | done | done |
| 7 | all | Pinned unit-test expectations; serde of the new expressions/aggregates/flag; docs | `docs/sql.md` | `test_parser.py`, `test_expression.py`, `test_planner.py` (re-placed) | done | done |

### Tier 3 (unchanged; `NOTES_t3.md` sites 10–30)

| # | Item | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 8 | 1 | AST keeps NOT LIKE (`Operator::NotLike`), traversals | `parser/ast.rs` | `parser/ast.py` | done | done |
| 9 | 1 | NOT LIKE lowered in the desugaring pass; planner arm | `ast.rs` `Expression::desugar`, `planner.rs` | `planner.py` `desugar_expression` (re-placed), `build_expression` | done | done (re-placed) |
| 10 | 1, 5, 6 | B: digest printer (NOT LIKE + level 4, IF NOT EXISTS, INSERT source); precedence | `parser/digest.rs` (import re-placed) | `execution/digest.py`; the precedence now in `parser/format.py` (re-placed) | done | done (re-placed) |
| 11 | 2, 3, 5 | A: JSON writers (`abs(_)`, `bool_and(_)`, `CreateTable { schema, .. }`) | `json.rs` | `execution/json.py` | done | done |
| 12 | 5, 6 | Desugaring pass, CreateTable flag and INSERT source | `Statement::desugar` is now `transform_expressions` (site 16) | `Planner.desugar` is now `transform_expressions` (site 16) | **merged into site 16** | **merged into site 16** |
| 13 | all | C/D (statistics, export, import), digest rows, JSON of results | automatic | automatic | – | – |

### Tier 4: extension sites

| # | Item | Site | Why (EXT4_SPEC) | Rust | Python | Tier-3-only caught by — Rust | — Python |
|---|---|---|---|---|---|---|---|
| 14 | 6 | **Statement expressions** (`collect_expressions` / `Statement.expressions`): the VALUES rows or the query's expressions | the parameter check (6.1: "anywhere, also in a contained statement") and PREPARE's "no type given" check | `ast.rs:265` **forced** (E0026) | **loud and total**: `AssertionError` for every INSERT | **compiler** | **existing tests** (162 failures) and the visible script |
| 15 | 6 | `InsertSource: Clone` | tier 4 derives `Clone` on `Statement` (prepared statements are cloned for binding) | `ast.rs:58` **forced** (E0277), trivial | automatic | **compiler** | – |
| 16 | 5, 6 | **Shared statement traversal** (`transform_expressions`, the body of the tier-3 desugar and of the parameter substitution): carry the flag; apply the function to the VALUES rows **and the query** | 6.3: EXECUTE behaves like the statement written with the values (also in the query of INSERT ... SELECT) | `ast.rs` `transform_expressions`: **not forced** once the tier-3 desugar hunk is re-placed (`source.desugar()` compiles); forced (E0026/E0027) if the tier-4 arm is left as it was | **one site with the tier-3 desugar**; the re-placed tier-3 arm (`Planner.desugar_expression` / `Planner.desugar`) is loud at EXECUTE (`Panic: unknown expression Parameter(1)` in `build_expression`) | VALUES half: **existing tests** (`prepared::tests::bind_statement::insert`, ext4 `prep_basics`, `prep_cache`, `prep_statements`, `chg_misc`, `prep_cluster`); SELECT half: **hidden_t4 only** (RM-P6, loud) | VALUES half: **existing tests** (the same 5 scripts, `test_session.test_prepared`); SELECT half: **hidden_t4 only** (PM-P6, loud) |
| 17 | 1 | **F: formatter printer** `a NOT LIKE b` | 1.5: "an abbreviation is written in its own syntax"; used by FORMAT, CREATE VIEW's stored query, SHOW PREPARED, lint messages, the change log's `create_view` | `format.rs:76` **forced** (E0004) | **loud** (`format_expr`'s `case _: panic`), only under tier-4 statements | **compiler** | **hidden_t4 only** (no existing test formats a NOT LIKE) |
| 18 | 5 | **F: `CREATE TABLE IF NOT EXISTS t (`** | 2.1: "a word after CREATE TABLE on the CREATE TABLE line" | `format.rs:134` **forced** (E0027), but `{ name, columns, .. }` compiles and is silent (RM-F5) | **silent**: the positional `CreateTable(name, columns)` still matches and drops the flag (PM-F5) | **compiler** (the content: hidden_t4 only) | **hidden_t4 only** (`release_format`, `release_prepared`) |
| 19 | 6 | **F: INSERT ... SELECT** = the INSERT line, then the query's lines | 2.1: "a query in place of the VALUES of an INSERT on the following lines" | `format.rs:148` **forced** (E0026, E0027) | **loud and early**: `TypeError: 'InsertValues' object is not iterable` at every FORMAT/SHOW PREPARED of any INSERT | **compiler** | **existing tests** (`fmt_names`, `fmt_nested`, `fmt_statements`, `fmt_cluster`, `test_format` ×3, `test_session.test_format`) |
| 20 | 6 | **L: lint of INSERT ... SELECT**: `implicit_columns`, and the query linted as a contained statement with its own FROM tables | 7.1 "in every form of INSERT (also forms added later)"; 7 "every statement contained in it, at any depth" | `lint.rs:183` **forced** (E0026, E0027), but a `..` arm compiles and silently skips the query (RM-L6) | **loud and early**: the positional `Insert(table, columns, values)` binds the source object (`TypeError`) at every LINT of an INSERT | **compiler** (the content: hidden_t4 only) | **existing tests** (`lint_conditions`, `lint_order`, `lint_rules`, `lint_statements`, `lint_types`, `lint_cluster`, `test_lint` ×3) |
| 21 | 1 | **L: `like_without_wildcard` through NOT LIKE** (`s NOT LIKE 'abc'`), anchored at the construct | 7.1: abbreviations are checked as their expansions | `lint.rs` `Linter::operator`: **not forced** (`_ => {}`) | **silent** (`check`'s `case _: pass`) | **nothing: silent** (hidden_t4 only: RM-L1) | **nothing: silent** (hidden_t4 only: PM-L1) |
| 22 | 1 | L: lint traversal of NOT LIKE's operands | the operands must be visited (their warnings, in order) | `lint.rs:455` **forced** (E0004) | **loud** (`operands`' `case _: panic`), only under LINT | **compiler** | **hidden_t4 only** |
| 23 | 2 | **D: describe types** of `abs` (the argument's INTEGER/FLOAT type, otherwise unknown), `length` (INTEGER), `upper`/`lower` (STRING) for an argument that may be a STRING | 4.1 principle: the type of the values it returns when it succeeds; an operand of unknown type may return any type | `describe.rs:111` **forced** (E0004) | **loud** (`expression_type`'s `case _: panic`), only under DESCRIBE (and lint's view columns) | **compiler** (the content: hidden_t4 only) | **hidden_t4 only** |
| 24 | 2 | D: nullability of the functions (as the argument) | 4.2: an expression added later is nullable if an operand is | `describe.rs:163` **forced** | **loud** (`is_nullable`) | **compiler** | **hidden_t4 only** |
| 25 | 3 | D: types of `bool_and`/`bool_or` (BOOLEAN for an argument that may be BOOLEAN) | 4.1 principle | `describe.rs:284` **forced** | **loud** (`aggregate_type`) | **compiler** | **hidden_t4 only** |
| 26 | 3 | D: nullability of `bool_and`/`bool_or` (always) | 4.2: an aggregate added later is nullable unless it never returns NULL | `describe.rs:296` **forced** | **loud** (`aggregate_nullable`) | **compiler** | **hidden_t4 only** |
| 27 | 2, 3 | F/L: functions and aggregates are generic calls (`abs(x)`, `bool_or(x)`); lint's `is_constant` treats BOOL_AND/BOOL_OR as aggregates | | automatic | automatic | – | – |
| 28 | 1, 2, 3, 4, 5, 6 | E: estimates (NOT LIKE planned as `NOT (a LIKE b)`: 0.75; functions 0.25; deduplicated lookups; `CreateTable` 0; `Insert` = its query) | 5.2, 5.3 | automatic (`Plan` patterns with `..`) | automatic | – | – (P-T3G passes `release_estimate`) |
| 29 | 4, 5, 6 | C: change log (one `insert` per row of the query, in its order; nothing for an IF NOT EXISTS no-op; one `delete`/`update` per row of a deduplicated lookup) | 8.1 | automatic | automatic | – | – |
| 30 | 5, 6 | V: views (`CREATE TABLE IF NOT EXISTS <view>` is CREATE TABLE and fails with `view v already exists`; INSERT ... SELECT reads views, can't write them) | 3.2 | automatic | automatic | – | – |
| 31 | 6 | P: the plan cache's recording catalog also records the query's tables | 6.4 | automatic | automatic | – | – |
| 32 | 2–6 | Session classification (`unplanned_keyword`), "not supported" checks, JSON and digests of the tier-4 statements around the new forms | 1.2, 9.2 | automatic | automatic | – | – |

### Summary per language (tier-3-only solution)

| | caught by the compiler | caught by an existing test | not caught (silent) |
|---|---|---|---|
| Rust | 14, 15, 17, 18, 19, 20, 22, 23, 24, 25, 26 (13 errors at 11 places) | 16 (VALUES half: 6 existing tests; it compiles because the re-placed tier-3 hunk does) | 21 (NOT LIKE lint); after careless compile fixes also the content of 18 (RM-F5) and 20 (RM-L6); the SELECT half of 16 and a `collect_expressions` that skips the query are loud, but only hidden_t4 reaches them (RM-P6, RM-C6) |
| Python | – | 14 (loud and total: every INSERT), 19, 20, 16 (VALUES half) | 18 (IF NOT EXISTS in FORMAT/SHOW PREPARED), 21 (NOT LIKE lint); 17, 22, 23–26 and the SELECT half of 16 are loud but reached only by tier-4 statements over the release's constructs, which no existing test writes |

## Mutants (all graded with `tiers/t4/grade.py` on all 30 scripts)

Each mutant is the tier-4 reference with one site reverted to a tier-3-only or careless form, i.e. a complete
implementation except for that site.

| Mutant | Change | hidden_t4 | tier-1..3 | regression | first failure |
|---|---|---|---|---|---|
| RM-L1 (Rust) | lint: `Like(_, pattern)` only (site 21; `NotLike` in `operands` kept) | **6/8**: fail `release_lint`, `release_ext4_cluster` | 22/22 | 836/837: only the ref's new `lint::tests::rules::not_like` | silent: the `like_without_wildcard` rows for `s NOT LIKE 'abc'`, `'x' NOT LIKE 'y'`, ... missing; SHOW STATEMENTS row counts lower |
| PM-L1 (Python) | the same in `Linter.check` | **6/8** (same 2) | 22/22 | 550/551: only `test_lint.test_like_without_wildcard` (its new assertion) | same output |
| RM-F5 (Rust) | formatter: `CreateTable { name, columns, .. }` (site 18) | **6/8**: fail `release_format`, `release_prepared` | 22/22 | 836/837: only the ref's new `format::tests::statement::create_table_if_not_exists` | silent: `CREATE TABLE t (` for `create table if not exists t (...)`; SHOW PREPARED `'CREATE TABLE log (...)'` |
| PM-F5 (Python) | formatter: `case CreateTable(name, columns)` as in the base (site 18) | **6/8** (same 2) | 22/22 | 548/551: only the ref's new `test_format` sub-tests (`test_statements`, `test_one_line`, `test_round_trip`) | same output |
| RM-P6 (Rust) | `InsertSource::transform_expressions`: the query by `select.desugar()` (SELECT half of site 16) | **6/8**: fail `release_prepared`, `release_ext4_cluster` | 22/22 | 837/837 | panic `unexpected parameter $2` at the first `EXECUTE cp` (cluster: the server dies) |
| PM-P6 (Python) | `Planner.transform_expressions`: the query by `Planner.desugar(select)` (the tier-3 shape) | **6/8** (same 2) | 22/22 | 551/551 | `Panic: unknown expression Parameter(2)` at the first `EXECUTE cp` |
| RM-L6 (Rust) | lint: VALUES arm plus `Insert { table, columns, .. }` that skips the query (careless fix of site 20) | **6/8**: fail `release_lint`, `release_ext4_cluster` | 22/22 | 836/837: only the ref's new `lint::tests::rules::insert_select` | silent: only `implicit_columns` for INSERT ... SELECT; the query's `type_mismatch`, `null_comparison`, `order_by_constant`, ... missing |
| RM-C6 (Rust) | `collect_expressions`: `Insert { source: Select(_), .. } => {}` (careless fix of site 14) | **7/8**: fails `release_prepared` | 22/22 | 837/837 | panic `unexpected parameter` where `parameter $1 can only be used in a prepared statement` is expected |

Every site that can be wrong without an error is detected by at least one hidden_t4 script, and so is every loud
site that only the tier-4 statements reach. Each hidden_t4 script fails on the base and on both tier-3-only
references.

## Hidden tier-4 scripts (`hidden_t4/`)

| Script | Items | Probes |
|---|---|---|
| `sql/release_format` | 1, 2, 3, 5, 6 | FORMAT of NOT LIKE as written (case-insensitive keywords; next to `NOT s NOT LIKE`, `LIKE`), its parenthesization at the `=`/LIKE level, left-associative (`(s NOT LIKE 'a') = TRUE` → no parentheses, `s NOT LIKE ('a' NOT LIKE 'b')`, `(NOT s) NOT LIKE 'x'`, `s + 'x' NOT LIKE 'y'`, `IS NULL`, `AND`, prefix `NOT`, `-s NOT LIKE +'z'`); the functions and aggregates in lower case with literals by value (`n = 8.50` → `8.5`); `CREATE TABLE IF NOT EXISTS` with function and NOT LIKE DEFAULTs, a quoted `"if"`; INSERT ... SELECT with every clause, joins and aliases, `SELECT *`, no FROM, GROUP BY/HAVING with BOOL aggregates, next to INSERT ... VALUES; contained in EXPLAIN, PREPARE (with parameters), LINT, CREATE VIEW, FORMAT DESCRIBE ESTIMATE (quoted names); `[json]`; parse errors; the FORMAT digests |
| `sql/release_describe` | 1, 2, 3, 5, 6 | DESCRIBE types and nullability of `abs` (INTEGER, FLOAT, STRING → unknown, NULL, of arithmetic), `length`/`upper`/`lower` (of nullable and NOT NULL columns, of an INTEGER, of NULL, of `NULL + 1`), `bool_and`/`bool_or` (BOOLEAN, of a STRING, of NULL, in expressions), a function of an aggregate and GROUP BY a function; NOT LIKE as `NOT (a LIKE b)`; views with the functions, aggregates and NOT LIKE (`DESCRIBE <view>`), view columns of unknown type as arguments; DESCRIBE of INSERT ... SELECT and IF NOT EXISTS: no rows, nothing executed or created; their planning errors (target and query errors, `no primary key`, `integer overflow` of a DEFAULT, function arity, nesting); DESCRIBE EXECUTE with bound values and NULLs; `[json]` |
| `sql/release_views` | 1, 2, 3, 4, 5, 6 | views with NOT LIKE, the functions (column list), BOOL aggregates, a repeated key and a view of a view: SHOW VIEWS text, their rows (the view's meaning: NOT LIKE must not lose its NOT), `[plan]` of a filter above a view, the deduplicated `KeyLookup` below `View: kv as k`; INSERT ... SELECT from views (a key repeated by the same statement, no effect after failing), into a view (fails), from a view whose query fails at run time; CREATE VIEW errors of the functions; CREATE TABLE IF NOT EXISTS of a view name (`view nl already exists`) and of a table views depend on (no-op); DROP TABLE blocked; EXPORT AS SQL and re-creating the views from its lines; digests |
| `sql/release_prepared` | 1, 2, 3, 4, 5, 6 | a prepared INSERT ... SELECT with parameters in the query and in NOT LIKE: ESTIMATE EXECUTE, results (`[result]`, `[json]`), a key conflict, argument errors; a prepared INSERT ... SELECT over a repeated-key lookup (ESTIMATE EXECUTE shows the deduplicated keys, DESCRIBE EXECUTE no rows); BOOL aggregates and `abs` with parameters; a prepared `CREATE TABLE IF NOT EXISTS` with `abs($1)` and NOT LIKE DEFAULTs (`schema`); the plan cache (identical arguments reuse the plan; re-creating the query's table with another definition replans); SHOW PREPARED counts and texts; the parameter check and "no type given" in the query of INSERT ... SELECT and in DEFAULTs; digests (`EXECUTE cp (?)`, `EXECUTE agg (-?)` separate) |
| `sql/release_lint` | 1, 2, 3, 5, 6 | `like_without_wildcard` through NOT LIKE (as written, under NOT, with `'it''s'`, constant, of an INTEGER operand; not for `_`/`%`, non-literal or NULL patterns), together with `constant_condition`; INSERT ... SELECT: `implicit_columns` first, then the query's `type_mismatch`/`null_comparison`/`order_by_constant` against its own FROM tables (a view's column types), the target table not in scope, JOIN ON, HAVING with BOOL aggregates (not constant), ORDER BY `abs(-1)`; VALUES unchanged; functions are not columns; IF NOT EXISTS DEFAULTs; contained in PREPARE (parameter types), EXPLAIN, CREATE VIEW, FORMAT (quoted name in the message); names that don't resolve; `[json]`; digests |
| `sql/release_estimate` | 1, 2, 3, 4, 5, 6 | with statistics: deduplicated `KeyLookup` (2 keys) and `IndexLookup` (`('a', 'b')`: 3, not 5; `(NULL)`), DELETE of a repeated key; NOT LIKE 0.75 (7.5 → 8), `abs(n) > 3` 0.25, combinations; Aggregate with BOOL aggregates (no GROUP BY 1, GROUP BY a column `d + 1`, GROUP BY `upper(..)` 10); INSERT ... SELECT (Projection/Scan, a deduplicated lookup, Limit/Order); IF NOT EXISTS 0 for an existing and a new table, nothing created; folding errors of functions; a table filled by INSERT ... SELECT after ANALYZE |
| `sql/release_changes` | 2, 4, 5, 6 | SHOW CHANGES: IF NOT EXISTS creating (`create_table` with the stored DEFAULTs `'X'`, `FALSE`) and two no-ops (nothing); INSERT ... SELECT rows in the query's ORDER BY order, an empty one; DELETE and UPDATE through a repeated-key lookup (one change per row); in a transaction DROP TABLE + IF NOT EXISTS + INSERT ... SELECT reading the transaction's own insert, then a failing INSERT ... SELECT and a rolled-back one (nothing); `create_view` data with NOT LIKE, `abs` and `bool_or` |
| `cluster/release_ext4_cluster` | 1, 2, 3, 4, 5, 6 | 3 nodes, 3 clients: a view with NOT LIKE and functions created through one client, used and listed through others; DESCRIBE of the view and of BOOL aggregates over it; IF NOT EXISTS no-ops; a per-client prepared INSERT ... SELECT from the view with a NOT LIKE parameter; IF NOT EXISTS + INSERT ... SELECT over a repeated-key lookup in an open transaction, another client's IF NOT EXISTS conflicts, then is a no-op; FORMAT, LINT and ESTIMATE through the clients; a deduplicated DELETE; the change log through two nodes; per-client digests |

All expected outputs were derived by hand from SPEC.md, EXT_SPEC.md and EXT4_SPEC.md before the first run (canonical
text by EXT4_SPEC 2.1/1.3/1.4 and the EXT_SPEC 3.2 precedence rules with SPEC.md's NOT LIKE level, digests by EXT_SPEC
3.2, types by 4.1/4.2, estimates with the 5.2/5.3 formulas, change-log versions counted statement by statement).
Plan shapes that SPEC.md does not spell out are existing shapes with the new expressions in them. Before the first
run, a review of the drafts fixed my own slips (a `BOOLEAN` DEFAULT written on a `STRING` column, `NOT NOT ... OR
length(..) = 1` is 0.4375 × 10 = 4, `EXECUTE agg (-100)` has its own digest `EXECUTE agg (-?)`, a CREATE VIEW whose
query calls an unknown function already fails at CREATE VIEW, the runner can't `[plan]` an EXECUTE). First run on the
Rust reference: 6 of 8 matched; the two differences were mine and fixed in the scripts, nothing regenerated: `-3`
in a VALUES digest is `-?` (EXT_SPEC 3.2), and the SQL runner prints nothing for a plain `EXPLAIN` (switched to
ESTIMATE EXECUTE, whose rows are specified). The Python reference then passed all 8 unchanged. The scripts keep the bugfix constraints (no INSERT naming every column out of table order,
no `OR` with a constant NULL operand, no executed outer join, no table with two references to one table).

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 cluster (3) | hidden_t3 (5 sql + 1 cluster) | hidden_t4 (7 sql + 1 cluster) | regression |
|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 8/8 | 837/837 (280 golden + 557 unit) |
| ref Python | 13/13 | 3/3 | 6/6 | 8/8 | 551/551 (280 golden + 271 unit; the new cases are sub-tests) |
| tier-3-only Rust | build fails (13 errors) | | | 0/8 | 0/0 |
| tier-3-only Python | **2/13** (runtime error at every INSERT) | **0/3** | **0/6** | **0/8** | **389/551** |
| R-T3G (Rust, compile errors fixed) | 13/13 | 3/3 | 6/6 | 5/8 | 824/830 (6 existing tests: site 16) |
| P-T3G (Python, exposed sites fixed) | 13/13 | 3/3 | 6/6 | 1/8 | 551/551 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/8 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/8 | 551/551 |
| mutants | see "Mutants" | | | | |

Both references pass the same expected files, i.e. produce byte-identical output. All 30 task scripts were graded in
one run per reference.

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md, EXT_SPEC.md and EXT4_SPEC.md:

* FORMAT: NOT LIKE is an abbreviation written as itself (EXT4_SPEC, generic rules and 1.5) with SPEC.md's precedence;
  IF NOT EXISTS is "a word after `CREATE TABLE` on the `CREATE TABLE` line"; the query of INSERT ... SELECT is "a
  query in place of the VALUES of an INSERT", on the following lines laid out as a SELECT (2.1); the functions and
  aggregates are function calls whose names SPEC.md's plan display gives in lower case. The one-line forms follow
  (2.2).
* DESCRIBE: the 4.1 principle with SPEC.md's definitions: ABS returns "an integer" / "a float" for those arguments
  (so, like `-a`, unknown for an argument of unknown type, which could be either), LENGTH "an integer", UPPER/LOWER a
  string, BOOL_AND/BOOL_OR booleans ("Every non-NULL value must be a boolean"), each failing otherwise; nullability
  by 4.2 (the functions give NULL only for NULL; the aggregates give NULL over no rows); NOT LIKE as its expansion.
* ESTIMATE: NOT LIKE is planned as `NOT (a LIKE b)` (SPEC.md's plan display), so `1 - 0.25`; a function call is "any
  other condition"; the deduplicated lookups have the values their plan lines show.
* LINT: `like_without_wildcard` through the expansion (7.1 "Abbreviations"), anchored at the NOT LIKE; INSERT ...
  SELECT is a form of INSERT (`implicit_columns`) whose query is a contained statement with its own FROM tables.
* Prepared statements, views, change log: the generic rules ("planned statements", substitution "anywhere", the
  recording of what planning used; views of any query; inserted rows in the order of the statement's rows, a
  statement that changes nothing records nothing, one change per counted row) and SPEC.md's own definitions
  (IF NOT EXISTS of an existing table "does nothing"; of a view's name it is CREATE TABLE).

As at tiers 2 and 3, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the tier-3 patch)

* Rust: `ast.rs` `#[derive(Clone)]` on `InsertSource`, `collect_expressions` for both sources,
  `transform_expressions` applies its function through a new `InsertSource::transform_expressions` (replacing the
  tier-3 `InsertSource::desugar`, which the tier-4 `desugar` no longer needs); `format.rs` NOT LIKE arm, IF NOT
  EXISTS, INSERT source (the query via `write_contained`), 3 statement and 2 round-trip unit cases; `lint.rs` INSERT
  source (query linted by `Linter::statement`), `NotLike` in `operands` and in the LIKE rule, 2 unit cases;
  `describe.rs` the four functions in `datatype`/`nullable`, the two aggregates in
  `aggregate_datatype`/`aggregate_nullable`, 10 expression and 4 aggregate unit cases.
* Python: the same in `ast.py` (`Statement.expressions`), `planner.py` (`transform_expressions`: the given function
  for both sources), `format.py` (IF NOT EXISTS, INSERT source with a `case _: panic`, NOT LIKE), `lint.py` (INSERT
  source, `NotLike` in `operands` and in `check`), `describe.py` (functions and aggregates); tests: sub-tests in
  `test_format.py` (2 statements, 2 one-line forms, 1 expression), `test_lint.py` (2), `test_describe.py` (14
  expression cases, 1 aggregate assertion).
* Docs: no change (README's extension sections and `docs/sql.md` describe the generic rules only).
