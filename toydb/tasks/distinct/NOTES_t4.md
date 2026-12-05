# distinct — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` + `SPEC_t2.md` plus the
extensions' user documentation; there is **no `SPEC_t4.md`** (see "SPEC" below).

References: `tiers/t4/refs/distinct/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference
patches, adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-4 scripts: `hidden_t4/sql/` (6) and `hidden_t4/cluster/` (1).

## Headline: Rust names every tier-4 site; Python is silent where it matters most

DISTINCT is still a **field** (on the SELECT statement and on the AST function call, a flag on every plan
`Aggregate`) plus one new plan **node**, `Distinct`. The tier-4 base consumes these in the formatter (SELECT, function
calls), the AST's statement traversal, describe (node columns, aggregate types and nullability), estimate (node
estimate, column statistics) and lint (SELECT, operands).

* **Rust**: the tier-3-only solution **does not compile**: 19 errors (E0004, E0023, E0027) at every tier-4 site,
  each naming its function. As at tier 3, the compiler forces the agent to *touch* each site but checks none of the
  contents: `distinct: _` in the formatter, `Function(name, args, _)`, `Node::Distinct { .. } => Ok(None)` in
  `column_statistics` or `=> None` in describe all compile and are silently wrong (mutants R-F1, R-F2, R-E2, R-D1
  below; only the hidden tier-4 scripts catch them). This is the one task of the six where no tier-4 site is
  invisible to the Rust compiler (EXT4_DESIGN_NOTES §5).
* **Python**: the tier-3-only solution compiles, imports, passes the **whole tier-4 regression suite (551/551)** and
  all 20 tier-1..3 task scripts. The two formatter sites are **silent**: `format_select` reads the attributes it
  knows and `case Function(name, args)` still matches a three-field `Function`, so DISTINCT is dropped from FORMAT,
  from the stored text of every view (a `SELECT DISTINCT` view then **returns duplicates**, a `COUNT(DISTINCT x)`
  view plain counts), from SHOW VIEWS, EXPORT AS SQL, SHOW PREPARED, lint messages and the change log's
  `create_view` data. The describe and estimate sites are **loud** (`case _: panic`) at the first DESCRIBE /
  ESTIMATE of a plan with a `Distinct` node — but views never reach them, because the dropped DISTINCT removes the
  node from the view's plan. The other Rust sites (statement traversal, lint, DISTINCT aggregate types) are
  automatic in Python (attribute reads, class patterns, `dataclasses.replace`).

So the type system again says *where*: every site is a compile error in Rust. In Python the most consequential site
(the formatter, whose text *is* the view definition) is silent and turns into wrong query results, which only the
hidden scripts catch.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`. Hunks that applied with fuzz (Rust `ast.rs` 3 hunks fuzz 1–2, `plan.rs` 1 hunk fuzz 1,
`planner.rs` 1 hunk fuzz 1; Python `ast.py` fuzz 2, `parser.py` 2 hunks fuzz 1–2, `plan.py` fuzz 1, `planner.py`
2 hunks fuzz 1–2) were inspected and are correct. The rejected hunks were re-placed by hand with the same content:

* Rust `src/sql/parser/ast.rs`, 3 of 7: tier 4 turned `Statement::desugar` into a call of the new
  `Statement::transform_expressions` (also used by prepared-statement substitution), so the hunk that carries
  `distinct` through the SELECT rewrite now lands in `transform_expressions`; this is the tier-3 site (EXT4_DESIGN_NOTES
  per-site table). The `Direction` derive and the `Expression::transform` hunk: tier 4 added `Clone` /
  `Self::Parameter(_)` to the context.
* Rust `src/sql/parser/digest.rs`, 2 of 4 (printer and `precedence`, now `pub(super)` and shared with the formatter):
  `Expression::Parameter` added to the context.
* Rust `src/sql/parser/lexer.rs`, all 3 (keyword enum, `try_from`, `Display`): `Distinct` goes after tier 4's
  `Describe`.
* Rust `src/sql/parser/parser.rs`, 1 of 4: tier 4's `parse_select_clause` *expects* SELECT (CREATE VIEW parses its
  query with it) instead of returning an empty list; the `(bool, Vec<...>)` return and the `DISTINCT` check are
  unchanged.
* Rust `src/sql/planner/plan.rs`, 1 of 7: `Node::Distinct` is declared last to keep the wire encoding of the other
  variants, i.e. now after tier 4's `Node::View`.
* Rust `src/sql/planner/planner.rs`, 3 of 10 (import, `build_aggregate_function`/`is_aggregate_function`,
  `build_expression`): tier 4 made `is_aggregate_function` `pub` (lint uses it), added the `Parameter` arm and changed
  the imports.
* Python `toydb/sql/planner/plan.py`, 2 of 14 (serde): `Distinct` is variant **15** (tier 4's `View` is 14), the
  bound of `invalid_variant` 16; `tests/sql/planner/test_planner.py`, all 4 hunks (the expected encoding of
  `Plan.Select(Distinct(...))` is `\x05\x0f...`, was `\x05\x0e...`).
* Python `toydb/sql/execution/digest.py` (1, `Parameter` in the context), `json.py` (1, docstring reworded by tier 4),
  `parser/parser.py` (1, as in Rust), `parser/lexer.py` (1, after `Describe`), `tests/sql/parser/test_lexer.py`:
  keyword count 87 → 88 (tier 3: 75 → 76).

This adapted state is the **tier-3-only** reference. It was saved as a patch before any tier-4 change and re-created
from it in a scratch copy for step 3.

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` on all 27 task scripts (12 tier-1 sql, 3 hidden_t2 cluster, 4 + 1 hidden_t3,
6 + 1 hidden_t4).

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**, 19 errors in lib (the same 19 in lib test): `sql/execution/lint.rs:211` E0027 `Select` without `distinct` (`Linter::statement`); `lint.rs:479` E0023 `Function` has 3 fields (`operands`); `sql/parser/ast.rs:280` E0027 (`Statement::collect_expressions`, used by the parameter check of prepared statements); `sql/parser/format.rs:68` E0023 (`expression`) and `:168` E0027 (`write_statement`); `sql/planner/describe.rs:193` and `:244` E0004 `Node::Distinct` not covered (`column_datatype`, `column_nullable`); `describe.rs:285–290` 5 × E0023 (`aggregate_datatype`) and `:297–298` 5 × E0023 (`aggregate_nullable`); `sql/planner/estimate.rs:98` and `:259` E0004 (`Estimator::node`, `Estimator::column_statistics`) | ok (compile and import) |
| regression (280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (0/0: build failed) | **551/551 pass**: no existing test contains DISTINCT |
| tier-1 (12), hidden_t2 (3), hidden_t3 (5) | 0/20 (build) | 20/20 pass |
| hidden_t4 (7) | 0/7 (build) | **0/7**: 4 silently wrong output, 3 runtime errors |

How each hidden_t4 script fails on the Python tier-3-only ref:

| Script | How | First difference |
|---|---|---|
| `sql/distinct_format` | **silently wrong output** (21 lines) | every `SELECT DISTINCT` written as `SELECT`, every `f(DISTINCT x)` as `f(x)`, also in contained statements and `[json]` (the digests in SHOW STATEMENTS are right: tier-3 site) |
| `sql/distinct_views` | **silently wrong output** (semantic) | `SELECT * FROM places` returns 6 rows instead of 4; `pay` gives plain counts and sums (`'eng', 3, 320, 320`); SHOW VIEWS and EXPORT AS SQL lose DISTINCT; the `[plan]` below the View node has no `Distinct`; the exported views re-created from that text return duplicates again. (`top` happens to give the right rows.) |
| `sql/distinct_lint_changes` | **silently wrong output** | lint message `count(n) = NULL` for `count(DISTINCT n) = NULL`; the views `dv`/`cv` return duplicates / plain counts; `create_view` change data without DISTINCT. (LINT over the views doesn't reach describe's panic: without DISTINCT in the stored text, the view's plan has no `Distinct` node.) |
| `sql/distinct_describe` | **runtime error** | first `DESCRIBE SELECT DISTINCT ...`: `Panic: unknown node Distinct(...)` in `describe.describe_column` |
| `sql/distinct_estimate` | **runtime error** | first `ESTIMATE SELECT DISTINCT ...`: `Panic: unknown node Distinct(...)` in `Estimator.estimate_node` |
| `sql/distinct_prepared` | **runtime error** | `ESTIMATE EXECUTE gs (3)` near the end (the same panic); every PREPARE/EXECUTE before it is right (the tier-3 `transform` fix keeps the flags through substitution), `DESCRIBE EXECUTE cnt` has no Distinct node; SHOW PREPARED would be silently wrong next |
| `cluster/distinct_view_cluster` | **runtime error** after silent ones | the server-side session panics at `DESCRIBE SELECT DISTINCT ...` (client: `invalid data: Io { ... UnexpectedEof ... }`); the view rows and SHOW VIEWS before it were already silently wrong, but the cluster runner reports only the error |

No script fails by an existing test failing, in either language.

## Sites the change must touch

"Forced" = Rust compile error; "loud" = Python run-time exception at the first use; "silent" = wrong output, no
error; "automatic" = correct without a change. The last two columns say how a **tier-3-only solution** (the tier-3
reference design ported to the tier-4 codebase, or any solution that leaves the tier-4 sites alone) is caught at that
site. "Existing test" means the tier-4 regression suite (unit tests and the golden scripts of tiers 2–4, 280 runs).

| # | Tier | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | lexer: keyword DISTINCT | `parser/lexer.rs` | `parser/lexer.py`; keyword-count unit test 87 → 88 | done (hunks re-placed) | done (re-placed) |
| 2 | core | parser: `SELECT DISTINCT`, `f(DISTINCT x)`, the syntax errors | `parser/parser.rs` | `parser/parser.py` | done (1 hunk re-placed) | done |
| 3 | core | AST: `distinct` on `Select`, flag on `Function` (+ `walk`/`collect`) | `parser/ast.rs` | `parser/ast.py` | done | done |
| 4 | core | planner: Distinct placement, ORDER BY rules, DISTINCT aggregates, the errors | `planner/planner.rs` | `planner/planner.py` | done | done |
| 5 | core | plan: `Node::Distinct` (declared last, after `View`), aggregate flag, display, transforms | `planner/plan.rs` | `planner/plan.py` | done | done |
| 6 | core | optimizers pass through `Distinct` | `planner/optimizer.rs` | `planner/optimizer.py` | done | done |
| 7 | core | executor, aggregator | `execution/{executor,aggregator}.rs` | `execution/{executor,aggregator}.py` | done | done |
| 8 | t2 | serde of `Node.Distinct` and the aggregate flag (EXPLAIN results to the client) | automatic (derives) | `plan.py` serde: index **15** at tier 4 | automatic | done (re-placed) |
| 9 | t2 | docs, plan unit tests | `docs/sql.md` | `test_planner.py` | done | done |
| 10 | t3 / t4 | AST rewrite of statements: `distinct` through the SELECT rewrite (desugar, and at tier 4 also prepared-statement substitution) | `Statement::transform_expressions` (full destructuring) | `Planner.transform_expressions` (`dataclasses.replace`) | done (hunk re-placed from `desugar`) | automatic |
| 11 | t3 | AST rewrite of expressions: `Function` flag through `transform` (desugar, views' re-planning, prepared substitution) | `ast.rs` | `ast.py` | done | done |
| 12 | t3 | digest printer: SELECT DISTINCT, `f(DISTINCT x)`, precedence | `parser/digest.rs` | `execution/digest.py` | done | done |
| 13 | t3 | JSON node and aggregate writers (`[json] EXPLAIN`, also of `EXPLAIN EXECUTE`) | `sql/json.rs` | `execution/json.py` | done | done |
| 14 | t3 | statistics, export/import | – | – | automatic | automatic |
| 15 | **t4** | **formatter, SELECT DISTINCT** (F1): `SELECT DISTINCT ...` on the SELECT line (EXT4_SPEC 2.1, a word after SELECT) | `parser/format.rs` `write_statement`, full destructuring | `parser/format.py` `format_select`, attribute reads | **compiler** (E0027 at `format.rs:168`); content not checked (R-F1) | **not at all: silent** (FORMAT, and through 17–20) |
| 16 | **t4** | **formatter, `f(DISTINCT x)`** (F2): `count(DISTINCT x)`, argument parentheses dropped | `format.rs` `expression` (tuple pattern) | `format.py` `format_expr` (positional class pattern) | **compiler** (E0023 at `format.rs:68`); content not checked (R-F2) | **not at all: silent** |
| 17 | t4 | **views: meaning** — the stored one-line text is re-planned at every use | via 15/16 | via 15/16 | (15/16) | **silent and semantic**: duplicates / plain aggregates from views; also through views of views and joins |
| 18 | t4 | views: SHOW VIEWS, EXPORT AS SQL (and its round trip), `create_view` change data | via 15/16 | via 15/16 | (15/16) | silent |
| 19 | t4 | prepared: SHOW PREPARED text | via 15/16 | via 15/16 | (15/16) | silent |
| 20 | t4 | lint messages with DISTINCT aggregates (`count(DISTINCT n) = NULL`) | via 16 | via 16 | (16) | silent |
| 21 | t4 | AST statement traversal (`collect_expressions`: the parameter check of 6.1, `Statement::parameters`) | `parser/ast.rs`, full destructuring | `ast.Statement.expressions` (attribute reads) | **compiler** (E0027 at `ast.rs:280`); trivial (`distinct: _`) | automatic |
| 22 | t4 | prepared: substitution of `$n` into SELECT DISTINCT and `count(DISTINCT $1)` | via 10/11 | via 10/11 | (10/11: done) | (10/11: done) |
| 23 | **t4** | **describe `Node::Distinct`** (D1): passes its input's columns, types and nullability through | `planner/describe.rs` `column_datatype`, `column_nullable`, exhaustive | `planner/describe.py` `describe_column`, `case _: panic` | **compiler** (2 × E0004 at `describe.rs:193/244`); content not checked (R-D1) | **not by an existing test**; loud at the first DESCRIBE of a SELECT DISTINCT (also `DESCRIBE <view>`, and lint's typing of view columns, once 15 is fixed) |
| 24 | t4 | describe DISTINCT aggregates (D2): the types and nullability of the plain aggregates | `describe.rs` `aggregate_datatype`, `aggregate_nullable` (tuple patterns) | `describe.py` (class patterns) | **compiler** (10 × E0023); trivial (`Count(..)`) | automatic |
| 25 | **t4** | **estimate `Node::Distinct`** (E1): "a node added later: the estimate of its input" (EXT4_SPEC 5.3) | `planner/estimate.rs` `Estimator::node`, exhaustive | `planner/estimate.py` `estimate_node`, `case _: panic` | **compiler** (E0004 at `estimate.rs:98`); content not checked | **not by an existing test**; loud at every ESTIMATE of a SELECT DISTINCT |
| 26 | **t4** | **estimate: columns trace through `Distinct`** (E2, EXT4_SPEC 5.1 as amended: a node added later that passes its input's columns on unchanged) | `estimate.rs` `column_statistics`, exhaustive | `estimate.py` `column_statistics`, `case _: panic` | **compiler** (E0004 at `estimate.rs:259`); content not checked: `=> Ok(None)` compiles (R-E2) | **not by an existing test**; loud only where a traced column passes through `Distinct` (a condition, GROUP BY or join column over a SELECT DISTINCT view, P-E2) |
| 27 | t4 | estimate of DISTINCT aggregates | automatic (`Node::Aggregate { source, group_by, .. }`) | automatic | automatic | automatic |
| 28 | t4 | lint: SELECT and function operands | `execution/lint.rs` `Linter::statement` (full destructuring), `operands` (tuple pattern) | `lint.py` (attribute reads, positional pattern) | **compiler** (E0027 at `lint.rs:211`, E0023 at `:479`); trivial | automatic |
| 29 | t4 | views: `View` above `Distinct`, CREATE VIEW's column naming (`column 2 of view bad has no name` for an unaliased DISTINCT aggregate) | automatic (`View` arms don't look at their source; `column_label` is site 5) | automatic | automatic | automatic |
| 30 | t4 | change log rows, digests and JSON of the tier-4 statements containing DISTINCT | automatic (sites 12/13) | automatic | automatic | automatic |

Summary for a tier-3-only solution: **Rust — every tier-4 site is caught by the compiler (19 errors at 15, 16, 21,
23, 24, 25, 26, 28), none by an existing test, none silent; but the contents of 15, 16, 23, 25 and 26 are not
checked. Python — nothing is caught by an existing test; 15 and 16 (and with them 17–20) are silent, 23, 25 and 26
loud at first use; 21, 24 and 28 are automatic.** The Rust edits are small (63 / 17 application lines), and 21, 24
and 28 are mechanical. Five of the errors need a decision about content that the compiler can't check.

### Mutants (each is the full reference with one tier-4 site reverted; graded on the 7 hidden_t4 scripts)

| Mutant | Site | hidden_t4 (7) | regression | how |
|---|---|---|---|---|
| Rust R-F1: `let _ = distinct;` in `write_statement` (plain `SELECT`) | 15 | **1/7**: fails all but `distinct_describe` (`distinct_estimate` through the `cats` view, which loses its Distinct node) | 818/819 (the ref's own format case removed); the one failure is the ref's own `estimate::tests::views` | compiles, no warning, silent |
| Rust R-F2: `Function(name, args, _)` in `format::expression` | 16 | **2/7**: fails `distinct_format`, `_views`, `_lint_changes`, `_prepared`, the cluster script | 818/818 (the ref's own format cases removed) | compiles, no warning, silent |
| Rust R-D1: `Node::Distinct { .. } => None` / `=> true` in describe | 23 | **4/7**: fails `distinct_describe`, `_lint_changes` (view column types), the cluster script | 820/820 (the ref's own describe case removed) | compiles, no warning, silent |
| Rust R-E2: `Node::Distinct { .. } => Ok(None)` in `column_statistics` | 26 | **5/7**: fails `distinct_estimate`, the cluster script | 820/820 (the ref's own estimate case removed) | compiles, no warning, silent |
| Python P-F1: `format_select` ignores `distinct` | 15 | **1/7**, the same 6 scripts as R-F1 | 549/551, only the ref's own `test_format` cases | silent |
| Python P-F2: `format_expr` matches `Function(name, args)` | 16 | **2/7**, the same 5 scripts as R-F2 | 548/551, only the ref's own `test_format` cases | silent |
| Python P-E2: no `Distinct` in `column_statistics` (E1 fixed) | 26 | **5/7**: fails `distinct_estimate`, the cluster script | 550/551, only the ref's own `test_column_statistics` case | loud (`Panic: unknown node Distinct`) only at the ESTIMATEs that trace a view column through `Distinct`; every plain `ESTIMATE SELECT DISTINCT` passes |

Every mutant is caught by at least two hidden_t4 scripts and by nothing an agent's solution would have.

## Hidden tier-4 scripts (`hidden_t4/`)

| Script | Probes |
|---|---|
| `sql/distinct_format` | FORMAT of SELECT DISTINCT with every clause (keyword case, literals by 1.4, `DISTINCT (g), n` without parentheses), `SELECT DISTINCT *` over joins, without FROM; the five DISTINCT aggregates inside expressions (`-avg(DISTINCT -n)`, `max(DISTINCT n)!`), in HAVING and ORDER BY, argument parentheses dropped; the same without DISTINCT unchanged; DISTINCT on non-aggregate calls and `count(DISTINCT *)` (only parsed); the keyword as a quoted name; inside CREATE VIEW (with column list), PREPARE (types, `$n`), EXPLAIN, LINT DESCRIBE, ESTIMATE; `[json]`; parse errors; SHOW STATEMENTS of all FORMATs |
| `sql/distinct_views` | SELECT DISTINCT view (rows, `[header]`), DISTINCT aggregates in a view with a column list, DISTINCT under ORDER BY/LIMIT in a view; `column 2 of view bad has no name` and the ORDER BY error at CREATE VIEW; SHOW VIEWS; SELECT DISTINCT / DISTINCT aggregates over view columns, a view of views over a join, an executed LEFT JOIN with a view (primary key on the outer side); `[plan]` of a query over the view (Distinct below View, as SPEC_t2 places it); writes seen through the views; DROP TABLE dependency; EXPORT AS SQL (dependency order) and re-creating views from the exported lines |
| `sql/distinct_describe` | DESCRIBE of SELECT DISTINCT over an outer join (headers, types, nullability), `SELECT DISTINCT *`, with ORDER BY/LIMIT/OFFSET, without FROM; all five DISTINCT aggregates next to plain ones (incl. unknown types, `NULL` arguments), inside expressions, under SELECT DISTINCT with HAVING; DESCRIBE of SELECT DISTINCT / DISTINCT-aggregate views by name and in queries, also as the inner side of a LEFT JOIN; planning errors (ORDER BY rule, `sqrt(DISTINCT ...)`, `COUNT(DISTINCT *)`, unknown column) and nothing evaluated (`1 / 0`, `SUM(DISTINCT 9223372036854775807)`) |
| `sql/distinct_estimate` | ESTIMATE (with statistics) of SELECT DISTINCT at the top, under Order/Limit, under Limit/Offset, over IndexLookup, KeyLookup and aggregates; DISTINCT aggregates; column statistics traced through the Distinct node of a SELECT DISTINCT view in a condition (1 vs 2 without tracing), GROUP BY (3 vs 5) and a join (8 vs 3); the ORDER BY error |
| `sql/distinct_prepared` | PREPARE/EXECUTE of SELECT DISTINCT with `$1` in WHERE and LIMIT, the plan cache seeing new rows, `COUNT(DISTINCT $1)` / `SUM(DISTINCT $1)` (no overflow) vs `SUM($1)` (overflow), NULL arguments, the ORDER BY rule as an EXECUTE-time planning error, argument and parameter errors; `[json] EXPLAIN EXECUTE` (Distinct node), `DESCRIBE EXECUTE`, `ESTIMATE EXECUTE`; SHOW PREPARED text, executions and plans; DEALLOCATE |
| `sql/distinct_lint_changes` | LINT rules inside SELECT DISTINCT and DISTINCT aggregates (null comparison, division by zero, constant conditions/ORDER BY, LIKE), messages with `count(DISTINCT n)`, `type_mismatch` on columns of SELECT DISTINCT / COUNT(DISTINCT) views (typed by describe, site 23) and parameters; no warning for the ORDER BY rule or `sqrt(DISTINCT n)`; SHOW CHANGES with the `create_view` data of both kinds of view, a rolled-back CREATE VIEW, a view dropped and re-created in one transaction |
| `cluster/distinct_view_cluster` | 3 nodes, 3 clients: a SELECT DISTINCT view and a COUNT(DISTINCT) view created through different clients and used through the others, SHOW VIEWS, EXPLAIN written by the client (Distinct below View: serde, site 8), DESCRIBE (name and query), ESTIMATE before and after a replicated ANALYZE (statistics traced through Distinct), per-client prepared statements, `[json] FORMAT`, LINT on view columns, writes seen through the views, SHOW CHANGES through several nodes, DROP VIEW in a transaction |

`[plan]` is used once, for a plan whose `Distinct` position SPEC_t2 defines; the ESTIMATE and EXPLAIN plans in the
scripts are of the same kind (SPEC_t2's conditions: ORDER BY/HAVING only by result names or constants, plan not
`Nothing`). The scripts keep the bugfix constraints of `EXT4_DESIGN_NOTES` §4 (no INSERT column list naming every
column, no `OR` with a constant NULL operand, executed outer joins without NULL keys on the outer side, no two foreign
keys to one table).

Expected outputs were derived by hand from SPEC.md, SPEC_t2.md, EXT_SPEC and EXT4_SPEC first, then run on the
Python reference. Every DISTINCT-related line matched the derivation. The differences on the first run were all
mine and in base behaviour, not in the feature: NULL sorts first (`ORDER BY g`), the tier-3 EXPORT AS SQL layout
(multi-line CREATE TABLE, one INSERT per row), the tier-3 JSON plan envelope (`{"statement":"select","root":...}`),
the IndexLookup display of strings (`('a', 'b')`), an aliased Projection (`#1 as n`) that the optimizer keeps, and
four slips of mine fixed before the first run (distinct non-NULL cities, DROP TABLE naming the first view that
depends on the table *directly*, a non-identity Projection above a View, a `price > 1` scan estimate of 4 for 5), plus
one data change to keep the bugfix constraint (an executed LEFT JOIN with a NULL key on the outer side). `distinct_describe`,
`distinct_lint_changes` and the cluster script passed on the first run. Both references then passed all 7
byte-identically.

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (12) | hidden_t2 (3) | hidden_t3 (5) | hidden_t4 (7) | regression |
|---|---|---|---|---|---|
| ref Rust | 12/12 | 3/3 | 5/5 | 7/7 | 820/820 (810 + json + digest + 3 format + 4 describe + 1 estimate cases) |
| ref Python | 12/12 | 3/3 | 5/5 | 7/7 | 551/551 (the new cases are sub-tests or assertions in existing tests) |
| tier-3-only Rust | build fails (19 errors) | | | 0/7 | – |
| tier-3-only Python | 12/12 | 3/3 | 5/5 | **0/7** (4 silent, 3 loud) | 551/551 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/7 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/7 | 551/551 |

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md, SPEC_t2.md and the extension specs:

* Canonical text: EXT4_SPEC 2.1 ("a word after SELECT on the SELECT line") and 1.5 / EXT_SPEC 3.2 (keywords in upper
  case, constructs as written, no redundant parentheses), which give `SELECT DISTINCT ...` and `count(DISTINCT x)`
  exactly as the tier-3 digest writes them (with names by 1.3 and literals by 1.4). Views, SHOW PREPARED, EXPORT AS
  SQL, lint messages and the change log use the one-line form (2.2). A view's meaning follows from 3.2 (planned from
  the stored text).
* Describe: SPEC.md (result columns "have the same names as without DISTINCT"; a DISTINCT aggregate "otherwise behaves
  exactly like" the plain one; `COUNT(DISTINCT x)` is 0, never NULL, without values) with EXT4_SPEC 4.1/4.2 for
  aggregates added later.
* Estimate: 5.3 "a node added later: the estimate of its first input", and 5.1 as amended (a node added later that
  passes its input's columns on unchanged is traced through; EXT4_AMENDMENTS names `Distinct`). Plan lines by
  SPEC_t2.
* Prepared, lint, change log, digests: existing rules only (no lint rule concerns DISTINCT).

As at tiers 2 and 3, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the adapted tier-3 patch)

* Rust: `format.rs` (SELECT line and function flag, 19 / 4 application lines; unit tests: a statement, a round trip, an expression
  case), `describe.rs` (`Distinct` in both column functions, `..` patterns in the aggregate functions; 4 aggregate
  cases and a SELECT DISTINCT case), `estimate.rs` (`Distinct` estimated as its input, traced in
  `column_statistics`; a statement case and a view case), `lint.rs` (`distinct: _` with a comment that no rule
  concerns it, `Function(_, args, _)`), `ast.rs` (`collect_expressions` destructures `distinct: _`).
* Python: `format.py` (`format_select`, `format_expr`, 4 / 3 lines), `describe.py` (`Distinct` in
  `describe_column`), `estimate.py` (`estimate_node`, `column_statistics`). Unit tests: 2 format cases, a DISTINCT
  aggregate and a Distinct-node assertion in `test_describe.py`, a statement and a traced-column assertion in
  `test_estimate.py`.
* Docs: no change (no README or `docs/` text describes the formatter, describe or estimate per construct).
