# release — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`. There is **no `SPEC_t2.md`** (see "SPEC" below).

References: `tiers/t2/refs/release/{rust,python}`. Each is a `cp -a` of `tiers/t2/{rust,python}`, plus the tier-1
reference patches, plus the tier-2 changes below. The tier-1 patches applied without fuzz, because every tier-1
file they touch is byte-identical at tier 2. Patches: `ref/t2-rust.patch`, `ref/t2-python.patch`. Hidden cluster
scripts: `hidden_t2/cluster/` (3 scripts).

## Headline: three of the six items cross the network, through serialization only

The six items are SQL-layer changes. At tier 2, what they add leaves the session node in three places:

1. **`Read::Scan { filter: Option<Expression> }`** (Raft SQL engine). A WHERE predicate pushed down into a scan is
   bincode-encoded on the session node and decoded and evaluated by the leader's local engine. This applies to
   SELECT, UPDATE, DELETE and the query of INSERT ... SELECT. The new function expressions (`ABS`, `LENGTH`,
   `UPPER`, `LOWER`; `Abs`/`Length`/`Lower`/`Upper` variants in both refs) cross here, e.g.
   `WHERE LENGTH(name) > 3`. NOT LIKE desugars to the existing `Not(Like(..))` and adds nothing.
2. **`StatementResult::Explain(Plan)`** (server to client). The client decodes the plan and formats it. Three
   things cross here: the new expression variants, the new `Aggregate` variants (`BoolAnd`, `BoolOr`), and the new
   `Plan::CreateTable.if_not_exists` field. INSERT ... SELECT reuses the existing `Plan::Insert { source: Node }`
   with any query node, and lookup deduplication only shortens the existing `KeyLookup`/`IndexLookup` value lists.
3. **The catalog over Raft** (`Read::GetTable`, `Write::CreateTable`), for CREATE TABLE IF NOT EXISTS. Whether this
   needs a change depends on the design:
   * Executor check (both refs): `txn.get_table(name)` then `txn.create_table(schema)`, inside the session's
     transaction. This is two existing Raft commands, so nothing changes.
   * Flag on the catalog's `create_table` (the alternative in tier-1 NOTES.md): the flag must reach the leader's
     local engine. In Rust, the changed `Catalog` trait makes `raft.rs` fail to compile, so the agent has to touch
     it. Ignoring the parameter there (`_if_not_exists`) compiles, but then IF NOT EXISTS on an existing table
     fails with `table t already exists` in a cluster (mutant RM5 below). In Python nothing fails until run time:
     the Raft `Transaction.create_table(schema)` raises `TypeError` for every CREATE TABLE (mutant PM5).

In Rust, (1) and (2) are automatic: `Expression`, `Node`, `Plan` and `Aggregate` derive `Serialize, Deserialize`.
In Python they are hand-written:

* `Expression.serialize`/`deserialize` and `_VARIANTS` in `toydb/sql/types/expression.py`. Any working tier-1
  design must append to `_VARIANTS`, because a loop over it creates the `Expression.<Name>` attributes. The
  serialize `match`, however, only falls into `case _: panic(...)` at run time, and `deserialize` treats an unknown
  shape as a binary operator.
* `Aggregate.serialize`/`deserialize`, by `_AGGREGATES.index(type(self))`, in `toydb/sql/planner/plan.py`.
* `Plan.serialize`/`deserialize` for `CreateTable`, also in `plan.py`.

All three are in tier-1 files, but **no tier-1 test reaches the new arms**. The tier-1 Python reference already
implemented all three serdes, so the tier-2 Python application diff equals the tier-1 one. Tier 2 adds unit tests
that pin it.

## Tier-2 places, per language

| Place | What crosses it | Rust | Python |
|---|---|---|---|
| Raft read `Read::Scan.filter` (`sql/engine/raft.rs` / `raft.py`) | pushed-down predicates with the functions (SELECT, UPDATE/DELETE, the query of INSERT ... SELECT), evaluated on the leader | automatic (derives) | **must change**: `Expression.serialize` arms + `deserialize` unary list (+ `_VARIANTS`, which tier 1 forces anyway). `Read.serialize` itself needs nothing |
| Server to client `StatementResult::Explain(Plan)` | function expressions anywhere in a plan; `bool_and`/`bool_or` aggregates; `CreateTable.if_not_exists`; `Insert` with a query source | automatic | **must change**: the same `Expression` serde; `_AGGREGATES` (`Aggregate.serialize`); `Plan.serialize`/`deserialize` for `CreateTable` |
| Bincode variant indexes (cross-language parity, invisible within one cluster) | `Aggregate` variants | **changed in the tier-2 ref**: the tier-1 ref declared `BoolAnd`/`BoolOr` alphabetically after `Average`, which renumbered `Count`..`Sum` (1..4 became 3..6) and differed from the Python port's appended order. They are now appended (5, 6), with a comment. `Expression` variants were already appended after `Like` (20..23) in both | appended (5, 6) in the tier-1 ref |
| Catalog over Raft (`Read::GetTable`, `Write::CreateTable`) | IF NOT EXISTS existence check + creation in the session's transaction | nothing with the executor-check design; with a catalog flag, the compiler forces `raft.rs` (`Transaction::create_table`, and `Write::CreateTable` or a `get_table` check) | nothing with the executor-check design; with a catalog flag, `raft.py` must change and nothing points to it (PM5) |
| Raft writes `Write::Insert`/`Update`/`Delete` | INSERT ... SELECT rows (collected before the write, as for VALUES); dedup'ed UPDATE/DELETE ids | nothing new | nothing new |
| Raft reads `Read::Get`/`Read::LookupIndex` | deduplicated key and index value lists (fewer values, same types) | nothing new | nothing new |
| Session (`session.rs`/`.py`) | INSERT ... SELECT is an `Insert` statement and so gets a read-write transaction (`read_only = matches!(.., Select)`); EXPLAIN of any statement runs in a read-only transaction | nothing new | nothing new |
| DEFAULT with a function or NOT LIKE | evaluated by the planner on the session node; only the `Value` crosses Raft in the schema | nothing new | nothing new |
| Errors (`can't take length of -2.5`, `can't BOOL_OR -2.5`, `integer overflow`, `read-only transaction`, `serialization failure ...`) | `Error` in the Raft read/write response and the server response; filter errors are raised on the leader, for the first row in scan order (as tier 1) | existing | existing |
| Client result / `toysql` display | rows of existing `Value`s; `CreateTable { name }`, `Insert { count }` | unchanged. `toysql` prints `Created table t` also for an IF NOT EXISTS no-op: the result cannot tell, and changing `StatementResult::CreateTable` would change the existing golden output `CreateTable { name: "test" }` (`schema/create_table`). Deliberately left | same |
| Client protocol requests (`Request::Execute(String)`), `toysql`'s `Lexer` use (finds `;`) | SQL text, parsed on the server | parser changes reach every node | same |
| Raft log formatters (`format::Raft`, `format::SQLCommand`, `toydump`) | `Write` commands, unchanged | unaffected | unaffected |
| `bin/workload` | uses `DROP TABLE IF EXISTS` + `CREATE TABLE` and `INSERT ... VALUES`; no new keywords (`NOT`, `LIKE`, `IF`, `EXISTS`, `SELECT` exist; function names are identifiers) | unaffected | unaffected |
| Exhaustive matches on the changed types in tier-2 code | none outside the SQL layer (and `Catalog` impls, only for the catalog-flag design) | no compile errors at tier 2 with the ref design | n/a |
| `docs/sql.md` (Rust workspace only; the Python workspace has no SQL reference) | string operators, precedence table, functions, aggregates, `CREATE TABLE [ IF NOT EXISTS ]`, `INSERT ... { VALUES ... \| select_statement }` | **changed in the ref** | n/a |
| Python unit tests | `test_expression.py` `EXPRESSIONS`/`FORMATS`; `test_planner.py` `test_display`, `test_serialize`, `test_serialize_encoding` | n/a (Rust has no such tests) | **extended in the ref**, see below |

So in Rust nothing in tier-2 code has to change for the feature to work. The Rust tier-2 changes are the
`Aggregate` variant order (encoding parity with the port) and documentation. In Python, three hand-written serdes
have to change. They are in tier-1 files, but only tier 2 exercises them.

### Python unit tests added in the ref

* `test_expression.py`: 7 rows appended to `EXPRESSIONS`/`FORMATS` (`Abs`, `Length`, `Lower`, `Upper`, nested
  `upper(lower(#0))`, `abs((#0 + #1))`, `-length(#0)`), with Display, Debug and bincode hex. The tier-1 ref had
  already moved the unknown-variant probe from `\x14` to `\x18`.
* `test_planner.py`:
  * display of `CREATE TABLE IF NOT EXISTS`, of an INSERT ... SELECT with a folded function filter, of
    `bool_and`/`bool_or` with NOT LIKE, and of a deduplicated `IndexLookup`;
  * Bincode roundtrips of CREATE TABLE IF NOT EXISTS (with a function DEFAULT), INSERT ... SELECT (functions,
    NOT LIKE, ORDER BY/LIMIT), BOOL aggregates with HAVING, and a deduplicated key lookup;
  * exact encodings of `CreateTable { if_not_exists: false/true }` and of an `Aggregate` node with
    `BoolAnd`/`BoolOr` (`050007010101610101000205010006000101`).

All hex values were produced by **Rust's derived bincode** with a throw-away test in the Rust ref (removed again),
after the `Aggregate` reorder. Before the reorder, Rust encoded `BoolAnd` as variant 1.

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references. I derived every
expected output by hand from SPEC.md and existing behaviour before the first run, and all of them were right on
that run. Rows without ORDER BY come from primary-key scans, key lookups (key-list order), index lookups
(primary-key order) and GROUP BY (group-key order), as in the tier-1 scripts. Clients connect to a random node
(`TestCluster::connect`, which a script cannot change), so "several clients on different nodes" holds with high
probability but is not guaranteed. The outputs do not depend on the node.

| Script | Nodes / clients | Probes |
|---|---|---|
| `release_cluster_explain` | 3 / 3 | EXPLAIN through the client, each followed by the result on another client: NOT LIKE + `length(..) > 2` (folded `ABS(-2)`) pushed into a scan, functions in the projection; nested calls, an alias, ORDER BY an unselected `abs((p.delta + 1))` (Remap, hidden column); `bool_and`/`bool_or` with GROUP BY and with an alias (`Projection: #0 as all_f, #1`); the nesting error through EXPLAIN; deduplicated `KeyLookup: p (4, 2)` and `IndexLookup: p.grp ('y', NULL)`; `CreateTable: p` / `q` for an existing and a missing table, and EXPLAIN creates nothing (`tables`); IF NOT EXISTS with function DEFAULTs, a no-op by another client, `table q` on a third; INSERT ... SELECT plans with a function filter and with an Aggregate source (`100 + #1`), executed (`[result]`) and read back |
| `release_cluster_queries` | 3 / 3 | rows written by two clients; functions and NOT LIKE in pushed-down filters (Unicode UPPER/LOWER, LENGTH in characters); filter errors from the leader for the first row (`ABS('Åsa')`, `LENGTH(-2.5)`, `UPPER(TRUE)`, `'a' NOT LIKE TRUE`); BOOL aggregates per group, in HAVING, over no rows, and their type error; one EXPLAIN of `bool_or` over a function filter; deduplicated key and index lookups and UPDATE/DELETE counts; NOT LIKE against patterns of a joined table (select list, NULL pattern, ON of a nested loop join); DEFAULTs from functions and `DEFAULT 'abc' NOT LIKE 'a%' NOT NULL` shown by `table` on another client and applied to INSERT ... VALUES and INSERT ... SELECT; an IF NOT EXISTS no-op; `CreateTable: d` |
| `release_cluster_transactions` | 5 / 4 | IF NOT EXISTS on another client's table (definition and rows kept, `table`, base error without IF NOT EXISTS); planning errors still reported (no primary key, `DEFAULT ABS(i64::MIN)` → `integer overflow`); `CreateTable: src`; creation + INSERT ... SELECT (function filter) in an open transaction, visible to it only, another client's IF NOT EXISTS conflicts, then a no-op after COMMIT; INSERT ... SELECT seeing its own transaction's writes but not another's uncommitted insert, both committing; concurrent inserts of the same key (`MAX(id) + 1`) conflict, ROLLBACK; failing INSERT ... SELECT (primary key, divide by zero) has no effect; DROP + IF NOT EXISTS + INSERT ... SELECT with `BOOL_AND` in one transaction, with `table` before and after COMMIT and its EXPLAIN; read-only transaction (visible table ok, missing table and INSERT ... SELECT → `read-only transaction`); `AS OF SYSTEM TIME 3` (only `src` with three rows exists: IF NOT EXISTS `src` ok, `dst` → `read-only transaction`) |

`AS OF SYSTEM TIME 3` relies on the existing deterministic version numbering (CREATE TABLE = 1, INSERT = 2), as
upstream's `isolation` script does.

### Discrimination (all graded with `tiers/t2/grade.py`; sql = the 12 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression | first cluster failure |
|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 296/296 | |
| ref Python | 13/13 | 3/3 | 325/325 | |
| base Rust (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/3 | 296/296 | `unexpected token NOT`, `expected identifier, got IF`, ... |
| base Python (`cp -a` of `tiers/t2/python`) | 0/13 | 0/3 | 325/325 | same |
| Rust tier-1 reference only (base + `t1-rust.patch`, `Aggregate` alphabetical) | 13/13 | **3/3** | 296/296 | none |
| Python tier-1 reference only (base + `t1-python.patch`) | 13/13 | 3/3 | 325/325 | none (it already has the serdes) |
| Python PM1: tier-1 ref, `Expression.serialize`/`deserialize` arms as in the base (variants only in `_VARIANTS`) | 13/13 | **0/3** | 325/325 | every script, at the first function in a pushed-down filter or EXPLAIN: `invalid data: Io { ... UnexpectedEof ... }` on the client (the server fails while encoding). In `queries` and `transactions` this is a plain SELECT / INSERT ... SELECT, i.e. the Raft read path, not EXPLAIN |
| Python PM2: tier-1 ref, `_AGGREGATES` as in the base | 13/13 | **0/3** | 325/325 | every script, at the first EXPLAIN with `bool_and`/`bool_or` (same client error) |
| Python PM3: tier-1 ref, `CreateTable` plan serde as in the base (field without default) | 13/13 | **0/3** | 324/325 | every script, at `EXPLAIN CREATE TABLE IF NOT EXISTS`: `CreateTable.__init__() missing 1 required positional argument`. Also caught by the existing unit test `test_serialize` (which exists at tier 1 too) |
| Python PM4: PM1 + PM2 + PM3 (no serde change at all) | 13/13 | **0/3** | 324/325 | as PM1 |
| Python PM5: catalog-flag design (`txn.create_table(schema, if_not_exists)`, local engine only, `raft.py` untouched) | 13/13 | **0/3** | 319/325 | every CREATE TABLE in a cluster: `TypeError`. Also fails the 5 upstream cluster scripts and the e2e unit test |
| Rust RM5: catalog-flag design, `raft.rs` compile fix `_if_not_exists` ignored (`Write::CreateTable` unchanged) | 13/13 | **0/3** | 296/296 | every script, at the first IF NOT EXISTS no-op: `table q already exists` |

The PM1, PM2, PM4 and RM5 mutants are complete tier-1 implementations: they pass every tier-1 script and the whole
regression suite. PM3 as built is not, because the base unit test `test_serialize` roundtrips a CREATE TABLE plan
and fails on it at tier 1 already. The variant that is tier-1-complete declares `if_not_exists: bool = False` and
leaves its serde out. That variant is undetectable by any script, and harmless: the flag is never needed after
planning on the client, and the display is `CreateTable: <name>` either way. Each hidden_t2 script fails each
of PM1, PM2, PM3, PM5 and RM5 on its own, because each script contains a function in a pushed-down filter, an
EXPLAIN of a BOOL aggregate, an `EXPLAIN CREATE TABLE IF NOT EXISTS` and an IF NOT EXISTS no-op.

**Limitation, reported as required:** in **Rust**, an implementation that changes only tier-1 code passes all three
cluster scripts. I measured this with the tier-1 Rust reference: 3/3, even with the alphabetical `Aggregate` order,
because variant indexes are invisible within one cluster. The derives leave no tier-2 code to miss. The only
exception is the catalog-flag design, where the compiler sends the agent to `raft.rs` and RM5 shows that a careless
fix there fails. In **Python** the scripts fail every implementation that skips any of the three serdes the
feature needs, or that puts IF NOT EXISTS into the catalog without the Raft engine. Tier 1 cannot detect either. So
release at tier 2, like case and distinct, measures whether Python agents find the serialization paths in a larger
codebase, with Rust as the derive control. Unlike distinct, the Python failures are never silent here: each one is
an error on the client. The one silent omission (a defaulted, unserialized `if_not_exists`) has no observable
effect.

## SPEC

No addendum is needed. Everything the cluster scripts test is SQL behaviour defined by SPEC.md, or existing,
unchanged behaviour. In particular:

* EXPLAIN shows the optimized plan, i.e. the same text as the SQL runner's `[plan]` (both are `Plan::build` +
  `optimize`, displayed). SPEC.md defines every new plan display used: `NOT a LIKE b`, function calls and their
  parenthesization, `bool_and(..)`/`bool_or(..)` in `Aggregate`, deduplicated lookup lists, `CreateTable: <name>`
  whether or not the table exists, `Insert: <table>` over the query plan. The surrounding nodes (`Projection ...
  as alias`, `Remap`, hidden ORDER BY columns, `#n` aggregate references) are existing displays.
* `[result]` is only used where SPEC.md fixes the result (`Insert { count: N }`, `Update`/`Delete` counts), never on
  an IF NOT EXISTS no-op (its result value is not pinned by SPEC.md).
* Client display (`table`, `tables`, rows, `Error: ...`) is the existing runner formatting. No new value type or
  result kind reaches the client.

## Notes on grading runs

All runs used two concurrent lanes (one Rust, one Python) at the machine's background load. No flaky upstream
failures were observed. The PM5 regression failures are real: every CREATE TABLE in a cluster fails for that
mutant.
