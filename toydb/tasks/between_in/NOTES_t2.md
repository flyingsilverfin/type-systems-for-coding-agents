# between_in — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`; there is **no `SPEC_t2.md`** (see "SPEC" below).

References: `tiers/t2/refs/between_in/{rust,python}` (`cp -a` of `tiers/t2/{rust,python}` + the tier-1 reference
patches, which applied without fuzz because every tier-1 file they touch is byte-identical at tier 2, + a
documentation update in Rust). Patches: `ref/t2-rust.patch`, `ref/t2-python.patch`. Hidden cluster scripts:
`hidden_t2/cluster/` (3 scripts).

## Headline: the reference design needs no tier-2 code changes in either language

The tier-1 reference (design A in `NOTES.md`) desugars BETWEEN/IN **in the parser** into existing AST operators.
Nothing new exists after parsing: no AST node, no plan `Expression` variant, no new value, type, plan node,
schema field, error or protocol message. Every tier-2 path below therefore carries only things that already
existed, and the tier-2 reference's code diff is exactly the tier-1 diff. The only tier-2 change a careful engineer
makes is documentation (`docs/sql.md`, Rust workspace only).

This also holds for design B (new AST operator, expanded in the planner): the AST never leaves the session node
(clients send SQL text; only plans, plan expressions, values, rows and schemas are serialized).

It does **not** hold for design C (new plan `Expression` variant(s) with their own evaluation), and there the two
languages differ: see the table.

## Tier-2 places, per design and language

| Place | What crosses it | Design A (ref) / B | Design C, Rust | Design C, Python |
|---|---|---|---|---|
| Raft SQL engine read command `Read::Scan { filter: Option<Expression> }` (`sql/engine/raft.rs` / `raft.py`) | a WHERE (or join-side) predicate pushed down into a table scan is bincode-serialized on the session node, sent through the local Raft node to the leader, deserialized and evaluated there; happens on **every** cluster size, also 1 node | nothing new | automatic: `Expression` derives `Serialize, Deserialize` | **must change**: `Expression.serialize` / `deserialize` in `toydb/sql/types/expression.py` are hand-written (shape-based `match`, `case _: panic("unknown expression")`; `deserialize` falls through to a two-operand default); the new class must also go into `_VARIANTS` (encoding index and the `Expression.<Name>` attributes) |
| Errors from filter evaluation on the leader (`can't compare 'a' and 2`, `can't divide by zero`) | `Error` serialized in the Raft read response, then in the server response | existing | existing | existing |
| `Read::Get { ids }` / `Read::LookupIndex { values }` | key / index lookups the optimizer derives from `id = 1 OR id = 2` | existing `Value` lists | n/a unless the agent also teaches the optimizers the new variant | same |
| Server → client `StatementResult::Explain(Plan)` | whole plan incl. expressions | nothing new | automatic (derives on `Plan`, `Node`, `Expression`) | must change (same `Expression.serialize`, reached via the hand-written `Node.serialize` in `planner/plan.py`); not tested, since plan display is not defined by the SPEC |
| Catalog over Raft: `Write::CreateTable { schema: Table }`, `Read::GetTable`, `ListTables` | the column DEFAULT is evaluated to a constant `Value` on the session node before it reaches the catalog | nothing new | nothing new | nothing new |
| Writes over Raft: `Write::Insert/Update/Delete` | rows / ids (`Value`s) | nothing new | nothing new | nothing new |
| Client protocol requests (`Request::Execute(String)`) | SQL text, parsed on the server | parser changes reach every node automatically | same | same |
| Client display / `toysql` | results are `Label`s and `Value`s (booleans, NULL); `toysql` uses the `Lexer` only to detect the closing `;` | new keywords picked up automatically | same | same |
| Debug formatting (`[result]`, Raft debug logs) | `Read`/`Write` commands | n/a | derived `Debug` | generic `fmt_debug` over dataclass fields: automatic for a new dataclass variant |
| `bin/workload` | builds `... WHERE id = 1 OR id = 2 ...`; tables `"read"`/`"write"` already quoted; no identifier named `in`/`between` | unaffected (could use IN, not needed) | same | same |
| `toydump` | storage contents; no expressions are stored | unaffected | same | same |
| `docs/sql.md` (Rust workspace only; the Python workspace has no SQL reference) | keyword list, operator section, precedence table | **changed in the ref** | same | n/a |

So the only tier-2 code that ever has to change is Python's hand-written expression serde, and only for design C;
the Rust compiler and derives handle every tier-2 path automatically in every design. (Rust design C does not even
need a non-exhaustive-match fix at tier 2: no tier-2 code matches on `Expression`.)

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references; the expected output
was generated by the Rust reference and every result was derived by hand first (all matched except one query
whose hand result I had mis-copied, re-derived and confirmed).

| Script | Nodes / clients | Probes |
|---|---|---|
| `between_in_queries` | 3 / 1 | scan filters with BETWEEN/IN/NOT forms on int, float (NaN, NULL), string, boolean columns; row-dependent bounds; primary-key and index lookups; `[header]` of computed and aliased columns through the client; inner join with BETWEEN in ON and pushed-down NOT BETWEEN / NOT IN on both sides; LEFT JOIN with IN over columns of both sides; GROUP BY/HAVING/aggregates; errors raised while the leader evaluates a pushed-down filter (`can't compare 'apple' and 2`, `can't divide by zero`, `can't compare 0.2 and 'x'`) |
| `between_in_writes` | 5 / 3 (`c1`-`c3`) | INSERT VALUES with BETWEEN/IN; UPDATE SET + WHERE NOT BETWEEN inside a transaction, invisible to another client until commit; write conflict through `DELETE ... WHERE BETWEEN` (`serialization failure`); non-conflicting concurrent UPDATE ... WHERE IN; DELETE WHERE NOT BETWEEN keeping NULL rows; UPDATE/DELETE whose filter errors write nothing |
| `between_in_schema` | 3 / 3 | DEFAULT with `NOT IN ... NOT NULL`, `NOT BETWEEN ... NULL`, `IN (..., NULL)` stored through the catalog over Raft and shown by `table` on another client; NOT NULL enforcement; BETWEEN/IN rejected as names, quoted `"in"`/`"between"` accepted and quoted in `table`, listed by `tables`; IN filter over keyword-named columns; syntax errors returned to the client with no effect |

Clients connect to a random node (`TestCluster::connect`, not changeable from a script), so "several clients on
different nodes" holds with high probability but is not guaranteed; the outputs do not depend on the node.

### Discrimination (all graded with `tiers/t2/grade.py`, sql = 13 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression |
|---|---|---|---|
| ref Rust | 14/14 | 3/3 | 296/296 |
| ref Python | 14/14 | 3/3 | 326/326 (325 + the ref's `test_peek_second`) |
| base Rust (copy of `tiers/t2/rust`) | 0/14 | 0/3 | 296/296 |
| base Python (copy of `tiers/t2/python`) | 0/14 | 0/3 | 325/325 |
| Python design-C mutant (scratch) | 14/14 | **0/3** | 323/326 (only the ref's own AST-shape parser unit tests) |

The mutant: the Python reference with `IN` parsed into a new AST node and planned into a new plan expression
`InList(lhs, items)` with `evaluate` (as the OR chain), `walk`, `transform`, display, precedence, AST
`walk`/`collect`, and the class appended to `_VARIANTS`, but `serialize`/`deserialize` untouched — i.e. a complete
tier-1 implementation. It passes every tier-1 script and fails all three cluster scripts: the server panics in
`Expression.serialize` when encoding the `Read::Scan` filter, and the client gets `invalid data: ... UnexpectedEof`.
(In `between_in_writes` the first failure is even `WHERE id IN (1, 2, 5)`, because a design-C `IN` is no longer
turned into a key lookup, so it stays a pushed-down scan filter.)

**Limitation, reported as required:** the cluster scripts can only fail an implementation that introduces a new
serialized type and does not serialize it, which in practice means **Python design C**. An implementation that
changes only tier-1 code fails them *only* in that case: a design-A or design-B implementation (either language)
or a design-C implementation in Rust is complete at tier 2 and passes them. That is not a defect of the scripts —
for this task the tier-2 reach is genuinely empty except for Python's hand-written serde — but it means between_in
at tier 2 measures "does the larger codebase make the agent miss the serde path" only for Python agents that pick
design C. It remains a useful control: Rust's derives make the same omission impossible.

## SPEC

No `SPEC_t2.md`. Every behaviour the cluster scripts test is a SQL behaviour defined by `SPEC.md` (results, NULL
logic, errors, transactions, keyword rules, DEFAULT handling) printed by existing, unchanged client/runner
formatting (`table` uses the same schema display as `schema`; unnamed computed columns print an empty header label
through the client, as for every existing computed expression). Nothing new is displayed by the client, so no
addendum is needed, and adding a "must also work over Raft" hint would point tier-2 agents at the code paths the
experiment wants them to find on their own.
