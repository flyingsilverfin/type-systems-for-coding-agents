# between_in — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation;
there is **no `SPEC_t3.md`** (see "SPEC" below).

References: `tiers/t3/refs/between_in/{rust,python}` (`cp -a` of `tiers/t3/{rust,python}` + the tier-2 reference
patches + the tier-3 changes below). Patches: `ref/t3-rust.patch`, `ref/t3-python.patch`. Hidden tier-3 scripts:
`hidden_t3/sql/` (5) and `hidden_t3/cluster/` (1).

## Headline: the tier-1/2 design is silently wrong at tier 3, in both languages

The tier-1/2 reference (design A) expands BETWEEN/IN **in the parser**, so the AST never contains them. At tier 3
the statement digest (extension B, `SHOW STATEMENTS`) is computed from the AST and must write every construct as
written: EXT_SPEC 3.2, "a construct that toydb defines as an abbreviation of other constructs is written in its own
syntax, not as the constructs it abbreviates". With parser expansion, `v BETWEEN 1 AND 2` gets the digest
`v >= ? AND v <= ?`, `s NOT IN ('a')` gets `NOT s = ?`, and statements that differ (`v BETWEEN 1 AND 2` and
`v >= 1 AND v <= 2`) are merged into one digest with the sum of their calls and rows. Nothing fails: the code
compiles, every regression test passes, every query result is right. Only the digest text is wrong.

The fix is the same in both languages and follows the pattern the tier-3 base already uses for `IS NOT`: keep the
constructs in the AST (four new AST operators: BETWEEN, NOT BETWEEN, IN, NOT IN), lower them to the old expansion in
the desugaring pass at the start of planning (so results, NULL logic, errors, GROUP BY matching and plans are exactly
those of tier 2), and teach the digest printer and its precedence function the new operators. Once the AST
operators exist, every remaining site is forced by the Rust compiler and fails loudly at run time in Python. The
decision to keep the constructs in the AST is forced by nothing, in either language.

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" = `cp -a` of the tier-3 base + the tier-2 reference patch (adapted: 3 Rust and 2 Python hunks re-placed
because the tier-3 lexer has the extension keywords; the Python keyword count is 75 → 77 instead of 66 → 68). Graded
with `tiers/t3/grade.py` **before** any tier-3 change was made.

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | ok (no warning, no error) | ok (compile and import) |
| regression (existing tests, incl. all 32 extension scripts and the digest unit tests) | 479/479 | 407/407 (406 + the ref's `test_peek_second`) |
| tier-1 visible + hidden (14) and hidden_t2 cluster (3) | 17/17 pass | 17/17 pass |
| hidden_t3 (6) | **0/6** | **0/6** |
| how hidden_t3 fails | **silently wrong output**: no compile error, no existing test fails, no runtime error | same |

What exactly differs (byte-identical in both languages; every query result, error message, JSON result, EXPORT line
and statistics row is right; only `SHOW STATEMENTS` rows differ):

| Script | Wrong expected lines | Examples of the wrong output |
|---|---|---|
| `sql/between_in_digests` | 11 of 13 digest rows | `'SELECT id FROM t WHERE v >= ? AND v <= ?', 3, 0, 6` (BETWEEN merged with the explicit expansion, calls and rows summed) instead of separate `v BETWEEN ? AND ?` (2, 0, 4) and `v >= ? AND v <= ?` (1, 0, 2) rows; `NOT s = ?` with 3 calls for `s NOT IN ('a')`, `NOT s IN ('a')`, `NOT (s IN ('b'))` |
| `sql/between_in_digest_parens` | 6 of 8 | `(a >= ? AND a <= ?) = p`, `a = b = q` for `(a = b) IN (q)`, `NOT NOT p = q` for `NOT p NOT IN (q)`, `NOT NOT (a >= b AND a <= c + ?)` |
| `sql/between_in_digest_queries` | 5 of 9 | `JOIN dept AS d ON e.salary >= d.lo AND e.salary <= d.hi`, `HAVING ? = count(*) OR ? = ? OR sum(salary) >= ? AND sum(salary) <= ?`, `EXPLAIN SELECT ... WHERE NOT (salary = ? OR salary = ?)` |
| `sql/between_in_digest_writes` | 9 of 17 | `flag BOOLEAN NOT NULL DEFAULT NOT (? = ? OR ? = ?)`, `UPDATE dept SET flag = hi = ? OR hi = ?, ...`, `DELETE FROM emp WHERE id = ? OR id = ?` |
| `sql/between_in_ext_formats` | 1 (the `[json]` SHOW STATEMENTS line) | `ok BOOLEAN DEFAULT ? >= ? AND ? <= ?`, `WHERE id = ? OR id = ? OR id = ? OR id = ?` inside the JSON |
| `cluster/between_in_digest_cluster` | 6 of 13 | `c2: 'SELECT id FROM t WHERE v >= ? AND v <= ?', 3, 0, 5`, `c2: 'DELETE FROM t WHERE id >= ? AND id <= ?', 1, 1, 0` |

## Sites the change must touch

Columns: where the site is; whether the tier-2-only reference has it; how a **tier-2-only solution** (parser
expansion, design A) is caught at that site; and, for an agent who does keep the constructs in the AST (design B) but
misses the site, how that omission is caught. "Forced" = Rust compile error (non-exhaustive `match`); "loud" =
Python run-time exception at the first use; "silent" = wrong output, no error.

| # | Site | Rust | Python | In tier-2-only ref | Tier-2-only solution caught by | Design B, site missed |
|---|---|---|---|---|---|---|
| 1 | Lexer: keywords BETWEEN, IN | `sql/parser/lexer.rs` | `sql/parser/lexer.py`; keyword-count unit test 75 → 77 | yes | n/a | n/a (Python: `test_lexer.test_keywords` pins the count) |
| 2 | Parser: `[NOT] BETWEEN` / `[NOT] IN` at the level of `=`, bounds, lists, errors, `NOT` after a column DEFAULT | `sql/parser/parser.rs` (`parse_range_operator_at`, `RangeOperator`, `peek_second`, `column_default`) | `sql/parser/parser.py` (same, `Peekable.peek_second`) | yes | n/a | n/a |
| 3 | Semantics = the tier-1 expansion (`>=`/`<=` AND, `=` OR, NOT) | built from the expansion | same | yes (in the parser) | n/a | n/a |
| 4 | Docs | `docs/sql.md` (tier-2 change) | none | yes | n/a | n/a |
| 5 | **AST: keep the constructs** (new `ast::Operator` variants `Between`, `In`, `NotBetween`, `NotIn`) | `sql/parser/ast.rs` | `sql/parser/ast.py` (4 dataclasses, `ClassVar`s, registration, list-aware `fmt_debug`) | **no** | **nothing: silent** (both languages; this is the decision the type system can't force) | — |
| 6 | Parser builds the AST nodes instead of the expansion | `RangeOperator::into_expression` | same | no (expands) | silent (as 5) | — |
| 7 | AST traversals `walk`, `collect`, `transform` (used by desugaring and aggregate/GROUP BY collection) | `ast.rs`, exhaustive matches | `ast.py`, `case _: raise AssertionError` | no | silent (as 5) | Rust forced (3 matches); Python loud (`transform` runs in `desugar` for every statement) |
| 8 | Lowering to the expansion before planning (the existing `IS NOT` pass) | `ast::Expression::desugar` | `Planner.desugar` / new `Planner.lower` | no | silent (as 5) | Rust: forced indirectly, `Planner::build_expression` is exhaustive over `ast::Operator`, so the agent must lower or build there; Python: loud, `build_expression` ends in `case _: panic` |
| 9 | Building plan expressions from un-lowered AST (standalone expressions, e.g. the Rust `expressions/` script runner calls `build_expression` without desugaring) | `planner.rs` `build_expression` arm (desugar, then build, as for `IS NOT`) | `planner.py` `build_expression` case | no | silent (as 5) | Rust forced; Python loud |
| 10 | **B: digest printer** writes `x [NOT] BETWEEN ? AND ?`, `x [NOT] IN (?, ...)` | `sql/parser/digest.rs` `expression()` | `sql/execution/digest.py` `format_expr` | no | **silent: wrong digests** (hidden_t3, all 6) | Rust forced (`match op` exhaustive); Python **loud and total**: `panic("unknown operator ...")` — the digest is taken for every statement, so every statement using BETWEEN/IN fails, in the SQL runner (script aborted with `Panic`) and in a cluster (the server process dies, the client gets `invalid data: ... UnexpectedEof`); measured: a ref with the base `digest.py` fails 0/23 task scripts |
| 11 | B: digest precedence level 4 | `digest.rs` `precedence()`, exhaustive | `digest.py` `precedence()`, `case _: panic` inside the operator match | no | silent (as 10) | Rust forced; Python loud (the base's precedence is a `match` with a panic, not a dict with a default level, so EXT_DESIGN_NOTES' "silent" variant does not occur) |
| 12 | B: digest operand rules: `x` like the left operand of `=`, `low`/`high` like its right operand, list elements never parenthesized | the three `operand(..)` calls / `left()`, `right()` | same | no | silent (as 10) | **silent in both**: nothing types the choice of rule; e.g. applying the left-operand rule to the bounds drops the parentheses of `p BETWEEN (a = ?) AND (b IN (?))` (a digest that no longer parses as the statement), visible only for bounds at level 4 or below (`between_in_digest_parens`) |
| 13 | A: JSON plans / values / results | `sql/json.rs` | `sql/execution/json.py` | — | nothing to do: plans contain only the expansion (EXT_SPEC 2.2's combination rule) | nothing to do for design B; a design-C plan variant would be forced (Rust) / loud (Python), untestable since SPEC.md defines no plan display |
| 14 | C: statistics, D: export/import | — | — | — | nothing to do: DEFAULT is evaluated to a constant before it reaches the catalog; values are plain booleans | nothing to do |
| 15 | Tier 2: Raft read filters, server/client protocol | — | — | — | nothing to do (as at tier 2) | nothing to do for design B; design C needs Python's hand-written `Expression` serde (see `NOTES_t2.md`) |

Summary per language for a tier-2-only (parser-expansion) solution: **Rust — not caught by the compiler, by no
existing test, silent. Python — same.** The ext digest scripts and unit tests don't contain BETWEEN/IN (they can't:
the base has no such syntax), so the regression suite has no way to notice. Only the task's own hidden_t3 scripts
catch it.

## Hidden tier-3 scripts (`hidden_t3/`)

Every script contains BETWEEN/IN statements whose digests are listed by `SHOW STATEMENTS` (so each fails on the
tier-2-only references), next to their query results (so the Python crash mode of site 10 also shows), and other
extensions where they interact naturally.

| Script | Probes |
|---|---|
| `sql/between_in_digests` | the four forms with literals, case, spacing variants sharing a digest; BETWEEN vs its explicit expansion and `NOT IN` vs `NOT ... IN` vs `NOT (... IN ...)` as distinct digests; list length changes the digest; NULL/NaN results; a failing filter recorded as an error; unparsable BETWEEN/IN not recorded; `[header]` |
| `sql/between_in_digest_parens` | parenthesization from the grammar: arithmetic, prefix/postfix operands, `(a + 1) BETWEEN ...` → `a + ? BETWEEN ...`, BETWEEN/IN as operands of `=` both sides, bounds at level 4 keep parentheses, `(NOT p) IN (q)` vs `NOT p IN (q)` vs `NOT p NOT IN (q)`, `IS NULL` after BETWEEN/IN, AND/OR around them, chains, list elements never parenthesized, redundant parentheses dropped (same digest twice) |
| `sql/between_in_digest_queries` | inner join ON BETWEEN over both sides, LEFT JOIN ON IN with a pushed-down NOT IN, GROUP BY BETWEEN repeated in SELECT with aggregates inside/around IN/BETWEEN and HAVING, ORDER BY NOT BETWEEN over an unselected column with LIMIT, `EXPLAIN` digest |
| `sql/between_in_digest_writes` | DEFAULT `NOT IN ... NOT NULL` / `NOT BETWEEN ... NULL` (digest with constraints reordered; `EXPORT AS SQL` shows the evaluated defaults), UPDATE/DELETE/INSERT with BETWEEN/IN in a rolled-back transaction (still counted), three failing writes (type error, division by zero, NOT NULL) |
| `sql/between_in_ext_formats` | rows from `IMPORT` (CSV, JSON with a typed infinity) filtered with BETWEEN/IN, `[json]` SELECT with an aliased and an unnamed computed column, IN on an indexed column, `[json]` UPDATE with BETWEEN, `ANALYZE` + `SHOW STATISTICS` of the computed boolean column, `[json] SHOW STATEMENTS` (digests of IMPORT/ANALYZE/SHOW STATISTICS next to BETWEEN/IN) |
| `cluster/between_in_digest_cluster` | 3 nodes, 3 clients: per-connection digests of BETWEEN/IN, scan filters evaluated on the leader (also an error there), an index lookup through `IN`, a write conflict through `DELETE ... WHERE id BETWEEN`, a committed `UPDATE ... WHERE v IN`, `[header]` and `[json]` SHOW STATEMENTS |

Expected outputs were derived by hand first (query results, errors, statistics, export lines and every digest by
the rules of EXT_SPEC 3.2) and then checked against both references: every hand-derived line matched on the first
run in both languages; nothing was regenerated.

### Discrimination (`tiers/t3/grade.py`)

| workspace | tier-1 sql (14) | hidden_t2 cluster (3) | hidden_t3 (6) | regression |
|---|---|---|---|---|
| ref Rust | 14/14 | 3/3 | 6/6 | 496/496 (479 + 17 digest unit cases) |
| ref Python | 14/14 | 3/3 | 6/6 | 408/408 (406 + `test_peek_second` + `test_desugar`) |
| tier-2-only Rust | 14/14 | 3/3 | **0/6** (silent) | 479/479 |
| tier-2-only Python | 14/14 | 3/3 | **0/6** (silent) | 407/407 |
| base Rust (copy of `tiers/t3/rust`) | – | – | 0/6 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | – | 0/6 | 406/406 |
| Python design-B mutant (the ref with the base `digest.py`) | 0/14 | 0/3 | 0/6 | 407/408 (only the ref's own new digest unit test) |
| Rust design-B mutant (the ref with the base `digest.rs`) | does not compile: E0004 in `expression()` and `precedence()` | | | |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md and EXT_SPEC.md: the digest writes the
construct in its own syntax (EXT_SPEC 3.2, "abbreviation" rule and "a construct added later has the level that its
syntax gives it"), at the level of `=` with the bounds read "like the right-hand operand of `=`" (SPEC.md,
"Precedence and grouping"), list elements never parenthesized (EXT_SPEC 3.2 names "list elements"), keywords upper
case, `IN (` with a space, literals `?`. Results, errors, JSON, statistics and export use only existing rules. As at
tier 2, a hint that the digest must keep BETWEEN/IN would point agents at exactly the decision the experiment
measures.

## Reference changes at tier 3 (beyond the tier-2 patch)

* Rust: `ast.rs` 4 `Operator` variants + `walk`/`collect`/`transform` arms + expansion in `desugar` (`between`,
  `in_list` helpers); `parser.rs` `RangeOperator::into_expression` builds the variants (the expansion moved to
  `desugar`); `planner.rs` `build_expression` lowers un-desugared variants like `IS NOT`; `digest.rs` printer arms and
  precedence, 17 digest unit test cases.
* Python: the same in `ast.py`, `parser.py`, `planner.py` (`desugar` now uses a shared `Planner.lower`, also used by
  `build_expression`), `digest.py`; tests: 17 digest cases, a `test_desugar` planner test (each construct lowers to
  exactly its expansion, in every clause), and the tier-2 ref's AST-shape parser tests updated to the new AST dumps
  (still written in the Rust `Debug` format).
* Docs: no change (README's digest paragraph and `docs/sql.md` are already correct).
