# bugfix — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`. There is **no `SPEC_t2.md`** and there are **no
`hidden_t2/` scripts** (see "Cluster scripts" below).

## Artifacts

* References (the fixed state): `tiers/t2/refs/bugfix/{rust,python}`. They are plain `cp -a` copies of
  `tiers/t2/{rust,python}`, because for bugfix the fix is the unmodified base. `diff -r` against the bases is empty.
  There is no `ref/` patch: the fix diff is the reverse of `inject/t2-*.patch`.
* Buggy workspaces (the agent's starting state): `tiers/t2/refs/bugfix/{rust,python}-buggy`. These are `cp -a` of the
  bases plus the injection.
* Injections: `inject/t2-rust.patch`, `inject/t2-python.patch` (`diff -ruN -x target -x __pycache__ a/ b/`, with
  `a/` = base and `b/` = buggy copy). Apply them with `patch -p1` inside a copy of `tiers/t2/rust` or
  `tiers/t2/python`. Both apply with no fuzz and no offset. A fresh source copy of each base plus the patch is
  identical to the buggy copy (`diff -r`).
* The hunks are **byte-identical to the tier-1 patches**, and only the timestamps in the headers differ. All eight
  touched files (`sql/engine/local`, `sql/execution/executor`, `sql/execution/join`, `sql/planner/optimizer`, in
  each language) are byte-identical between tier 1 and tier 2.

## Headline: no tier-2 place has to change, in either language

The four bugs are wrong logic in existing code. No fix introduces or changes a type, plan node, expression
variant, value, error, schema field or protocol message. Every tier-2 path below only carries things that already
exist, so nothing at tier 2 needs to change for a correct fix. This holds in both languages. Hand-written Python
serde versus derived Rust serde makes no difference, because no serialized shape changes. The tier-2 suite doesn't
catch any of the bugs either (see "Verification").

What tier 2 adds for this task is **reach and distance**. More code surrounds the four sites, and one of them
(bug 4) now runs on a different process than the statement: it runs in the Raft state machine on every node, not
on the node the client talks to. An agent that reasons "where does DELETE check references?" has to follow
`Transaction::delete` through the Raft engine (`raft.rs` / `raft.py`: `Write::Delete` → `State::write` →
`Local` → `table_references`) to find the same function as at tier 1. It must not mistake the Raft
`Transaction::delete`, which only forwards the ids, for the place to fix.

## Tier-2 places, per bug

| Bug | Where it runs at tier 2 | What crosses the wire | Must change at tier 2? Rust | Python |
|---|---|---|---|---|
| 1 INSERT column list (`Executor::insert` fast path) | session node (the server the client is connected to), in the executor | `Write::Insert { rows }`: the rows already rearranged into table order (`Vec<Value>`). `validate_row` then runs on the state machine (`Local::insert`) and its errors come back in the Raft response | no | no |
| 2 `x OR NULL` (`ConstantFolding`) | session node, during `Plan::optimize` | the folded expression: as a `Read::Scan { filter }` pushed-down predicate (WHERE, and the WHERE of UPDATE/DELETE), evaluated on the leader; or in `StatementResult::Explain(Plan)` to the client | no (`Expression` derives serde) | no (the fix produces existing variants, which the hand-written `Expression.serialize` already handles) |
| 3 outer hash join NULL keys (`HashJoiner::try_next`) | session node, in the executor, over rows fetched by `Read::Scan` | rows only | no | no |
| 4 second FK column (`Transaction::table_references` in the local engine) | **Raft state machine on every node**, when it applies `Write::Delete` and `Write::Update` (`Local::update` → `delete` + `insert` for primary-key changes). The leader returns the result to the session node | `Write::Delete { ids }` / `Write::Update { rows }`. The error `row referenced by flight.id=10` is an existing `Error::InvalidInput`, serialized back through Raft and the server protocol | no | no |

Other tier-2 places checked, all unaffected and needing no change:

* **Catalog over Raft** (`Write::CreateTable { schema }`, `Read::GetTable`, `ListTables`): `Column.references` is an
  existing field. `table_references` is computed on the state machine from `list_tables()`, so a fix there needs no
  catalog change.
* **`StatementResult::Explain(Plan)`**: `EXPLAIN INSERT ...` sends `Plan::Insert { column_map }` to the client. This
  is existing serde in both languages (Rust derive; Python `_COLUMN_MAP` in `planner/plan.py`). Only an agent that
  changed the *type* of `column_map` (e.g. to a list) would have to update Python's hand-written serde. Rust would
  get it automatically. No such fix is needed.
* **Server/client protocol, `toysql`**: results are `Value`s and labels. Errors are existing variants. Nothing new is
  displayed.
* **`bin/workload`**: its `INSERT INTO "read" (id, value)` / `"write" (id, value)` column lists are in table order,
  so bug 1 is harmless there. The bank workload uses no column list, only inner joins, one FK column per table and
  no DELETE. So none of the bugs changes workload behaviour, and fixing them doesn't either.
* **`toydump`**: dumps storage. Unaffected.
* **`docs/sql.md`** (Rust workspace only): it already describes the correct behaviour (three-valued logic,
  `REFERENCES` "enforcing referential integrity", DELETE predicates). No doc change.
* No tier-2-only file contains a copy of any of the four pieces of logic. `grep` for `table_references`,
  `HashJoin`, `ConstantFolding`/`fold`, `column_map` and `is_undefined` only finds tier-1 files.

A careful senior engineer would note one tier-2 consequence, though nothing tests it. The bug-4 fix changes what
the Raft state machine does when it **applies** an already committed `Write::Delete`/`Write::Update`. That command
succeeds with the bug and fails without it. Nodes running different versions (a rolling upgrade), or a fixed node
re-applying log entries written by a buggy cluster, would end up with different state. toyDB has no command
versioning, and no test exercises this. Bugs 1-3 are evaluated on the session node before anything is replicated,
so they never make replicas diverge.

## Cluster scripts

None, per the porting rules: no bug is observable through the cluster path in a way the SQL scripts miss. This was
checked with a scratch probe (3 nodes, clients `c1`-`c3`, not kept as a hidden script). It contains the visible
script's four reproductions, plus `WHERE NOT (direct OR NULL)`, a RIGHT JOIN, and the PK-changing
`UPDATE city SET id = 9 WHERE id = 2`, all through the client library. Results:

* It passes on both references.
* It fails on both buggy copies.
* With the expected errors turned into plain commands, the buggy outputs regenerated with `UPDATE_GOLDENFILES=1`
  are **byte-identical between Rust and Python**. They show exactly the tier-1 symptoms: permuted columns,
  `10, FALSE` plus the extra row from `NOT (direct OR NULL)`, the lost NULL-key rows in LEFT and RIGHT JOIN, and
  the DELETE that succeeds. There is no extra or different cluster-only symptom.

Bug 4 does run in a different place over Raft, but its observable behaviour is the same as in the SQL runner.

## Verification (all with `tiers/t2/grade.py`; scripts = `visible/` + `hidden/`, 10 SQL scripts)

| workspace | scripts | regression |
|---|---|---|
| ref Rust (= base) | 10/10 | 296/296 |
| ref Python (= base) | 10/10 | 325/325 |
| buggy Rust | 0/10 | 296/296 |
| buggy Python | 0/10 | 325/325 |

* `check.sh` on the buggy copies with empty task dirs is green. Rust: `build: ok (0 warnings)`, golden 203/203, unit
  93/93. Python: golden 203/203, unit 122/122. This includes the 68 Raft scripts and the 5 cluster scripts (and, in
  Python, the e2e unit test that runs them again).
* With `visible/bugfix` added to the SQL task dir, `check.sh` fails only on that script. Python reports golden
  203/204 and unit 121/122, the latter from the `sql/test_mod` runner that includes the task dir. In Rust, the lib
  target fails on `sql::tests::task::bugfix` (198/199), and `cargo test` then stops before the cluster target.
  That target is covered by the run with empty task dirs.
* **The tier-2 suite catches none of the four bugs**, neither all together nor singly. It doesn't exercise any of
  them. The cluster scripts in `tests/scripts` have only inner joins, one FK column per referencing table, no
  permuted column lists, no `OR NULL` and no deletes of referenced rows. The Raft scripts don't touch SQL.
* Single-bug variants (base plus one file of the patch), both languages, regression clean in every variant
  (296/296, 325/325). They match the tier-1 table exactly:

  | injected bug | failing scripts |
  |---|---|
  | executor (1) | `bugfix`, `insert_column_constraints`, `insert_column_order` |
  | optimizer (2) | `bugfix`, `or_null_filters`, `or_null_select`, `or_null_writes` |
  | join (3) | `bugfix`, `outer_join_null_keys`, `outer_join_null_keys_queries` |
  | local (4) | `bugfix`, `delete_multiple_references`, `update_multiple_references` |

## Grader / infrastructure observation

No grader bug was found. One flake occurred. The first grade of the Python reference ran concurrently with three
other grades, at a load average of about 21. It reported 324/325: `tests.e2e.test_tests` failed on cluster script
`anomalies` with `operation aborted` on its first `CREATE TABLE`. The same script had passed in the
`run_goldenscripts.py` pass of the same grade, and a re-grade alone gave 325/325. This is the class of failure
LAYOUT.md describes, a leadership change on an overloaded 5-node Python cluster. The 30 s readiness timeout covers
the first election, but not a re-election after readiness, which aborts the in-flight write. Under heavy parallel
grading, a single Python e2e failure should be re-run before it is counted as a regression.
