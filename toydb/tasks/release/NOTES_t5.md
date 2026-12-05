# release — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get the unchanged `SPEC.md`, the one-paragraph addendum `SPEC_t5.md` (see "SPEC"
below) and the tier-2 README; the tier-5 rules reach them only through the code and its doc comments
(`EXT5_DOCS.md`).

References: `tiers/t5/refs/release/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference
patches, adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (`diff -ruN -x
target -x __pycache__ -x task`, run in `tiers/t5/`; applied with `patch -p3` to a copy of the base they reproduce
both refs exactly, checked). Hidden tier-5 scripts: `hidden_t5/sql/` (13) and `hidden_t5/cluster/` (1), one per
tier-5 site. Per-site data: `sites_t5.json`. Line counts: `ref/STATS.md`, section "Tier 5". The refs' Rust `target/`
was deleted afterwards.

## Headline: no forced site at all; every tier-5 site is a rule about "a part added later" that nothing connects

Of the six items, three reach the tier-5 layers with rules that need code, and all of these rules are stated in a
module doc for constructs "added later" — none is a variant that an exhaustive match could flag:

* **U4 (item 6, `privileges`)**: INSERT ... SELECT reads the tables and views of its query. The privileges doc says "A
  part of an existing statement added later (a clause, an option, a query in place of a `VALUES` list) adds the
  accesses that follow from what it does": `dst (insert), src (read)`. The access function's arm is
  `Statement::Insert { table, .. }` (Rust) / `case Insert(table=table)` (Python), which still matches the new form.
  **Silent in both**, and a privilege hole: a user with only INSERT on `dst` copies `src` without the SELECT
  privilege. The audit log's objects come from the same function (A3), so `SHOW AUDIT` silently lacks `src (read)`.
* **U5 (item 5, `users`)**: "a CREATE TABLE that doesn't create a table doesn't change the existing table's owner"
  (user doc). The session makes the current user the owner of every `CreateTable` execution result, and the tier-4
  executor returns that result for the IF NOT EXISTS no-op too. **Silent in both**: a user running
  `CREATE TABLE IF NOT EXISTS t (...)` on another user's `t` becomes its owner (and so may read, write and drop it).
  Rust has one shared `set_creator` (used by the plain path, `execute_plan` for EXECUTE, and EXPLAIN (ANALYZE));
  Python has **three** copies of the check (the plain path, EXECUTE, EXPLAIN (ANALYZE)), each a site of its own.
* **S3 (items 2 and 3, `catalog`)**: `toydb_functions` lists "every function and aggregate function that expressions
  can call, also those added later". `FUNCTIONS` is a hand-written list in both languages (the planner dispatches
  function names in code). **Silent in both**: six rows missing. Doing it makes three existing tests fail (golden
  `ext5/sys_language` and `ext5/sys_cluster` in both languages, and the Rust unit test `system::tests::language`,
  whose first row becomes `abs`); `SPEC_t5.md` allows updating them.

A fourth rule, C4 (item 5, `checks`: "A CREATE TABLE that doesn't create a table neither checks nor creates
constraints"), is **automatic** for the tier-4 reference's structure: its existence test sits in the executor's
`CreateTable` arm, around the call that creates table and constraints. That arm is also the one place the tier-5
compiler flags (indirectly): the Rust tier-4-only build fails only in **test code**, a unit-test helper in
`execution/checks.rs` that destructures `Plan::CreateTable { schema, checks }` (E0027 for the new `if_not_exists`
field). Everything else (the CHECK constraints and policies of rows that INSERT ... SELECT writes, the policies of the
rows its query reads, the pgwire names and tags, backups, materialized views, profiles, the audit class) is automatic
and has a hidden script each, to catch designs that break it.

So the release task is the cleanest "WHERE" probe of tier 5: **the compiler names none of the tier-5 sites in
application code**, Python fails at none of them, and every existing test stays green until S3 is done. Both
tier-4-only solutions end at the same place, 37/44 with a green regression, the 7 failures all silently wrong output.

## Step 1: porting the tier-4 patches

`patch -p3` on fresh `cp -a` copies (`tiers/t5/refs/release/{rust,python}`). Hunks with offsets or fuzz were inspected
(all at the right place: Rust `ast.rs` `if_not_exists` field and `collect_expressions` fuzz 1, `lexer.rs` `Clone` fuzz
2; Python `ast.py` `Statement.expressions` fuzz 1, `planner.py` the INSERT arms of `transform_expressions` fuzz 1,
`executor.py` the `insert` comment fuzz 1). Rejected hunks were re-placed by hand with the same content:

* Rust `src/sql/json.rs`: hunk 1 (`Plan::CreateTable { schema, .. }`) was detected as already applied (tier 5 writes
  the arm with `..` for its `checks` field) and skipped; hunks 2-4 applied.
* Rust `src/sql/planner/plan.rs`, Python `toydb/sql/planner/plan.py`: tier 5 gave `Plan::CreateTable` a `checks`
  field; `if_not_exists` was appended after it (Rust `{ schema, checks, if_not_exists }`; Python dataclass field last,
  so the base's positional `case Plan.CreateTable(schema, checks)` patterns keep matching). Python serde writes the
  flag after the schema as at tier 4 (the base does not serialize `checks`); the tier-4 encoding assertion is kept,
  with `checks=[]`.
* Rust `planner.rs` (3 hunks), Python `planner.py` (3 hunks): tier 5 builds CREATE TABLE before the statement
  desugar (its CHECK conditions are stored as written); the flag is passed to `build_create_table` there. The INSERT
  dispatch and `Plan::Select(self.build_select(..))` re-placed unchanged.
* **Rust `execution/executor.rs`, Python `execution/executor.py`, the `CreateTable` arm**: tier 5 calls
  `checks::create_table(self.txn, schema, checks)` (Python: `create_checks` or `create_table`) where tier 4 called
  `txn.create_table(schema)`. The tier-4 existence test was re-placed around that call (Rust: `if !if_not_exists ||
  get_table(&name)?.is_none() { checks::create_table(..) }`; Python: the early `return` before the `if checks:`).
  This placement is what makes C4 automatic; a test inside the catalog's `create_table` would not be (mutant R-C4).
* Rust `ast.rs` `transform_expressions`, `parser.rs`, `digest.rs` (import, `CreateTable` arm, 2 unit cases),
  `format.rs` (import, `CreateTable` arm, 5 unit cases); Python `ast.py` (the field appended after `checks`),
  `parser.py`, `digest.py` (`CreateTable(name, if_not_exists=...)` keyword pattern, the INSERT source), `format.py`:
  re-placed on tier 5's CHECK-aware CREATE TABLE code.
* Python tests: `test_parser.py` (the three AST debug strings now end `checks: [], if_not_exists: false }`, the
  dataclass case gets `if_not_exists=False`), `test_planner.py` (imports, 4 statements, the encoding assertions
  after tier 5's `MaterializedView` one).

No keyword changes (the release adds none at any tier). This adapted state is the **tier-4-only** reference. It was
saved as a patch before any tier-5 change and re-created from it in scratch copies for step 3.

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (13 sql) + hidden_t3 sql (5) + hidden_t4 sql (7) and
hidden_t2..t4 cluster (3 + 1 + 1) = 30 scripts.

* Python tier-4-only: **30/30, regression 815/815** at once.
* Rust tier-4-only: the lib test target doesn't build (the E0027 above). With `..` added to that test helper (the only
  Rust change step 2 needed): **30/30, regression 1208/1208**.

With the tier-5 changes both refs pass all 30 (and the 14 hidden_t5) with a green regression: Rust 1210/1210 (346
golden + 864 unit), Python 815/815 (346 + 469).

## Step 3: the tier-4-only references on all scripts

Graded with `tiers/t5/grade.py` on all 44 task scripts (30 earlier + 14 hidden_t5) before any tier-5 change:

| Scripts | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | **compile error, test code only**: 1 × E0027 `pattern does not mention field if_not_exists` at `src/sql/execution/checks.rs:146` (the unit-test helper `create`, `let Plan::CreateTable { schema, checks } = ...`), lib test target; the library itself compiles | ok (compile and import) |
| regression (346 golden runs incl. the 66 ext5 scripts, unit tests) | not run (0/0: build failed) | **815/815** (nothing fails) |
| tier-1..4 scripts (30) | 0/30 (build) | **30/30** |
| hidden_t5 (13 sql + 1 cluster) | 0/14 (build) | **7/14**; the 7 failures are all **silently wrong output** (below) |

How the hidden_t5 scripts fail on the Python tier-4-only ref, and on R-T4G (the Rust tier-4-only ref with `..` in
the test helper, i.e. what an agent has after fixing the one compile error; **37/44, regression 1208/1208**: the
same 7 scripts, the same way):

| Script | How | First failure |
|---|---|---|
| `release_privileges` | **silently wrong output** (U4) | `INSERT INTO dst SELECT id, name FROM src` by a user with only INSERT on `dst` succeeds instead of `has no SELECT privilege on src` |
| `release_audit_objects` | **silently wrong output** (U4/A3) | `'dst (insert)'` where `'dst (insert), src (read)'` is expected (every INSERT ... SELECT entry); bob's refused copy runs and fails on a key instead |
| `cluster/release_privileges_cluster` | **silently wrong output** (U4) | the logged-in `bob` copies `src` without the SELECT privilege |
| `release_owner_kept` | **silently wrong output** (U5) | after alice's `CREATE TABLE IF NOT EXISTS t` of admin's `t`, alice's `INSERT INTO t` succeeds (she became the owner) |
| `release_owner_kept_execute` | **silently wrong output** (U5, EXECUTE path) | the same through `EXECUTE` of a prepared IF NOT EXISTS |
| `release_owner_kept_profile` | **silently wrong output** (U5, EXPLAIN (ANALYZE) path) | the same through `EXPLAIN (ANALYZE)` |
| `release_sys_functions` | **silently wrong output** (S3) | `toydb_functions` has 6 rows instead of 12; `'aggregate', 5` / `'scalar', 1` |
| the other 7 | pass | automatic sites |

So a tier-4-only solution fails at tier 5:
* in Rust, by a **compile error in a unit test** (not in application code, and not at a tier-5 site: the helper
  destructures the plan the tier-4 change extended), and then by nothing: R-T4G's regression is green;
* in Python, by nothing: no compile error, no existing test, no run-time error;
* in both, by **silently wrong output** at all three tier-5 sites that need code (U4, U5, S3) — which only the hidden
  scripts see.

The two languages end at exactly the same place. A first draft of `release_policies` also failed on R-T4G: its last
block let alice run `CREATE TABLE IF NOT EXISTS src`, which (U5) made her the owner and so lifted her policies; that
statement was removed (run as admin only), so the script depends on its own site only.

## Sites the change must touch

"Forced" = Rust compile error once the tier-4 reference's changes exist; "loud" = Python run-time exception at the
first use; "silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-4-only solution** is caught at that site. "Existing test" = the tier-5 regression suite (unit tests and the
golden scripts of tiers 2-5, 346 runs). Sites 1-32 are those of `NOTES_t4.md` (tiers 1-4), unchanged in content and
done by the ported tier-4 patch; they are summarized here.

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1-7 | core | parser (NOT LIKE, IF NOT EXISTS, INSERT ... SELECT), plan expressions and function dispatch, aggregates, lookup dedup, the executor's existence check (re-placed around tier 5's `checks::create_table`) and the materialized INSERT source, pinned unit tests, docs | `parser/{parser,ast}.rs`, `types/expression.rs`, `planner/{planner,plan,optimizer}.rs`, `execution/{executor,aggregator}.rs`, `docs/sql.md` | the same `.py` modules; `test_parser.py`, `test_expression.py`, `test_planner.py` | done (step 1) | done (step 1) |
| 8-13 | t3 | AST `NotLike` and its traversals, the NOT LIKE lowering and planner arm, digest printer (NOT LIKE level 4, IF NOT EXISTS, INSERT source), JSON writers, the desugaring pass (merged into 16), statistics/export/import (automatic) | `parser/{ast,digest}.rs`, `json.rs` | `parser/ast.py`, `execution/{digest,json}.py`, `parser/format.py` (precedence) | done | done |
| 14-32 | t4 | statement expressions, `InsertSource: Clone`, the shared traversal (`transform_expressions`), formatter (NOT LIKE, IF NOT EXISTS, INSERT ... SELECT), lint (INSERT ... SELECT, NOT LIKE operands and rule), describe (4 functions, 2 aggregates), and the automatic estimate/change-log/views/plan-cache sites | `parser/{ast,format}.rs`, `execution/lint.rs`, `planner/describe.rs` | `parser/{ast,format}.py`, `planner/planner.py`, `execution/lint.py`, `planner/describe.py` | done | done |
| 33 | **t5** | **U4 accesses of INSERT ... SELECT**: `insert` of the target, then the accesses of the query (`read` of every table and view of its FROM clause, system tables excepted), in canonical-text order; so the SELECT privilege on each, checked before execution; also through EXPLAIN, DESCRIBE, ESTIMATE, EXPLAIN (ANALYZE), EXECUTE | `execution/privileges.rs` `collect_accesses` (`Insert { table, source, .. }`: recurse into the query) | `execution/privileges.py` `accesses` (`Insert(table=table, source=source)`) | **not at all: silent** (`Insert { table, .. }` still matches) | **not at all: silent** (`Insert(table=table)` still matches) |
| 34 | t5 | A3 audit objects `dst (insert), src (read)`, class WRITE | `execution/audit.rs` (objects from 33) | `execution/audit.py` | automatic once 33 is done; **silent** without it | likewise |
| 35 | **t5** | **U5 owner kept, plain statement path**: the executor reports whether `CreateTable` created the table; the session sets the owner only then | `execution/executor.rs` (`ExecutionResult::CreateTable { name, created }`), `execution/session.rs` `set_creator` (`created: true`) — one function for all three paths | `execution/executor.py` (`CreateTable(name, created)`), `execution/session.py` (new `set_creator`; the generic `case other` path) | **not at all: silent** (the no-op returns `CreateTable { name }`) | **not at all: silent** (`isinstance(result, StatementResult.CreateTable)`) |
| 36 | **t5** | **U5 owner kept, EXECUTE path** | (the same `set_creator`, via `execute_plan`) | `session.py`, `case Execute` | (as 35) | **not at all: silent** (a separate copy of the check) |
| 37 | **t5** | **U5 owner kept, EXPLAIN (ANALYZE) path** | (the same `set_creator`) | `session.py`, `execute_profiled` | (as 35) | **not at all: silent** (a third copy, on the `ExecutionResult`) |
| 38 | **t5** | **S3 `toydb_functions` rows** `abs`, `length`, `lower`, `upper` (`scalar`, 1) and `bool_and`, `bool_or` (`aggregate`, 1) | `execution/system.rs` `FUNCTIONS` (const slice) | `execution/system.py` `FUNCTIONS` (list) | **not at all: silent** | **not at all: silent** |
| 39 | t5 | existing tests pinning the function list (`SPEC_t5.md` allows updating them): golden `ext5/sys_language` (the 12 rows), cluster `ext5/sys_cluster` (`'aggregate', 7`, `'scalar', 5`); Rust unit `system::tests::language` (first row `'abs', 'scalar', 1`) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/`, `execution/system.rs` | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/` (Python's `test_system.test_functions` derives from `FUNCTIONS`) | needed once 38 is done (they then fail) | likewise |
| 40 | t5 | C4 CHECK constraints of an IF NOT EXISTS no-op: none checked or created, the existing ones stay | the existence test around `checks::create_table` in the executor arm (step 1) | the early return in the executor arm (step 1) | **automatic** with that placement; the arm itself is a forced tier-1 site (E0027 when the plan field is added; here also the test helper in `checks.rs`) | automatic with that placement (the positional `case Plan.CreateTable(schema, checks)` is not flagged) |
| 41 | t5 | C5 CHECK constraints of the rows INSERT ... SELECT writes (in the query's row order, after the query, before key/NULL checks) | `Executor::insert` → `check_rows` | `Executor.insert` → `check_rows` | automatic | automatic |
| 42 | t5 | P1/P2 policies: the query reads through the user's policies; written rows satisfy a check condition of `dst`, row by row after the constraints; IF NOT EXISTS keeps a table's policies | executor node arms, `check_rows` | same | automatic | automatic |
| 43 | t5 | W pgwire: unnamed `abs`/`length`/`upper`/`lower`/`bool_and`/`bool_or` columns named by the function, NOT LIKE `?column?`; tags `INSERT 0 <n>`, `CREATE TABLE`; Describe of INSERT ... SELECT `NoData` | `pgwire/connection.rs` (`Function(name, ..)`, existing results) | `pgwire/connection.py` | automatic | automatic |
| 44 | t5 | B7 backups: restored rows and constraints; a TABLE record of an existing table still fails with `table t already exists` (no IF NOT EXISTS) | `backup/mod.rs` (catalog/`checks` paths) | `backup/__init__.py` | automatic | automatic |
| 45 | t5 | M IF NOT EXISTS of a materialized view's or view's name fails as CREATE TABLE does; INSERT ... SELECT from a materialized view reads its stored rows, into one fails (`table m does not exist`) | executor (`get_table`, then `validate_create`), `Node::MaterializedView` | same | automatic | automatic |
| 46 | t5 | R3 EXPLAIN (ANALYZE) of INSERT ... SELECT (Insert count, the query's nodes run to completion, deduplicated KeyLookup) and of IF NOT EXISTS (`'CreateTable: t', 0, 0`) | `execution/profile.rs` (`_ => 0`), `executor.rs` | `execution/profile.py` | automatic | automatic |
| – | t5 | keywords, keyword categories, types, statement names, command tags, digests of the new syntax | no new keyword, data type, statement or result | – | no site | no site |

Summary for a tier-4-only solution: **Rust — no tier-5 site caught by the compiler (the one compile error is a unit
test helper next to the tier-1 executor site, site 40's neighbour), none by an existing test; 3 code sites (33, 35,
38) not at all, silent.** **Python — nothing caught; the same 3 sites silent, and U5 is three separate sites (35, 36,
37) where Rust has one function.** 34 follows from 33, 39 from 38; 40-46 are automatic with the reference structure.

### Mutants (each is the full reference with one tier-5 site reverted; graded on the 14 hidden_t5 scripts)

| Mutant | Site | hidden_t5 (14) | regression | how |
|---|---|---|---|---|
| Rust R-U4: `Insert { table, .. } \| Import { .. }` arm as in the base (and the ref's own `insert select` unit case removed) | 33 | **11/14**: fails `release_privileges`, `release_audit_objects`, `release_privileges_cluster` | 1209/1209 | silent |
| Python P-U4: `case Insert(table=table) \| Import(table=table)` as in the base | 33 | **11/14**: the same 3 | 814/815: only the ref's own `test_privileges.test_accesses` case | silent |
| Rust R-U5: `set_creator` matches `CreateTable { name, .. }` | 35-37 | **11/14**: fails the three `release_owner_kept*` | 1209/1210: only the ref's own `users::tests::create_table_if_not_exists_keeps_owner` | silent |
| Python P-U5a: the plain path's old `isinstance(result, StatementResult.CreateTable)` check | 35 | **13/14**: fails `release_owner_kept` | 814/815: the ref's extended `test_session.TestUsers.test_ownership` | silent |
| Python P-U5b: the EXECUTE path's old check | 36 | **13/14**: fails `release_owner_kept_execute` | 814/815 (same test) | silent |
| Python P-U5c: the EXPLAIN (ANALYZE) path's old check | 37 | **13/14**: fails `release_owner_kept_profile` | 814/815 (same test) | silent |
| Rust R-S3 / Python P-S3: `FUNCTIONS` and the pinned tests as in the base | 38-39 | **13/14**: fails `release_sys_functions` | 1210/1210 / 815/815 | silent |
| Rust R-C4 / Python P-C4: the constraints are created (and checked) whenever the statement has any, even when the table exists — the "existence test inside the catalog's create" design | 40 | **13/14**: fails `release_checks_kept` | 1210/1210 / 815/815 | `Error: invalid input: table t already exists` for `CREATE TABLE IF NOT EXISTS t (..., CHECK (...))` of an existing `t` |
| Python P-M: the IF NOT EXISTS test also treats a view or materialized view of that name as existing | 45 | **13/14**: fails `release_matviews` | 815/815 | silent success (the tier-4 `release_views` would also catch it) |
| Rust R-T4G (tier-4-only + `..` in the test helper) | 33-39 | **7/14**: fails the 3 U4, the 3 U5 and the S3 script | 1208/1208 | compiles, no warning, all silent |
| Python tier-4-only | 33-39 | **7/14** (the same 7) | 815/815 | all silent |

Every single-site mutant fails exactly the script(s) of its site and nothing in the regression suite but the
reference's own unit tests. (R-C4 was first graded with a draft of `release_backup` that ran a no-op `CREATE TABLE IF
NOT EXISTS src (..., CHECK (...))`; it failed that script too, so the CHECK was dropped from that statement, and R-C4
was graded again on the final scripts: only `release_checks_kept`.)

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site (U4 has three: the privilege check, the audit log, a cluster with login). All names are
unique across the task's scripts. Every script fails on the tier-5 base (none of the release's syntax exists there:
0/14 in both languages, regression green); the scripts of the code sites fail on both tier-4-only refs, those of the
automatic sites pass on them and measure whether an agent's own design breaks what the reference design gets for
free.

| Script | Site | Probes |
|---|---|---|
| `sql/release_privileges` | U4 (33) | a user with only INSERT on `dst`: `INSERT INTO dst SELECT ... FROM src` refused (`has no SELECT privilege on src`) also with `WHERE FALSE`, `LIMIT 0`, other spelling, a query error (`1 / 0`: the check comes first), from `dst` itself, through joins (the first unreadable table in text order); `SELECT` without FROM allowed; without INSERT the target first; SELECT on a view over `src` suffices; a missing table reports its own error; a system table needs nothing; EXPLAIN, DESCRIBE, ESTIMATE, EXPLAIN (ANALYZE), EXECUTE and a transaction are checked, PREPARE not; GRANT then REVOKE |
| `sql/release_audit_objects` | U4/A3 (33, 34) | `SHOW AUDIT` objects of INSERT ... SELECT forms (`dst (insert), src (read)`; a view, a join and the target itself in text order; no FROM; a system table; VALUES; a key error; a missing source and a missing target), EXPLAIN/DESCRIBE/ESTIMATE/EXPLAIN (ANALYZE)/EXECUTE (`WRITE`), PREPARE (`MISC`); a refused copy by a non-superuser with its error; counts by objects |
| `cluster/release_privileges_cluster` | U4 (33) | 3 nodes: an MD5-login user copies only after a GRANT through another node; a view he can't read; a REVOKE committed by another node during his transaction is seen by his next one; a prepared INSERT ... SELECT checked at each EXECUTE |
| `sql/release_owner_kept` | U5 (35) | a non-owner's IF NOT EXISTS of admin's table (also another spelling) leaves it admin's (no INSERT/SELECT, not the owner for DROP/GRANT); a new table is the creator's; in a transaction, for another user's table and for one created earlier in it; after DROP TABLE a new owner; `SHOW GRANTS`, `toydb_tables` |
| `sql/release_owner_kept_execute` | U5 (36) | the same through prepared statements (an existing table, another user's table, a new one, executed twice, in a transaction, after DROP) |
| `sql/release_owner_kept_profile` | U5 (37) | the same through `EXPLAIN (ANALYZE)` (`'CreateTable: t', 0, 0` whether or not it creates) |
| `sql/release_sys_functions` | S3 (38) | `SELECT * FROM toydb_functions` (12 rows), counts and min/max per kind, filters with LIKE/NOT LIKE, the new functions applied to its columns, `bool_and`/`bool_or` over it; every listed function called with its arity; a view over it, a self-join |
| `sql/release_checks_kept` | C4 (40) | IF NOT EXISTS of a table with constraints: new constraints ignored, also invalid ones (unknown column, duplicate and empty names, an aggregate, a type error); old ones enforced; `toydb_checks`, `toydb_tables`, `EXPORT t AS SQL`; the errors that come before the existence check (no primary key, a DEFAULT error, a parse error); a new table gets its constraints checked and created; DROP + IF NOT EXISTS in a transaction, then ROLLBACK |
| `sql/release_checks_insert_select` | C5 (41) | violations by selected rows (row order of the query: a key lookup's order, ORDER BY DESC, LIMIT), NULL satisfies, nothing inserted; a query error first; constraints before key and NULL errors; a non-boolean constraint; in a transaction |
| `sql/release_policies` | P1/P2 (42) | a policy user copies only the rows she reads (`[result]` counts, a deduplicated lookup, an aggregate, none); into a protected target: WITH CHECK violations, a CHECK violation, row by row (policy before the next row's constraint); the owner unrestricted; admin's IF NOT EXISTS keeps the policies; repeated keys filtered once |
| `sql/release_pg` | W (43) | simple query names and types of the new functions and aggregates (`abs float8`, `abs int8`, `length`, `upper`, `lower`, `bool_and`, `bool_or`), NOT LIKE and operators `?column?`, an alias; tags of IF NOT EXISTS (existing and new), INSERT ... SELECT (2 and 0 rows), in a transaction and after ROLLBACK, a key error; extended protocol: Describe `NoData`, Execute twice (`INSERT 0 1`, `INSERT 0 0`), IF NOT EXISTS through a portal |
| `sql/release_backup` | B7 (44) | a backup with rows copied by INSERT ... SELECT and a table (with a CHECK and a function DEFAULT) created by IF NOT EXISTS; restore fails (`table dst already exists`) and restores nothing; into an empty database it re-creates rows and constraints (`backup-diff` empty); later INSERT ... SELECT rows and an IF NOT EXISTS table appear in `backup-diff` |
| `sql/release_matviews` | M (45) | IF NOT EXISTS of a materialized view's and a view's name (`... already exists`), of a table (no-op); INSERT ... SELECT from a materialized view before and after REFRESH (stored rows; `upper`, `bool_and`, NOT LIKE); INSERT into one fails; a materialized view over an IF NOT EXISTS table with NOT LIKE and `abs` blocks DROP TABLE, not IF NOT EXISTS |
| `sql/release_profile` | R3 (46) | `EXPLAIN (ANALYZE)` of INSERT ... SELECT: Scan, Limit/Order/Projection (all rows below the limit), a deduplicated KeyLookup, an aggregate over no rows, a key error, in a rolled-back and a read-only transaction; of IF NOT EXISTS for an existing and a new table |

`[plan]` is not used. The scripts keep the bugfix constraints (no INSERT column list naming every column out of table
order, no `OR` with a constant NULL operand, no executed outer join, no table with two references to one table), use
the table name `copy` (not a keyword), and avoid what POSTRUN_AMENDMENTS found underdetermined at tier 4: no LINT,
no DESCRIBE types of the new functions over pgwire (tier-4 describe sites), no stored-query text that depends on the
tier-4 formatter's NOT LIKE (the matviews script checks rows, not `toydb_matviews.query`), no backup checksums. The
"policy error before the next row's constraint error" case relies on the row-by-row order that the existing
`ext5/policy_writes` script shows for VALUES and that SPEC.md carries over ("inserted exactly as if it had been
written as one row of a VALUES list"). Scripts are independent of each other's sites: no non-admin user runs IF NOT
EXISTS outside the owner scripts (an earlier draft of `release_policies` did, see step 3), and the privilege-free
scripts run as admin or grant every privilege their copies need.

Expected outputs were derived by hand from SPEC.md and the tier-5 module docs before any run; formats were taken from
the existing ext5 scripts. On the first run on the Python reference 10 of 13 SQL scripts matched; the three
differences were mine: five where six error lines were due, `abs((#1 - 1000))` (SPEC.md's extra parentheses around a
non-atomic argument), and `avg` of an integer being an integer (`1`, not `1.0`). The cluster script matched at once.
The Rust reference then passed all 14 unchanged. Nothing was regenerated; both references pass all 44 scripts
byte-identically.

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (8) | hidden_t5 (14) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 6/6 | 8/8 | 14/14 | 1210/1210 (346 golden + 864 unit: 835 + 27 tier-1..4 cases + 2 tier-5: the `insert select` accesses case, `users::tests::create_table_if_not_exists_keeps_owner`) |
| ref Python | 13/13 | 3/3 | 6/6 | 8/8 | 14/14 | 815/815 (346 + 469; the new cases are sub-tests and assertions) |
| tier-4-only Rust | build fails (1 × E0027, test code) | | | | 0/14 | – |
| tier-4-only Python | 13/13 | 3/3 | 6/6 | 8/8 | **7/14** (7 silent) | 815/815 |
| R-T4G Rust (+ `..` in the test helper) | 13/13 | 3/3 | 6/6 | 8/8 | **7/14** (7 silent) | 1208/1208 |
| base Rust / Python (`tiers/t5/{rust,python}`) | – | – | – | – | 0/14 | 1181 / 815 |

## SPEC

`SPEC_t5.md` is one paragraph: it extends SPEC.md's "If the code base has unit tests that pin the exact internal form
of parsed statements or of expressions ... those are the only existing test expectations that may change" by tests
— unit tests or golden scripts — "that pin the exact set of functions and aggregate functions that expressions can
call". This is unavoidable at tier 5 and at no earlier tier: the existing golden scripts `ext5/sys_language` and
`ext5/sys_cluster` (and the Rust unit test `system::tests::language`) pin `toydb_functions`, and the system-table doc
requires the new functions there ("every function and aggregate function that expressions can call, also those added
later"); with SPEC.md's wording ("all existing golden scripts must keep producing byte-identical output") the task
would be contradictory, and a literal-minded agent would be pushed to leave the list alone. As with date's addendum,
it names no extension, file or table and adds no behaviour, but it does say that some test lists the functions —
the price of not making the task contradictory.

Everything else the tier-5 scripts test follows from SPEC.md and the tier-5 module docs: `sql/execution/privileges`
("A part of an existing statement added later (a clause, an option, a query in place of a `VALUES` list) adds the
accesses that follow from what it does in the same way", `read` requires SELECT, text order, names that are not
tables or views not checked, EXPLAIN/DESCRIBE/ESTIMATE/EXECUTE), `sql/execution/audit` (objects = accesses, the class
rule), `sql/types/user` ("a CREATE TABLE that doesn't create a table doesn't change the existing table's owner"),
`sql/execution/checks` ("A CREATE TABLE that doesn't create a table neither checks nor creates constraints, and the
existing table's constraints stay as they are"; rows checked before keys and NULLs), `sql/execution/policies`,
`sql/execution/system` (`toydb_functions`), `pgwire/connection` (names and tags), `backup`, `sql/execution/matviews`
and `sql/execution/profile`. The error texts are the existing ones (visible in the code and the ext5 scripts).

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust (application +18 / -7 in 4 files, tests +25 / -2, golden +8 / -2, vs tier-4-only):
  * `execution/privileges.rs`: the `Insert` arm adds the query's accesses (`collect_accesses` of the
    `InsertSource::Select` query); `Import` gets its own arm.
  * `execution/executor.rs`: `ExecutionResult::CreateTable { name, created }`, `created = !if_not_exists ||
    get_table(..).is_none()`; `execution/session.rs`: `set_creator` matches `created: true`, the conversion `..`.
  * `execution/system.rs`: `FUNCTIONS` + 6 entries (by name).
  * Tests: an `insert select` accesses case, `users::tests::create_table_if_not_exists_keeps_owner`, the
    `system::tests::language` first row and a `bool_or` row, the `checks.rs` test helper's `..`.
* Python (application +28 / -17 in 4 files, tests +13 / -1, golden +8 / -2): the same design: `privileges.py`
  (`Insert(table=table, source=source)`: the query's accesses via `accesses()`), `executor.py`
  (`CreateTable(name, created)`), `session.py` (a `set_creator` method used by the three paths, which now check the
  `ExecutionResult` before converting it), `system.py` (`FUNCTIONS`). Tests: a `test_privileges` case,
  `test_session.TestUsers.test_ownership` extended (IF NOT EXISTS through all three paths).
* Both: `ext5/sys_language` (12 function rows) and `ext5/sys_cluster` (`'aggregate', 7`, `'scalar', 5`) updated,
  byte-identical in the two workspaces.
* Docs: no change (the module docs already state every rule).

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet for routine code,
Haiku for running grade.py and summarising). This session had **no subagent tool** (no `Agent`/`Task` tool was
offered), so nothing was delegated; everything was done directly, one build or grade at a time. The candidates would
have been: the Python port of the finished Rust changes and their unit tests (Sonnet), the two pinned golden-script
updates (Sonnet), and the 17 grade runs (refs, tier-4-only, base, mutants) with their failure summaries (Haiku).
