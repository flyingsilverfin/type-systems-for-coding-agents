# between_in — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get the unchanged `SPEC.md` and the tier-2 README; the tier-5 rules reach them only
through the code and its doc comments (`EXT5_DOCS.md`). There is **no `SPEC_t5.md`** (see "SPEC" below).

References: `tiers/t5/refs/between_in/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference
patches, adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-5 scripts: `hidden_t5/sql/` (8) and `hidden_t5/cluster/` (1).
The refs' Rust `target/` was deleted afterwards.

## Headline

between_in stays the small control at tier 5. BETWEEN/IN are lowered to the tier-1 expansion before planning and are
written as tier-4 canonical text wherever a tier-5 layer stores an expression (CHECK constraints, policies,
materialized views, backups), so every tier-5 layer that handles expressions is **automatic**. The only tier-5 sites
are two entries of the language catalog `toydb_keywords` (system tables, EXT5_SPEC 8.4):

* **S1, the keyword rows `BETWEEN` and `IN`.** Rust: `Keyword::ALL` in `parser/lexer.rs` is a const array
  (`[Keyword; 106]`, doc `All keywords.`); a new `Keyword` variant compiles without it, so the rows are **silently**
  missing (count 106, joins on the word find nothing). Python: automatic (`for keyword in Keyword`).
* **S2, their category `operator`** (words of operators at a level of the precedence table; SPEC.md puts BETWEEN/IN
  at the level of `=`). Rust `execution/system.rs` `keyword_category` ends in `_ => "reserved"`; Python
  `execution/system.py` `keyword_category` falls back to `"reserved"` after the `OPERATOR_KEYWORDS` frozenset.
  **Silent in both**: the rows say `reserved`.

And one test-maintenance consequence that differs between the languages: three existing tier-5 golden scripts pin
the keyword set and count (`ext5/sys_language` lists every keyword with its category and counts per category,
`ext5/sys_queries` and the cluster script `ext5/sys_cluster` count 106 keywords). SPEC.md allows exactly this change
("If the code base has a test that pins the exact number or set of reserved keywords, update it"). In **Python** they
fail as soon as the lexer has the two keywords (S1 is automatic, so the rows appear, as `reserved`): an **existing
test** points the agent at `toydb_keywords` — but regenerating its expectation without thinking bakes the wrong
category (S2) into it. In **Rust** they keep passing until S1 is done (nothing points anywhere).

So at tier 5 between_in has no forced site in Rust, and the Rust agent gets *less* help than the Python agent: the
Rust tier-4-only solution is green everywhere (1204/1204), the Python one fails three existing scripts.

## Step 1: porting the tier-4 patches

`patch -p1` on fresh `cp -a` copies; everything applied (several hunks with offsets, Rust `lexer.rs` hunks 1, 3, 5, 7
with fuzz, all landing correctly; the tier-4 `#[derive(Clone)]` on `Lexer` applied to tier 5's struct with its new
`input` field) except:

* Rust `src/sql/parser/format.rs` hunks 2 and 3 (unit-test cases only): tier 5 added test cases at the end of both
  `#[test_case]` lists; re-placed after them.
* Python `tests/sql/parser/test_lexer.py`: keyword count 106 → 108 (tier 5 added 19 keywords).
* Python `toydb/sql/planner/planner.py` hunk 2 (the new `Planner.lower`): context changed because tier 5's
  `transform_expressions` handles CHECK conditions in `CreateTable`; re-placed after `transform_expressions`.
* Python `tests/sql/parser/test_parser.py`: applied, but one tier-4 expectation (the `DEFAULT 1 IN (2) NOT NULL`
  CREATE TABLE) failed at run time: tier 5's AST debug form has `checks: []` on every `Column` and on `CreateTable`;
  the expectation was adapted.

This adapted state is the **tier-4-only** reference (graded in step 3, before any tier-5 change).

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (14 sql) + hidden_t3 sql (5) + hidden_t4 sql (5) and
hidden_t2..t4 cluster (3 + 1 + 1): both tier-4-only refs pass all 29. Regression: Rust 1204/1204; Python 812/818
(the three keyword-pinning `ext5` scripts, their two aggregate unit tests, and the `test_parser` expectation of step
1, fixed then). After the tier-5 changes (below) both refs pass all 29 earlier scripts with a green regression.

## Step 3: the tier-4-only references on the tier-5 scripts

Graded on the 9 hidden_t5 scripts before any tier-5 change:

| Script | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | ok | ok |
| regression (existing tests: 346 golden runs incl. the 66 ext5 scripts, unit tests) | **1204/1204 pass** | **813/818**: existing tests fail — golden `ext5/sys_language` (rows `'BETWEEN', 'reserved'`, `'IN', 'reserved'`; `'reserved', 63`), `ext5/sys_queries` (108), cluster `ext5/sys_cluster` (108), and the two unit tests that wrap the SQL and cluster golden runs |
| `sql/between_in_sys_keywords` (S1) | **FAIL, silently wrong output**: no `BETWEEN`/`IN` rows, `106, 'ANALYZE', 'WRITE'`, the LEFT JOIN gives `NULL` for both words, the JOIN count is 0 | pass |
| `sql/between_in_sys_categories` (S2) | **FAIL, silently wrong output**: rows missing (S1), `'operator', 5`, JSON `"rows":[]` | **FAIL, silently wrong output**: `'BETWEEN', 'reserved'`, `'IN', 'reserved'`, `'operator', 5`, `'reserved', 63`, the join lists the 61 other reserved words |
| `sql/between_in_pg_columns`, `sql/between_in_checks`, `sql/between_in_policies`, `sql/between_in_matviews`, `sql/between_in_backup`, `sql/between_in_lint_conditions`, `cluster/between_in_t5_cluster` (automatic sites) | pass | pass |

No compile error, no runtime error, no crash anywhere: every tier-5 failure of a tier-4-only solution is silently
wrong output (plus, in Python only, the three existing scripts that pin the keyword set).

## Sites the change must touch

"Forced" = Rust compile error once the four `ast::Operator` variants exist; "loud" = Python run-time exception at the
first use; "silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-4-only solution** (the tier-4 reference design ported to the tier-5 codebase) is caught at that site.

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | lexer: keywords BETWEEN, IN | `parser/lexer.rs` | `parser/lexer.py`; keyword-count unit test 106 → 108 | done | done |
| 2 | core | parser: `[NOT] BETWEEN`/`[NOT] IN` at the level of `=`, bounds, lists, errors, `NOT` after a column DEFAULT | `parser/parser.rs` | `parser/parser.py` | done | done |
| 3 | core / t3 | AST: 4 operators + `walk`/`collect`/`transform` | `parser/ast.rs` | `parser/ast.py` | done | done |
| 4 | core / t3 | lowering to the expansion before planning (also for CHECK conditions: tier 5's `transform_expressions` covers them); standalone `build_expression` arm | `ast.rs` `desugar`, `planner.rs` | `planner.py` `lower`, `desugar_expression`, `build_expression` | done | done (hunk re-placed, step 1) |
| 5 | t2 | Raft, server, client | – | – | automatic | automatic |
| 6 | t2 | docs | `docs/sql.md` | none | done | n/a |
| 7 | t3 | digest printer | `parser/digest.rs` `expression` | `execution/digest.py` `format_expr` | done | done |
| 8 | t3 + t4 | operator precedence, shared by digest and formatter | `digest.rs` `precedence` | `parser/format.py` `precedence` | done | done |
| 9 | t3 | JSON, statistics, export/import | – | – | automatic | automatic |
| 10 | t4 | formatter printer (canonical text; tier 5 stores it for checks, policies, materialized views and writes it to backups) | `parser/format.rs` `expression` | `parser/format.py` `format_expr` | done | done |
| 11 | t4 | views, prepared statements, change log, describe, estimate, digests of tier-4 statements | via 3, 4, 7, 10 | via 3, 4, 7, 10 | automatic | automatic |
| 12 | t4 | lint traversal | `execution/lint.rs` `operands` | `execution/lint.py` `operands` | done | done |
| 13 | t4 | lint rules through the expansion | `lint.rs` `Linter::operator` → `comparisons` | `lint.py` `comparisons` | done | done |
| 14 | **t5** | **S1 `toydb_keywords` rows `BETWEEN`, `IN`** | `parser/lexer.rs` `Keyword::ALL` (array length 106 → 108) | automatic (`for keyword in Keyword`) | **not at all: silent** (rows missing; no existing test notices) | automatic; **existing tests** fail: `ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster` (they pin the set/count, site 16) |
| 15 | **t5** | **S2 category `operator`** (operator words at a level of the precedence table) | `execution/system.rs` `keyword_category` (`_ => "reserved"`) | `execution/system.py` `OPERATOR_KEYWORDS` (fallback `"reserved"`) | **not at all: silent** | **not at all: silent** (the failing `ext5/sys_language` shows the two rows as `reserved`; regenerating it keeps the bug) |
| 16 | t5 | existing tests pinning the keywords (SPEC.md allows updating them): `ext5/sys_language` (rows, category counts, operator list), `ext5/sys_queries` (108), `ext5/sys_cluster` (108) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/` | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/` | needed once 14 is done (they then fail) | needed at once (they fail) |
| 17 | t5 | W7 pgwire column name of an unnamed BETWEEN/IN column: `?column?` (an operator); type `bool` from the first non-NULL value; Describe types via tier-4 DESCRIBE | `pgwire/connection.rs` `expression_name` (`Operator(_)` arm) | `pgwire/connection.py` `column_name` (`Operator()` case) | automatic | automatic |
| 18 | t5 | C checks: condition stored as canonical text (10), planned again on every write (4), evaluated like the expansion; EXPORT AS SQL | via 4, 10 | via 4, 10 | automatic | automatic |
| 19 | t5 | P policies: USING / WITH CHECK as canonical text, evaluated like the expansion | via 4, 10 | via 4, 10 | automatic | automatic |
| 20 | t5 | M materialized views: stored query text, REFRESH, DESCRIBE | via 4, 10, 11 | via 4, 10, 11 | automatic | automatic |
| 21 | t5 | B backups: CHECK / VIEW / MATVIEW / POLICY records as stored text; restore re-plans them | via 10 | via 10 | automatic | automatic |
| 22 | t5 | LINT of CHECK and policy conditions (expression rules, BETWEEN/IN through the expansion; no type mismatches) | via 12, 13 | via 12, 13 | automatic | automatic |
| 23 | t5 | users, audit, profile | – (accesses come from FROM; no rule concerns expressions; plan display of the expansion not defined by SPEC.md) | – | no site | no site |

Summary for a tier-4-only solution: **Rust — nothing caught by the compiler or by an existing test; both tier-5 sites
silent. Python — S1 automatic, S2 silent; three existing golden scripts fail (because S1 is automatic), pointing at
the table whose category is wrong.** Neither site has a semantic subtlety: the content is a list entry and a category
read off the precedence table (tier 5's "mechanical" rules); the difficulty is entirely *finding* `Keyword::ALL` and
`keyword_category` in the system-tables module.

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site. S1 and S2 can only be observed through the same rows, so the S2 script also fails in Rust
when S1 is missed (a Rust solution with S2 but without S1 fails both; read the S2 result as "reached" only when the S1
script passes). The other seven scripts exercise the automatic sites (17-22): they pass on both tier-4-only refs and
fail on the tier-5 base (parse errors), so they measure whether an agent's own design breaks something the reference
design gets for free.

| Script | Site | Probes |
|---|---|---|
| `sql/between_in_sys_keywords` | S1 (14) | rows `BETWEEN`/`IN` among neighbours (IN list incl. a lower-case word and a non-keyword), a BETWEEN range of words, `count(*)` 108 with min/max, `LIKE 'I%'` descending, LEFT JOIN / JOIN of a table of words (`INBOX`, `PIN`, `BETWEEN_` are not keywords), a view over the table; no `category` column |
| `sql/between_in_sys_categories` | S2 (15) | categories of BETWEEN/IN next to AND/IS/LIKE/NOT and a reserved and a statement keyword; the operator list (7 words); the counts per category (`operator` 7, `reserved` 61); a view with a computed `category = 'operator'` column; a self-join on the category; `[json]` |
| `sql/between_in_pg_columns` | W7 (17) | simple query with four unnamed / aliased BETWEEN/IN columns (`?column?`, `bool(16,1)`, `t`/`f`/NULL), a parenthesized one, all-NULL columns (`text`), aggregates around and over BETWEEN/IN (`count`, `max`), `IN (1) = TRUE`; extended protocol with `$n` in IN and BETWEEN (ParameterDescription, Describe row types, Bind/Execute); `;` inside an IN list's string; errors (`can't compare`, empty list) |
| `sql/between_in_checks` | C (18) | column and table CHECKs with all four forms (generated and explicit names), NULL satisfying, each violation, a list element that is a column, `toydb_checks` text, EXPORT AS SQL, UPDATE row order, 3VL with NULL in lists and bounds, evaluation errors at write time (no short-circuit, division by zero), planning errors at CREATE TABLE, empty list |
| `sql/between_in_policies` | P (19) | USING with BETWEEN and WITH CHECK with IN for one user, NOT IN for another, NULL hiding rows / failing checks, reads through key lookups, UPDATE/DELETE of visible rows only, write violations, `toydb_policies` text, a policy whose comparison fails (`can't compare 'alice' and 1`), a policy that is always NULL, a policy for every user |
| `sql/between_in_matviews` | M (20) | select list and WHERE with BETWEEN/IN, stored rows (3VL), `toydb_matviews` text and dependencies, DESCRIBE (types and nullability of the expansion), stale rows until `[json]` REFRESH, BETWEEN/IN over its columns, a materialized view of it with ORDER BY, the "column 2 of view m2 has no name" error for an unnamed BETWEEN/IN column, an execution error at CREATE |
| `sql/between_in_backup` | B (21) | `backup-list` (TABLE with the evaluated DEFAULT, CHECK, ROWs, VIEW, MATVIEW, POLICY as stored text; checksum), `backup-verify`, restore into an empty database (view, materialized view rows, checks enforced, policy applied to a new user), `backup-diff` after changes |
| `sql/between_in_lint_conditions` | LINT (22) | `null_comparison` through the expansion in a DEFAULT, a column CHECK and table CHECKs, `division_by_zero` in a bound, no `type_mismatch` (unresolved columns), no `constant_condition`; the same in CREATE POLICY USING / WITH CHECK, vs. a SELECT where `type_mismatch` applies; the statements then execute and store their text |
| `cluster/between_in_t5_cluster` | C, P, W7, M, B across nodes (17-21) | a CHECK and a policy created on one client enforced through the others; a PostgreSQL connection as the policy's user (`?column?` bool column, a WITH CHECK violation, a permitted insert); a materialized view refreshed through another client; a backup through one client restored through another after DROP USER; `toydb_checks`/`toydb_policies`/`toydb_matviews` texts |

No `[plan]`, EXPLAIN (ANALYZE) or ESTIMATE (plan displays of the expansion are not defined by SPEC.md, as in tiers
1-4). Rows whose order could depend on the design are in key/scan order of single-table queries or have ORDER BY.

Expected outputs were derived by hand from SPEC.md and the tier-5 code docs (EXT5_SPEC for cross-checking) before
any run; the backup checksum was computed with a scratch encoder written from EXT5_SPEC 7.1 (checked against
`bk_basics`' checksum `f4f47c67`), not with an implementation. On the first runs every line matched in both
languages except one: an `ok` line I had written for an empty LINT result in the middle of a block (the runner prints
`ok` only for a block without any output); removed before the tier-4-only grading of step 3 was final (the Rust
tier-4-only run was repeated for that script: pass). Nothing was regenerated.

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (14) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (6) | hidden_t5 (9) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 14/14 | 3/3 | 6/6 | 6/6 | 9/9 | 1206/1206 (1181 + 23 tier-1..4 unit cases + 2 `keyword_category` cases) |
| ref Python | 14/14 | 3/3 | 6/6 | 6/6 | 9/9 | 818/818 (815 + `test_peek_second`, `test_desugar`, `test_expansions`) |
| tier-4-only Rust | 14/14 | 3/3 | 6/6 | 6/6 | **7/9** (S1, S2: silent) | 1204/1204 |
| tier-4-only Python | 14/14 | 3/3 | 6/6 | 6/6 | **8/9** (S2: silent) | 813/818 (existing `ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster`) |
| base Rust (copy of `tiers/t5/rust`) | – | – | – | – | 0/9 | 1181/1181 |
| base Python (copy of `tiers/t5/python`) | – | – | – | – | 0/9 | 815/815 |
| Rust mutant: ref without the `keyword_category` arm (S2 missed) | | | | | 8/9: fails only `between_in_sys_categories` | 1203/1206 (`ext5/sys_language` + the ref's 2 new unit cases) |

Both references pass the same expected files, i.e. produce byte-identical output. (The Python S1-done / S2-missed case
is the Python tier-4-only row: `sys_keywords` passes, `sys_categories` fails.)

## SPEC

No `SPEC_t5.md`. Everything the tier-5 scripts test follows from SPEC.md (precedence level of BETWEEN/IN, semantics
of the expansion, errors, "a result column computed by BETWEEN or IN has no name", the sentence allowing tests that
pin the keyword set to be updated) and the tier-5 code docs: `execution/system.rs`/`system.py` module doc
(`toydb_keywords`: "every reserved keyword, also those added later ... `operator` (it is a word of an operator of the
precedence table, levels 1 to 10 — ... — or of an operator added later at one of those levels)"), the precedence
function's doc (levels 1-11; `=` at 4), `pgwire/connection` ("every other expression `?column?`. Constructs added
later are named ..."), and the checks, policies, matviews, backup and lint module docs for the automatic sites. A
hint would point the agent at exactly what the experiment measures.

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust: `Keyword::ALL` gets `Between` and `In` (alphabetical, as the array is) and length 108; `keyword_category`'s
  operator arm becomes `And | Or | Not | Like | Is | Between | In`; two `keyword_category` unit cases.
* Python: `OPERATOR_KEYWORDS` gets `Keyword.Between`, `Keyword.In`; two cases in `test_system.py`'s category test.
* Both: `ext5/sys_language` (two rows, `'operator', 7`, the operator list), `ext5/sys_queries` and `ext5/sys_cluster`
  (106 → 108), byte-identical in the two workspaces.
* Docs: no change (the module docs already state the rule for keywords added later).

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet/Haiku). This session
had no subagent tool (no `Agent`/`Task` tool was available, and a tool search found none), so nothing was delegated;
everything above was done directly. The mechanical part was small (4 application lines and 9 test lines per
language); the bulk of the work was script design, expected outputs and grading, which the rule keeps for the main
agent anyway.
