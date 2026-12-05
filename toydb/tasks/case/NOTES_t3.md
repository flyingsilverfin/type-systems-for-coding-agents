# case — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation;
there is **no `SPEC_t3.md`** (see "SPEC" below).

References: `tiers/t3/refs/case/{rust,python}` (`cp -a` of `tiers/t3/{rust,python}` + the tier-2 reference
patches + the tier-3 changes below). Patches: `ref/t3-rust.patch`, `ref/t3-python.patch`. Hidden tier-3 scripts:
`hidden_t3/sql/` (4) and `hidden_t3/cluster/` (1).

## Headline: a tier-2 solution is caught everywhere at tier 3, but only Rust is told where

CASE is a new AST node and a new plan expression (it can't be expressed with the existing ones, see
`NOTES_t2.md`). The tier-3 base consumes both in four places, and each of them is an exhaustive `match` in Rust and a
`match ... case _: panic/raise` in Python:

* the AST rewrite `ast::Expression::transform` (used by the `IS NOT` desugaring that the planner runs first),
* the digest printer and the digest precedence function (extension B, `SHOW STATEMENTS`),
* the JSON expression writer (extension A, `[json]`/`!format json` of plans).

So the tier-2 reference, applied unchanged to the tier-3 base, **does not compile in Rust** (four E0004 errors that
name exactly the four sites) and **crashes at run time in Python** on the first statement that contains a CASE (the
digest is computed for every statement, before planning). Python's crash is visible through the task's own visible
script, so no Python agent can miss the digest printer and the AST rewrite either; what Python can miss is the
JSON writer, which only `[json]` plan output reaches (no existing test, no tier-1/2 script, no visible script), and
whose omission is then a crash in a feature the agent never ran. In Rust the compiler forces all four, and what is
left unchecked is the content of the arms (template text, parenthesization, descending into the parts).

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" = `cp -a` of the tier-3 base + the tier-2 reference patch. The patch applied with offsets and three
lexer hunks with fuzz 1 in each language (the keyword lists have the 9 extension keywords; the new keywords still
land in alphabetical order: `Case` after `By`, `Else`/`End` after `Drop`, `Then` after `Text`, `When` after
`Varchar`), and one rejected Python test hunk: `test_lexer.py`'s keyword count, re-applied by hand as 75 → 80
(tier 2: 66 → 71). Graded with `tiers/t3/grade.py` **before** any tier-3 change was made (snapshot taken right
after applying the patch).

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | **compile error**: 4 × E0004 non-exhaustive patterns, `Case { .. }` not covered, at `sql/json.rs:252` (`json::expression`), `sql/parser/ast.rs:477` (`ast::Expression::transform`), `sql/parser/digest.rs:210` (`digest::expression`), `sql/parser/digest.rs:289` (`digest::precedence`); lib and lib-test targets | ok (compile and import) |
| regression (existing tests, incl. the 32 extension scripts and the digest/JSON unit tests) | not run (0/0: build failed) | 406/406, nothing notices |
| tier-1 visible + hidden (13) and hidden_t2 cluster (3) | 0/16 (build failed) | **0/16, runtime error** |
| hidden_t3 (5) | **0/5** (build failed) | **0/5, runtime error** |
| how it fails | compiler | **runtime error** in every script at the first statement containing a CASE: `Panic: unknown expression Case { operand: None, branches: [...], else: ... }` raised by `digest.format_expr` (`case _: panic`), called from `Session.execute` before planning; in a cluster the server-side session panics on the statement and drops the connection, and the client gets `invalid data: Io { inner: Error { kind: UnexpectedEof, message: "failed to fill whole buffer" }, additional: 1 }` (first at `c2:[json]> EXPLAIN ...` in `case_ext_cluster`, after the CASE-free CREATE/INSERT of `c1` succeeded) |

No script fails by an existing test failing, and none fails with silently wrong output, in either language.

## Sites the change must touch

"Forced" = Rust compile error (non-exhaustive `match`); "loud" = Python run-time exception at the first use;
"silent" = wrong output, no error; "automatic" = nothing to do. The last column says how a **tier-2-only solution**
(the tier-2 reference, or any tier-2 implementation that leaves the tier-3 sites alone) is caught at that site.
"Existing test" means the regression suite (unit tests and the golden scripts of tier 2 and the extensions); the
task's own visible script is listed separately, since the agent has it.

### Tier-1 core (unchanged from tier 1; see `NOTES.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 1 | Lexer: keywords CASE WHEN THEN ELSE END | `sql/parser/lexer.rs` | `sql/parser/lexer.py`; keyword count test `test_lexer.py` 75 → 80 | has it |
| 2 | Parser: `parse_case`, CASE as an atom, the syntax errors | `sql/parser/parser.rs` | `sql/parser/parser.py` | has it |
| 3 | AST node + `walk`, `collect` (aggregate and GROUP BY collection) | `sql/parser/ast.rs` `Expression::Case` | `sql/parser/ast.py` `Case` | has it |
| 4 | Planner: build all parts (unknown columns always error) | `planner.rs` `build_expression` | `planner.py` | has it |
| 5 | Plan expression: lazy `evaluate`, `walk`, opaque `transform`, `map_columns`/`replace_column`/`shift_column`, display, display precedence (atom), constant folding of column-free CASE | `sql/types/expression.rs` | `sql/types/expression.py` (+ comment in `optimizer.py`) | has it |
| 6 | Docs | `docs/sql.md` | none | has it |

### Tier 2 (unchanged; see `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 7 | Serde of the plan expression (`Read::Scan` filters over Raft, `Explain(Plan)` to the client) | automatic (derives) | `Expression.serialize`/`deserialize` + `_VARIANTS` in `expression.py` | has it |
| 8 | `test_expression.py::test_encoding` (unknown-variant probe `\x14` → `\x15`, CASE rows) | n/a | unit test | has it |

### Tier 3: extension sites

| # | Site | Why | Rust | Python | Tier-2-only solution caught by |
|---|---|---|---|---|---|
| 9 | **AST rewrite** `ast::Expression::transform` (run by `Statement::desugar` / `Planner.desugar` at the start of planning, to lower `IS NOT`) | must rebuild a CASE from its rewritten parts, so that `IS NOT` inside a CASE is lowered like everywhere else | `sql/parser/ast.rs`: **forced** (E0004 at 477) | `sql/parser/ast.py`: **loud and total**: `AssertionError: unknown expression Case` from `case _: raise` for every planned statement with a CASE (measured: mutant M2 below fails 21/21 task scripts) | Rust: **compiler**. Python: no existing test; the task's visible script and every tier-1/2 script (runtime error) — but in the tier-2-only state the digest panic (site 10) comes first |
| 10 | **B: digest printer** | write `CASE [x] WHEN ? THEN ? ... [ELSE ?] END`, keywords upper case, parts never parenthesized as a whole (EXT_SPEC 3.2: keyword-delimited parts) | `sql/parser/digest.rs` `expression()`: **forced** (E0004 at 210) | `sql/execution/digest.py` `format_expr()`: **loud and total**: `panic("unknown expression ...")`; the digest is taken for every statement, so every statement with a CASE fails, in the SQL runner (script aborted) and in a cluster (client: `invalid data: ... UnexpectedEof`) | Rust: **compiler**. Python: **no existing test** (406/406); the task's visible script `case_expr` and all tier-1/2 scripts (0/16, runtime error) |
| 11 | **B: digest precedence** | CASE is an atom (SPEC.md: "The whole `CASE ... END` is an expression atom"), level 11: never parenthesized as an operand (`CASE ... END + ?`, `-CASE ... END`, `CASE ... END!`, `NOT CASE ... END`) | `digest.rs` `precedence()`: **forced** (E0004 at 289) | `digest.py` `precedence()`: **automatic and correct** (`case _: return 11` for every non-operator expression) | Rust: **compiler**. Python: nothing to catch |
| 12 | **A: JSON expression writer** | `{"op":"CASE WHEN _ THEN _ ELSE _ END","args":[...]}`: the display template with one `_` per part, built from the form, the number of branches and the ELSE; args in display order (EXT_SPEC 2.2) | `sql/json.rs` `expression()`: **forced** (E0004 at 252; the arm can't use the static `&str` table, it builds the template) | `sql/execution/json.py` `expression_to_json()`: **loud, but only when a plan containing a non-folded CASE is written as JSON** (`[json] EXPLAIN`, `toysql !format json`); in a cluster it is raised in the client (the runner), not the server | Rust: **compiler**. Python: **nothing but hidden_t3**: no existing test, and no tier-1/2 or visible script writes JSON. Mutant M3 (all other sites done) passes 18/21: everything except the 3 scripts with `[json] EXPLAIN` |
| 13 | A: JSON values and results | CASE results are ordinary values (typed forms for NaN/±inf, mixed types per row) | automatic | automatic | – |
| 14 | B: digest row counts, quoting of the new keywords as names (`"case"`, `"when"`, `"end"`) | `format_ident` uses the lexer's keyword table | automatic | automatic | – |
| 15 | C: statistics | values written by CASE writes are ordinary values | automatic | automatic | – |
| 16 | D: export / import | a constant CASE DEFAULT is folded to its value before it reaches the catalog, so `EXPORT AS SQL` writes `DEFAULT 'std'`; imported rows are ordinary rows | automatic | automatic | – |
| 17 | Tier 2 + extensions: `[json] EXPLAIN` through the client | the client decodes the plan (site 7) and writes it with site 12 | automatic | site 7 (has it) + site 12 | as 12 |

Content checks the compiler does not make (Rust) and that the hidden_t3 scripts do: the exact template text (upper
case, single spaces, `_` per part, no `_` for a missing ELSE/operand), args in display order, the digest's keyword
spelling, never parenthesizing parts (`WHEN v > ? OR g = ? THEN`, `ELSE -v` for `ELSE (-v)`) while keeping
parentheses inside parts (`WHEN (v > ? OR g = ?) AND id < ?`, `THEN (v + ?) * ?`), and the atom level (`CASE ...
END + ?`, `-CASE ... END`, `CASE ... END!`, `NOT CASE ... END`). A wrong level or a printer that parenthesizes the
parts compiles and fails `case_digests`/`case_ext_clauses`; a template that ignores ELSE or the operand compiles and
fails the JSON scripts.

### The one silent site: descending into CASE in the AST rewrite (site 9), not tested

The natural mistake at site 9 is to copy the plan-level design (where `transform` keeps a CASE opaque, which the
tier-1 reference does and SPEC.md's optimizer rules require) and write `| Self::Case { .. } => expr` /
`case Case(): expr = self`. That compiles and runs, and passes every task script (Rust mutant R1: 21/21,
regression 483/483): an `IS NOT` left inside a CASE is still lowered when the planner builds it (the base's
`build_expression` lowers stray `IS NOT` too), so results and plans are identical. The only difference is GROUP BY
matching when the two spellings are mixed: `SELECT CASE WHEN v IS NOT NULL THEN 'set' END, COUNT(*) FROM t GROUP BY
CASE WHEN NOT v IS NULL THEN 'set' END` works on the references (and at tier 2, where the parser produced `NOT (v IS
NULL)` for both) but fails on R1 with `Error: invalid input: column v must be used in an aggregate or GROUP BY
expression`. SPEC.md only promises GROUP BY reuse for an expression "written the same way", so this is not tested
(it would need a SPEC_t3 addendum about a behaviour no reader of SPEC.md would expect to be at stake).

## Hidden tier-3 scripts (`hidden_t3/`)

Every script contains CASE statements reached through an extension (so each fails on the base and, in both
languages, on the tier-2-only references), next to their query results.

| Script | Probes |
|---|---|
| `sql/case_json_plans` | `[json] EXPLAIN` of: the searched form with two branches and ELSE; the simple form without ELSE; CASE as an operand of `*`, unary `-`, `!`; normalized `>=`/`!=` inside parts, a nested unfolded constant CASE, an alias and a table alias; folded constant CASE as constants (`Values: blank row` → `"rows":[[]]`), in a `KeyLookup` key, an `IndexLookup` value, and `Nothing`; CASE in a scan filter with unfolded constant parts, in a `Filter` over a `KeyLookup`, with the expressions around it folded; `[json]` SELECT with mixed result types per row, NULL and the typed NaN/-inf; a failing constant CASE as a planning error under `[json]`, a failing column-CASE part only when reached |
| `sql/case_json_queries` | `[json] EXPLAIN` and results of: CASE inside `sum(...)` and around `count(TRUE)` (`#2` → `"label":null`); GROUP BY a CASE (`#0 as band`, ordered by the alias); a simple CASE over a group column choosing aggregates; HAVING and ORDER BY by CASE expressions that are not selected (Remap/Order/Filter/Aggregate), a folded constant CASE in HAVING; a hash join with CASE pushed into both scans (each resolved against its own table), a nested loop join on a CASE (columns of both inputs, left first), CASE over the NULLs of a LEFT JOIN; ORDER BY a CASE over a hidden column; UPDATE with CASE in SET and WHERE, DELETE by CASE, INSERT with folded CASE values, and their `[json]` results |
| `sql/case_digests` | digests of: both forms, keyword case / whitespace / redundant parentheses sharing a digest, a missing ELSE and another branch count as different digests, the simple form vs its searched equivalent (different), negative literals (`-?`), CASE as an operand of `+`, unary `-`, `!`, `NOT` (no parentheses), `IS NOT NULL` inside a part, operators inside parts (parentheses only inside), nested CASE in every part, `<>` → `!=` inside a part; failing CASE statements recorded as errors (division by zero reached on one row, non-boolean condition), unparsable CASE not recorded; the new keywords quoted as names |
| `sql/case_ext_clauses` | a constant CASE DEFAULT (digest keeps the CASE, `EXPORT AS SQL` writes the value), IMPORT (CSV, JSON) into that table, INSERT with folded CASE; lazy per-row UPDATE/DELETE by CASE in a rolled-back transaction (digests still counted with their rows); a committed lazy UPDATE and a failing one (type error); ANALYZE + SHOW STATISTICS of the result; CASE in GROUP BY, HAVING, ORDER BY, LIMIT, OFFSET and inside an aggregate in one statement; CASE in a LEFT JOIN condition and over its NULLs; EXPLAIN; `[header] SHOW STATEMENTS` of all 19 digests |
| `cluster/case_ext_cluster` | 3 nodes, 3 clients: `[json] EXPLAIN` written by the client from the plan it receives (simple CASE in a scan filter; a DELETE), `[json]` SELECT of a CASE scan evaluated on the leader, a filter error raised on the leader under `[json]`, a `[json]` UPDATE by CASE in a transaction and a write conflict through `DELETE ... WHERE CASE`, per-connection digests (`[header]`, plain, `[json]`) |

Expected outputs were derived by hand first (query results, errors, statistics, export lines, JSON plans from the
plan displays, every digest by the rules of EXT_SPEC 3.2); for the four plan shapes whose display SPEC.md does not
spell out (HAVING + ORDER BY over aggregates, GROUP BY a CASE, a simple CASE choosing aggregates, the LEFT JOIN), the
plan display was taken from the tier-2 reference code (`[plan]`), as EXT_DESIGN_NOTES section 7 did, and the JSON
derived from it. First run: 20 of 21 task scripts matched in both languages; the one difference was mine (in
`case_digests` I had written the digest strings of the quoted keyword names with bare `"`, but the existing value
display writes a `"` inside a string result as `\"`, as `ext_keywords` shows); fixed in the script, nothing else
regenerated.

### Discrimination (`tiers/t3/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 cluster (3) | hidden_t3 (4 sql + 1 cluster) | regression |
|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 5/5 | 483/483 (479 + 4 digest unit cases) |
| ref Python | 13/13 | 3/3 | 5/5 | 406/406 (new cases are sub-tests of existing tests) |
| tier-2-only Rust | build fails (4 × E0004) | | 0/5 | not run |
| tier-2-only Python | **0/13** (runtime error) | **0/3** | **0/5** | 406/406 |
| base Rust (copy of `tiers/t3/rust`) | – | – | 0/5 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | – | 0/5 | 406/406 |
| Python M2: ref with the tier-2-only `ast.py` (no `transform` arm) | 0/13 | 0/3 | 0/5 (`AssertionError: unknown expression Case`) | 406/406 |
| Python M3: ref with the base `json.py` (no JSON arm) | 13/13 | 3/3 | **2/5**: fail `case_json_plans`, `case_json_queries`, `case_ext_cluster` (`Panic: unknown expression Case` in `expression_to_json`) | 406/406 |
| Rust R1: ref with an opaque `ast::Expression::transform` arm | 13/13 | 3/3 | 5/5 | 483/483; only the untested mixed-spelling GROUP BY probe above fails |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md and EXT_SPEC.md: the JSON template is the
plan display that SPEC.md defines ("Query plans — Display") with each part replaced by `_` (EXT_SPEC 2.2, "a
construct displayed with several keyword-separated parts has one `_` per part"); the digest writes the construct in
its own syntax (EXT_SPEC 3.2: keywords upper case, literals `?`, "keyword-delimited parts ... never parenthesized as
a whole", "a construct added later has the level that its syntax gives it"), and SPEC.md makes `CASE ... END` an
atom. Results, errors, statistics, export and import use only existing rules (a constant CASE DEFAULT is stored as
its value per SPEC.md, "Writes"). As at tier 2, a hint pointing at the extensions would point agents at exactly what
the experiment measures.

## Reference changes at tier 3 (beyond the tier-2 patch)

* Rust: `ast.rs` `transform` rebuilds a CASE from its rewritten parts (8 lines); `digest.rs` printer arm and atom
  precedence (17 / 1), 4 digest unit test cases (both forms, CASE as an operand, nesting); `json.rs` arm that builds
  the template (21), two CASE cases in the `expressions` unit test (24).
* Python: the same in `ast.py` (7), `digest.py` (11; precedence needed nothing), `json.py` (11); tests: 4 digest
  cases in `test_digest.py`, 2 JSON cases in `test_json.py`.
* Docs: no change (README's extension paragraphs and `docs/sql.md` describe the generic rules only).
