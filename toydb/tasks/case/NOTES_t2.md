# case — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`; there is **no `SPEC_t2.md`** (see "SPEC" below).

References: `tiers/t2/refs/case/{rust,python}` (`cp -a` of `tiers/t2/{rust,python}` + the tier-1 reference patches,
which applied without fuzz because every tier-1 file they touch is byte-identical at tier 2, + the tier-2 changes
below). Patches: `ref/t2-rust.patch`, `ref/t2-python.patch`. Hidden cluster scripts: `hidden_t2/cluster/`
(3 scripts).

## Headline: CASE necessarily adds a serialized type, and only Python has to serialize it by hand

Unlike between_in (which a parser desugaring keeps entirely inside the parser), CASE cannot be expressed with the
existing plan expressions: it needs lazy evaluation, and the SPEC requires the simple form to be kept in plans. So
**every** correct implementation adds a new plan `Expression` variant (or something equivalent that the plan
carries). Plan expressions cross the network in two places at tier 2, both on every cluster size (also 1 node):

1. **`Read::Scan { filter: Option<Expression> }`** (Raft SQL engine). A WHERE predicate (or a join-side predicate)
   pushed down into a table scan is bincode-encoded on the session node, sent through the local Raft node to the
   leader, decoded there and evaluated by the leader's local engine. This includes the filters of UPDATE and DELETE.
2. **`StatementResult::Explain(Plan)`** (server → client). The whole optimized plan, with every expression of
   every node (Projection, Filter, Order, Aggregate, joins, Update SET, ...), is encoded by the server and decoded by
   the client, which displays it.

In Rust both are automatic: `Expression`, `Node`, `Plan` derive `Serialize, Deserialize`, and the new variant (in
the ref a struct variant with `Option<Box<Expression>>`, `Vec<(Expression, Expression)>`, `Option<Box<Expression>>`)
is covered by the derive. In Python they are hand-written: `Expression.serialize` (a `match` on the variant shapes
ending in `case _: panic("unknown expression")`), `Expression.deserialize` (shape checks with a **two-operand
fall-through default**) and the `_VARIANTS` table (encoding index and the `Expression.<Name>` attributes), all in
`toydb/sql/types/expression.py`. That file is in the tier-1 file set, but **no tier-1 test reaches serialization**
(tier 1 has no Raft engine and no client), so a Python agent can complete tier 1 without it (tier-1 NOTES.md, "Python-
only extra places"). At tier 2 every query with a column CASE in a pushed-down predicate, every UPDATE/DELETE
filtered by such a CASE and every EXPLAIN of a CASE fails without it.

The tier-1 Python reference already implemented the serde (the author was careful), so the tier-2 Python code diff
equals the tier-1 one; what tier 2 adds are tests that pin it, below. The tier-2 Rust code diff also equals the
tier-1 one; the only Rust tier-2 change is documentation.

## Tier-2 places, per language

| Place | What crosses it | Rust | Python |
|---|---|---|---|
| Raft SQL engine read command `Read::Scan.filter` (`sql/engine/raft.rs` / `raft.py`) | pushed-down WHERE/ON-side/UPDATE/DELETE predicates, evaluated on the leader | automatic (derives) | **must change**: `Expression.serialize`/`deserialize` + `_VARIANTS` (`Read.serialize` itself calls `serde.Option(Expression)` and needs nothing) |
| Server → client `StatementResult::Explain(Plan)` | the whole plan | automatic (derives on `Plan`, `Node`, `Expression`) | must change: the same `Expression` serde, reached through the hand-written `Node.serialize`/`deserialize` in `planner/plan.py` (which need nothing new) |
| Errors raised while the leader evaluates a CASE (`CASE condition returned 10, expected boolean`, `can't compare 'fruit' and 3`, `can't divide by zero`, `filter returned 3, expected boolean`) | `Error::InvalidInput(String)` in the Raft read response, then the server response | existing | existing |
| Laziness on the leader | the leader runs the same `evaluate`; an unreached `1 / 0` in a scan filter must not fail there | same code | same code |
| Column remapping of pushed-down CASE predicates (right side of a join) | done on the session node before encoding (`shift_column`); a CASE whose columns are not remapped is evaluated against the wrong columns on the leader | tier-1 code | tier-1 code |
| `Read::Get` / `Read::LookupIndex` | key/index lookups from a folded constant CASE (`id = CASE WHEN TRUE THEN 2 ... END`) | existing `Value` lists | same |
| Catalog over Raft: `Write::CreateTable { schema }`, `Read::GetTable`, `ListTables` | a constant CASE DEFAULT is evaluated to a `Value` on the session node before the schema is written | nothing new | nothing new |
| Writes over Raft: `Write::Insert/Update/Delete` | rows / ids (`Value`s); UPDATE SET is evaluated on the session node | nothing new | nothing new |
| Raft log formatters (`format::Raft`, `format::SQLCommand`, `toydump`) | only `Write` commands are logged; reads (and so expressions) never are | unaffected | unaffected |
| Client protocol requests (`Request::Execute(String)`) | SQL text, parsed on the server | parser changes reach every node | same |
| Client display / `toysql` | results are `Label`s and existing `Value`s; `toysql` uses the `Lexer` only to find the closing `;` (a multi-line CASE ... END works) | new keywords picked up automatically | same |
| Debug formatting (Raft debug logs of `Read` commands) | `Read::Scan` with a CASE filter | derived `Debug` (prints `else: ...` for the raw field `r#else`) | `Case.fmt_debug` (already in the tier-1 ref; same text as Rust) |
| `bin/workload` | identifiers: tables `"read"`/`"write"` (quoted), `customer`, `account`; columns `id`, `value`, `name`, `customer_id`, `balance`. None of them becomes reserved | unaffected | unaffected |
| Exhaustive matches on `Expression`/`Keyword` in tier-2 code | none (`toysql` matches only `Token::Semicolon`) | no compile errors at tier 2 | n/a |
| `docs/sql.md` (Rust workspace only; the Python workspace has no SQL reference) | keyword list, expression list, CASE section, precedence note | **changed in the ref** | n/a |
| Python unit test `tests/sql/types/test_expression.py::test_encoding` | encodings of every variant, and `b"\x14"` as an unknown variant index | n/a (Rust has no such test) | **changed in the ref**, see below |

So: in Rust nothing in tier-2 code has to change for the feature to work (derives, no exhaustive matches outside the
SQL layer). In Python the serde has to change, in a tier-1 file, but only tier 2 exercises it.

### The Python unit test that silently changed meaning

`test_encoding` asserts that decoding `b"\x14"` as an `Expression` fails, meaning "variant index 20 is unknown". With
`Case` appended to `_VARIANTS`, index 20 **is** `Case`, and the assertion still passes, only because decoding then hits
the end of the input. The tier-1 reference left it (tier 1 is frozen). The tier-2 Python reference:

* moves the unknown-variant probe to `b"\x15"`;
* adds both CASE forms to the `EXPRESSIONS`/`FORMATS` tables, with their Display, Debug and bincode (hex). The hex
  values were produced by **Rust's derived bincode** (a throw-away unit test in the Rust ref, removed again), and
  the Debug strings match Rust's derived `Debug` (checked with a standalone `rustc` program: Rust prints the field
  `r#else` as `else`). So the Python encoding is byte-identical to Rust's, which the cluster tests alone cannot show
  (Python clusters only talk to Python).

An agent that inserts its new variant in the middle of `_VARIANTS` (instead of appending it) breaks this test's
existing rows (a regression failure); in Rust, inserting a variant in the middle of the enum changes encodings
silently and nothing notices (expressions are never persisted).

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references. Every expected result was
derived by hand first; the scripts then passed unchanged on both references (the only fixes before the first full
run were a mis-derived join row of mine, `4, 3`, since row 4 has `v = NULL`, and `table`/`tables` written as
`c2:> table acct`, which makes the whole line a SQL statement; non-SQL commands with arguments are written
`c2: table acct`).

| Script | Nodes / clients | Probes | Serialized CASE first reached at |
|---|---|---|---|
| `case_queries` | 3 / 1 | searched and simple CASE as pushed-down scan predicates (lazy guard of `price / qty`, unreached constant `1 / 0`, NULL results not selecting, `NOT CASE`); errors raised while the leader evaluates them (`filter returned 3`, `CASE condition returned 10`, `can't compare 'fruit' and 3`, `can't divide by zero`); `[header]` of unnamed and aliased CASE columns through the client; inner join with CASE predicates pushed into **both** scans (the right side's column references remapped); LEFT JOIN with CASE over outer-join NULLs in the SELECT list and a pushed-down CASE on the left side; GROUP BY a CASE with an alias, CASE inside SUM and a CASE scan filter | the first query (`Read::Scan`) |
| `case_explain` | 3 / 3 (`c1`-`c3`) | EXPLAIN through the client of: both forms, normalized `>=`/`!=`, nested and unfolded constant parts, scan filter, `Filter` over `KeyLookup`, a folded constant CASE as `IndexLookup`, HashJoin with CASE pushed into both sides, NestedLoopJoin on a CASE, `Order` + `Remap` over a hidden column, `Aggregate` with CASE inside and around aggregates, `Update` SET + scan filter, `Delete`; EXPLAIN of writes does not execute them; a failing constant CASE is a planning error, a failing column-CASE part is not; results of the explained queries on another client (table created by `c1` through the catalog over Raft) | the first EXPLAIN (`Explain(Plan)`) |
| `case_writes` | 5 / 3 | constant CASE as DEFAULT (stored as its value, shown by `table` on another client), INSERT VALUES with folded CASE; UPDATE with a lazy CASE in SET and a CASE in WHERE inside a transaction, invisible to another client until commit; write conflict through `DELETE ... WHERE CASE` (`serialization failure`); concurrent non-conflicting UPDATE; failing UPDATE (type error) and DELETE (division by zero on the leader for one row) write nothing; DELETE with a per-row lazy predicate; reserved words rejected, quoted `"case"`/`"when"`/... accepted, listed by `tables` and quoted by `table`; syntax error returned to the client | the transactional UPDATE (`Read::Scan` of its WHERE; the DEFAULT and VALUES CASEs before it are folded to values on the session node) |

Every behaviour tested is defined by `SPEC.md` or is existing, unchanged behaviour (client/runner formatting, plan
display of the surrounding nodes, snapshot isolation, EXPLAIN not executing writes). Rows without ORDER BY come from
single-table scans in primary-key order, as in the tier-1 scripts.

Clients connect to a random node (`TestCluster::connect`, not changeable from a script), so "several clients on
different nodes" holds with high probability but is not guaranteed; the outputs do not depend on the node.

### Discrimination (all graded with `tiers/t2/grade.py`; sql = the 12 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression |
|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 296/296 |
| ref Python | 13/13 | 3/3 | 325/325 |
| base Rust (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/3 | 296/296 |
| base Python (`cp -a` of `tiers/t2/python`) | 0/13 | 0/3 | 325/325 |
| Python mutant M1: tier-1 ref, `Case` arms removed from `serialize` and `deserialize` (`Case` still in `_VARIANTS`) | 13/13 | **0/3** | 325/325 |
| Python mutant M2: as M1, and `Case` not in `_VARIANTS` (`Expression.Case` set by hand) | 13/13 | **0/3** | 325/325 |
| Python mutant M3: tier-1 ref, only the `deserialize` arm removed (falls through to the two-operand default) | 13/13 | **0/3** | 325/325 |

The mutants are complete tier-1 implementations (they pass every tier-1 script and the whole regression suite,
including the base's `test_encoding`). They fail every cluster script at its first serialized CASE: M1 and M2 with
`invalid data: Io { ... UnexpectedEof ... }` on the client (the server panics while encoding); M3 with
`Case.__init__() missing 1 required positional argument: 'else_'` (EXPLAIN, decoded by the client),
`operation aborted` (scan filter, the leader fails to decode the read) and `invalid data: ... expected variant
index ...` (UPDATE).

**Limitation, reported as required:** in **Rust**, an implementation that changes only tier-1 code passes all three
cluster scripts. The tier-1 Rust reference is exactly such an implementation (the tier-2 Rust code diff is identical
to it), and the derives leave no tier-2 code that could be missed. This is inherent in the task at this tier, not a
defect of the scripts: the tier-2 reach of CASE is the serialization of the new plan expression, which Rust's
derives provide and Python's hand-written serde does not. In **Python** the scripts fail every implementation that
skips or breaks that serde, which every Python design must touch (there is no CASE design without a new plan
expression), and tier 1 cannot detect the omission. So case at tier 2 measures "does the agent find the
serialization path in a larger codebase" for Python agents, with Rust as the type-system/derive control.

## SPEC

No `SPEC_t2.md`. Every behaviour the cluster scripts test is a SQL behaviour defined by `SPEC.md` (results, NULL and
laziness rules, errors, keyword rules, DEFAULT handling, plan display "in plans (`[plan]`, `EXPLAIN`)") printed by
existing, unchanged client/runner formatting (`table` uses the schema display of `schema`; unnamed computed columns
print an empty header label through the client, as for every computed expression; EXPLAIN prints the plan display).
Nothing new is displayed by the client, so no addendum is needed, and a "must also work over Raft" hint would point
tier-2 agents at the code paths the experiment wants them to find on their own.
