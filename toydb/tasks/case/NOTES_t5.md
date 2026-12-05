# case — tier-5 notes for experimenters (never shown to agents)

Tier 5 adds nine extension layers on top of tier 4 (users and privileges, audit log, CHECK constraints, row-level
security policies, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles; see
`tiers/t5/EXT5_SPEC.md`). Agents get the unchanged `SPEC.md` and the tier-2 README; the tier-5 rules reach them only
through the code and its doc comments (`EXT5_DOCS.md`). There is **no `SPEC_t5.md`** (see "SPEC" below).

References: `tiers/t5/refs/case/{rust,python}` (`cp -a` of `tiers/t5/{rust,python}` + the tier-4 reference patches,
adapted, + the tier-5 changes below). Patches: `ref/t5-rust.patch`, `ref/t5-python.patch` (reproduce the refs
exactly from the base, checked). Hidden tier-5 scripts: `hidden_t5/sql/` (9) and `hidden_t5/cluster/` (1). The refs'
Rust `target/` was deleted afterwards.

## Headline

CASE is an expression atom that begins with a keyword, and it brings five reserved keywords. Every tier-5 layer that
stores or evaluates expressions (CHECK constraints, policies, materialized views, backups, LINT of conditions) uses
the tier-4 canonical text and the ordinary planner/evaluator, so it is **automatic**. Exactly two tier-5 places need
a change, and they are the two "WHERE" situations the tier-5 design was built to contrast:

* **W7, the PostgreSQL name of an unnamed CASE column: `case`** (`pgwire/connection` module doc: "an expression atom
  that begins with a keyword and is not a literal by that keyword in lower case ... Constructs added later are named
  by what they are"). Rust `expression_name` in `pgwire/connection.rs` is exhaustive over `ast::Expression`, so the
  tier-4-only build **does not compile** (one E0004 at `connection.rs:830`). The content is not checked: an arm
  `Case { .. } => "?column?"` compiles and is silently wrong (mutant M2 below). Python `column_name` in
  `pgwire/connection.py` ends in `case _: panic(...)`: **loud** at the first pg simple query, Describe or Execute that
  has an unnamed CASE column (the pg connection dies; the SQL runner then reports `no PostgreSQL connection`, the
  cluster client sees `Closed`). No existing test has a CASE, so nothing in the regression suite notices in either
  language.
* **S1, the `toydb_keywords` rows `CASE`, `WHEN`, `THEN`, `ELSE`, `END`** (system-tables module doc: "every reserved
  keyword, also those added later"). Rust `Keyword::ALL` in `parser/lexer.rs` is a const array (`[Keyword; 106]`, doc
  `All keywords.`); new `Keyword` variants compile without it, so the rows are **silently** missing and no existing
  test notices. Python: automatic (`for keyword in Keyword`). Their category (S2, `reserved`: CASE is an atom, not an
  operator, and no statement begins with any of the five) is the default in both languages: automatic.

And the test-maintenance consequence that between_in also has: three existing tier-5 golden scripts pin the keyword
set and count (`ext5/sys_language`, `ext5/sys_queries`, cluster `ext5/sys_cluster`). SPEC.md allows exactly this
change. In **Python** they fail as soon as the lexer has the five keywords (S1 automatic): an **existing test**. In
**Rust** they keep passing until S1 is done.

So for case the two languages are mirror images at tier 5: the site the Rust compiler flags (W7) is the one Python
also surfaces loudly on first use, and the site Python gets for free (S1) is the one that is silent in Rust. Neither
has semantic subtlety (a keyword in lower case; five list entries); the difficulty is entirely *finding*
`expression_name`/`column_name` in the protocol module and `Keyword::ALL` next to the enum.

## Step 1: porting the tier-4 patches

`patch -p1` on fresh `cp -a` copies; everything applied (many hunks with offsets; Rust `lexer.rs` hunks 1, 3, 4, 5,
7, 8, 9, 11, 12 and Python `lexer.py` hunks 1 and 3, 4 with fuzz 2, all landing at the right alphabetical places:
checked) except:

* Rust `src/sql/parser/format.rs` hunk 2 (the round-trip unit-test case): tier 5 added two round-trip cases at the
  end of that `#[test_case]` list; re-placed after them, unchanged.
* Python `tests/sql/parser/test_lexer.py`: keyword count 106 → 111 (tier 5 added 19 keywords; tier 4's hunk said
  87 → 92).

This adapted state is the **tier-4-only** reference (saved as a patch before any tier-5 change and re-created from it
in scratch copies for step 3).

## Step 2: the earlier scripts

`tiers/t5/grade.py`, scripts dir = tier-1 visible + hidden (13 sql) + hidden_t3 sql (4) + hidden_t4 sql (6) and
hidden_t2..t4 cluster (3 + 1 + 1). With the tier-5 changes (below) both refs pass all 28 with a green regression:
Rust 1202/1202, Python 817/817. (The tier-4-only Rust ref doesn't build; the tier-4-only Python ref passes all 28 but
fails the three keyword-pinning `ext5` scripts, see step 3.)

## Step 3: the tier-4-only references on the tier-5 scripts

Graded on the 10 hidden_t5 scripts before any tier-5 change (the 28 earlier scripts behave as said in step 2):

| Script | Rust tier-4-only | Python tier-4-only |
|---|---|---|
| build | **compile error**: 1 × E0004 non-exhaustive patterns, `&ast::Expression::Case { .. }` not covered, at `src/pgwire/connection.rs:830` (`expression_name`); lib and lib-test targets | ok |
| regression (existing tests: 346 golden runs incl. the 66 ext5 scripts, unit tests) | not run (build failed) | **811/816: existing tests fail** — golden `ext5/sys_language` (5 new rows `'CASE'/'ELSE'/'END'/'THEN'/'WHEN', 'reserved'`, `'reserved', 66`), `ext5/sys_queries` (111), cluster `ext5/sys_cluster` (`111, 'ANALYZE', 'WRITE'`), and the two unit tests that wrap the SQL and cluster golden runs. The output is correct; the pinned expectations are outdated (SPEC.md allows updating them) |
| `sql/case_pg_names` (W7) | FAIL (build) | **FAIL, runtime error** at the first `pg query` with an unnamed CASE column (line 18): `Panic: unknown expression Case { operand: None, ... }` from `column_name`'s `case _: panic`, raised in the pg connection's thread; the connection is gone and the script aborts at the next `pg` command (`no PostgreSQL connection`, line 27) |
| `cluster/case_pg_cluster` (W7) | FAIL (build) | **FAIL, runtime error**: the server-side pg connection panics at the first query; the client prints `p1: Closed` instead of the RowDescription |
| `sql/case_sys_keywords` (S1, S2) | FAIL (build) | pass |
| `sql/case_pg_values`, `sql/case_pg_describe`, `sql/case_matviews`, `sql/case_checks`, `sql/case_policies`, `sql/case_lint_conditions`, `sql/case_backup` (automatic sites) | FAIL (build) | pass (all CASE columns sent over pg have aliases, so these scripts never reach W7) |

Summary: Rust tier-4-only — caught by the **compiler** (W7) and nothing else; once the compile error is fixed (mutant
M1 below: the W7 arm and nothing else), the regression is green (1199/1199) and only `case_sys_keywords` fails
(**silently wrong output**: no CASE/WHEN/THEN/ELSE/END rows, `106`, `'reserved', 61`). Python tier-4-only — W7
**loud (runtime error)** in the two W7 scripts, S1 automatic, and three **existing tests** failing because of S1. No
script anywhere fails by silently wrong output in Python.

## Sites the change must touch

"Forced" = Rust compile error once `ast::Expression::Case` exists; "loud" = Python run-time exception at the first
use; "silent" = wrong output, no error; "automatic" = correct without a change. The last two columns say how a
**tier-4-only solution** (the tier-4 reference design ported to the tier-5 codebase) is caught at that site. Sites
1-24 are those of `NOTES_t4.md` (tiers 1-4), unchanged in content; they come on top.

| # | Tier | Site | Rust | Python | Tier-4-only, Rust | Tier-4-only, Python |
|---|---|---|---|---|---|---|
| 1 | core | lexer: keywords CASE WHEN THEN ELSE END | `parser/lexer.rs` (enum, `try_from`, `Display`) | `parser/lexer.py`; keyword-count unit test 106 → 111 | done (hunks with fuzz, checked) | done (count adapted, step 1) |
| 2 | core | parser: `parse_case`, CASE as an atom, the syntax errors | `parser/parser.rs` | `parser/parser.py` | done | done |
| 3 | core / t3 | AST node + `walk`/`collect`/`transform` | `parser/ast.rs` | `parser/ast.py` | done | done |
| 4 | core | planner `build_expression` | `planner/planner.rs` | `planner/planner.py` | done | done |
| 5 | core | plan expression: lazy evaluation, display, folding, transforms | `types/expression.rs` | `types/expression.py` (+ comment in `optimizer.py`) | done | done |
| 6 | t2 | serde of the plan expression | automatic (derives) | `expression.py` serde + `_VARIANTS` | automatic | done |
| 7 | t2 | docs | `docs/sql.md` | none | done | n/a |
| 8 | t3 | digest printer | `parser/digest.rs` `expression` | `execution/digest.py` `format_expr` | done | done |
| 9 | t3 + t4 | atom precedence (digest and formatter) | `digest.rs` `precedence` | `parser/format.py` `precedence` (`case _: return 11`) | done | automatic |
| 10 | t3 | JSON expression writer | `sql/json.rs` | `execution/json.py` | done | done |
| 11 | t3 | statistics, export/import, JSON values, digest quoting | – | – | automatic | automatic |
| 12 | t4 | formatter printer (canonical text; tier 5 stores it for CHECKs, policies, materialized views and writes it to backups) | `parser/format.rs` `expression` | `parser/format.py` `format_expr` | done | done |
| 13-15 | t4 | views (stored text, re-planning, unnamed column error), prepared statements | via 3, 4, 12 | via 3, 4, 12 | automatic | automatic |
| 16 | t4 | describe type: the "choice" rule (tier 5's pgwire Describe and DESCRIBE of materialized views use it) | `planner/describe.rs` `datatype` | `planner/describe.py` `expression_type` | done | done |
| 17 | t4 | describe nullability: a nullable result or no ELSE | `describe.rs` `nullable` | `describe.py` `is_nullable` | done | done |
| 18 | t4 | lint traversal | `execution/lint.rs` `operands` | `execution/lint.py` `operands` | done | done |
| 19 | t4 | lint rules through the simple form's expansion | `lint.rs` CASE arm + `comparisons` | `lint.py` `comparisons` | done | done |
| 20-24 | t4 | lint constness, estimate, change log, digests and JSON of tier-4 statements | – | – | automatic | automatic |
| 25 | **t5** | **W7 pgwire name of an unnamed CASE column: `case`** (an expression atom that begins with a keyword); a CASE as an operand or a function argument names nothing (`?column?`, the function) | `pgwire/connection.rs` `expression_name`, exhaustive over `ast::Expression` | `pgwire/connection.py` `column_name`, `case _: panic` | **compiler** (E0004 at `connection.rs:830`); content unchecked (`"?column?"` compiles: silent) | **not by an existing test; loud** at the first pg query/Describe/Execute with an unnamed CASE column |
| 26 | **t5** | **S1 `toydb_keywords` rows `CASE`, `WHEN`, `THEN`, `ELSE`, `END`** | `parser/lexer.rs` `Keyword::ALL` (array length 106 → 111) | automatic (`for keyword in Keyword`) | **not at all: silent** (rows missing; no existing test notices) | automatic; **existing tests** fail (site 28) |
| 27 | t5 | S2 their category `reserved` (not a statement, type, literal or operator word) | `execution/system.rs` `keyword_category` (`_ => "reserved"`) | `execution/system.py` `keyword_category` (fallback `"reserved"`) | automatic | automatic |
| 28 | t5 | existing tests pinning the keywords (SPEC.md allows updating them): `ext5/sys_language` (rows, `'reserved', 66`), `ext5/sys_queries` (111), `ext5/sys_cluster` (111) | `src/sql/testscripts/ext5/`, `tests/scripts/ext5/` | `tests/sql/testscripts/ext5/`, `tests/e2e/scripts/ext5/` | needed once 26 is done (they then fail) | needed at once (they fail) |
| 29 | t5 | W2/W3 pgwire values of a CASE column with results of different types: each value in its own type's text or binary format; simple-query column type of the first non-NULL value (text if none) | `pgwire/types.rs` encoders, exhaustive over `Value` | `pgwire/types.py` | automatic | automatic |
| 30 | t5 | W8 pgwire Describe types (parameters as NULL for a statement, bound for a portal) | via 16 | via 16 | automatic | automatic |
| 31 | t5 | C CHECK constraints: condition stored as canonical text (12), re-planned and evaluated lazily per written row; a non-boolean result is the generic `check constraint <c> returned <v>, expected boolean`; `toydb_checks`, EXPORT AS SQL | via 4, 5, 12 | via 4, 5, 12 | automatic | automatic |
| 32 | t5 | P policies: USING / WITH CHECK as canonical text, evaluated per row; `policy <p> returned <v>, expected boolean`; `toydb_policies` | via 4, 5, 12 | via 4, 5, 12 | automatic | automatic |
| 33 | t5 | M materialized views: stored query text (`toydb_matviews`), stored rows, REFRESH, DESCRIBE of the view (16, 17), failing CREATE/REFRESH | via 12, 16, 17 | via 12, 16, 17 | automatic | automatic |
| 34 | t5 | B backups: CHECK / VIEW / MATVIEW / POLICY records as stored text; the folded constant DEFAULT; restore re-plans them | via 12 | via 12 | automatic | automatic |
| 35 | t5 | LINT of CHECK and policy conditions (expression rules, simple CASE through its comparisons; unresolved columns, so no type mismatches) | via 18, 19 | via 18, 19 | automatic | automatic |
| 36 | t5 | users, audit, profile; pgwire statement splitting and COPY | – (accesses come from FROM; no rule concerns expressions; profile counts rows generically) | – | no site | no site |

Summary for a tier-4-only solution: **Rust — one site caught by the compiler (25, content unchecked), one silent
(26), no existing test fails. Python — 25 loud at first use (no existing test notices), 26 automatic, three existing
golden scripts fail because 26 is automatic.** Every other tier-5 layer is automatic in both languages.

## Hidden tier-5 scripts (`hidden_t5/`)

One script per tier-5 site. S1 and S2 can only be observed through the same rows, and S2 is automatic, so they share
`case_sys_keywords`. The seven scripts for the automatic sites (29-35) pass on the Python tier-4-only ref and fail on
the tier-5 base (parse errors), so they measure whether an agent's own design breaks something the reference design
gets for free; they send no unnamed CASE column over pg, so they never reach W7.

| Script | Site | Probes |
|---|---|---|
| `sql/case_sys_keywords` | S1, S2 (26, 27) | the five rows (`[header]`, all `reserved`), `count(*)` 111 with min/max, the counts per category (`reserved` 66), four ranges of neighbouring words, a simple CASE over `category` for the `E%` words, no lower-case words |
| `sql/case_pg_names` | W7 (25) | simple query with both forms unnamed (`case`, types from the first non-NULL value); lower-case keywords, parenthesized, constant (folded in the plan, still `case`), nested, aliased, inside `sqrt(...)`; CASE as an operand of `+`, unary `-`, `NOT`, `!`, `IS NULL` (`?column?`); `sum(CASE ...)`, CASE over `count(*)`, GROUP BY a CASE; `*, CASE ...`; `PREPARE`/`EXECUTE` (names from the prepared select list); Parse + Describe of a statement and a portal with `$1` inside a CASE, Bind, Execute |
| `cluster/case_pg_cluster` | W7 (25) | 3 nodes: a non-superuser pg connection (MD5 login) on node 1, an unnamed and an aliased CASE; Parse/Describe/Bind/Execute of a GROUP BY query with CASE over a group column and over `count(*)` on node 2; nested CASE and CASE as an operand on node 3 after a CASE UPDATE through a client |
| `sql/case_pg_values` | W2/W3 (29) | a CASE column with INTEGER, FLOAT, STRING, BOOLEAN results: the column type from the first non-NULL value in both orders, NULLs first, an all-NULL column (`text`), NaN/-Infinity/-0.0/1e100 in the text format; Describe (`text`: DESCRIBE doesn't know the type) and binary DataRows (`\x...05`, IEEE 22.5, `none`, `\x00`), then text |
| `sql/case_pg_describe` | W8 (30) | Describe of seven aliased CASE columns: STRING, INTEGER, FLOAT (with `ELSE NULL`), BOOLEAN, INTEGER vs FLOAT (text), only NULL (text), INTEGER vs STRING (text); the same for a portal, Execute; a `$1` result: `int8` for the statement (NULL constant ignored), `text` for the portal bound to a FLOAT |
| `sql/case_matviews` | M (33) | CASE in the select list and WHERE: stored rows, DESCRIBE (STRING nullable through an `ELSE`-less/NULL result), `toydb_matviews` text; stale rows until REFRESH after a CASE UPDATE; a materialized view over a view with a CASE column; CASE over the stored columns in SELECT, WHERE and DESCRIBE; lazy evaluation: CREATE succeeds, REFRESH and a second CREATE fail with division by zero once a row reaches it, the old rows stay |
| `sql/case_checks` | C (31) | a simple-form and a lazy searched-form CHECK (`100 / bal` only when `bal != 0`): violations by name and row, NULL kind/bal satisfying; UPDATE with CASE in SET and WHERE (row order, violations); a CHECK whose CASE returns an integer for some rows (`returned 5, expected boolean`) and FALSE/NULL for others; `toydb_checks`, EXPORT AS SQL |
| `sql/case_policies` | P (32) | USING (simple form) and WITH CHECK (searched form) for one user: rows read, a CASE in the user's query, INSERT/UPDATE violations and a CASE UPDATE that passes; a lazy policy (division only for `level != 0`) and a policy that returns `'x'` for some rows, reached only after an UPDATE (`policy odd returned 'x', expected boolean`); `toydb_policies` |
| `sql/case_lint_conditions` | LINT (35) | `null_comparison` through the simple form in a column CHECK and table CHECKs, `division_by_zero` inside a part, no `type_mismatch` for `CASE v WHEN 'x'` (unresolved), nothing for a constant CASE DEFAULT; the same in CREATE POLICY USING / WITH CHECK (nested CASE, `like_without_wildcard` in a part) vs. a SELECT where `type_mismatch` applies; the statements then execute and store their text |
| `sql/case_backup` | B (34) | `backup-list` (TABLE with the folded `DEFAULT 'std'`, CHECK, ROWs, VIEW, MATVIEW, POLICY as stored text; checksum), `backup-verify`, restore into an empty database (view and materialized view planned from their text, CHECK enforced, the policy applied to a new user, a CASE over the restored rows), `backup-diff` after changes |

No `[plan]`, EXPLAIN (ANALYZE) or ESTIMATE in the tier-5 scripts (no tier-5 rule concerns them for CASE). Rows whose
order could depend on the design are in key/scan order of single-table queries or have ORDER BY.

Expected outputs were derived by hand from SPEC.md and the tier-5 code docs (EXT5_SPEC for cross-checking) before any
run; the backup checksum (`f40d5c3a`) was computed with a scratch encoder written from EXT5_SPEC 7.1 (checked against
`bk_basics`' empty-backup checksum `407b665b`), not with an implementation. Before the first run I fixed three of my
own arithmetic mistakes (in `case_matviews` the band counts of a view and two result lines; in `case_policies` a row
of the lazy policy with `10 / 5 > 1`). After that every line matched on the first run in both languages except the
checksum placeholder in `case_backup` (left as `00000000` until the encoder's value was in; the refs' value equalled
it). Nothing was regenerated.

### Discrimination (`tiers/t5/grade.py`)

| workspace | tier-1 sql (13) | hidden_t2 (3) | hidden_t3 (5) | hidden_t4 (7) | hidden_t5 (10) | regression |
|---|---|---|---|---|---|---|
| ref Rust | 13/13 | 3/3 | 5/5 | 7/7 | 10/10 | 1202/1202 (1181 + 18 tier-1..4 unit cases + `names::case`, 2 `keyword_category` cases) |
| ref Python | 13/13 | 3/3 | 5/5 | 7/7 | 10/10 | 817/817 (815 + tier 4's `test_case` in `test_lint.py` + `test_column_names_case`) |
| tier-4-only Rust | build fails (1 × E0004 in `pgwire/connection.rs`) | | | | 0/10 | – |
| tier-4-only Python | 13/13 | 3/3 | 5/5 | 7/7 | **8/10** (`case_pg_names`, `case_pg_cluster`: runtime error) | 811/816 (existing `ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster` + their 2 aggregate unit tests) |
| base Rust (copy of `tiers/t5/rust`) | – | – | – | – | 0/10 | 1181/1181 |
| base Python (copy of `tiers/t5/python`) | – | – | – | – | 0/10 | 815/815 |
| Rust M1: tier-4-only + the W7 arm (`"case"`), i.e. the compile error fixed and nothing else | | | | | **9/10**: fails only `case_sys_keywords` (S1 silent) | 1199/1199 |
| Rust M2: ref with W7 content wrong (`Case { .. } => "?column?"`) | | | | | 6/8 of the first eight (`case_lint_conditions`, `case_backup` added later send nothing over pg): fails only `case_pg_names`, `case_pg_cluster` | 1201/1202 (the ref's `names::case`) |
| Python P1: tier-4-only + the W7 case (`"case"`), golden scripts not updated | | | | | 8/8 of the first eight | 811/816 (the three keyword-pinning scripts) |
| Python P2: ref with W7 content wrong (`"?column?"`) | | | | | 6/8 of the first eight: fails only `case_pg_names`, `case_pg_cluster` | 816/817 (the ref's `test_column_names_case`) |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t5.md`. Everything the tier-5 scripts test follows from SPEC.md ("The whole `CASE ... END` is an expression
atom", the five reserved keywords, "a result column computed by a CASE has no name in the result header ... unless
it is given an alias", the sentence allowing tests that pin the keyword set to be updated, the lazy-evaluation and
result-value rules) and the tier-5 code docs: `pgwire/connection` ("an expression atom that begins with a keyword and
is not a literal by that keyword in lower case, every other expression `?column?`. Constructs added later are named by
what they are. In a simple query, a column's type is that of its first non-NULL value (text if none)"; Describe "as
DESCRIBE describes the statement"), `execution/system` (`toydb_keywords`: "every reserved keyword, also those added
later", the category rule), the tier-4 describe docs (the choice rule), and the checks, policies, matviews, backup and
lint module docs for the automatic sites. The existing `ext5/pgwire/pg_types` script shows the naming rule in action
(`(max(f))` → `max`, `TRUE` → `?column?`) and that each value is written in its own type's format. A hint would
point the agent at exactly what the experiment measures.

## Reference changes at tier 5 (beyond the adapted tier-4 patch)

* Rust: `expression_name` gets `ast::Expression::Case { .. } => "case".to_string()` (after the `Function` arm); one
  `names` test case (`case`, `?column?` for a CASE operand, an alias); `Keyword::ALL` gets `Case`, `Else`, `End`,
  `Then`, `When` (alphabetical, as the array is) and length 111; two `keyword_category` unit cases (`Case`, `End` →
  `reserved`).
* Python: `column_name` gets `case ast.Expression.Case(): return "case"`; `test_column_names_case` in
  `tests/pgwire/test_connection.py`; two cases in `test_system.py`'s category test.
* Both: `ext5/sys_language` (five rows, `'reserved', 66`), `ext5/sys_queries` and `ext5/sys_cluster` (106 → 111),
  byte-identical in the two workspaces.
* Docs: no change (the module docs already state the rules for constructs and keywords added later).

## Delegation

The step instructions asked for mechanical sub-work to be delegated to cheaper subagents (Sonnet/Haiku). This session
had no subagent tool (no `Agent`/`Task` tool was available, and a tool search for it found none), so nothing was
delegated; everything above was done directly. The mechanical part was small (2 application lines in Python, 7 in
Rust, a dozen test lines per language and 8 golden lines); the bulk of the work was site analysis, script design,
expected outputs and grading.
