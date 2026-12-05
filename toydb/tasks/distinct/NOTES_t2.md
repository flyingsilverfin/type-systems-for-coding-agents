# distinct — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md` **plus `SPEC_t2.md`**, a short addendum that
replaces SPEC.md's last section ("Query plans": plan display of DISTINCT not specified) with a definition of how
EXPLAIN shows DISTINCT (see "SPEC" below for why it is needed).

References: `tiers/t2/refs/distinct/{rust,python}` (`cp -a` of `tiers/t2/{rust,python}` + the tier-1 reference
patches, which applied without fuzz because every tier-1 file they touch is byte-identical at tier 2, + the tier-2
changes below). Patches: `ref/t2-rust.patch`, `ref/t2-python.patch`. Hidden cluster scripts: `hidden_t2/cluster/`
(3 scripts).

## Headline: DISTINCT reaches tier-2 code only through EXPLAIN, and only Python has to serialize it by hand

DISTINCT is executed entirely on the node the client is connected to: the Raft SQL engine only serves the rows
(`Read::Scan` / `Read::Get` / `Read::LookupIndex`, with scan filters that DISTINCT never adds to) and applies
writes; duplicate removal and the DISTINCT aggregators run in the session node's executor on rows that have
already crossed Raft. So no Raft command, no catalog request and no client request carries anything new. The one
place where the new plan structures leave the process is

* **`StatementResult::Explain(Plan)`** (server → client). The server encodes the whole optimized plan with
  bincode, the client decodes and displays it. A SELECT DISTINCT plan carries the new duplicate-removal node (in
  the references `Node::Distinct { source }`), and every plan with a DISTINCT aggregate carries the new flag (in the
  references `Aggregate::Count(Expression, bool)` etc.). The plan is formatted **on the client**, from the decoded
  plan.

In Rust this is automatic: `Plan`, `Node` and `Aggregate` derive `Serialize, Deserialize`, so any representation
an agent chooses (a new node, a flag on an existing node, a field or new variants on `Aggregate`) is carried. In
Python it is hand-written: `Node.serialize` (a `match` ending in `case _: panic("unknown node")`),
`Node.deserialize` (a `match` on the variant index ending in `invalid_variant`), `Aggregate.serialize` (writes the
`_AGGREGATES` index and the expression) and `Aggregate.deserialize` (constructs `_AGGREGATES[index](expr)`), all in
`toydb/sql/planner/plan.py`. That file is in the tier-1 file set, but **no tier-1 test reaches plan
serialization** (tier 1 has no server/client; the base unit test `test_serialize` roundtrips only statements
without DISTINCT), so a Python agent completes tier 1 without it. At tier 2:

* a new node without serde makes the server panic while encoding the EXPLAIN result; the client gets
  `invalid data: Io { ... UnexpectedEof ... }` for every EXPLAIN of a SELECT DISTINCT;
* a DISTINCT flag added as a dataclass field with a default (`distinct: bool = False`, the natural Python design;
  tier-1 NOTES.md, "Python") but not serialized is **silently dropped**: the client decodes the aggregate with the
  default and prints `count(t.n)` for `COUNT(DISTINCT n)`. No error anywhere; only the displayed plan is wrong.
  (The query results stay correct, because execution never crosses the wire.)

The tier-1 Python reference already implemented both serdes (`Node.Distinct` as variant 14, `Aggregate` as a tuple
variant with the flag after the expression), so the tier-2 Python code diff equals the tier-1 one; tier 2 adds unit
tests that pin it. (Tier-1 NOTES.md says "the Python reference does not extend them either"; that sentence predates
the reconciled reference, whose `t1-python.patch` does extend them.)

## Tier-2 places, per language

| Place | What crosses it | Rust | Python |
|---|---|---|---|
| Server → client `StatementResult::Explain(Plan)` (`server.rs`/`client.rs`, `session.rs` / `.py`) | the duplicate-removal node and the DISTINCT flag of aggregates, in every EXPLAIN of such a statement | automatic (derives on `Plan`, `Node`, `Aggregate`) | **must change**: `Node.serialize`/`deserialize` for the new node and `Aggregate.serialize`/`deserialize` for the flag, in `toydb/sql/planner/plan.py` (`StatementResult.serialize`/`Plan.serialize` need nothing) |
| Plan display on the client | the client formats the decoded plan (`Display for Node`, `Aggregate::format`) | tier-1 code, runs on the client | same; a flag lost in the serde shows as a plain aggregate |
| Variant index of a new `Node` variant | bincode encodes the declaration index | inserting a variant alphabetically (`Distinct` after `Aggregate`, as the tier-1 ref does) renumbers every later node; harmless inside one cluster, but the encoding no longer matches the Python port. **Changed in the tier-2 ref**: declared last, with a comment | appending (index 14) is forced in practice: `test_serialize_encoding` pins `Limit` = 5 and `Nothing` = 7, so renumbering breaks the regression suite |
| Errors (`for SELECT DISTINCT, ORDER BY expressions must appear in select list`, `DISTINCT specified, but ... is not an aggregate function`, parse errors) | `Error::InvalidInput(String)` in the server response | existing | existing |
| Raft SQL engine reads `Read::Scan { filter }`, `Read::Get`, `Read::LookupIndex` | rows and pushed-down WHERE predicates; DISTINCT adds no expression variant and is never pushed down | nothing new | nothing new |
| Raft SQL engine writes, catalog over Raft (`Write::CreateTable`, `Read::GetTable`, `ListTables`) | `Value`s, rows, schemas; a quoted `"distinct"` table/column is an ordinary name | nothing new | nothing new |
| Raft log formatters (`format::Raft`, `format::SQLCommand`, `toydump`) | only `Write` commands are logged | unaffected | unaffected |
| Client protocol requests (`Request::Execute(String)`) | SQL text, parsed on the server | parser changes reach every node | same |
| Client result display / `toysql` | results are `Label`s and existing `Value`s (an unnamed DISTINCT aggregate has `Label::None`, as every aggregate); `toysql` uses the `Lexer` only to find the closing `;` | the new keyword is picked up automatically | same |
| `bin/workload` | identifiers `"read"`/`"write"` (quoted), `customer`, `account`, `id`, `value`, `name`, `customer_id`, `balance`; none becomes reserved | unaffected | unaffected |
| Exhaustive matches on `Node`/`Aggregate`/`ast::Expression`/`Keyword` in tier-2 code | none outside the SQL layer (`toysql` matches only `Token::Semicolon`) | no compile errors at tier 2 | n/a |
| `docs/sql.md` (Rust workspace only; the Python workspace has no SQL reference) | keyword list, aggregate functions, SELECT synopsis | **changed in the ref** | n/a |
| Python unit tests `tests/sql/planner/test_planner.py` (`test_display`, `test_serialize`, `test_serialize_encoding`) | plan display, Bincode roundtrip, exact encodings | n/a (Rust has no plan unit tests) | **extended in the ref**: DISTINCT display, roundtrips of a SELECT DISTINCT and a DISTINCT-aggregate plan, the encodings of `Node.Distinct` (`05 0e 05 07 01 01 01 61 03`) and of `[COUNT(DISTINCT 1), SUM(#0)]` (`05 00 07 00 00 02 01 00 02 02 01 04 01 00 00`), both produced by Rust's derived bincode with a throw-away unit test in the Rust ref (removed again) |

So: in Rust nothing in tier-2 code has to change for the feature to work (derives, no exhaustive matches outside the
SQL layer); the Rust tier-2 changes are the variant position (encoding parity with the port) and documentation. In
Python the plan serde has to change, in a tier-1 file, but only tier 2 exercises it.

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references. Every expected output
was derived by hand from SPEC.md, SPEC_t2.md and existing behaviour first. One expectation was wrong and corrected
after the first run: I had assumed that an aliased aggregate (`COUNT(DISTINCT cust) AS custs`) needs no
`Projection` above the `Aggregate` node; the base gives `Projection: o.item, #1 as custs` for the same statement
without DISTINCT, which SPEC_t2 ("plans of statements without the word DISTINCT don't change"; aggregates shown as
today) makes the expected display. Additionally, every EXPLAIN expectation was checked mechanically against the
**base** plan of the same statement with DISTINCT removed (SELECT DISTINCT: base plan + the SPEC_t2 insertion rule;
DISTINCT aggregates: base plan + `distinct `); all agree, except `COUNT(DISTINCT sub), COUNT(sub)`, where the
stripped statement has two identical aggregates that the base merges, which SPEC.md says are different aggregates.

| Script | Nodes / clients | Probes | First serialized DISTINCT at |
|---|---|---|---|
| `distinct_explain` | 3 / 3 (`c1`-`c3`) | EXPLAIN through the client, each followed by the results on another client: SELECT DISTINCT over a full scan, `SELECT DISTINCT *` with a pushed-down filter, an `IndexLookup` (with duplicates among the looked-up rows), a `KeyLookup`, ORDER BY alias and column with OFFSET and LIMIT, an inner `HashJoin` with ORDER BY, an outer `NestedLoopJoin` (NULL duplicates), SELECT DISTINCT over aggregate rows with ORDER BY an alias, all five DISTINCT aggregates next to a plain `COUNT` of the same column, DISTINCT aggregates only in HAVING and ORDER BY (hidden columns, `Remap`), a DISTINCT aggregate over a join with a pushed-down filter, constants without FROM; the ORDER BY error through EXPLAIN. Tables created by `c1`, i.e. read through the catalog over Raft by the others | the first EXPLAIN (`Explain(Plan)` with the node) |
| `distinct_queries` | 3 / 2 | SELECT DISTINCT and DISTINCT aggregates over Raft reads: NULL/NaN/case-sensitive duplicates in first-occurrence order, `[header]` of plain, aliased and unnamed DISTINCT-aggregate columns through the client, WHERE before DISTINCT, ORDER BY/OFFSET/LIMIT after it, the alias-shadowing rule (`-n AS n ... ORDER BY -n`), the ORDER BY error and its precedence (unknown column), HAVING before DISTINCT, outer-join NULL duplicates, per-group sets, integer AVG, no overflow with DISTINCT vs overflow without, errors of the plain aggregates; one EXPLAIN of DISTINCT aggregates and one of a SELECT DISTINCT | the EXPLAIN of the DISTINCT aggregates (flag); the last command for the node |
| `distinct_writes` | 5 / 3 | uncommitted inserts counted by SELECT DISTINCT / `COUNT(DISTINCT)` only in their own transaction, a concurrent UPDATE by another client invisible to the open snapshot, both commit (no conflict: disjoint rows and index entries), ORDER BY on the merged result, DELETE, EXPLAIN of an index lookup and of an aliased DISTINCT aggregate inside a transaction, `BEGIN READ ONLY AS OF SYSTEM TIME 3`, the reserved word through the client, quoted `"distinct"` table and column (`tables` on another client, `table distinct` with the quoting), syntax errors returned to the client that change nothing | the EXPLAIN inside the transaction |

Rows without ORDER BY come from single-table scans (primary-key order), index lookups (primary-key order of the
indexed rows), hash joins (left rows in scan order, right matches in insertion order) and nested loop joins, as in
the tier-1 scripts; GROUP BY output comes in group-key order as today. Clients connect to a random node
(`TestCluster::connect`, not changeable from a script), so "several clients on different nodes" holds with high
probability but is not guaranteed; the outputs do not depend on the node. `AS OF SYSTEM TIME 3` relies on the
existing deterministic version numbering (CREATE TABLE = 1, INSERT = 2, the next read-write transaction = 3; read-only
statements take no version), as upstream's `isolation` script does.

### Discrimination (all graded with `tiers/t2/grade.py`; sql = the 11 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression |
|---|---|---|---|
| ref Rust | 12/12 | 3/3 | 296/296 |
| ref Python | 12/12 | 3/3 | 325/325 |
| base Rust (`cp -a` of `tiers/t2/rust`) | 0/12 | 0/3 | 296/296 |
| base Python (`cp -a` of `tiers/t2/python`) | 0/12 | 0/3 | 325/325 |
| Rust tier-1 reference only (base + `t1-rust.patch`, `Distinct` declared alphabetically) | 12/12 | **3/3** | 296/296 |
| Python tier-1 reference only (base + `t1-python.patch`) | 12/12 | 3/3 | 325/325 |
| Python mutant M1: tier-1 ref, `Distinct` arms removed from `Node.serialize`/`deserialize` | 12/12 | **0/3** | 325/325 |
| Python mutant M2: tier-1 ref, `Aggregate.serialize`/`deserialize` as in the base (flag not encoded, decoded as the default `False`) | 12/12 | **0/3** | 325/325 |
| Python mutant M3: M1 + M2 (no serde change at all) | 12/12 | **0/3** | 325/325 |

The mutants are complete tier-1 implementations (they pass every tier-1 script and the whole regression suite,
including the base's `test_serialize`/`test_serialize_encoding`). M1 and M3 fail every cluster script at its first
EXPLAIN of a SELECT DISTINCT with `invalid data: Io { ... UnexpectedEof ... }` on the client (the server panics
while encoding). M2 fails every cluster script with a diff only: `Aggregate: item.cat, count(item.sub),
count(item.sub), sum(item.qty), ...` instead of `count(distinct item.sub), count(item.sub), sum(distinct
item.qty), ...` (all three scripts contain an EXPLAIN of a DISTINCT aggregate for this reason).

**Limitation, reported as required:** in **Rust**, an implementation that changes only tier-1 code passes all three
cluster scripts (measured: the tier-1 Rust reference, with `Distinct` in the middle of the enum, 3/3). The derives
leave no tier-2 code that could be missed, and the variant position is invisible within one cluster. This is
inherent in the task at this tier, not a defect of the scripts: DISTINCT's only tier-2 reach is the serialization of
the new plan structures, which Rust's derives provide and Python's hand-written serde does not. In **Python** the
scripts fail every implementation that skips or breaks either serde (node or aggregate flag), which every Python
design must touch (any design adds plan state that EXPLAIN must carry), and tier 1 cannot detect the omission. So
distinct at tier 2, like case, measures "does the agent find the serialization path in a larger codebase" for
Python agents, with Rust as the type-system/derive control. Unlike case, half of the Python failure mode is silent
(M2: a wrong plan display, no error), which only a test that compares EXPLAIN output can catch.

## SPEC

`SPEC_t2.md` is needed because SPEC.md says "How DISTINCT is shown in query plans (EXPLAIN) is not specified",
and the only tier-2 path DISTINCT reaches is the EXPLAIN result: a cluster script that does not print EXPLAIN output
cannot tell a Python implementation with the serde from one without, and one that prints it needs a defined
display. The addendum defines the minimum the scripts use, as display only:

* a DISTINCT aggregate is shown as the plain aggregate with `distinct ` before the argument (both references'
  tier-1 display);
* SELECT DISTINCT is a `Distinct` line, inserted directly underneath `Order`, else `Offset`/`Limit`, else at the
  top, into the plan of the statement without DISTINCT; specified only for statements whose ORDER BY/HAVING use
  result-column names and constants and whose plan is not `Nothing` (the references move the hidden-column `Remap`
  below `Distinct` when HAVING or ORDER BY need hidden columns, and short-circuit `Distinct` over `Nothing`; neither
  is pinned, so agents keep that freedom).

Both independent tier-1 references (`tiers/t1/refs/distinct`) chose exactly this display, so the addendum codifies
the natural design rather than forcing an unusual one; it does constrain a tier-2 agent who would otherwise show
DISTINCT differently (e.g. as a flag on `Projection`), which is tier-1 code work induced by the addendum. Everything
else the cluster scripts test is SQL behaviour defined by SPEC.md, or existing, unchanged behaviour (client/runner
formatting, `table`/`tables` display, snapshot isolation, AS OF, plan display of the surrounding nodes). The
addendum does not mention Raft, the server or the client, so it does not point tier-2 agents at the code paths the
experiment wants them to find.

## Notes on grading runs

One Python reference grade (4 grades running concurrently, load average ~22) failed one **upstream** regression
script, `tests/e2e/scripts/isolation`, with `operation aborted` on a `BEGIN` (a Raft leader change under load);
the same workspace graded alone right after passed 325/325, as did all other runs. This is the load sensitivity
LAYOUT.md describes for 5-node Python clusters, not a grader bug and not related to the change; keep concurrent
grades of Python workspaces low on a loaded machine.
