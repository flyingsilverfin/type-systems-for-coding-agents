# between_in — tier-4 notes for experimenters (never shown to agents)

Tier 4 adds seven extension layers on top of tier 3 (formatter, views, describe, estimate, prepared statements,
lint, change log; see `tiers/t4/EXT4_SPEC.md`). Agents at tier 4 get the unchanged `SPEC.md` plus the extensions'
user documentation; there is **no `SPEC_t4.md`** (see "SPEC" below).

References: `tiers/t4/refs/between_in/{rust,python}` (`cp -a` of `tiers/t4/{rust,python}` + the tier-3 reference
patches, adapted, + the tier-4 changes below). Patches: `ref/t4-rust.patch`, `ref/t4-python.patch` (reproduce the
refs exactly from the base, checked). Hidden tier-4 scripts: `hidden_t4/sql/` (5) and `hidden_t4/cluster/` (1).

## Headline

The tier-3 design (BETWEEN/IN kept as four AST operators, lowered to the tier-1 expansion at the start of planning)
carries over: after lowering nothing new exists, so describe, estimate, the plan cache, views' re-planning and the
change log's row data are automatic. Three tier-4 sites remain, in the formatter and in lint:

* **Rust**: the compiler flags two of them (the formatter's printer and lint's operand traversal, E0004). The third,
  lint's rules applied **through the expansion** (EXT4_SPEC 7.1 "abbreviations are checked as their expansions"),
  is not flagged: lint's rule test ends in `_ => {}`, so once the two forced arms exist the code compiles and LINT
  silently gives no `null_comparison`/`type_mismatch` warning for `x IN (1, NULL)` or `id IN ('a')`.
* **Python**: no existing test notices anything (the tier-3-only ref passes the whole tier-4 regression suite,
  553/553). The printer and the traversal are loud (`case _: panic` at the first FORMAT, CREATE VIEW, SHOW PREPARED or
  LINT of a statement with BETWEEN/IN; in a cluster the server process dies). The expansion site is silent, as in
  Rust.

So at tier 4 the type system again tells the agent *where* (two forced sites, which in Python would also surface
loudly on first use) but not *what*: the one site whose content is "apply the comparison rules to each comparison
of the expansion" is silent in both languages.

## Step 1: porting the tier-3 patches

Applied with `patch -p1`; everything applied with offsets except:

* Rust `src/sql/parser/parser.rs` hunk 5 (the new `parse_column_default`) failed because tier 4 replaced
  `parse_drop_table` by `parse_drop` (DROP TABLE / DROP VIEW); re-placed after `parse_create_table_column`.
* Python `tests/sql/parser/test_lexer.py`: keyword count 87 → 89 (tier 4 added 12 keywords; tier 3 was 75 → 77).
* Python `toydb/sql/execution/digest.py` hunk 2 (BETWEEN/IN at level 4 in `precedence`) failed: tier 4 moved
  `precedence` to `toydb/sql/parser/format.py`, shared by the digest and the formatter; the four lines went there.
  (In Rust `digest::precedence` stayed in `digest.rs` and is `pub(super)`-shared with the formatter; the hunk applied.)
* Python `toydb/sql/planner/planner.py` hunk 1 (`desugar` uses the shared `Planner.lower`) failed: tier 4 split
  `desugar` into `transform_expressions` + `desugar_expression` (the latter also used by prepared statements to
  evaluate EXECUTE arguments); `desugar_expression` now returns `expr.transform(Planner.lower)`.

This adapted state is the **tier-3-only** reference (scratch copy, graded in step 3).

## Step 3: the tier-3-only references on the tier-4 scripts

Graded with `tiers/t4/grade.py` before any tier-4 change, on all 29 task scripts (14 tier-1 sql, 3 hidden_t2
cluster, 6 hidden_t3, 6 hidden_t4).

| Scripts | Rust tier-3-only | Python tier-3-only |
|---|---|---|
| build | **compile error**: E0004 non-exhaustive `Operator` match in `format::expression` (`sql/parser/format.rs:76`) and in lint's `operands` (`sql/execution/lint.rs:455`) | ok |
| regression (existing tests: 280 golden runs incl. the 45 ext4 scripts, unit tests) | not run (build failed) | **553/553 pass** (no existing test contains BETWEEN/IN) |
| tier-1 (14), hidden_t2 (3), hidden_t3 (6) | 0/23 (build) | 23/23 pass |
| hidden_t4 (6) | 0/6 (build) | **0/6, runtime error** in every script |

How each hidden_t4 script fails on the Python tier-3-only ref (all are `Panic: unknown operator ...` from
`format_expr`'s `case _: panic`; the SQL runner aborts the script, the cluster server process dies):

| Script | First failing statement | Path |
|---|---|---|
| `sql/between_in_format` | the first `FORMAT ... BETWEEN ...` | FORMAT → `format_statement` → `format_expr` |
| `sql/between_in_views` | the first `CREATE VIEW` (query with BETWEEN) | `create_view` → `format_one_line` (stored query text) |
| `sql/between_in_lint` | the setup `CREATE VIEW v ... n IN (1, 2) ...` | as views (the LINT statements would panic next, in lint's `operands`) |
| `sql/between_in_prepared` | the final `SHOW PREPARED` (every earlier PREPARE/EXECUTE/DESCRIBE EXECUTE is right) | `PreparedStatements.rows` → `format_one_line` |
| `sql/between_in_changes` | `CREATE VIEW mid ...` | as views |
| `cluster/between_in_view_cluster` | `c1: CREATE VIEW mid ...` | as views, on the server; the client gets `invalid data: ... UnexpectedEof` |

No hidden_t4 script fails on the tier-3-only refs through silently wrong output: the silent site (lint expansion)
is behind the loud/forced ones. It is measured separately with the mutants below.

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`); "loud" = Python run-time exception at the first use;
"silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-3-only solution** (the tier-3 reference design ported to the tier-4 codebase) is caught at that site.

| # | Tier | Site | Rust | Python | Tier-3-only, Rust | Tier-3-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | lexer: keywords BETWEEN, IN | `parser/lexer.rs` | `parser/lexer.py`; keyword-count unit test 87 → 89 | done | done |
| 2 | core | parser: `[NOT] BETWEEN`/`[NOT] IN` at the level of `=`, bounds, lists, errors, `NOT` after a column DEFAULT | `parser/parser.rs` | `parser/parser.py` | done | done |
| 3 | core / t3 | AST: 4 operators + `walk`/`collect`/`transform` (prepared's substitution and parameter check use them too) | `parser/ast.rs` | `parser/ast.py` | done | done |
| 4 | core / t3 | lowering to the expansion before planning; standalone `build_expression` arm | `ast.rs` `desugar`, `planner.rs` | `planner.py` `lower`, `desugar_expression`, `build_expression` | done | done (hunk re-placed into `desugar_expression`, step 1) |
| 5 | t2 | Raft, server, client | – | – | automatic | automatic |
| 6 | t2 | docs | `docs/sql.md` | none | done | n/a |
| 7 | t3 | digest printer | `parser/digest.rs` `expression` | `execution/digest.py` `format_expr` | done | done |
| 8 | t3 + t4 | **operator precedence, shared by digest and formatter** (F2) | `digest.rs` `precedence`, exhaustive | `parser/format.py` `precedence` (moved there from `digest.py` at tier 4), `case _: panic` | done (one site) | done (hunk re-placed, step 1) |
| 9 | t3 | JSON, statistics, export/import | – | – | automatic | automatic |
| 10 | **t4** | **formatter printer** (F1): `x [NOT] BETWEEN a AND b`, `x [NOT] IN (...)` with literal values, operands parenthesized as in the digest | `parser/format.rs` `expression` | `parser/format.py` `format_expr` | **compiler** (E0004) | **not by an existing test**; loud at the first FORMAT / CREATE VIEW / SHOW PREPARED / LINT warning (all 6 hidden_t4 scripts) |
| 11 | t4 | views: stored one-line text, SHOW VIEWS, EXPORT AS SQL, DROP TABLE dependency | via 10 | via 10 | (10) | (10): loud at CREATE VIEW |
| 12 | t4 | views: re-planning the stored text on use | automatic (parse + `desugar`) | automatic | automatic | automatic |
| 13 | t4 | prepared: SHOW PREPARED text | via 10 | via 10 | (10) | (10): loud at SHOW PREPARED |
| 14 | t4 | prepared: `$n` inside BETWEEN/IN (substitution, parameter check), BETWEEN/IN in EXECUTE arguments | automatic (site 3; arguments through `build_expression`'s arm, site 4) | automatic (site 3; arguments through `desugar_expression`, site 4) | automatic | automatic |
| 15 | t4 | change log: `create_view` data | via 10 | via 10 | (10) | (10): loud at CREATE VIEW, before anything is recorded |
| 16 | t4 | **lint traversal** (L3): the operands of the constructs, in canonical order (also `is_constant`) | `execution/lint.rs` `operands`, exhaustive | `execution/lint.py` `operands`, `case _: panic` | **compiler** (E0004) | **not by an existing test**; loud at every LINT of a statement with BETWEEN/IN (`between_in_lint`, cluster) |
| 17 | t4 | **lint rules through the expansion** (L1/L2): `null_comparison` and `type_mismatch` once per comparison of `x >= a AND x <= b` / `x = a OR ...`, about the construct, null warnings before type warnings, type warnings in expansion order | `lint.rs` `Linter::operator` (`_ => {}`) → new `comparisons` | `lint.py` `comparisons` (was `as_comparison`, `case _: return None`) | **not at all: silent** (no compile error once 10 and 16 have arms; no existing test) | **not at all: silent** |
| 18 | t4 | describe: types and nullability | automatic (lowered; the planned `>=`/`<=` forms are recognized) | automatic | automatic | automatic |
| 19 | t4 | estimate | automatic (lowered) | automatic | automatic | automatic |
| 20 | t4 | digests of the tier-4 statements (`CREATE VIEW`, `PREPARE`, `FORMAT`, `LINT` containing BETWEEN/IN) | automatic (site 7) | automatic | automatic | automatic |

Summary for a tier-3-only solution: **Rust — two sites caught by the compiler (10, 16), one silent (17);
Python — nothing caught by the compiler or by an existing test; 10 and 16 loud at first use, 17 silent.**
Rust fixes for 10 and 16 are mechanical arms (they don't need 17); an agent who fixes the compile errors and stops
has the silent bug.

## Hidden tier-4 scripts (`hidden_t4/`)

| Script | Probes |
|---|---|
| `sql/between_in_format` | FORMAT of the four forms with literal values (`-1`, `2E3`, `'a''b'`, NULL, `1.50`, NAN, ±INFINITY); parenthesization: arithmetic and `<` in operands, bounds at level 4 or below keep parentheses, `(a = 1) IN (...)` vs `TRUE = (a IN (1))`, `(NOT a) IN`, `NOT a NOT BETWEEN`, IS NULL after, AND after, list elements never parenthesized; quoted `"in"`/`"between"`; every clause (JOIN ON, GROUP BY, HAVING, ORDER BY DESC); CREATE TABLE defaults with `NOT IN ... NOT NULL` (constraint order), INSERT, UPDATE (assignment order), DELETE; EXPLAIN, CREATE VIEW, PREPARE with `$n`, EXECUTE arguments, LINT, FORMAT FORMAT (read-back); `[json]`; parse errors |
| `sql/between_in_views` | five views with BETWEEN/IN (WHERE, select item, column list, GROUP BY repeated in SELECT, a view of views with a join); SHOW VIEWS text; rows; BETWEEN/IN over view columns (incl. a join `ON m.id IN (k.id, k.id + 1)`); DESCRIBE of view columns; errors at use (no short-circuit `can't compare 'apple' and 2`) and at creation; dependency check; EXPORT AS SQL and a round trip through the exported lines |
| `sql/between_in_lint` | `null_comparison` through the expansion (one per comparison: `NULL IN (1, 2)` twice), `type_mismatch` in expansion order with the column on either side, rule order within the construct then its operands (incl. a nested BETWEEN and LIKE in an IN list), constant conditions / ORDER BY, qualified join columns, view columns (incl. a BOOLEAN column computed by IN), UPDATE/DELETE/CREATE TABLE DEFAULT/INSERT, parameter types of the enclosing PREPARE, `[header]` |
| `sql/between_in_prepared` | `$1 BETWEEN $2 AND $3`, `s [NOT] IN ($1, $2)`, NULL arguments (3VL), errors through a parameter, BETWEEN/IN as EXECUTE arguments (value, error, non-constant, wrong type), parameter checks (`no type given for parameter $2`, outside PREPARE), writes, the plan cache (`executions`/`plans`), DESCRIBE EXECUTE (types of the expansion), SHOW PREPARED text |
| `sql/between_in_changes` | SHOW CHANGES of UPDATE/DELETE with BETWEEN/IN filters, `create_view` data of a view using them, a table whose DEFAULTs are BETWEEN/IN (evaluated), a rolled-back and a committed transaction with view + update, a failing UPDATE (nothing recorded), DROP VIEW, versions |
| `cluster/between_in_view_cluster` | 3 nodes, 3 clients: a view created on one client used on the others, SHOW VIEWS, per-client prepared statements, FORMAT (text and `[json]`), LINT through the expansion, writes changing the view's rows, SHOW CHANGES through every node, EXPORT AS SQL, DROP VIEW in a transaction, per-client SHOW STATEMENTS (digests of CREATE VIEW, FORMAT, LINT, PREPARE with `$n`, EXECUTE) |

No `[plan]`, EXPLAIN output or ESTIMATE (plan displays of the expansion are not defined by SPEC.md, as in tiers
1-3). Rows whose order could depend on the design have ORDER BY; DELETE/UPDATE through key lookups use ascending
lists only (the change log records lookup order). Every script contains statements whose output depends on sites
10 and 16/17, so each fails on the tier-4 base (parse errors) and on the Python tier-3-only ref (panic).

Expected outputs were derived by hand from SPEC.md, EXT_SPEC and EXT4_SPEC first and then run: every line matched
on the first run in both languages, nothing was regenerated (the only edits after writing were a reordering of
three EXECUTEs, made before any run because the plan-cache count had been derived for the wrong order, and an
ORDER BY added to a two-row view query).

### Discrimination (`tiers/t4/grade.py`)

| workspace | tier-1 sql (14) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (6) | regression |
|---|---|---|---|---|---|
| ref Rust | 14/14 | 3/3 | 6/6 | 6/6 | 833/833 (810 + 17 digest + 4 format + 2 lint unit cases) |
| ref Python | 14/14 | 3/3 | 6/6 | 6/6 | 554/554 (551 + `test_peek_second`, `test_desugar`, `test_expansions`) |
| tier-3-only Rust | build fails (E0004 ×2) | | | 0/6 | – |
| tier-3-only Python | 14/14 | 3/3 | 6/6 | **0/6** (loud) | 553/553 |
| base Rust (copy of `tiers/t4/rust`) | – | – | – | 0/6 | 810/810 |
| base Python (copy of `tiers/t4/python`) | – | – | – | 0/6 | 551/551 |
| Rust mutant: ref without the lint expansion arms (site 17 missed; compiles, no warning) | | | | 4/6: fails `between_in_lint` (35 missing warning lines) and the cluster script (3 LINT lines) | 831/833 (only the ref's own 2 new lint cases) |
| Python mutant: same (site 17 missed) | | | | 4/6, the same two scripts, same lines | 553/554 (only the ref's `test_expansions`) |
| Python mutant: ref with the base `lint.py` (sites 16 and 17 missed) | | | | 4/6, loud: `Panic: unknown operator In(...)` at the first LINT; the cluster server dies at the LINT | 553/554 |

Both references pass the same expected files, i.e. produce byte-identical output. Site 17 (silent in both languages)
is caught only by `between_in_lint` and `between_in_view_cluster`.

## SPEC

No `SPEC_t4.md`. Everything the tier-4 scripts test follows from SPEC.md (the expansions, precedence, keywords,
three-valued logic, errors) and the extension specs: the canonical text writes an abbreviation in its own syntax at
the level its syntax gives it with literals by EXT4_SPEC 1.4 (EXT4_SPEC 1.5, 2.1; EXT_SPEC 3.2 for the levels and
list elements, as at tier 3); lint checks abbreviations as their expansions, one warning per comparison, about the
construct, rules in table order and type mismatches in expansion order (EXT4_SPEC 7.1, 7.2); describe types an
abbreviation as its expansion (4.1, 4.2); views, prepared statements, the change log and EXPORT use the one-line
form (2.2). As at tiers 2 and 3, a hint would point the agent at exactly what the experiment measures.

## Reference changes at tier 4 (beyond the adapted tier-3 patch)

* Rust: `format.rs` printer arms for the four operators (like the digest's, with literals); `lint.rs`: `operands`
  arms (the operand, then the bounds or the list), and the rule test `Linter::operator` gets arms for the four
  operators that pass the expansion's comparisons, `(x, low), (x, high)` or `(x, ei)...`, to `comparisons` (the old
  `comparison`, generalized to a list of operand pairs: NULL warnings for each pair, then type mismatches for each
  pair, so a single comparison behaves exactly as before). Unit tests: 4 formatter cases (2 statements, 2 round
  trips), 2 lint cases.
* Python: the same in `format.py` (`format_expr`) and `lint.py` (`operands`; `as_comparison` becomes
  `comparisons`, returning the list of operand pairs; `check` gives the NULL warnings, then the type warnings).
  Unit tests: 3 expression cases and 1 one-line case in `test_format.py`, `test_expansions` in `test_lint.py`.
* Docs: no change (no README or `docs/` text describes lint rules or the formatter per operator).
