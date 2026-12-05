# case — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation; there is **no `SPEC_t4.md`** (see "SPEC" below).

References: `tiers/t4/refs/case/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference
patches, adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-4 scripts: `hidden_t4/sql/` (6) and `hidden_t4/cluster/` (1).

## Headline

CASE is a new AST node and a new plan expression, and the tier-4 base consumes both in exhaustive matches: the
formatter's expression printer and lint's operand traversal (AST), describe's type and nullability functions (plan
expression). So:

* **Rust**: the tier-3-only solution **does not compile** — four E0004 errors that name exactly the four forced
  sites (`format::expression`, `lint::operands`, `describe::datatype`, `describe::nullable`). What the compiler
  can't see is lint's rules applied **through the simple form's expansion** (`CASE x WHEN v ...` means
  `CASE WHEN x = v ...`, so `null_comparison`/`type_mismatch` apply to each `x = v`): lint's rule test ends in
  `_ => return`, so once the four arms exist the code compiles and LINT silently gives no warning for
  `CASE n WHEN NULL ...` or `CASE id WHEN 'a' ...`. The contents of the forced arms (the describe "choice" rule,
  nullability without ELSE, the formatter's template) are not checked either; the hidden scripts check them.
* **Python**: **no existing test notices anything** (the tier-3-only ref passes the whole tier-4 regression suite,
  551/551, and all 21 tier-1..3 task scripts). The four forced sites are loud (`case _: panic`) at the first
  FORMAT, CREATE VIEW, SHOW PREPARED, LINT or DESCRIBE of a statement with CASE; in a cluster the server-side
  session dies at CREATE VIEW. The expansion site is silent, as in Rust. The formatter's precedence site is
  automatic in Python (`case _: return 11`) and was already forced in Rust at tier 3 (one shared `precedence`).

As for between_in, the type system tells the agent *where* (four forced sites, which Python also surfaces loudly on
first use) but not *what*: the one site whose content is "check the simple form as its comparisons" is silent in
both languages, and the forced sites' contents are only checked by the hidden scripts.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`; everything else applied with offsets/fuzz, except these hunks, re-placed by hand with the
same content:

* Rust `src/sql/parser/lexer.rs`: 9 of 12 hunks (the keyword enum, `try_from` and `Display` lists): tier 4 added 12
  keywords, so the context no longer matched. The new keywords keep their alphabetical places: `Case` after `By`
  (before tier 4's `Changes`), `Else`/`End` after `Drop` (before `Estimate`), `When` after `Views`; `Then` applied.
* Rust `src/sql/parser/ast.rs`: 3 of 4 hunks (the `walk`, `collect` and `transform` arms): tier 4 added
  `Self::Parameter(_)` to the leaf arm that served as context. The variant hunk applied (fuzz 1).
* Rust `src/sql/parser/digest.rs`: the `precedence` hunk (CASE at the atom level 11): tier 4 added
  `Expression::Parameter(_)` to the same arm (`precedence` is now `pub(super)`, shared with the formatter).
* Python `toydb/sql/parser/ast.py`: all 5 hunks (the `Case` class var, `walk`, `transform`, `collect`, the `Case`
  class): tier 4 added `Parameter` next to them. The `Case` class goes between `ExpressionOperator` and `Parameter`.
* Python `toydb/sql/parser/lexer.py`: 3 of 4 hunks (as in Rust); `tests/sql/parser/test_lexer.py`: keyword count
  87 → 92 (tier 3: 75 → 80).

Nothing else needed adapting: Python's digest precedence (moved to `parser/format.py` at tier 4) is
`case _: return 11`, which is CASE's level, and the planner hunks landed in tier 4's `build_expression`. This adapted
state is the **tier-3-only** reference; it was saved as a patch before any tier-4 change and re-created from it in
a scratch copy for step 3.

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` on all 28 task scripts (13 tier-1 sql, 3 hidden_t2 cluster, 4 + 1 hidden_t3,
6 + 1 hidden_t4).

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**: 4 × E0004 non-exhaustive patterns, `Case { .. }` not covered, at `sql/execution/lint.rs:454` (`operands`, ast), `sql/parser/format.rs:61` (`expression`, ast), `sql/planner/describe.rs:111` (`datatype`, plan) and `:163` (`nullable`, plan); lib and lib-test targets | ok (compile and import) |
| regression (280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (0/0: build failed) | **551/551 pass**: no existing test contains CASE |
| tier-1 (13), hidden_t2 (3), hidden_t3 (5) | 0/21 (build) | 21/21 pass |
| hidden_t4 (7) | 0/7 (build) | **0/7, runtime error** in every script |

No script fails by an existing test failing, and none with silently wrong output, in either language. How each
hidden_t4 script fails on the Python tier-3-only ref (the SQL runner aborts the script at the panic; in the cluster
the server-side session panics and the client gets `invalid data: Io { ... UnexpectedEof ... }`):

| Script | First failing statement | Raised by |
|---|---|---|
| `sql/case_format` | the first `FORMAT` with a CASE | `format_expr`: `Panic: unknown expression Case {...}` |
| `sql/case_views` | the first `CREATE VIEW` (query with CASE) | `format_expr`, via the stored one-line text |
| `sql/case_lint` | the setup `CREATE VIEW v ... CASE ...` | `format_expr` (the LINTs would panic next, in lint's `operands`) |
| `sql/case_describe` | the first `DESCRIBE SELECT CASE ...` | `describe.expression_type`: `Panic: unknown expression Case {...}` |
| `sql/case_prepared` | `DESCRIBE EXECUTE band (...)` near the end: every PREPARE, EXECUTE (CASE in parts and as arguments, the plan cache) and `[json] EXPLAIN EXECUTE` before it is right | `describe.expression_type` (`SHOW PREPARED` would panic next, in `format_expr`) |
| `sql/case_changes` | `CREATE VIEW tier ...` (the CASE DEFAULT, CASE inserts and updates before it are right) | `format_expr` |
| `cluster/case_view_cluster` | `c1:[json]> CREATE VIEW sized ...` | `format_expr` on the server; client: `invalid data: ... UnexpectedEof` |

The silent site (lint expansion) is behind the loud/forced ones in every script; it is measured with the mutants
below.

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`); "loud" = Python run-time exception at the first use;
"silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-3-only solution** (the tier-3 reference design ported to the tier-4 codebase) is caught at that site.
"Existing test" means the tier-4 regression suite (unit tests and the golden scripts of tiers 2-4).

| # | Tier | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | lexer: keywords CASE WHEN THEN ELSE END | `parser/lexer.rs` | `parser/lexer.py`; keyword-count unit test 87 → 92 | done | done |
| 2 | core | parser: `parse_case`, CASE as an atom, the syntax errors | `parser/parser.rs` | `parser/parser.py` | done | done |
| 3 | core / t3 | AST node + `walk`/`collect`/`transform` (also used by prepared's substitution and parameter check, and the views' re-planning desugar) | `parser/ast.rs` | `parser/ast.py` | done (hunks re-placed, step 1) | done (re-placed) |
| 4 | core | planner `build_expression` (also EXECUTE arguments) | `planner/planner.rs` | `planner/planner.py` | done | done |
| 5 | core | plan expression: lazy evaluation, display, folding rules, transforms | `types/expression.rs` | `types/expression.py` (+ comment in `optimizer.py`) | done | done |
| 6 | t2 | serde of the plan expression (Raft, client) | automatic (derives) | `expression.py` serde + `_VARIANTS`; `test_expression.py` | automatic | done |
| 7 | t2 | docs | `docs/sql.md` | none | done | n/a |
| 8 | t3 | digest printer | `parser/digest.rs` `expression` | `execution/digest.py` `format_expr` | done | done |
| 9 | t3 + t4 | **atom precedence, shared by digest and formatter** | `digest.rs` `precedence`, exhaustive | `parser/format.py` `precedence`, `case _: return 11` | done (hunk re-placed) | automatic |
| 10 | t3 | JSON expression writer (`[json] EXPLAIN`, also of `EXPLAIN EXECUTE`) | `sql/json.rs` | `execution/json.py` | done | done |
| 11 | t3 | statistics, export/import | – | – | automatic | automatic |
| 12 | **t4** | **formatter printer** (F1): `CASE [x] WHEN ... THEN ... [ELSE ...] END`, keywords upper case, literals by EXT4_SPEC 1.4, parts never parenthesized as a whole | `parser/format.rs` `expression` | `parser/format.py` `format_expr` | **compiler** (E0004 at `format.rs:61`) | **not by an existing test**; loud at the first FORMAT / CREATE VIEW / SHOW PREPARED / LINT warning text (5 of 7 hidden_t4 scripts fail here first) |
| 13 | t4 | views: stored one-line text, SHOW VIEWS, EXPORT AS SQL, `create_view` change data | via 12 | via 12 | (12) | (12): loud at CREATE VIEW, before anything is stored or recorded |
| 14 | t4 | views: re-planning the stored text; a CASE result column has no name unless aliased (`column 2 of view bad has no name`) | automatic (parse + desugar; `Label::None`) | automatic | automatic | automatic |
| 15 | t4 | prepared: `$n` in CASE parts (substitution, parameter check), CASE as EXECUTE argument, plan cache, SHOW PREPARED text | automatic via 3/4; text via 12 | automatic via 3/4; text via 12 | (12) | (12): loud at SHOW PREPARED |
| 16 | **t4** | **describe type** (D1): the "choice" rule of EXT4_SPEC 4.1 — the common known type of the THEN/ELSE results other than NULL constants, else unknown | `planner/describe.rs` `datatype`, exhaustive | `planner/describe.py` `expression_type`, `case _: panic` | **compiler** (E0004 at `describe.rs:111`); content not checked | **not by an existing test**; loud at the first DESCRIBE (and in lint's view-column resolution, which calls describe) |
| 17 | **t4** | **describe nullability** (D2): nullable if a result is nullable or there is no ELSE (4.2) | `describe.rs` `nullable`, exhaustive | `describe.py` `is_nullable`, `case _: panic` | **compiler** (E0004 at `describe.rs:163`); content not checked | **not by an existing test**; loud likewise |
| 18 | **t4** | **lint traversal** (L3): operand, WHEN/THEN pairs, ELSE in written order (also `is_constant`) | `execution/lint.rs` `operands`, exhaustive | `execution/lint.py` `operands`, `case _: panic` | **compiler** (E0004 at `lint.rs:454`) | **not by an existing test**; loud at every LINT of a statement with CASE |
| 19 | **t4** | **lint rules through the simple form's expansion** (L1/L2): `null_comparison` and `type_mismatch` once per `x = vi`, about the CASE as written, NULL warnings before type warnings, type warnings in WHEN order | `lint.rs` `Linter::operator` (`_ => return`) → CASE arm + `comparisons` (the old `comparison`, generalized to operand pairs) | `lint.py` `comparisons` (was `as_comparison`, `case _: return None`) | **not at all: silent** (no compile error once 12/18 have arms; no existing test) | **not at all: silent** |
| 20 | t4 | lint: a CASE without columns/aggregates/parameters is constant (WHERE, ORDER BY) | automatic (through 18) | automatic | (18) | (18) |
| 21 | t4 | estimate: a CASE condition is "any other condition" (0.25), a CASE GROUP BY expression has 10 groups, a CASE projection has no statistics | automatic (`_ => OTHER_SELECTIVITY`, `_ => None`) | automatic (`case _:` defaults) | automatic | automatic |
| 22 | t4 | change log rows of CASE writes; a constant CASE DEFAULT is stored as its value (`create_table` data `DEFAULT 'std'`) | automatic | automatic | automatic | automatic |
| 23 | t4 | digests of the tier-4 statements containing CASE (`FORMAT`, `CREATE VIEW`, `LINT`, `PREPARE` with `$n`, `EXECUTE (?)`) | automatic (site 8) | automatic | automatic | automatic |
| 24 | t4 | JSON of the tier-4 results (FORMAT lines, CREATE VIEW), the View node | automatic | automatic | automatic | automatic |

Summary for a tier-3-only solution: **Rust — four sites caught by the compiler (12, 16, 17, 18), one silent (19),
and the contents of 16/17 unchecked; Python — nothing caught by the compiler or by an existing test; 12, 16, 17 and
18 loud at first use, 19 silent.** In Rust the four arms are not mechanical: 16 and 17 need the choice rule and the
missing-ELSE rule, which the compiler can't check (content mutants below). An agent who fixes the compile errors
and stops has the silent lint bug.

## Hidden tier-4 scripts (`hidden_t4/`)

| Script | Probes |
|---|---|
| `sql/case_format` | FORMAT of both forms (keyword case, literals `007`/`1.50`/`2E3`/`-1`/NAN/INFINITY/`'it''s'`/NULL), parentheses around whole parts dropped and inside parts kept, operators as written inside parts (`>=`, `<>` → `!=`, `IS NOT NULL`, `NOT v = 1`), CASE as an operand of `+`, `*`, unary `-`, `!`, `NOT`, `IS NULL`, `^`, `-`, a function; nested CASE in every part; CASE in every clause (JOIN ON, WHERE, GROUP BY, HAVING, ORDER BY DESC, LIMIT, OFFSET) and inside/around aggregates; CREATE TABLE DEFAULT (constraint order), INSERT rows, UPDATE (assignment order), DELETE; PREPARE with `$n`, EXECUTE arguments, CREATE VIEW, EXPLAIN, FORMAT LINT; `[json]`; a read-back of the canonical text; parse errors; SHOW STATEMENTS of all the FORMATs |
| `sql/case_views` | views with CASE in the select list (aliased), with a column list, in WHERE; `column 2 of view bad has no name`; lazy evaluation per row and a failing constant CASE that fails only at use; SHOW VIEWS text; CASE over view columns in GROUP BY, aggregates, WHERE, ORDER BY; `[plan]` of a view (CASE displays below the View node); a view of views LEFT JOINed on a CASE; writes by CASE seen through the views; DROP TABLE dependency error; EXPORT AS SQL order and a round trip through the exported lines |
| `sql/case_describe` | the choice rule (same type, INTEGER vs FLOAT unknown, no ELSE, `ELSE NULL`, only NULL results, `NULL + 1` not a NULL constant, unknown-typed result, nested CASE), operand and conditions not counted, nullability (nullable results, missing ELSE), CASE as an operand, aggregates inside/around, GROUP BY a CASE (`[header]`), outer-join columns, view columns of CASE and CASE over view columns; nothing evaluated; ESTIMATE of CASE conditions (0.25, combined with an equality), a CASE GROUP BY (10 groups), folded constant CASEs (Nothing, KeyLookup), a Filter over a KeyLookup, an UPDATE, a nested loop join on a CASE |
| `sql/case_lint` | `null_comparison` through the expansion (one per WHEN NULL; `CASE NULL WHEN 1 ... WHEN 2` twice), searched form only through its parts, `type_mismatch` in WHEN order with the column as operand or as WHEN value (signs, numeric compatibility, a non-literal `+f`), the CASE's warnings before its parts' in written order, constant CASE conditions / ORDER BY, qualified join columns, view columns (STRING, unknown), UPDATE/CREATE TABLE DEFAULT/DELETE/INSERT/EXECUTE arguments, PREPARE parameter types |
| `sql/case_prepared` | `$n` as a result, in conditions, as the operand and WHEN values (NULL never matches), lazy per-row evaluation through parameters, a constant CASE folded at planning (its failure is a planning error that keeps the cached plan), CASE as EXECUTE arguments (lazy, error, wrong type, non-constant, NULL), INSERT/UPDATE with CASE, parameter errors, `[json] EXPLAIN EXECUTE` (folded vs left as written), DESCRIBE EXECUTE (NULL argument changes nullability), SHOW PREPARED text and executions/plans |
| `sql/case_changes` | change log of a table with a CASE DEFAULT (`create_table` data with the value), CASE inserts/updates, `create_view` data of a view with CASE, a failing lazy UPDATE (nothing recorded, version used), a committed and a rolled-back transaction, a primary key changed by a CASE (delete + insert), DROP VIEW |
| `cluster/case_view_cluster` | 3 nodes, 3 clients: a view with CASE created on one client and used on the others, SHOW VIEWS, DESCRIBE of the view and over it, per-client prepared statements, FORMAT (text and `[json]`), LINT through the expansion, writes changing the view's rows, SHOW CHANGES through several nodes, DROP VIEW in a transaction, per-client SHOW STATEMENTS |

`[plan]` is used once (the View node over a query whose plan display SPEC.md defines); `EXPLAIN EXECUTE` is
`[json]` because the SQL runner prints EXPLAIN results only with `[json]` (and `[plan]` can't plan an EXECUTE).
DESCRIBE cases avoid conditions whose type or constness could matter (see "SPEC"). The scripts keep the bugfix
constraints of `EXT4_DESIGN_NOTES` §4 (column lists are proper subsets in table order, no `OR` with a constant NULL,
the executed LEFT JOIN has primary keys on the outer side).

Expected outputs were derived by hand from SPEC.md, EXT_SPEC and EXT4_SPEC first, then run. Before the first run I
fixed two of my own mistakes (DROP TABLE names the first view that depends on the table *directly*, `priced`, not
`combo`; and `||`, which toydb doesn't have). First run, Python ref: 4/7. The three differences were all mine:
(1) a plain `EXPLAIN EXECUTE` prints nothing in the SQL runner, so those three lines became `[json]` with the JSON
plans derived by hand from the plan displays; (2) a digest line written with four WHEN branches for a statement
with three; (3) the ESTIMATE of `SELECT <case>, COUNT(*) ... GROUP BY <case>`: the existing optimizer removes the
identity Projection above the Aggregate, which I had kept (plan shape not spelled out in SPEC.md; taken from the
refs, which agree). After that both refs passed all 7 on the first try, byte-identically.

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (3) | hidden_t3 (5) | hidden_t4 (7) | regression |
|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 5/5 | 7/7 | 828/828 (810 + 4 digest + 4 format + 7 describe + 3 lint unit cases) |
| ref Python | 13/13 | 3/3 | 5/5 | 7/7 | 552/552 (551 + `test_case` in `test_lint.py`; the other new cases are sub-tests) |
| tier-3-only Rust | build fails (4 × E0004) | | | 0/7 | – |
| tier-3-only Python | 13/13 | 3/3 | 5/5 | **0/7** (loud) | 551/551 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/7 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/7 | 551/551 |
| Rust mutant L: ref without the lint expansion arm (site 19 missed; compiles, no warning) | | | | 5/7: fails `case_lint` (31 missing warning lines) and the cluster script (2 LINT lines) | 826/828 (only the ref's own `case_simple`, `case_parts` lint cases) |
| Python mutant L: same (site 19 missed) | | | | 5/7, the same two scripts, the same 31 + 2 missing lines | 551/552 (only the ref's `test_case`) |
| Rust mutant D1: describe's choice rule counts NULL constants (site 16 content wrong, compiles) | | | | 5/7: fails `case_describe`, `case_prepared` (`DESCRIBE EXECUTE band (50, NULL)`) | 827/828 (the ref's `case_with_null`) |
| Rust mutant D2: no-ELSE CASE nullable only through its results (site 17 content wrong, compiles) | | | | 5/7: fails `case_describe`, the cluster script | 827/828 (the ref's `case_without_else`) |

Both references pass the same expected files, i.e. produce byte-identical output. Site 19 (silent in both
languages) is caught only by `case_lint` and `case_view_cluster`; the describe contents (16, 17) only by
`case_describe`, `case_prepared` and `case_view_cluster`.

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md and the extension specs:

* Canonical text: CASE written in its own syntax with literals by EXT4_SPEC 1.4 (1.5: constructs as written,
  EXT_SPEC 3.2's rules for constructs added later — keyword-delimited parts never parenthesized as a whole, the
  level its syntax gives it, i.e. an atom per SPEC.md). Views, SHOW PREPARED, EXPORT AS SQL and the change log use
  the one-line form (2.2).
* Describe: EXT4_SPEC 4.1's bullet for "an expression whose value is the value of one of several of its operands,
  chosen when it is evaluated" (the results; NULL constants aside; all NULL constants → unknown) and 4.2's bullet
  for nullability ("nullable if one of those operands is nullable or if it can return NULL without choosing one":
  no ELSE). Describe works on the unoptimized plan, so a constant CASE is described, not folded.
* Lint: SPEC.md defines the simple form by its searched equivalent with `x = vi` ("has exactly the meaning ... of
  the searched form"), so EXT4_SPEC 7.1's abbreviation rule applies: one warning per comparison of the expansion,
  about the CASE as written; 7.2 gives the order (the CASE before its parts, NULL warnings before type warnings,
  type warnings in expansion order). This reading is the one recorded in `EXT4_AMENDMENTS` (per-site table).
* Estimate: "any other condition ... every kind of expression added later" 0.25; GROUP BY "any other expression" 10.
* Prepared, change log, digests: existing rules only.

Deliberately not tested, because EXT4_SPEC doesn't settle it for CASE: whether describe's type principle ("unknown
if it can't return any non-NULL value") or the "can return NULL without choosing one" clause should look at the
conditions (a CASE whose conditions have a non-BOOLEAN known type always fails; `CASE WHEN TRUE THEN 1 END` can't
reach its implicit NULL). The refs apply the choice rule to the results only and treat every CASE without ELSE as
nullable; every DESCRIBE in the scripts uses BOOLEAN-typed, non-constant conditions (or has an ELSE). As at tiers 2
and 3, a hint pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the adapted tier-3 patch)

* Rust: `format.rs` printer arm (like the digest's, with literals; 15 lines); `describe.rs` `datatype` arm (the
  choice rule over THEN/ELSE results, as the `Values` arm does for rows) and `nullable` arm (no ELSE → nullable;
  19); `lint.rs`: `operands` arm (operand, WHEN/THEN pairs, ELSE), a CASE arm in `Linter::operator` that passes the
  pairs `(x, vi)` of the simple form to `comparisons` (the old `comparison`, generalized to a list of operand pairs:
  NULL warnings for each pair, then type mismatches for each pair, so a single comparison behaves exactly as
  before; 36 / 15). Unit tests: 1 round-trip and 3 expression cases in `format.rs`, 7 describe expression cases,
  3 lint cases.
* Python: the same in `format.py` (`format_expr`, 11), `describe.py` (`expression_type`, `is_nullable`, 17) and
  `lint.py` (`operands` returns `Case.parts()`; `as_comparison` becomes `comparisons`, returning the list of operand
  pairs; `check` gives the NULL warnings, then the type warnings; 14 / 7). Unit tests: 3 expression cases in
  `test_format.py`, 7 type and 5 nullability cases in `test_describe.py`, `test_case` and a `test_operands` case in
  `test_lint.py`.
* Docs: no change (no README or `docs/` text describes the formatter, describe or lint per expression kind).
