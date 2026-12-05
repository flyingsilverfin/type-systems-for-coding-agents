# toydb benchmark tasks — briefs (the same tasks are used at every tier)

These tasks will be given to weak and strong coding agents working on toydb, in Rust or in a structurally
identical Python port. The experiment measures whether Rust's type system helps agents make changes correctly
as the codebase grows. A task's SPEC.md is the only description the agent gets (plus the codebase and one small
visible test script). Hidden golden scripts then decide pass/fail. So:

- **SPEC.md must be complete and unambiguous about observable behaviour**: syntax, results, NULL semantics,
  output formatting, and the **exact text of every error** the hidden tests exercise. It must not prescribe the
  implementation (no "add a variant to X"), but it may say which existing behaviour must keep working.
- **Language-neutral**: never mention Rust or Python, files or type names. Speak in SQL and in terms of the
  golden-script output.
- **"Nothing else changes"**: all existing golden scripts must stay byte-identical. Tasks are additive.
- Hidden tests are golden scripts for the existing SQL runner (`> SQL` commands with results, `!>` for expected
  errors, `schema`, multiple sessions via `a:`/`b:` prefixes, `[header]`, `[plan]`...). Look at
  `src/sql/testscripts/**` for the format and style, and at `src/sql/mod.rs` (`mod tests`) for the runner.
  - Use `[plan]` only for constructs whose plan display SPEC.md defines exactly, and only where the existing
    optimizers' behaviour on them is pinned down by the spec. Never use `[ops]`, `dump`, `[opt]` or raw encodings.
  - 8–12 hidden scripts per task, each focused on one aspect (a script passes or fails as a whole), 5–20
    commands each. Cover every SPEC bullet, plus the interactions with existing features that a careless
    implementation would miss (indexes, primary keys, joins, GROUP BY/aggregates, HAVING, ORDER BY, LIMIT,
    NULLs, UPDATE/DELETE, transactions and multiple sessions, schema display, error paths).
  - One small visible script (3–8 commands) showing the main happy path; it is given to the agent.
- Good tasks for this experiment need changes in **several places** that a single sweeping edit won't fix. The
  hidden tests should probe each of those places.

## The tasks

### between_in — BETWEEN and IN
`expr [NOT] BETWEEN low AND high` and `expr [NOT] IN (e1, e2, ...)`, usable anywhere an expression is allowed
(SELECT list, WHERE, HAVING, ORDER BY, JOIN ON, UPDATE SET, ...). Standard SQL three-valued logic (BETWEEN is
`low <= expr AND expr <= high`; IN is the OR of `expr = ei`), precedence like the comparison operators (the
`AND` of a BETWEEN belongs to it), errors for malformed syntax such as an empty list. Expected to be a fairly
local change: a control task for "small" work. Do not use `[plan]` in its hidden tests.

### case — CASE expressions
Searched `CASE WHEN c THEN r [WHEN ...] [ELSE e] END` and simple `CASE x WHEN v THEN r ... END`. Missing ELSE
gives NULL, simple CASE compares with `=` (so NULL never matches), evaluation is lazy (unchosen branches are not
evaluated, e.g. a division by zero there is not an error). Must work everywhere expressions are allowed,
including inside aggregates (`SUM(CASE ...)`), around aggregates (`CASE WHEN COUNT(*) > 1 ...`), in GROUP BY,
HAVING and ORDER BY, and with column references from joined tables. Define its display in plans exactly
(e.g. `CASE WHEN a > 1 THEN 'x' ELSE 'y' END`) and how existing optimizations (constant folding etc.) apply to it.

### date — a DATE data type
A new column type `DATE` and literal `DATE 'YYYY-MM-DD'` (proleptic Gregorian; define the valid range and the
exact error for invalid literals). Display of values in results, in `schema` output and in plans. Comparisons
(with each other; with other types per the existing rules for mixed types), ORDER BY, MIN/MAX, GROUP BY,
DISTINCT-like grouping, joins on dates, PRIMARY KEY and INDEX on DATE columns (rows of a table with a DATE
primary key come back in date order), DEFAULT values, NULL, type checking on INSERT/UPDATE (exact errors),
arithmetic `date + int`, `int + date`, `date - int` (days) giving a date, `date - date` giving an integer,
and errors for other arithmetic and aggregates such as SUM/AVG on dates.

### distinct — SELECT DISTINCT and DISTINCT aggregates
`SELECT DISTINCT ...` (duplicates by value, NULLs equal to each other, applied before ORDER BY/LIMIT/OFFSET
semantics as in standard SQL; define what happens when ORDER BY uses an expression not in the select list), and
`COUNT(DISTINCT expr)` plus DISTINCT for every other existing aggregate function. Works with WHERE, GROUP BY,
HAVING, joins, and expressions.

### alter — ALTER TABLE
`ALTER TABLE t ADD [COLUMN] <column definition>` (same column syntax and constraints as CREATE TABLE),
`ALTER TABLE t DROP [COLUMN] c` and `ALTER TABLE t RENAME [COLUMN] a TO b`. Existing rows: ADD fills in the
default (NULL if none); exact errors for NOT NULL without a default on a non-empty table, UNIQUE violations by
the backfill, duplicate/missing column names, dropping the primary key or the last column, etc. Indexes must
keep working after every kind of change (lookups through an index on a renamed column, ADD with INDEX builds the
index for existing rows, DROP removes it). Foreign-key references must be handled (define the rules). ALTER is
transactional like CREATE/DROP TABLE (rollback undoes it; other sessions see the old schema until commit, per
the existing snapshot-isolation rules for schema changes). `schema` shows the new definition.

### release — release notes (six small, independent changes)
Six small additive changes, each in a **different** part of the system (at least four distinct areas among:
lexer/parser, planner, optimizers, executor/aggregates, value types and expression evaluation, session/
transactions, schema/catalog). Each should be a few lines to a few dozen lines in a codebase you have read.
Choose items that fit toydb, e.g. new scalar functions, a new aggregate, a clause or keyword alias, a relaxed
restriction with defined semantics, a new statement option. Each item gets its own hidden script(s).

### bugfix — four bug reports (control)
Inject four independent, realistic logic bugs into the codebase (each in a different module, e.g. an off-by-one,
a wrong comparison, a missed case in a NULL rule, a wrong ordering), written as user-facing bug reports in
SPEC.md (symptoms and a reproduction, never the location or the cause). The bugs must be equivalent in both
languages, must not be type errors, and must **not** be detected by any existing golden script or unit test
(the visible suite stays green with the bugs in). The hidden tests fail with the bugs and pass without them.
This is a control: a type system should help little here.
