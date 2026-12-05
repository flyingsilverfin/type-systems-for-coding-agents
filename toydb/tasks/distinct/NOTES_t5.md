# distinct — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get the unchanged `SPEC.md` + `SPEC_t2.md` and the tier-2 README; the tier-5 rules
reach them only through the code and its doc comments (`EXT5_DOCS.md`). There is **no `SPEC_t5.md`** (see "SPEC"
below).

References: `tiers/t5/refs/distinct/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference
patches, adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-5 scripts: `hidden_t5/sql/` (10) and `hidden_t5/cluster/` (1).
The refs' Rust `target/` was deleted afterwards. Per-site data: `sites_t5.json`.

## Headline: a thin tier-5 surface, two real sites, mirror images

As EXT5_DESIGN_NOTES §4 predicted, distinct has the thinnest tier-5 surface of the feature tasks. DISTINCT is a field
(on the SELECT statement, on the AST function call, a flag on plan aggregates) plus one plan node; no protocol,
storage, security or catalog layer has a rule about it beyond the keyword list and PostgreSQL's naming of aggregate
columns. Every other tier-5 layer either reuses a tier-4 site (the canonical text of F1/F2 for stored queries, D1/D2
for column types, E1 for the profile's estimate column) or handles the construct generically. Exactly two tier-5
places need a change:

* **W7, the PostgreSQL name of an unnamed DISTINCT aggregate: the function's name** (`count`, `sum`, ...;
  `pgwire/connection` doc: "a function or aggregate call by the function's name ... Constructs added later are named
  by what they are"). Rust `expression_name` matches `ast::Expression::Function(name, _)`; with the reference's
  three-field `Function(name, args, distinct)` the tier-4-only build **does not compile** (one E0023 at
  `pgwire/connection.rs:832`, in lib and lib test). The fix is one `_`; nothing about it needs judgment. Python
  `column_name` matches `ast.Expression.Function(name)`, a positional class pattern with fewer sub-patterns than
  fields, so it is **automatic** (correct without a change).
* **S1, the `toydb_keywords` row `DISTINCT`** (system-tables doc: "every reserved keyword, also those added later").
  Rust `Keyword::ALL` is a const array (`[Keyword; 106]`, doc `All keywords.`); a new variant compiles without it, so
  the row is **silently** missing and no existing test notices. Python: automatic (`for keyword in Keyword`). Its
  category (S2, `reserved`: no statement begins with DISTINCT, it names no type, is no literal and no operator word)
  is the default in both languages.

The test-maintenance consequence that between_in and case also have: three existing tier-5 golden scripts pin the
keyword set and count (`ext5/sys_language`, `ext5/sys_queries`, cluster `ext5/sys_cluster`), which SPEC.md allows
updating ("If the code base has a test that pins the exact number or set of reserved keywords, update it"). In
**Python** they fail as soon as the lexer has the keyword (S1 automatic): **existing tests**. In **Rust** they keep
passing until S1 is done.

So distinct is, like case, a mirror image: the site the Rust compiler flags (W7) is automatic in Python, and the site
Python gets for free (S1) is silent in Rust. Unlike case, the Rust-flagged site is not even loud in Python, so a
Python agent that ignores the tier-5 layers entirely loses nothing but the three pinned golden scripts, which the
regression suite shows it.

**Base observation (not a task site):** the Rust tier-5 base declares `Node::MaterializedView` and
`Node::SystemTable` alphabetically, so its derived bincode indexes of `NestedLoopJoin` ... `View` (6-16) differ from
the Python port's hand-written ones (Python keeps tier 4's indexes and appends `SystemTable` 15, `MaterializedView`
16, and its `MaterializedView` carries `query` where Rust's carries `columns`/`types`). Python's
`test_serialize_encoding` says its expected bytes are "produced by Rust", which is no longer true for those nodes. It
matters to no run (each language only talks to itself), and `Distinct` comes out as index 17 in both, but the
tier-5 build should know. The references follow each base: Rust `Distinct` stays last in the enum, Python serializes
it as 17.

## Step 1: porting the tier-4 patches

`patch -p3` on fresh `cp -a` copies; everything applied (many hunks with offsets, Rust `plan.rs` hunk 2 and
`planner.rs` hunk 2 and Python `executor.py` hunk 2, `plan.py` hunk 4, `test_planner.py` hunk 4 with fuzz 1, all
checked) except these, re-placed by hand with unchanged content:

* Rust `src/sql/parser/format.rs` hunk 4 (the round-trip unit-test case): tier 5 added two round-trip cases at the
  end of that `#[test_case]` list; placed after them.
* Rust `src/sql/planner/planner.rs` hunk 1 (`Direction` in the `plan` import): tier 5 added `use super::describe;`
  and other imports around it.
* Python `toydb/sql/execution/executor.py` hunk 1 (imports `Self`, `CloneIterator`, `Bucket`, `BTreeSet`): tier 5
  changed the import block (`TYPE_CHECKING`, the checks/policies/system imports).
* Python `toydb/sql/planner/plan.py` hunks 7 and 8 (Node serde): `Distinct` is variant **17** (tier 5 appended
  `SystemTable` 15 and `MaterializedView` 16), the bound of `invalid_variant` 18; `tests/sql/planner/test_planner.py`
  hunks 1 and 3 (imports; two roundtrip statements, after tier 5's `toydb_tables` one) and the expected encoding of
  `Plan.Select(Distinct(...))`, now `\x05\x11...` (was `\x05\x0f...`).
* Python `tests/sql/planner/test_estimate.py` hunk 2 (one assertion, after tier 5's system-table and
  materialized-view assertions) and `tests/sql/parser/test_lexer.py`: keyword count 106 → 107 (tier 5 added 19
  keywords; tier 4's hunk said 87 → 88).

This adapted state is the **tier-4-only** reference (saved as a patch before any tier-5 change and re-created from it
in scratch copies for step 3).

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (12 sql) + hidden_t3 sql (4) + hidden_t4 sql (6) and
hidden_t2..t4 cluster (3 + 1 + 1) = 27 scripts. With the tier-5 changes (below) both refs pass all 27 with a green
regression: Rust 1193/1193, Python 816/816. (The tier-4-only Rust ref doesn't build; the tier-4-only Python ref passes
all 27 but fails the three keyword-pinning `ext5` scripts, see step 3.)

## Step 3: the tier-4-only references on the tier-5 scripts

Graded on all 38 task scripts (27 earlier + 11 hidden_t5) before any tier-5 change:

| Script | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | **compile error**: 1 × E0023 "this pattern has 2 fields, but the corresponding tuple variant has 3 fields" at `src/pgwire/connection.rs:832:35` (`expression_name`'s `ast::Expression::Function(name, _)`); lib and lib-test targets | ok (compile and import) |
| regression (346 golden runs incl. the 66 ext5 scripts, unit tests) | not run (build failed) | **810/815: existing tests fail** — golden `ext5/sys_language` (the new row `'DISTINCT', 'reserved'`, `'reserved', 62`), `ext5/sys_queries` (107), cluster `ext5/sys_cluster` (`107, 'ANALYZE', 'WRITE'`), and the two unit tests that wrap the SQL and cluster golden runs (`tests.sql.test_mod.TestSQL.test_goldenscripts`, `tests.e2e.test_tests.Goldenscripts.test_goldenscripts`). The output is correct; the pinned expectations are outdated (SPEC.md allows updating them) |
| tier-1 (12), hidden_t2 (3), hidden_t3 (5), hidden_t4 (7) | 0/27 (build) | 27/27 pass |
| `sql/distinct_pg_names`, `cluster/distinct_pg_cluster` (W7) | FAIL (build) | pass (W7 automatic) |
| `sql/distinct_sys_keywords` (S1, S2) | FAIL (build) | pass (S1 automatic) |
| `sql/distinct_profile`, `_matviews`, `_policies`, `_checks`, `_backup`, `_pg_queries`, `_audit`, `_sys_tables` (automatic sites) | FAIL (build) | pass |

Summary: Rust tier-4-only — caught by the **compiler** (W7) and nothing else; once that one compile error is fixed
and nothing more (mutant M1 below), the regression is green (1191/1191) and only `distinct_sys_keywords` fails, with
**silently wrong output** (no `DISTINCT` row, `106, 106`, `'reserved', 61`). Python tier-4-only — **no runtime error,
no silently wrong output**: all 11 hidden_t5 scripts pass, and only the three **existing** keyword-pinning golden
scripts (plus their two aggregate unit tests) fail.

## Sites the change must touch

"Forced" = Rust compile error once the tier-4 reference's AST/plan changes exist; "loud" = Python run-time exception
at the first use; "silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say
how a **tier-4-only solution** (the tier-4 reference design ported to the tier-5 codebase, or any solution that
leaves the tier-5 layers alone) is caught at that site. "Existing test" = the tier-5 regression suite (unit tests and
the golden scripts of tiers 2-5, 346 runs). Sites 1-30 are those of `NOTES_t4.md` (tiers 1-4), unchanged in content
and done by the ported tier-4 patch; they are summarized here.

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1-7 | core | lexer, parser, AST, planner, plan (`Node::Distinct` last), optimizers, executor/aggregator | `parser/{lexer,parser,ast}.rs`, `planner/{planner,plan,optimizer}.rs`, `execution/{executor,aggregator}.rs` | the same `.py` modules; keyword-count unit test 106 → 107 | done (hunks re-placed, step 1) | done (count adapted, step 1) |
| 8 | t2 | serde of `Node.Distinct` and the aggregate flag | automatic (derives) | `plan.py` serde: index **17** at tier 5 | automatic | done (re-placed, step 1) |
| 9 | t2 | docs, plan unit tests | `docs/sql.md` | `test_planner.py` | done | done |
| 10-11 | t3 | AST rewrites: `distinct` through `transform_expressions`, the function flag through `Expression::transform` | `parser/ast.rs` | `planner/planner.py` (automatic), `parser/ast.py` | done | done |
| 12-13 | t3 | digest printer; JSON node and aggregate writers | `parser/digest.rs`, `sql/json.rs` | `execution/{digest,json}.py` | done | done |
| 14 | t3 | statistics, export/import, keyword quoting | – | – | automatic | automatic |
| 15-16 | t4 | formatter F1 (`SELECT DISTINCT`), F2 (`count(DISTINCT x)`): the canonical text, which tier 5 also stores for materialized views and writes to backups, `toydb_views`, `toydb_prepared` | `parser/format.rs` | `parser/format.py` | done | done |
| 17-22 | t4 | views, SHOW PREPARED, lint messages (via 15/16); statement traversal; prepared substitution | `parser/ast.rs` (`collect_expressions`) | automatic | done | done |
| 23-24 | t4 | describe D1 (`Distinct` node), D2 (DISTINCT aggregates): also tier 5's pgwire Describe and materialized-view column types | `planner/describe.rs` | `planner/describe.py` | done | done |
| 25-27 | t4 | estimate E1 (`Distinct` node), E2 (statistics through it), DISTINCT aggregates: E1 is also the estimate column of EXPLAIN (ANALYZE) | `planner/estimate.rs` | `planner/estimate.py` | done | done |
| 28-30 | t4 | lint operands; views above `Distinct`; change log, digests, JSON of tier-4 statements | `execution/lint.rs` | automatic | done | done |
| 31 | **t5** | **W7 pgwire name of an unnamed DISTINCT aggregate: the function's name**; as an operand `?column?` | `pgwire/connection.rs` `expression_name` (`Function(name, _)` → `Function(name, _, _)`) | `pgwire/connection.py` `column_name` (`Function(name)` matches) | **compiler** (E0023 at `connection.rs:832`); content trivial, not checked | automatic |
| 32 | **t5** | **S1 `toydb_keywords` row `DISTINCT`** | `parser/lexer.rs` `Keyword::ALL` (array length 106 → 107) | automatic (`for keyword in Keyword`) | **not at all: silent** (row missing; no existing test notices) | automatic; **existing tests** fail (site 33) |
| 33 | t5 | existing tests pinning the keywords (SPEC.md allows updating them): `ext5/sys_language` (row, `'reserved', 62`), `ext5/sys_queries` (107), `ext5/sys_cluster` (107) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/` | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/` | needed once 32 is done (they then fail) | needed at once (they fail) |
| 34 | t5 | S2 the category of `DISTINCT`: `reserved` | `execution/system.rs` `keyword_category` (`_ => "reserved"`) | `execution/system.py` (fallback `"reserved"`) | automatic | automatic |
| 35 | t5 | R2 profile: the `Distinct` node's line with the rows it produced, its input with all rows, every node run to completion (estimates by site 25) | `execution/executor.rs` (the tier-1 `Distinct` arm calls `self.execute_node`) | `execution/executor.py` (likewise) | automatic | automatic (silent if the arm called `node_rows`: mutant P-R2) |
| 36 | t5 | M2 materialized views of SELECT DISTINCT and DISTINCT aggregates: stored rows and text, REFRESH re-plans the text, DESCRIBE, `Distinct` above `MaterializedView`, EXPORT AS SQL, the CREATE VIEW checks | via 15, 16, 23, 24 | via 15, 16, 23, 24 | automatic | automatic |
| 37 | t5 | P policies: SELECT DISTINCT / DISTINCT aggregates read through the Scan, KeyLookup and IndexLookup arms and through views; a DISTINCT aggregate in a policy condition fails as in WHERE | generic | generic | automatic | automatic |
| 38 | t5 | C CHECK constraints: DISTINCT aggregates in conditions fail as in WHERE; `"distinct"` in conditions and names, `toydb_checks`, EXPORT AS SQL | generic (+ site 14's quoting) | generic | automatic | automatic |
| 39 | t5 | B backups: VIEW / MATVIEW records hold the stored text, TABLE / CHECK / ROW records the names; restore re-plans | via 14, 15, 16 | via 14, 15, 16 | automatic | automatic |
| 40 | t5 | W pgwire results: SELECT DISTINCT rows, column types (first non-NULL value), `*` items, EXPLAIN lines, errors, extended Describe / binary Execute / row limit | generic (+ 23, 24) | generic (+ 23, 24) | automatic | automatic |
| 41 | t5 | U/A privileges and audit: the accesses of a SELECT DISTINCT come from its FROM clause (SELECT privilege; on a view only), class READ, statement `select` | `execution/{privileges,audit}.rs` (`Select { from, .. }`) | attribute reads | automatic | automatic |
| 42 | t5 | S system tables: SELECT DISTINCT / DISTINCT aggregates over them (`Distinct` above `SystemTable`), `toydb_views` and `toydb_prepared` text | generic (+ 15, 16) | generic (+ 15, 16) | automatic | automatic |
| – | t5 | `toydb_functions` (no new function), checks/policies/matviews dependency rules, COPY, change log | – | – | no site | no site |

Summary for a tier-4-only solution: **Rust — one site caught by the compiler (31, trivial content), one silent (32),
no existing test fails. Python — nothing to catch: 31 and 32 are automatic, and three existing golden scripts fail
because 32 is automatic.** Every other tier-5 layer is automatic in both languages.

### Mutants (graded on all 38 task scripts, or the 11 hidden_t5 scripts)

| Mutant | Site | Scripts | Regression | How |
|---|---|---|---|---|
| Rust M1: tier-4-only + the W7 pattern (`Function(name, _, _)`), i.e. the compile error fixed and nothing else | 32, 33 | **37/38**: fails only `distinct_sys_keywords` | 1191/1191 | compiles, no warning, silent |
| Python P-R2: the ref with the `Distinct` executor arm calling `node_rows` instead of `execute_node` | 35 | **10/11** hidden_t5: fails only `distinct_profile` | 816/816 | silent (the counts shift; `zip` stops at the shortest) |

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site. S1 and S2 can only be observed through the same rows, and S2 is automatic, so they share
`distinct_sys_keywords`; W7 has a SQL and a cluster script. The eight scripts for the automatic sites (35-42) pass on
the Python tier-4-only ref and fail on the tier-5 base (parse errors), so they measure whether an agent's own design
breaks something the reference design gets for free. Only the two W7 scripts send unnamed DISTINCT aggregates over
pg (the others alias them), only `distinct_sys_keywords` reads `toydb_keywords`, and only `distinct_profile` uses
EXPLAIN (ANALYZE).

| Script | Site | Probes |
|---|---|---|
| `sql/distinct_sys_keywords` | S1, S2 (32, 34) | the `DISTINCT` row (`[header]`, `reserved`); `count(*)` and `count(DISTINCT word)` 107 with min/max; the counts per category (`reserved` 62); the neighbouring words `DESC` ... `DROP`; no lower-case words; SELECT DISTINCT over the categories (first-occurrence order, with ORDER BY) |
| `sql/distinct_pg_names` | W7 (31) | all five DISTINCT aggregates next to `count(v)`; any letter case, parenthesized, GROUP BY, an alias; as an operand (`+`, unary `-`, `>`) and as the argument of `sqrt`; in a SELECT DISTINCT and its ORDER BY; PREPARE/EXECUTE (names from the prepared select list); Parse + Describe of a statement and a portal with `$1`, Bind, Execute |
| `cluster/distinct_pg_cluster` | W7 (31) | 3 nodes: a non-superuser pg connection (MD5 login) on node 1; Parse/Describe/Bind/Execute of a SELECT DISTINCT GROUP BY with DISTINCT aggregates on node 2; HAVING and an operand on node 3 after a write through a client |
| `sql/distinct_profile` | R2 (35) | EXPLAIN (ANALYZE) of SELECT DISTINCT at the top, under Order/Limit (all distinct rows below the LIMIT), under Limit/Offset, over KeyLookup, a filtered Scan, an Aggregate and a HashJoin, inside a view; DISTINCT aggregates (no node of their own, with and without GROUP BY); a division by zero below a LIMIT that the profile reaches (every node runs to completion); the ORDER BY error (the plain query `SELECT DISTINCT 10 / (id - 4) AS q FROM t LIMIT 1`, which succeeds only with a streaming `Distinct`, was removed by the pre-run audit, `tiers/t5/PRERUN_AUDIT.md`) |
| `sql/distinct_matviews` | M2 (36) | `[json]` CREATE and REFRESH counts; stored rows of SELECT DISTINCT and of DISTINCT aggregates with a column list, stale until REFRESH; `toydb_matviews`; DESCRIBE (`count` not nullable); `[plan]` Distinct above MaterializedView; DISTINCT aggregates and a SELECT DISTINCT join over the stored rows; a materialized view over a SELECT DISTINCT view; the ORDER BY error and `column 2 of view bad has no name`; EXPORT AS SQL in dependency order |
| `sql/distinct_policies` | P (37) | a policy user's SELECT DISTINCT and DISTINCT aggregates through a scan, an index lookup and a key lookup; a user without applicable policy (no rows, `0, 0`) and the owner; a SELECT DISTINCT view read by two policy users and the owner; DISTINCT aggregates, `sqrt(DISTINCT ...)` and a parse error in policy conditions; `toydb_policies` |
| `sql/distinct_checks` | C (38) | DISTINCT aggregates in table and column CHECKs (`unknown function count with 1 arguments`), `sqrt(DISTINCT n)`, the parse errors (`DISTINCT n`, `CONSTRAINT distinct`); a table and column `"distinct"` with column, table and `"Distinct"` constraints: violations by name and key on INSERT and UPDATE, SELECT DISTINCT over it; `toydb_checks`, EXPORT AS SQL (quoted names) |
| `sql/distinct_backup` | B (39) | `backup-list` and `backup-verify` of the `"distinct"` table (TABLE, CHECK, ROWs), a DISTINCT-aggregate materialized view and a SELECT DISTINCT view (MATVIEW before VIEW by name, stored text); restore into an empty database (DISTINCT kept by both queries, the CHECK enforced, `schema`); `backup-diff` of the restored database (nothing) and after an insert and REFRESH (one ROW) |
| `sql/distinct_pg_queries` | W (40) | simple queries of SELECT DISTINCT (NULL rows, types from the first non-NULL value, `*` with an alias, a column without values as `text`); a multi-statement query ended by the ORDER BY error; EXPLAIN over pg (Distinct under Order); Parse with an `int4` parameter, Describe, Bind with binary results, Execute with `max_rows=1` twice (PortalSuspended) and the rest; parse and `sqrt(DISTINCT ...)` errors as ErrorResponse |
| `sql/distinct_audit` | U/A (41) | a user with SELECT on a SELECT DISTINCT view only: denied on the table (also before the ORDER BY error), allowed through the view (SELECT DISTINCT and DISTINCT aggregates over it), `table nosuch does not exist`, the ORDER BY error on its own table, a parse error (not recorded), DESCRIBE; the whole SHOW AUDIT; SELECT DISTINCT and DISTINCT aggregates over `toydb_audit` |
| `sql/distinct_sys_tables` | S (42) | SELECT DISTINCT over `toydb_columns`, `toydb_grants`; DISTINCT aggregates per table and over all grants; `[plan]` Distinct above SystemTable, with an alias under ORDER BY; `toydb_views` and `toydb_prepared` text of SELECT DISTINCT and DISTINCT aggregates |

`[plan]` is used only for plans whose `Distinct` position SPEC_t2 defines (ORDER BY only by result names, plan not
`Nothing`); the EXPLAIN (ANALYZE) and pg EXPLAIN plans are of the same kind. The estimate column of EXPLAIN (ANALYZE)
includes the `Distinct` node, whose estimate POSTRUN_AMENDMENTS 4 found underdetermined (its input's estimate, or the
input's rows capped by the product of its columns' groups as for an Aggregate). Every `Distinct` in
`distinct_profile` has an input no larger than that product (ANALYZEd 7-row table; expression columns count 10
groups), so both readings give the same numbers. Rows whose order could depend on the design are in key/scan order of
single-table queries, in group order with ORDER BY, or in first-occurrence order that SPEC.md defines.

Expected outputs were derived by hand from SPEC.md, SPEC_t2.md and the tier-5 code docs (EXT5_SPEC for
cross-checking) before any run; plan shapes, estimates and display formats of the same statements without DISTINCT
were taken from a scratch copy of the Python tier-5 base. The backup checksum (`70d1f5b7`) was computed with a scratch
encoder written from EXT5_SPEC 7.1 (it reproduces `bk_basics`' `f4f47c67` and `bk_catalog`'s `ac448b23`), not with an
implementation. Before the first run I fixed one count of my own in `distinct_matviews` (three distinct non-NULL
groups, not four) and in `distinct_audit` (ten distinct `objects` values, not eight). On the first run every line
matched in both languages except one mistake of mine in `distinct_checks`: the value display escapes `"` inside
strings (`'\"distinct\" != \'\''`), base behaviour. Nothing was regenerated.

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (12) | hidden_t2 (3) | hidden_t3 (5) | hidden_t4 (7) | hidden_t5 (11) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 12/12 | 3/3 | 5/5 | 7/7 | 11/11 | 1193/1193 (1181 + 10 tier-1..4 unit cases + `names::distinct` + the `keyword_category` `distinct` case) |
| ref Python | 12/12 | 3/3 | 5/5 | 7/7 | 11/11 | 816/816 (815 + `test_column_names_distinct`; the other new cases are sub-tests or assertions in existing tests) |
| tier-4-only Rust | build fails (1 × E0023 in `pgwire/connection.rs`) | | | | 0/11 | – |
| tier-4-only Python | 12/12 | 3/3 | 5/5 | 7/7 | **11/11** | 810/815 (existing `ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster` + their 2 aggregate unit tests) |
| base Rust (copy of `tiers/t5/rust`) | – | – | – | – | 0/11 | 1181/1181 |
| base Python (copy of `tiers/t5/python`) | – | – | – | – | 0/11 | 815/815 |
| Rust M1 (tier-4-only + the W7 pattern) | 12/12 | 3/3 | 5/5 | 7/7 | **10/11**: fails `distinct_sys_keywords` (S1 silent) | 1191/1191 |
| Python P-R2 (ref, `Distinct` arm bypasses `execute_node`) | | | | | **10/11**: fails `distinct_profile` | 816/816 |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t5.md`. Everything the tier-5 scripts test follows from SPEC.md (the semantics, the ORDER BY rule and its
error, "a DISTINCT aggregate otherwise behaves exactly like" the plain one, "aggregate where aggregates aren't allowed"
errors, the reserved keyword and the sentence allowing tests that pin the keyword set to be updated), SPEC_t2.md (the
plan display and the position of the `Distinct` node), and the tier-5 code docs: `pgwire/connection` ("a function or
aggregate call by the function's name ... every other expression `?column?`. Constructs added later are named by what
they are. In a simple query, a column's type is that of its first non-NULL value (text if none)"; Describe "as
DESCRIBE describes the statement"), `execution/system` (`toydb_keywords`: "every reserved keyword, also those added
later", the category rule), `execution/profile` ("every node, also one added later, has the rows it produced"), and
the checks, policies, matviews, backup, privileges and audit docs for the automatic sites. The existing
`ext5/pgwire/pg_types` script shows the naming rule in action (`count(*)` → `count`, `(max(f))` → `max`). A hint would
point the agent at exactly what the experiment measures.

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust: `expression_name` in `pgwire/connection.rs` matches `ast::Expression::Function(name, _, _)` (1 application
  line); one `names` test case (`count`, `?column?` for an operand, `max` parenthesized, in a SELECT DISTINCT);
  `Keyword::ALL` gets `Distinct` (alphabetical, after `Describe`) and length 107 (2 / 1 application lines); one
  `keyword_category` unit case (`Distinct` → `reserved`).
* Python: no application change. `test_column_names_distinct` in `tests/pgwire/test_connection.py`; one case in
  `test_system.py`'s category test.
* Both: `ext5/sys_language` (the row, `'reserved', 62`), `ext5/sys_queries` and `ext5/sys_cluster` (106 → 107),
  byte-identical in the two workspaces.
* Docs: no change (the module docs already state the rules for function calls and keywords added later).

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet/Haiku). This session
had no subagent tool (no `Agent`/`Task` tool was offered), so nothing was delegated; everything above was done
directly. The mechanical part was tiny (3 application lines in Rust, none in Python, a dozen test lines and 8 golden
lines); the bulk of the work was site analysis, script design, expected outputs and grading.

## Pre-run audit (`tiers/t5/PRERUN_AUDIT.md`)

One amendment, before any agent run: `sql/distinct_profile` lost the plain query `> SELECT DISTINCT 10 / (id - 4) AS
q FROM t LIMIT 1` and its expected `-3` (class B: it passes only if the `Distinct` executor node streams its input;
SPEC.md and SPEC_t2.md don't say whether SELECT DISTINCT under a LIMIT stops early, and a `Distinct` that collects its
input first is a reasonable implementation that fails with `can't divide by zero`). The `EXPLAIN (ANALYZE)` of the same
statement, which fails in every implementation because every node runs to completion, is kept; the comment above it
was reworded. Original: `tiers/t5/prerun_audit_backup/distinct/hidden_t5/sql/distinct_profile`. The site table and
`sites_t5.json` are unchanged (the script still tests R2 only).
