# Tier-5 extensions — amendments from reconciliation

Companion to `EXT5_SPEC.md`, `EXT5_DOCS.md` and `EXT5_DESIGN_NOTES.md`. Each tier-5 extension was implemented
independently in Rust (`tiers/t5/rust`) and Python (`tiers/t5/python`) and then reconciled: both implementations run
the extension's golden scripts (`ext5_scripts/<id>/`) byte-identically, every disagreement found by cross-running
each side's own tests and probes against the other was decided with `EXT5_SPEC.md` as the authority, and the code
was reviewed for the fairness and documentation-parity rules. One section per extension, in build order; the
per-site record (which tier-5 sites each benchmark task reaches, and how each language reacts when one is missed) is
at the end and grows with each extension.

---

## 2. Users and privileges (`users`)

### Result

* Both workspaces pass the 7 scripts of `ext5_scripts/users/` (6 SQL, 1 cluster) byte-identically, unchanged, plus
  all tier-4 scripts and unit tests: Rust `check.sh` 287/287 golden scripts, 603/603 unit tests, 0 warnings;
  Python 287/287 golden scripts, 308/308 unit tests (307 before: one display test added).
* None of the scripts' expected outputs contradicted the spec; no script was changed.
* Cross-runs: six probe scripts (parser errors of 11.1 not in the scripts, keywords, FORMAT/digest/JSON/`[result]`
  forms, "not supported" and LINT of every new statement; the privilege check of every existing statement and its
  order against each statement's own errors; EXPLAIN/DESCRIBE/ESTIMATE/EXECUTE of prepared statements and the SHOW
  PREPARED counts; no-op GRANT/REVOKE in read-only transactions; grants to `admin` and to the owner; memberships with
  `admin`; SET ROLE inside a rolled-back transaction; dropping another session's current user; the DROP USER check
  order; version allocation of failing statements; ownership through EXECUTE of a prepared CREATE TABLE; the raw
  `dump` and `[ops]` output of every new key; a cluster probe of login edge cases, SET ROLE by a superuser login,
  and the Raft `status` sizes) and the cases of each side's unit tests (Rust `privileges`/`users` test modules,
  Python `test_privileges.py`/`test_users.py`/`test_session.py`) were run against both. Every output agreed except
  the readable display of the new keys and Raft commands (change 1 below). The raw keys, values, Raft command
  encodings and storage sizes were identical from the start.
* The nine keywords of this extension plus `TO` (10: `GRANT GRANTS PASSWORD RESET REVOKE ROLE SUPERUSER TO USER
  USERS`) are in both lexers (97 keywords); the other nine of 1.1 come with the extensions that use them (both
  sides agree; the Python lexer test pins 97 now, 106 at the end).

### Spec and documentation changes

1. **Readable display of the new keys and Raft commands** (11.2; `dump`, `[ops]`, `toydump`). The two sides
   differed: Rust showed a user as `alice superuser=false password=md5…` (the `key=value` style of the tier-3
   statistics display), Python as `alice PASSWORD md5…` / `Bob SUPERUSER`; the Raft commands as `MEMBERSHIP m OF u`
   / `NO MEMBERSHIP m OF u` and `PRIVILEGES t u SELECT,DELETE` (Rust) vs. `MEMBERSHIP m u true` and
   `GRANT t u (SELECT,DELETE)` (Python). Decided for Rust's user display (it shows every field, like the statistics
   display) and membership commands, and for parenthesized privileges (`PRIVILEGES t u (SELECT,DELETE)`, so an
   empty set is `()`, not a trailing space). 11.2 now lists the displays. Python changed; Rust's privileges command
   changed. No golden script prints these displays.
2. **No-op GRANT/REVOKE in a read-only transaction** (2.3). Both sides let a GRANT or REVOKE that changes nothing
   (privilege already held / not held, membership already present / absent) succeed in a read-only transaction,
   since it writes nothing, as `DROP USER IF EXISTS` of a missing user and the existing toydb statements do (the
   read-only error comes from the first write). The spec listed `read-only transaction` as a check without saying
   so; 2.3 now states it for both forms. No code change.
3. **Login after a failed statement** (2.6). Both sides treat any statement, also one that fails or fails to parse,
   as the connection's first statement (a login after it fails with `session already started`). 2.6 now says so.
   No code change.
4. **Ownership by statements that don't create a table, and by ALTER-like statements** (2.2; documentation gap).
   The spec's rule that a statement changing a table's definition doesn't change its owner was missing from the
   module docs, and neither spec nor docs said what a `CREATE TABLE` that creates nothing does to ownership. Both
   bases set the owner in the session from the `CreateTable` execution result, so a release-task `CREATE TABLE IF
   NOT EXISTS` that returns that result for an existing table would silently make the current user the owner of
   another user's table (site U5 below). 2.2 now says: a statement that changes a table's definition doesn't
   change its owner or the privileges granted on it; a `CREATE TABLE` that doesn't create a table (for example
   because of an option added later) doesn't change the existing table's owner. The same rule was added to the
   module doc of `sql/types/user` (EXT5_DOCS 1.1), identically in both languages ("A statement that creates a
   table or view, also one added later, makes the current user its owner. A statement that changes a table's
   definition doesn't change its owner or its privileges, and a CREATE TABLE that doesn't create a table doesn't
   change the existing table's owner."), phrased generically like the checks extension's C4 rule.

### Code changes (review)

Rust:

* `encoding/format.rs`: the `SetPrivileges` Raft command display is parenthesized (change 1).
* `sql/engine/local.rs`: removed `KeyPrefix::Owner` ("All owners."), which nothing used (owners are read by key);
  the Python base has no such prefix. The extension that first needs to scan owners can add it to both.
* `client.rs`: the `login` doc comment had a stray indentation and the next method's doc comment was mis-indented
  (unformatted code; `rustfmt` isn't installed here, so formatting was checked by eye); the doc is now the one-line
  summary both sides use ("Logs in as a user.").
* `sql/types/user.rs`: module doc (change 4).

Python:

* `sql/execution/privileges.py`, `check()`: the statement's own requirement ended in `case _: pass`, while Rust's
  `requirement()` is exhaustive over `ast::Statement`, as every Rust function over statements in the base is
  (`unplanned_keyword`, lint, digest, format, the planner). The port's convention for those is an explicit list and
  `case _: panic` (`lint.py`, `session.unplanned_keyword`, `accesses()` itself), so the requirement match now lists
  the statements without a requirement and ends in `case _: panic(f"unknown statement ...")`. Effect: a statement
  added later reaches this match for every user (the superuser short-circuit skips `accesses()`, not the
  requirement), so in Python it fails loudly here as Rust fails to compile.
* `sql/execution/session.py`: removed the field docstrings of the `Grant`/`Revoke` results (EXT5_DOCS 10: results
  have no doc comments, and Rust's have none).
* `server.py`: `Request.Authenticate`'s debug form hid the password ("Don't log the password."), while the port's
  debug forms mirror Rust's derived `Debug`, which shows it (`Authenticate { user: "alice", password: Some("pw") }`)
  — as the logged `Execute` request shows a `CREATE USER ... PASSWORD '...'` statement. Now mirrors `Debug`.
* `bin/toysql.py`: `--password` help text as Rust's ("Password to log in with."), and `--password` without `--user`
  is rejected like Rust's clap `requires = "user"` (`parser.error`).
* `sql/types/user.py`: `User.__str__` (doc "Formats the user for the catalog key display.", as Rust's `Display`),
  used by `encoding/format.py` (change 1), which drops its own `SQL.user`; the one-line docs of `ADMIN` and
  `User.admin()` now read as Rust's; module doc (change 4).
* `encoding/format.py`: Raft command displays (change 1).
* Tests: `tests/sql/engine/test_raft.py` and `tests/sql/engine/test_local.py` expectations of the displays;
  `tests/sql/types/test_user.py` gains a display test (as Rust's `display` test).

### Design choices recorded (EXT5_DESIGN_NOTES §3)

| Place | Rust | Python |
|---|---|---|
| accesses of a statement | `privileges::accesses` → `collect_accesses`, exhaustive over `ast::Statement`; the no-access statements in one arm; `Insert { table, .. }`, `Select { from, .. }` (the FROM items walked by `collect_reads`) | `privileges.accesses`: explicit cases, the no-access statements in one case, `case _: panic`; `Insert(table=table)`; SELECT's FROM names from the tier-4 `views.dependencies` |
| EXECUTE | the session checks the prepared statement with its arguments bound (`PrivilegeCheck` of the bound statement); `accesses(Execute)` itself returns nothing (commented) | `accesses()` takes the session's prepared statements and binds the arguments itself |
| own requirement | `requirement()` → `Requirement::{Nothing, Superuser, SetRole}`, exhaustive | inline match in `check()`, explicit list, `case _: panic` (changed, above) |
| access kind → privilege | exhaustive `match access.kind` | `match kind` ending in `case _: panic` |
| superusers | `check()` skips the accesses for a superuser; `admin` is recognized by name without a catalog read | same |
| ownership of created objects | the session, from the `CreateTable` execution result (`execute_plan`, also for EXECUTE) and in CREATE VIEW | the session, from the `CreateTable` statement result (both executor paths) and in CREATE VIEW |
| `admin` in the catalog | not stored; the local catalog's `get_user`/`list_users` don't return it, `users::get_user` and SHOW USERS add it | not stored; the local catalog's `get_user`/`list_users` return it |
| no-op writes | `set_membership`/`set_privileges`/`set_owner` read the key and write only on a change | `grant`/`revoke`/`grant_membership`/`revoke_membership` compare first and call the catalog only on a change |
| MD5 | `encoding/md5.rs` (RFC 1321, hand-written, RFC test vectors) | `hashlib.md5` |

Both are what a careful engineer writes in each language; neither side has code whose only purpose is a future
task. Module docs of the three modules and `encoding/md5` were compared word for word with EXT5_DOCS (script), and
the listed item docs and section-10 one-liners checked in both.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| tier 4 | 12,498 | 14,930 |
| after `users` | 13,858 (+1,360) | 16,239 (+1,309) |

### Notes for the later extensions

* `audit` needs the accesses of EXECUTE: Python's `accesses()` computes them; in Rust the session must pass the
  bound statement (as its privilege check does). (Done in `audit`.)
* `policies` adds the DROP USER check `user <name> is used by policy <p> on table <t>` (2.1); neither side has it
  yet (the module doc of `sql/execution/users` already states it).
* `matviews`: `is_object` (Rust) / `check_access`'s table-or-view test (Python), `objects()` (SHOW GRANTS, DROP USER's
  ownership check, EXPORT AS SQL accesses) and the view test of `check_grant` must include materialized views.

---

## 3. Audit log (`audit`)

### Result

* Both workspaces pass the 7 scripts of `ext5_scripts/audit/` (6 SQL, 1 cluster) byte-identically, plus all earlier
  scripts and unit tests: Rust `check.sh` 294/294 golden scripts, 638/638 unit tests (603 before), 0 warnings;
  Python 294/294 golden scripts, 316/316 unit tests (308 before).
* Two scripts contradicted the spec and were fixed in `ext5_scripts/` and in both workspaces (changes 1 and 2 below).
  Both implementers found both errors independently. They fixed `audit_sessions` the same way and
  `audit_transactions` differently; the Rust fix was adopted.
* Cross-runs: five probe scripts, with expected output generated by Rust and run unchanged against Python. They
  covered the class, statement name and objects of every existing statement that the scripts don't cover (SHOW
  USERS/GRANTS/STATEMENTS/PREPARED/CHANGES/SESSIONS, failing BEGIN/COMMIT, EXPLAIN/ESTIMATE/DESCRIBE of writes,
  DESCRIBE/EXPLAIN/ESTIMATE EXECUTE with unknown statements, wrong argument types and `$n` arguments, EXECUTE of a
  prepared CREATE TABLE, DEALLOCATE, `CREATE VIEW vv AS SELECT * FROM vv`, quoted and `'`-containing names,
  EXPORT/IMPORT/SHOW STATISTICS of missing tables, ANALYZE and EXPORT AS SQL on an empty database, EXPLAIN
  ANALYZE). They also covered every privilege failure and its recorded error, a dropped current user that keeps
  working, sessions created by `schema` and `dump`, `executed` with failing SHOW AUDIT and parse errors, SHOW
  PREPARED counts after a permission-denied EXECUTE, `SINCE` overflow and non-integer parse errors, `[json]`
  forms, the `[ops]` output of ANALYZE, EXPORT AS SQL, SHOW AUDIT and SHOW SESSIONS (no new writes), and a
  one-node cluster probe of login, failed login, open transactions, `close` and SHOW SESSIONS / SHOW AUDIT after it.
  The cases of each side's unit tests (Rust `audit` test module: classes, precedence, names, log, session list,
  sessions; Python `test_audit.py`: classify, names, log, rows, recording, sessions) are covered by these probes.
  Every output agreed; no implementation behaviour changed.

### Spec, script and documentation changes

1. **`audit_sessions`, line 27** (script error). `a:> SHOW AUDIT` expected `Error: permission denied: ...`
   (session `a` is `alice` at that point), but without the `!` marker the runner treats the error as a script
   failure. Now `a:!> SHOW AUDIT`.
2. **`audit_transactions`** (script error). `b:!> DELETE FROM t` in a `BEGIN READ ONLY` transaction expected
   `Error: read-only transaction`, but `t` is empty there (`a`'s insert was rolled back). A DELETE that matches no
   row writes nothing, so it succeeds in toydb (12.1: existing behaviour doesn't change). Python's copy dropped the
   error (`b:> DELETE FROM t`, entry 7 without error). Rust's copy kept the script's intent, a statement that
   fails in an explicit transaction with a non-`invalid input` error: `b:!> INSERT INTO t VALUES (3, 'c')`, with
   entry 7 as `7, 'admin', 'WRITE', 'insert', 't (insert)', 'read-only transaction'`. Rust's version was adopted.
3. **Statement names in the module doc** (documentation gap). The module doc defined the name as "its leading
   keywords in lower case joined by `_`". It did not repeat 1.2's "without optional words and operands", and the
   JSON module it points to doesn't state the rule either. Read literally, `CREATE TABLE IF NOT EXISTS t` would
   then be named `create_table_if_not_exists` (release task item 5). EXT5_DOCS 2 and both module docs now say
   "its leading keywords in lower case joined by `_`, without optional words and operands, as in JSON results",
   identically in both languages. No spec change: 1.2 already says so.

### Code changes (review)

Rust:

* `sql/execution/audit.rs`: module doc (change 3). The first line no longer splits the code span `SHOW SESSIONS`
  across two lines.

Python:

* `sql/execution/audit.py`: module doc (change 3).
* `sql/execution/session.py`: the docstring of `Session.executed` now matches Rust's one-line field doc ("The
  number of statements the session executed."). The extra "as recorded in the audit log" was a rule that only
  Python stated.

No other changes. Both modules are what a careful engineer writes in each language. Neither has code whose only
purpose is a future task, and nothing is scattered or hidden. A script compared the module docs and the four item
docs word for word with EXT5_DOCS 2. The section-10 one-liners (AST statements, the engine's audit log and
sessions) were checked in both.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

| Place | Rust | Python |
|---|---|---|
| class | `Class` enum in precedence order (derived `Ord`); `class()`: `matches!` for the four ROLE statements, then the minimum of `access_class(kind)`, an exhaustive match over `AccessKind`, MISC if there are no accesses | `classify()`: `isinstance` of the four ROLE statements, then set intersections of the access kinds per class, MISC otherwise |
| statement name | `statement_name()`, exhaustive over `ast::Statement` | `statement_name()`, explicit cases, `case _: panic` |
| when the accesses are taken | before execution (`Session::audit_entry`), in the session's transaction or an implicit read-only one; the session binds EXECUTE (also under EXPLAIN/DESCRIBE/ESTIMATE) and skips binding when the arguments contain parameters | after execution (`Session.record_audit`), in the session's or an implicit read-only transaction; `privileges.accesses` binds EXECUTE itself and a bind error gives no accesses; `PreparedStatement.bind` rejects `$n` arguments with the session's message |
| session list | `SessionList` of `SessionInfo` snapshots, which the session updates after login and after every statement | `SessionList` of live `Session` references, read by SHOW SESSIONS |
| sequence numbers | from the position in the log | stored in `Entry.seq` |
| where log and list live | fields of `Local` and `Raft`; `Engine::audit()` / `Engine::sessions()` | attributes set in `Engine.__init__` |

Before and after execution give the same accesses for every statement that exists now. Only ANALYZE (without a
table) and EXPORT AS SQL read the catalog for their accesses, and neither changes the set of tables and views.
None of the benchmark tasks adds a statement whose accesses depend on the catalog.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| tier 4 | 12,498 | 14,930 |
| after `users` | 13,858 | 16,239 |
| after `audit` | 14,187 (+329) | 16,506 (+267) |

---

## 4. CHECK constraints (`checks`)

### Result

* Both workspaces pass the 8 scripts of `ext5_scripts/checks/` (7 SQL, 1 cluster) byte-identically, plus all earlier
  scripts and unit tests: Rust `check.sh` 302/302 golden scripts, 648/648 unit tests (638 before), 0 warnings;
  Python 302/302 golden scripts, 335/335 unit tests (316 before).
* One script contradicted the spec (change 1 below). Both implementers found it on their own and corrected only
  their installed copy, the same way. The fix is now in `ext5_scripts/` too, so all three copies are identical.
* Cross-runs: five probe scripts, four with expected output generated by Rust and run unchanged against Python
  and one generated by Python and run against Rust. They covered:
  * names and quoting: generated names after a quoted table name, unquoted `X` versus `x`, quoted `"X"`, `"select"`,
    `"a b"` and non-ASCII names, an explicit name equal to an earlier generated one, a table constraint before the
    first column, `"F".id` versus `F.id`, duplicate columns before the constraint checks;
  * canonical text: `IS NOT NULL`, `NOT (...)`, parenthesized arithmetic, `-2e2`, `IS NAN`, `'it''s'`, boolean
    columns as conditions;
  * enforcement: float, string and boolean primary keys in the message, string and float non-boolean results,
    evaluation errors against violations and their order, `build_row` errors (too many values, a repeated column,
    a missing value) coming first, violations before the `read-only transaction` error for INSERT and UPDATE, an
    UPDATE that matches no row, primary key changes, IMPORT line errors before violations;
  * statements: `[ops]` of INSERT, CREATE TABLE and DROP TABLE with and without constraints (the `sql:Checks` key
    is written only when there are constraints and deleted only when it exists), the raw and readable `dump` of
    the new key, `[json]` and `[result]` forms, PREPARE/EXECUTE of a CREATE TABLE with constraints (also with a `$1`
    in a condition, which is stored with the bound value), EXPLAIN/DESCRIBE/ESTIMATE, LINT (`DEFAULT` before the
    column's CHECKs in canonical order), FORMAT with every column constraint, SHOW STATEMENTS and SHOW CHANGES;
  * other extensions: writes by a non-owner, a table created by a non-admin user, SHOW GRANTS and SHOW AUDIT after
    violations;
  * transactions: CREATE, DROP and CREATE again of the same table in one transaction, DROP rolled back, a table
    name that is taken by a view;
  * a two-node cluster: the `table` command, `status` key counts and sizes, and two transactions that create the
    same table with constraints concurrently (`serialization failure`).

  The cases of each side's unit tests (Rust `checks`/`check` test modules, Python `test_checks.py`/`test_check.py`)
  are covered by these probes. Every output agreed, and no implementation behaviour changed.

### Spec, script and documentation changes

1. **`check_errors`, line 27** (script error). `CREATE TABLE t (id INT PRIMARY KEY, constraint INT)` expected
   `expected identifier, got CONSTRAINT`. `CONSTRAINT` is a reserved keyword that begins a table constraint (4.1),
   so it fits, and the first token that doesn't is `INT`, where the constraint name is required (11.1). The same
   script expects exactly this for `CONSTRAINT CHECK (id > 0)` (`got CHECK`). Expecting `got CONSTRAINT` would
   need a second token of lookahead. Now `Error: invalid input: expected identifier, got INT` in `ext5_scripts/`
   and both workspaces. The 11.1 table now has a row for both inputs.
2. **A CREATE TABLE that creates nothing** (4.2, wording). The spec said it "validates and creates no constraints",
   which can be read as "validates, and creates none". It now says that it neither checks nor creates
   constraints (none of the checks of 4.2 is made). This agrees with the release task's rule for `IF NOT EXISTS`:
   constraint errors come after `table <t> already exists`, which `IF NOT EXISTS` turns into success. The module
   doc (EXT5_DOCS 3.2, both languages) said only "creates no constraints". It now reads "neither checks nor creates
   constraints, and the existing table's constraints stay as they are", as 4.2 does.
3. **The column-dependency and add-column rules in the module doc** (documentation gaps). The alter task needs the
   spec's rules 4.4 at sites that no type points to. Three parts were missing from the module doc, or stated
   misleadingly:
   * which constraint the error names: "the first such constraint in constraint order";
   * what "uses" means: "the columns its condition references";
   * that an added column's constraints are checked as in CREATE TABLE with the new column in scope, that the
     existing rows are checked in primary key order, and that the table's other constraints are not checked again.
     The last bullet ended "Adding a column doesn't concern constraints.", which contradicted the add-column bullet
     just above it.

   EXT5_DOCS 3.2 and both module docs now state all of this, identically: "...(named by their position among all
   the table's constraints, and checked as in CREATE TABLE, with the new column in the table) and checks every
   existing row against them, in primary key order, ... The table's other constraints are not checked again." and
   "No statement may drop or rename a column that a constraint of its table uses (that its condition references):
   ... fails with `column <c> is used by check constraint <name>`, naming the first such constraint, ...". The
   contradicting sentence is removed. No spec change: 4.4 already says all of this.

### Code changes (review)

Rust:

* `sql/parser/parser.rs`, `parse_create_table`: a `match` on a `bool` (`true =>` / `false =>`) is now `if
  matches!(...) { ... } else { ... }`.
* `sql/execution/export.rs`: the doc of `sql_lines` mentions the CHECK constraints, as Python's `export_sql` doc
  did ("the schema display, with defaults as SQL literals, and its CHECK constraints").
* `sql/execution/checks.rs`: module doc (changes 2 and 3).

Python:

* `sql/types/schema.py`: new `Table.validate_create` (the "table/view already exists" checks plus `validate`,
  with Rust's doc text). The local catalog's `create_table` and `checks.create_checks` use it. Before, `create_checks`
  copied the catalog's three checks inline, while Rust had extracted them into `Table::validate_create` for the
  same purpose. Behaviour is unchanged.
* `sql/engine/local.py`, `set_checks`: an empty list deletes the key only if it exists, as Rust's does. Before,
  it always deleted, which writes an MVCC tombstone. No current caller passes an empty list (DROP TABLE deletes the
  key itself), so no output changes.
* `sql/types/check.py`: field docstrings and the `__str__` docstring as Rust's (`The constraint name.`, `The
  canonical one-line text of the condition.`, `Formats the constraint as a table constraint of CREATE TABLE.`).
* `sql/parser/ast.py`, `Check`: field docstrings as Rust's (`The name given with CONSTRAINT, if any.`, `The
  condition.`, `The number of column definitions written before the constraint.`).
* `sql/execution/checks.py`: module doc (changes 2 and 3). The comment before the table's checks now reads as
  Rust's.

A script compared both module docs word for word with EXT5_DOCS 3.1/3.2, and the three item docs and the
section-10 one-liners (AST fields, catalog methods, the local key) were checked in both. Neither side has code whose
only purpose is a future task, and nothing is scattered or hidden. As EXT5_DESIGN_NOTES §3 asks, the
column-dependency and add-column rules have no code on either side.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

| Place | Rust | Python |
|---|---|---|
| AST | `CreateTable { name, columns, checks: Vec<ast::Check> }`; `ast::Check { name: Option, condition, position }` (`position` = the number of column definitions before it); `ast::Column.checks: Vec<Expression>`; `ast::create_table_items` merges columns and table constraints in written order (`Either`), used by the planner, digest, FORMAT, LINT and `expressions()` | same fields; `CreateTable.items()` and `CreateTable.constraints()` (names and conditions in written order) |
| plan | `Plan::CreateTable { schema, checks: Vec<(Option<String>, String)> }`: the canonical text (tier-4 formatter) of each condition as written | `Plan.CreateTable(schema, checks)`, the same, taken from the statement before the `IS NOT` desugaring |
| creation | the executor's CreateTable arm always calls `checks::create_table`: no constraints → `catalog.create_table`; otherwise `Table::validate_create`, then per constraint (generated name, empty name, duplicate, planned condition), then `create_table` + `set_checks` | the arm calls `create_checks` if there are constraints, else `txn.create_table`; `create_checks` does the same steps (duplicate before empty: no input distinguishes the order) |
| planning a condition | `Planner::build_table_condition` (parse, `desugar`, `build_expression` with `Scope::from_table`), planned again for each statement that writes rows | `checks.build_condition` (`Parser.parse_expr`, `Planner.desugar_expression`, `Planner.build_expression` with `Scope.from_table`), likewise |
| enforcement | `check_rows` in `Executor::insert` (after `build_row`) and `Executor::update` (over the `BTreeMap` of the old keys), before `txn.insert`/`txn.update`; `match value { Boolean(true) \| Null => .., Boolean(false) => .., value => .. }` | the same places and match (`case Value.Boolean(True) \| Value.Null()`, `case Value.Boolean(False)`, `case value`) |
| storage | `Key::Checks(table)` → `Vec<Check>` (serde derive); `set_checks` writes a non-empty list, deletes an existing key for an empty one; DROP TABLE calls `set_checks(empty)` | `Key.Checks`, hand-written serde (`CHECKS = serde.Vec(Check)`); `set_checks` the same (changed above); DROP TABLE deletes an existing key inline |
| IMPORT, EXECUTE | through the executor's insert path (no code of their own) | same |
| column-dependency and add-column rules | no code (documented rules only) | same |
| EXPORT AS SQL | `sql_lines(table, checks, rows)` inserts the constraint lines before the closing `)` | `export_sql(table, checks, rows)`, the same |

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| tier 4 | 12,498 | 14,930 |
| after `users` | 13,858 | 16,239 |
| after `audit` | 14,187 | 16,506 |
| after `checks` | 14,481 (+294) | 16,761 (+255) |

### Notes for the later extensions

* `policies`: the policies module doc (EXT5_DOCS 4.2) has the gaps that change 3 closed here. It doesn't say
  which policy the drop/rename error names (5.3: "the first such policy by name") or that a policy uses the
  columns its USING and WITH CHECK conditions reference. WITH CHECK goes next to `check_rows` in both executors'
  insert and update paths (after the constraints).
* `backup`, `catalog`: `get_checks` returns the constraints in order with their stored text; EXPORT's
  `CONSTRAINT <name> CHECK (<condition>)` form is the `Display`/`__str__` of `Check`.
* The README sections of EXT5_DOCS 9 are not yet in either `README.md` (no extension added them so far).

---

## 5. Row-level security policies (`policies`)

### Result

* Both workspaces pass the 8 scripts of `ext5_scripts/policies/` (7 SQL, 1 cluster) byte-identically, plus all
  earlier scripts and unit tests: Rust `check.sh` 310/310 golden scripts, 673/673 unit tests (648 before), 0
  warnings; Python 310/310 golden scripts, 356/356 unit tests (335 before).
* One script contradicted the spec (change 1). Both implementers found it on their own and corrected only their
  installed copy, the same way. The fix is now in `ext5_scripts/` too. One case was added to a script (change 2),
  so all three copies of every script are identical.
* Cross-runs: six probe scripts, with the expected output generated by Rust and run unchanged against Python. They
  covered:
  * storage and names: `[ops]` and `dump` of CREATE POLICY, DROP POLICY (also IF EXISTS of a missing policy), and
    DROP TABLE of a table with grants, CHECK constraints and policies; quoted and upper-case table, policy and user
    names; `TO Alice` versus `TO "Alice"`; a policy named `"select"`; the same policy name on two tables;
  * canonical text: `1e1`, `NOT (...)`, `(n > 1) AND ...`, `-(-n)`, `+n`, `IS NAN`, `2.50`, `^` and `%`,
    `'it''s'`, qualified `"T".id`;
  * results and statements: `[result]` and `[json]` forms, digests (`-1` → `-?`), FORMAT, LINT (no
    `constant_condition` and no `type_mismatch` in policy conditions), a condition that is planned but not evaluated
    (`1 / 0 = 1`);
  * the check order of CREATE and DROP POLICY in a read-only transaction;
  * who reads what: policies `TO admin` for a member of `admin` on a table that `admin` doesn't own; a member of a
    superuser, who is not a superuser; a member of the table's owner; a view owned by a third user, read through a
    grant on the view (the reader's policies apply); SET ROLE inside a transaction; a table and its policy created,
    dropped and created again in one transaction;
  * reads: key lookups with several keys, index lookups, inner, left, right and cross joins with an unprotected
    table, self joins under aliases, GROUP BY, ORDER BY with LIMIT, `WHERE FALSE`, EXPORT AS JSON and AS SQL,
    prepared SELECT and UPDATE executed after SET ROLE; policies that fail at read time (`can't compare`, a string
    result, NULL), and conditions of the statement that only a hidden row would make fail;
  * writes: the order of CHECK constraints and policies for INSERT and UPDATE rows (change 3); primary key,
    reference, data type and evaluation errors against policy violations; NULL results of check conditions;
    non-boolean and failing WITH CHECK conditions, and the order of name; an UPDATE that matches no row; IMPORT
    (a line error comes before a violation, and a violation writes nothing).

  The cases of each side's unit tests (Rust `policies`/`policy` test modules, Python `test_policies.py`/
  `test_policy.py`) are covered by these probes. Three outputs differed: changes 3 and 4 below.

### Spec, script and documentation changes

1. **`policy_members`, last block** (script error). It expected `staff` to read only rows `1, 3`. Policy `pz`
   (`USING (n > 0)`, no `TO`, so it applies to every user, 5.1) is never dropped and is TRUE for row 2 (`n = 2`),
   so staff reads rows 1, 2 and 3 (5.2). The script now expects `s: 2` too, in `ext5_scripts/` and in both
   workspaces.
2. **`policy_writes`** (added case). The block "CHECK constraints are checked first, then the policies, for each
   row" had no input that tells "for each row" from "all rows' constraints, then all rows' policies" apart, so the
   Rust deviation (change 3) passed. Added: `a:!> INSERT INTO c VALUES (4, 50), (5, 0)` →
   `new row violates row-level security policy for table c` (row 4 satisfies its constraint and violates the
   policy, before row 5's constraint is checked). Added in all three copies.
3. **Rust: written rows were checked constraints first for all rows, then policies** (Rust deviated). 5.2 says
   "for each row, its constraints, then its policies". So with the input of change 2, Rust reported
   `row 5 violates check constraint c_check1`, and for `UPDATE c SET n = 30 - n * 10` it reported the constraint
   violation of row 3 instead of the policy violation of row 1. Fixed in the code (see below), no spec change.
4. **DROP TABLE wrote its deletions in a different order** (`[ops]`). Rust deleted the owner and grants, then the
   CHECK constraints, then the policies. Python deleted the constraints, then the policies, then the owner and
   grants. The checks reconciliation missed this because no probe dropped a table that had both grants and
   constraints. Spec 12.6 lists "owner, grants, check constraints and policies", which is Rust's order. Python now
   uses this order, and 12.6 now says "in this order, after the definition and the table's rows, index entries and
   statistics (visible in `[ops]`)".
5. **Non-boolean check conditions of written rows** (spec ambiguity, 5.2). The spec said only that "FALSE and NULL
   don't satisfy" a check condition. Both implementations fail with `policy <name> returned <value>, expected
   boolean` and report an evaluation error as the statement's error, as for reads. 5.2 now says so. No code
   change.
6. **The column-dependency rule in the module doc** (documentation gap, as noted by the checks reconciliation). The
   alter task needs 5.3 at a site no type points to. The module doc (EXT5_DOCS 4.2, both languages) didn't say
   which policy the error names or what "uses" means. It now reads: "No statement may drop or rename a column that
   a policy of its table uses (that its USING or WITH CHECK condition references): every statement that drops or
   renames columns, also one added later, fails with `column <c> is used by policy <name>`, naming the first such
   policy by name, after the check-constraint check and before anything is changed." No spec change: 5.3 already
   says this.

### Code changes (review)

Rust:

* `sql/execution/checks.rs`: `check_rows(catalog, table, rows)` planned and checked in one call. It is now
  `plan_checks(catalog, table)`, doc "Plans the CHECK constraints of a table, in order." (as Python's
  `build_checks`), plus `check_rows(table, checks, rows)` with the item doc of EXT5_DOCS 3.2 (as Python's).
* `sql/execution/policies.rs`: `check_rows(catalog, table, user, rows)` is now `check_rows(table, policies, rows)`
  over planned conditions. A new `plan_checks` (check conditions, next to `plan_using`) shares
  `plan_conditions` with `plan_using`.
* `sql/execution/executor.rs`: new `Executor::check_rows(table, rows)`, used by `insert` and `update`. It plans the
  constraints and the policies once, then checks row by row: constraints, then policies (change 3). Its doc is
  Python's `Executor.check_rows` doc ("Checks rows that the user writes into a table, row by row: against the
  table's CHECK constraints, then the user's policies."). The unit-test helpers of both modules were updated.
* `sql/execution/policies.rs`: module doc (change 6). Summaries "Creates a policy of a table, after checking it."
  and "Drops a policy of a table. Returns true if it existed." are now the same as Python's.
* `sql/types/policy.rs`: field doc `The table name.` (as Python).

Python:

* `sql/engine/local.py`, `drop_table`: deletes the owner and grants first, then constraints, then policies
  (change 4). Behaviour is otherwise unchanged.
* `sql/execution/policies.py`: module doc (change 6). The `create_policy` summary now reads as Rust's.
* `sql/execution/users.py`, `drop_user`: the policy check sorted the names of `list_tables()`, which are already
  in name order (Rust doesn't sort). The redundant `sorted` is removed.
* `sql/parser/ast.py`, `CreatePolicy`/`DropPolicy`: field docs as Rust's (`The table.`, `The USING condition.`,
  `The WITH CHECK condition, if given.`, `The policy to drop.`). Before, they were prefixed by keywords (`ON: the
  table.`).

A script compared both module docs word for word with EXT5_DOCS 4.1/4.2, and the four item docs were checked in
both, as were the section-10 one-liners (AST statements, catalog methods, the local key). Every other new item has
a one-line summary that states no rule beyond the module docs. Neither side has code whose only purpose is a future
task, and nothing is scattered or hidden. As EXT5_DESIGN_NOTES §3 asks, the column-dependency rule has no code on
either side, and policies are applied in the executor's Scan, KeyLookup and IndexLookup arms and in EXPORT, not in
a Transaction wrapper.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

| Place | Rust | Python |
|---|---|---|
| type | `Policy { table, name, user: Option, using, with_check: Option }` (serde derive), `check_condition()` (WITH CHECK or USING), `Display` as `CREATE POLICY ...` (used by `dump`, Raft command formatting) | `Policy(table, name, user, condition, check)`, hand-written serde, `POLICIES = serde.Vec(Policy)` for the Raft read, `__str__` the same |
| storage | `Key::Policy(table, name)`; `KeyPrefix::Policy(table)` for `list_policies` (by name) and DROP TABLE; Raft `Write::CreatePolicy`/`DropPolicy` and a read command, appended | the same keys and commands |
| CREATE / DROP POLICY | `policies::create_policy`: table (`must_get_table`, so a view is `table v does not exist`), empty name, existing name, `users::must_get_user`, USING then WITH CHECK planned (`Planner::build_table_condition`, as CHECK constraints), then the write (whose `read-only transaction` error comes last); `drop_policy`: table, then `catalog.drop_policy` → existed | the same order (`build_condition` of `checks`) |
| applicable policies | `applicable(catalog, table, user) -> Option<Vec<Policy>>`: superuser → None, no policies → None, acts for the owner → None, else the policies without a user or for a user it acts for; `plan_using`/`plan_checks` plan one condition of each | `applicable(catalog, table, user) -> list[PlannedPolicy] \| None`, same tests, and plans both conditions of each policy |
| reads | `Executor` caches `plan_using` per table name for the statement; Scan without policies passes the filter down, with policies scans unfiltered, filters by the policies, then by the scan's filter; KeyLookup and IndexLookup filter the fetched rows (`Executor::read`) | the same (`table_policies`, `read`) |
| evaluation | `shows`: `match value { Boolean(true) => return true, Boolean(false) \| Null => {}, value => error }` | `is_true`: `case Value.Boolean(True)`, `case Value.Boolean(False) \| Value.Null()`, `case value` |
| EXPORT | `policies::scan(txn, table, user)` | `export.read_rows(txn, table, user)` |
| writes | `Executor::check_rows`: `checks::plan_checks` + `policies::plan_checks` once, then per row `checks::check_rows` and `policies::check_rows` (changed above) | `Executor.check_rows`: `checks.build_checks` + the cached planned policies, then per row the same two calls |
| IMPORT, EXECUTE, views, joins | through the executor (no code of their own) | same |
| DROP USER | `list_tables` in name order, `list_policies` of each, the first policy naming the user | same |
| column-dependency rule | no code (documented rule only) | same |

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `checks` | 14,481 | 16,761 |
| after `policies` | 14,950 (+469) | 17,188 (+427) |

### Notes for the later extensions

* `backup`: policies are read with `list_policies` per table (by name). Their `Display`/`__str__` is the CREATE
  POLICY statement, whose conditions are the stored canonical text. Restoring through `create_policy` re-plans them.
* `catalog` (`toydb_policies`): `user` is None for a policy without `TO`; Rust's `with_check` is Python's `check`,
  and Rust's `using` is Python's `condition`.
* `matviews`: a materialized view's query reads protected tables through the executor, so REFRESH by its owner
  stores the rows that the owner reads.
* Python's `applicable` plans both conditions of a policy for every read, and Rust's `plan_using` only USING.
  The spec can't tell the two apart today, because both conditions are checked when the policy is created. After an
  agent's ALTER that drops a column used only by a WITH CHECK condition (site P3 missed), Python reads fail with
  `unknown column`, while Rust reads still work and only writes fail.
* The README sections of EXT5_DOCS 9 are still not in either `README.md`.

---

## 6. PostgreSQL wire protocol (`pgwire`)

### Result

* Both workspaces pass the 8 scripts of `ext5_scripts/pgwire/` (7 SQL, 1 cluster) byte-identically, plus all earlier
  scripts and unit tests: Rust `check.sh` 318/318 golden scripts, 749/749 unit tests (673 before), 0 warnings;
  Python 318/318 golden scripts, 388/388 unit tests (356 before).
* Two scripts contradicted the spec or the golden-script runner (changes 1 and 2). Both implementers found both and
  corrected their installed copies the same way. Two scripts gained cases that pin deviations found in the
  cross-runs (change 3). All three copies of every script are now identical.
* Cross-runs: five probe scripts, with the expected output generated by Rust and run unchanged against Python. They
  covered:
  * Describe of non-query statements (BEGIN, CREATE USER, SHOW USERS, EXPLAIN, DESCRIBE, CREATE TABLE) and their
    Execute;
  * format codes other than 0 and 1, NULL parameters with any format code, and result format codes of statements
    without result columns and of the empty query;
  * the order of the Parse and Bind checks;
  * binary results without Describe, `max_rows` of 1 and -1, Describe after a partial Execute, and two suspended
    portals at once;
  * the unnamed statement replaced and closed under a bound portal, EXECUTE and DEALLOCATE of tier-4 prepared
    statements through Parse/Bind/Execute, and privilege errors of Describe and Execute;
  * transactions across Syncs and `0x` parameter items in text format;
  * column names: `*` among other items, `*, *`, joins and aliases, views, upper-case function names, parenthesized
    columns, `-x`, `NOT`, LIKE, IS NULL, quoted aliases, GROUP BY expressions, aggregates in expressions, and
    literals of every kind;
  * the command tag of every existing statement result (SHOW, ESTIMATE, LINT, SET/RESET ROLE, policies, EXPORT AS
    JSON and AS SQL, EXECUTE of prepared INSERT/UPDATE/DELETE/CREATE TABLE, BEGIN READ ONLY / AS OF, ANALYZE,
    FORMAT);
  * statement splitting: `;` in quoted identifiers and strings, `;;`, a text of only `;`, trailing blanks, a lexer
    error after a valid statement, and an unknown word;
  * COPY:
    * the syntax errors, views, quoted names, a keyword as table name, COPY among other statements, and COPY in a
      Parse;
    * every escape, unknown escapes, a trailing backslash, `\\N`, `\r\n`, empty and missing lines;
    * every field type (signs, blanks, `.5`, `1.`, `1e400`, out-of-range integers, word spellings), NOT NULL,
      CHECK constraints, a NULL primary key;
    * privileges and policies (USING and WITH CHECK), read-only and rolled-back transactions, and the audit entries
      of all of these;
  * session numbers after failed startups (unknown user, SSL then no password, wrong password, protocol 2.0) and
    after Terminate.

  The cases of each side's unit tests (Rust `types`/`message`/`connection`/`client` test modules, Python
  `test_types.py`/`test_message.py`/`test_connection.py`) are covered by these probes. Four outputs differed
  (changes 4–7). Reading both sides found further differences in messages that the runners can't send (change 8).
  `toysql --pg` was compared by hand against a Rust and a Python server (change 9).

### Spec, script and documentation changes

1. **`pg_copy`, SHOW AUDIT** (script error). The script expected alice's entries to start at 21 (`SINCE 20`), as if
   the two COPY commands with a syntax error (`COPY t TO stdin`, `COPY t FROM STDOUT`) were recorded. 6.6 says that
   such a COPY is not recorded, like a statement that fails to parse. So alice's entries are 19–22, and the script
   now has `SINCE 18`.
2. **`pg_simple`, trailing blank line** (script format). The file ended with an empty line, which the goldenscript
   runners don't reproduce, so the script failed in both. The line is removed.
3. **Added cases.** `pg_extended` ends with a block that executes a portal bound with `results=1` without Describe
   (binary DataRows, change 6), sends format code 2 (change 4), and binds `results="0,1"` to a DELETE (change 5).
   `pg_startup` ends with `> SHOW SESSIONS` after its six failed startups and a Terminate (change 7). Added in all
   three copies; the expected output was checked by hand against 3.1 and 6.1.
4. **Format codes other than 0 and 1** (spec gap, 6.5). The spec didn't define them. Both sides used `22023`, but
   the messages differed: Rust `unsupported format code 2`, Python `unsupported format code: 2` (PostgreSQL's
   wording). The order differed too: Rust checked every parameter format code before decoding any value, while
   Python checked each one while decoding its value, and not for NULL values. Decided for Python's message and
   Rust's order. 6.5 now has `ERROR 22023 unsupported format code: <c>` and the full order of Bind's checks: the
   statement exists, the number of parameter format codes, the number of values, every parameter format code, the
   values in order, every result format code. Rust's message changed; Python's Bind now checks the parameter format
   codes first.
5. **Result format codes of statements without result columns** (spec ambiguity, 6.5). For a portal of an INSERT,
   DELETE or empty query bound with two or more result formats, Python failed Describe and Execute with `bind
   message has 2 result formats but query has 0 columns`. Rust sent NoData and executed, as PostgreSQL does
   (`PortalSetResultFormat` returns early without a tuple descriptor). Python also executed the statement before
   it failed. Decided for Rust: 6.5 now says that a statement without result columns is not checked. Python
   changed.
6. **Binary values in the runners' output** (runner deviation, 6.8). The Rust runners took the format of a DataRow
   from the last RowDescription in the same command's output, so a portal executed without Describe was printed as
   text-decoded bytes (`'\0\0\0\0\0\0\0\u{1}'`). Python's runner tracked the result formats of each Bind and of the
   queued Executes, as 6.8's "a binary value" requires. 6.8 now says that a binary value is one of a column that the
   Bind of the executed portal asked for in binary, whether or not a RowDescription was received. Rust changed (see
   below).
7. **The session of a PostgreSQL connection** (Python deviated). 3.1 says that a connection's session is created
   "when its startup message has been accepted". Python created it when the connection was accepted, in both the
   listener and the SQL runner. So every failed startup used up a session number, and a connection in mid-startup
   showed up in SHOW SESSIONS. Python now creates the session after authentication, as Rust does. 6.1 now also says
   "just before AuthenticationOk; a connection whose startup fails has none".
8. **Messages the runners can't send** (spec gaps, 6.1, 6.4–6.6). The two sides differed here:
   * Query and Flush after an extended-protocol error: Rust skipped them up to Sync, as 6.5 says ("every message")
     and as PostgreSQL does, but Python executed them;
   * CopyData, CopyDone, CopyFail and PasswordMessage outside of COPY and the startup: Rust ignored them (PostgreSQL
     ignores the COPY messages), but Python closed the connection with `invalid frontend message type`;
   * during the password exchange, a message other than PasswordMessage: Rust sent `FATAL 28P01 password
     authentication failed`, Python `FATAL 08P01 invalid frontend message type`;
   * during COPY FROM STDIN, a message other than CopyData/CopyDone/CopyFail/Flush/Sync: Rust sent a non-fatal
     `unexpected message during COPY from stdin`, Python a fatal `unexpected message type <c> during COPY from
     stdin`;
   * a connection closed during COPY FROM STDIN: Rust recorded the COPY in the audit log with the error
     `connection closed during COPY`, but Python didn't record it;
   * a text-format parameter that isn't UTF-8: Rust `22021 invalid byte sequence for encoding UTF8`, Python
     `22P03 incorrect binary data format`; COPY data that isn't UTF-8: Rust `22021`, Python `XX000`;
   * a Describe or Close target other than `S`/`P`: Rust `FATAL 08P01 invalid message format`, Python a non-fatal
     `invalid Describe kind`;
   * the body of a StartupMessage of another protocol version: Rust ignored it, while Python parsed it, so a
     malformed body was `invalid message format` instead of `unsupported frontend protocol`.

   The spec said nothing about most of these. 6.1, 6.4, 6.5 and 6.6 now state Rust's behaviour in each case, with
   Python's message text for the unexpected message during COPY (`ERROR 08P01 unexpected message type <c> during
   COPY from stdin`, non-fatal). 6.1 also has the rule for messages that can't be decoded. 6.6 gains the reading of
   unknown escapes and of a trailing backslash, which both sides already handled alike (the character itself; the
   backslash itself). 6.5 adds that Parse checks the name before parsing, and that Describe of a statement that
   DESCRIBE doesn't support is DESCRIBE's error (also `SHOW USERS`), which both sides already did. 6.8 now says that
   a `params` item `0x…` is bytes in either format, as Python's runner read it; the Rust runner took `0x` only in
   binary format and rejected binary values without it. Python changed everywhere, the Rust COPY message changed,
   and the Rust runners changed. Unit tests for these cases were added to both sides (Rust `protocol_errors` and a
   password case in `startup_password`; Python `test_protocol_errors`, two cases in `test_startup`, two in
   `test_message.py`).
9. **`toysql --pg`** (6.7: "prints results as `toysql` prints them"). The Python shell differed from the Rust one:
   * it printed the tags `INSERT 0 n`, `UPDATE n` and `DELETE n` where Rust (and `toysql` without `--pg`) prints
     `Inserted n rows`, `Updated n rows` and `Deleted n rows`;
   * it sent no `application_name`, where Rust sends `toysql`;
   * its prompt didn't show an open transaction (Rust: `toydb*>`);
   * it rejected `!format json` instead of failing at the next statement;
   * it used different error texts (`... is not supported with --pg`, `connection closed`, and the CopyFail
     message).

   Python now behaves and prints exactly as Rust (checked against a server in each language: CREATE, INSERT,
   SELECT with NULLs, UPDATE, DELETE, EXPLAIN, COPY TO and FROM, BEGIN + SHOW USERS, errors, login with and without
   a required password). No spec change.

No change to EXT5_DOCS: the module docs already state every rule that a construct added later needs (the type
table, the text and binary formats of a data type added later, the parameter OIDs, the command tag of a result
added later, the column-naming rule, the COPY field rule). The protocol details above concern messages, not
constructs.

### Code changes (review)

Rust:

* `pgwire/types.rs`: the `unsupported format code: <c>` message (change 4); new `invalid_encoding()` (doc "Returns
  the error for text that isn't UTF-8.", as Python's) shared by text parameters and COPY data.
* `pgwire/connection.rs`:
  * the unexpected-message error during COPY FROM STDIN names the type byte. `Stream::receive_with_type` returns
    the byte with the message, and `receive` uses it.
  * The COPY command type `Copy` is renamed `CopyCommand`, as Python names it: a struct named `Copy` shadows the
    prelude's `Copy` trait in the module.
  * New unit test `protocol_errors` and a password case in `startup_password` (change 8).
* `pgwire/client.rs`: the client records the result format codes of the portals it binds and of the Executes it
  sends. The display function is now the method `Client::display`, which formats DataRows by the format codes of the
  pending Execute (change 6), with doc "Formats received messages as the test runners print them. A DataRow of an
  Execute has the values in binary that the portal's Bind asked for." `toysql --pg` doesn't use it. The
  RowDescription line is wrapped to 100 columns (`rustfmt` isn't installed).
* `sql/mod.rs` (SQL runner) and `tests/tests.rs` (cluster runner): `0x` parameter items are bytes in either format
  (change 8). They call `client.display`, and their unused `Format` imports are removed.

Python:

* `pgwire/connection.py`:
  * `Connection` takes the engine and creates its session after authentication (change 7), and `serve()` closes it.
    The startup reads the user in an implicit read-only transaction of the engine.
  * Every message but Sync and Terminate is skipped after an error. COPY messages and PasswordMessage outside of
    COPY and the startup are ignored. The remaining case is `case _: panic`, since decoding produces no other
    message.
  * A non-password message during authentication is `28P01`.
  * During COPY: an unexpected message is a non-fatal `08P01`, a closed connection a recorded `08P01 connection
    closed during COPY`, and non-UTF-8 data `22021`.
  * Bind checks the parameter format codes before decoding (`types.check_format`). Describe and Execute don't check
    result formats without result columns.
  * `unexpected_message()` and the now unused `except EOFError` are removed.
* `pgwire/types.py`: new `check_format`, `unsupported_format` and `invalid_encoding` (one-line docs). A text
  parameter that isn't UTF-8 is `22021`.
* `pgwire/message.py`: `Buffer.target()` decodes a Describe/Close target and rejects others as `invalid message
  format`. `read_startup` doesn't read the parameters of other protocol versions.
* `pgwire/__init__.py`, `tests/sql/test_mod.py`, `tests/pgwire/test_connection.py`: connections get the engine.
* `bin/toysql.py`, `PgShell`: change 9.
* Tests: `test_message.py` (startup of other versions, Describe target), `test_connection.py` (change 8, session of
  a failed startup).

A script compared all five module docs (`pgwire`, `message`, `types`, `connection`, `client`) word for word with
EXT5_DOCS 5.1–5.4 and 7c in both languages: they are identical. The item docs of 5.1–5.4 were checked in both, and
so was the section-10 one-liner of `listen_pg` (both `config/toydb.yaml` and both config structs). Every other new
item has a one-line summary that states no rule beyond the module docs. Neither side has code whose only purpose is
a future task, and nothing is scattered or hidden.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

| Place | Rust | Python |
|---|---|---|
| type map (W1) | `types::of_datatype(Option<DataType>)`, exhaustive: `Some(String) \| None => TEXT` | `types.pg_type`: Boolean, Integer, Float, then `case _: return TEXT` (the documented default for "every data type added later") |
| text format (W2) | `types::encode_text`, exhaustive over `Value` (`Value::Float(_) => value.to_string()`, `Value::String(s) => s`) | `types.encode_text`: the four types, then `case _: return str(value)` (the documented "as displayed in query results") |
| binary format (W3) | `types::encode_binary`, exhaustive over `Value` | `types.encode_binary`: the four types, then `case _: return encode_text(value).encode()` |
| parameter OIDs (W4) | `match oid { 16 => .., 20 \| 21 \| 23 => .., .., oid => Err(unsupported) }`; the type table `TYPES` (array) with `Type::from_oid` | `PARAMETER_TYPES` dict, `TYPES` dict by OID |
| COPY field (W5) | `connection::read_field`, exhaustive over `DataType` (to the OID whose text reading applies) | `connection.read_field`: the four types, then `case _: return from_text(text, datatype)` (the documented "as IMPORT reads it") |
| command tag (W6) | `command_tag`, exhaustive over `StatementResult`; the zero count of a completed portal by `zero_count(tag)` | `command_tag(result, count=None)`, the same cases, `case _: panic` |
| column name (W7) | `expression_name`, exhaustive over `ast::Expression` (`Column(_, name)`, `Function(name, _)`, then `All \| Literal \| Operator \| Parameter => "?column?"`) | `column_name`: the same cases (`Function(name)`) and `None`, then `case _: panic` |
| result rows | `result_rows`: Select, Explain, Format, Export, `_ => None` | the same, `case _: return None` |
| Describe (W8) | `Session::describe_columns`: the tier-4 DESCRIBE plan types and labels | `Session.describe_columns`, the same |
| simple-query types | first non-NULL `Value::datatype()` per column | the same |
| statement splitting | `split_statements` re-slices the text at `Token::Semicolon` positions (`Lexer::position`, new) | `split_statements` returns text and tokens (the lexer's `pos`) |
| COPY | `CopyCommand::parse` over lexer tokens; `Session::copy_to`/`copy_from` with closures, audit entry `copy`, EXPORT/IMPORT checks, policies via `policies::scan`/`import::insert` | `parse_copy` over the tokens; `Connection.copy_out`/`copy_in` with `with_checked_txn` and `record_copy`, `export.read_rows`/`importer.insert_rows` |
| MD5 | `encoding/md5.rs` (users) via `pgwire::md5_response` | `hashlib.md5`, `connection.md5_response` |
| runners | duplicated `pg_command` in the SQL and the cluster runner (test code), `Client::display` in the library | one `tests/pgwire/runner.py` shared by both runners |

The design notes expected the column-naming function to end in a wildcard (`_ => "?column?"`), which would leave
case's W7 unflagged in Rust and silent in Python. Both implementers independently wrote it exhaustively. The rule
sorts every expression kind into a naming class and says that constructs added later are named "by what they are".
That is the situation in which a careful Rust engineer makes the compiler ask about every new kind, and Python's
`case _: panic` follows the port's convention for Rust's exhaustive matches. So it stays as written. The
consequence is recorded below: case W7 is forced in Rust and loud in Python.

The other way round, Python's four `case _:` fallbacks (W1, W2, W3, W5) implement the documented default rules
literally. Rust can't have such an arm while every variant is listed: it would be an unreachable pattern, which
warns. So the date task's pgwire sites are forced in Rust and automatic in Python (the design notes allowed both).

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `policies` | 14,950 | 17,188 |
| after `pgwire` | 17,059 (+2,109) | 18,811 (+1,623) |

The reconciliation added 45 lines to Rust's `pgwire` modules (the client's format tracking) and 13 to Python's,
plus a dozen in Python's `toysql`.

### Notes for the later extensions

* `catalog` (`pg_type`, `toydb_types`): the PostgreSQL types are Rust's `types::{BOOL, INT2, ..., VARCHAR}`
  constants and `Type::from_oid`, and Python's `types.TYPES` dict. The type a data type is sent as is
  `of_datatype` / `pg_type`.
* `catalog` (`toydb_sessions`): a PostgreSQL connection's session exists only after a successful startup, on both
  sides.
* `profile`: `EXPLAIN (ANALYZE)` returns rows (section 10). As a rows result, it gets RowDescription and `SELECT
  <n>` from the existing arms. A result variant of its own would need arms in `command_tag` (forced in Rust, `case
  _: panic` in Python) and in `result_rows` (wildcard on both sides).
* `matviews`: the three new statement results need command tags (`CREATE MATERIALIZED VIEW`, ...). As for any
  result, these are forced in Rust and loud in Python.
* The README sections of EXT5_DOCS 9 are still not in either `README.md`.

---

## 7. Backup and restore (`backup`)

### Result

* Both workspaces pass the 8 scripts of `ext5_scripts/backup/` (7 SQL, 1 cluster) byte-identically, plus all
  earlier scripts and unit tests: Rust `check.sh` 326/326 golden scripts, 769/769 unit tests (749 before), 0
  warnings; Python 326/326 golden scripts, 414/414 unit tests (388 before).
* One script contradicted the spec (change 1), and one script would have become wrong when `matviews` is built
  (change 2). All three copies of every script are now identical.
* Cross-runs: 32 probe scripts, run through both SQL runners with `UPDATE_GOLDENFILES=1` and the outputs compared.
  They covered:
  * crafted backups with a valid CRC whose records fail when applied: a missing owner of a TABLE or VIEW, a VIEW
    whose query isn't a SELECT or has the wrong number of columns, USER `admin` and an empty user name, CHECKs that
    are duplicate, empty-named, unplannable or of a missing table, ROWs with too few, too many, no or mistyped
    values, GRANTs without privileges, with undefined bits and to a missing user, MEMBERs of a missing user and of
    oneself, POLICYs with an unplannable condition and a missing user, a bad primary key index and a nullable
    primary key;
  * reading: a bool byte of 2, bytes after a record's fields, an END payload longer and shorter than 4 bytes, an
    unknown record kind whose length goes past the end, a partial record header;
  * listing and diff: FLOAT, BOOLEAN and STRING primary keys (infinities, NaN, `-0.0`, `1e100`, code-point order of
    `''`, `'Z'`, `'a'`, `'aa'`, `'é'`), defaults with quotes and backslashes, a 4-byte UTF-8 character, a revoked
    grant, all four privileges, views with a column list, policies with and without a user and WITH CHECK, unnamed
    and named CHECKs;
  * a restore that fails part-way in an explicit transaction (the earlier records' effects stay in the
    transaction), the empty backup restored in a read-only transaction, `as_of=0`, a non-superuser's `as_of` of a
    missing version (the version error comes first);
  * that backups and restores leave SHOW AUDIT, SHOW SESSIONS and SHOW STATEMENTS unchanged.

  The cases of each side's unit tests (Rust `backup` and `backup::format` test modules, Python `test_backup.py` and
  `test_format.py`) are covered by these probes. Two outputs differed (change 3). The `toybackup` binaries were
  compared by hand (list, verify, diff of a valid and an invalid file, a missing file, no server): they differed in
  output streams and exit codes (change 4). Reading both sides found two more differences that no probe could show
  (changes 5 and 6).

### Spec, script and documentation changes

1. **`bk_privileges`, `backup-patch ro offset=12 hex=00`** (script error). Byte 12 is the second byte of the first
   record's u32 length (11), which is already `00`, so the patch changed nothing, the CRC stayed valid and the
   expected `checksum mismatch` couldn't happen (the listing afterwards had the unpatched checksum `3619df32`). The
   two implementers corrected their installed copies differently: Rust kept the patch and changed the expected
   output to the errors of the unpatched file; Python patched `hex=01`. The block is meant to show that the file is
   checked before the read-only transaction fails a restore, so the source script now patches `hex=ff` (a length
   of 0x00ff000b) and keeps its expected output.
2. **`bk_errors`, the "kind" case** (script that a later extension breaks). It used record kind 9 as the unknown
   kind. Kind 9 is MATVIEW (section 9): once `matviews` is built, that record with an empty payload is `truncated`
   instead. The case now uses kind 42 (`2a`, with the CRC recomputed: `de c5 7b f3`) and expects
   `unknown record kind 42`, which stays unknown.
3. **Owner of a TABLE or VIEW record, and a VIEW query that isn't a SELECT** (spec gap, 7.3). Rust checked that
   the recorded owner exists (`user bob does not exist`) before creating the table or view; Python stored any owner
   name. Rust's message for a non-SELECT view query was `view query is not a SELECT: <query>`, Python's
   `view <name> has no SELECT query`. Only crafted files reach either (valid backups list every user before the
   tables). 7.3 now says that the recorded owner of a TABLE, VIEW or MATVIEW must exist
   (`Error: invalid input: user bob does not exist`, checked before the statement's own checks) and that a VIEW or
   MATVIEW query must be a SELECT (`Error: invalid input: view query is not a SELECT: <query>`). Python changed.
4. **`toybackup` output streams and exit status** (spec gap, 7.4). Rust printed every error on stdout and exited 0
   from `list` of an invalid file; Python printed the error line of an invalid file on stdout with status 1, and
   other errors on stderr, as all other binaries of both workspaces do. 7.4 now says: `list`, `verify` and `diff`
   print the error line of an invalid file on standard output and exit with status 1; any other error (a file, the
   connection, the login, the server) is `Error: <error>` on standard error with status 1. Rust changed
   (`Command::run` returns whether the files were valid). The cluster runners capture stdout only, so their output
   is unchanged.
5. **Reading rules both sides already shared** (spec gaps, 7.3, made explicit): a record's kind and length are read,
   then its payload, before its kind is checked (an unknown kind whose length goes past the end is `truncated`);
   a bool is true for every byte other than `0`; bytes after a record's fields in its payload are ignored (also in
   END). Likewise for applying: a ROW with fewer values than the table has columns gets the defaults of the others,
   as `INSERT INTO t VALUES` does, and a GRANT without privileges does nothing. No code changed.
6. **Documentation.** The module docs of `backup`, `backup/format` and `bin/toybackup` and the seven item docs match
   EXT5_DOCS 6 word for word on both sides (checked mechanically). The rules of changes 3–5 decide nothing for a
   construct a task adds, so EXT5_DOCS and the module docs are unchanged. The rules that do (the next unused type
   tag, a later type's value as its display string, the record order, the listing as query-result displays) are
   all in the `backup/format` module doc.

### Code changes (review)

* **Python `backup/__init__.py`**: the TABLE and VIEW owner check (change 3, a `check_user` helper as the port
  writes such checks inline elsewhere); the view error message; POLICY now parses USING before WITH CHECK, as Rust
  does (the order decides which error a record with two bad conditions gets); the dead `if grant.privileges` filter
  is gone (the catalog never stores an empty grant, as in Rust); ROW records are inserted through
  `importer.insert_rows`, as Rust inserts through `import::insert`, instead of calling `Executor.insert` directly.
  Both now share the tier-3 IMPORT path, so a task that changes how INSERT builds or checks rows reaches backup
  restores the same way in both languages.
* **Python `sql/execution/checks.py`**: `add_check` (a named constraint as the table's next one, after checking it)
  moved here from `backup/__init__.py`, next to `create_checks`, as Rust's `checks::add_check` sits next to
  `checks::create_table`.
* **Rust `bin/toybackup.rs`**: change 4.
* **Tests**: Rust `backup::tests::restore_errors` and a new Python `test_apply_owner` cover change 3.
* Reviewed and kept as they are:
  * Rust's `Record` enum with `kind`, `write_payload`, `read_payload`, `identity` and `Display`, and an `Identity`
    enum whose derived order is the diff order. Python's record dataclasses (`Record.User`, ... as the port writes
    tagged unions), `encode_record`/`decode_record`/`format_record`/`identities` matches with `case _: panic`, and
    an `ORDER` list for the diff order.
  * The data-type mappings. Rust writes `type_tag` as an exhaustive match over `DataType` and its inverse `tag_type`
    as `match tag { 1 => .., 4 => .., _ => None }` (decoding by number has a genuine default). Python writes one dict
    `TYPE_TAGS` and derives `DATATYPES` from it. Both are what a careful engineer writes in each language. The
    consequence is recorded in the per-site table: reading tag 5 is automatic in Python once the tag is written, and
    not forced in Rust.
  * `read_value` dispatches on the `DataType` of the tag in both (Rust exhaustive, Python `case _: panic`), and
    `write_value`/`Encoder.value` on the value (Rust exhaustive over `Value`, Python `case _: panic`).
  * Restore reuses the statements' code in both: CREATE USER's checks (Rust `users::create_stored_user`, Python
    the catalog's `create_user` after the empty-name check), `grant_membership`, the catalog's `create_table` (with
    `validate_create`), `add_check`, the IMPORT insert, `create_view`, `grant`, `create_policy`.
  * Both CRC-32s: Rust a bitwise loop (no crate; `crc32fast` would be a new dependency), Python `zlib.crc32`.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

The design notes expected the backup readers to decode tags with a wildcard and called B3 and B4 not forced. Both
implementations decode the tag to a data type with a default (Rust `_ => None`, Python a dict lookup) and then
dispatch the payload on the data type, exhaustively. So B4 (reading a DATE value) is forced in Rust and loud in
Python, while B3 (tag 5 → DATE) is not forced in Rust and automatic in Python, because Python derives the reverse
table from the forward one. Both stay as written.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `pgwire` | 17,059 | 18,811 |
| after `backup` | 17,816 (+757) | 19,557 (+746) |

Rust: `backup/format.rs` 491, `backup/mod.rs` 102, `bin/toybackup.rs` 105, the rest in existing files (client
requests, server, session). The reconciliation added about 15 lines to Rust (`toybackup`) and about 10 to Python.

### Notes for the later extensions

* `matviews`: the MATVIEW record (kind 9) needs an arm in Rust's `Record` (`kind`, `write_payload`,
  `read_payload`, `identity`, `Display`, `Identity`, all forced) and in Python's `encode_record`, `decode_record`,
  `format_record` and `identities` (`case _: panic`, or the reader's `unknown record kind 9`), plus `ORDER`; in
  `records()` the views and materialized views are written together in the dependency order of EXT4 3.5. Restore
  applies the owner and SELECT checks of change 3 to it.
* `catalog`: the backup is not a system table; nothing to do.
* The README sections of EXT5_DOCS 9 are still not in either `README.md`.

---

## 8. System tables (`catalog`)

### Result

* Both workspaces pass the 7 scripts of `ext5_scripts/catalog/` (6 SQL, 1 cluster) byte-identically, plus all
  earlier scripts and unit tests: Rust `check.sh` 333/333 golden scripts, 789/789 unit tests (769 before), 0
  warnings; Python 333/333 golden scripts, 430/430 unit tests (414 before). All three copies of every script are
  identical.
* One script was wrong (change 1), and Python's installed copies of three scripts had been edited to match a
  Python deviation from the spec (change 2).
* Cross-runs: 9 probe scripts (8 SQL, 1 cluster), run through both runners with `UPDATE_GOLDENFILES=1` and the
  outputs compared. They covered:
  * name resolution: tables and views named like system tables (also created after a view over the system table),
    `TOYDB_TABLES` unquoted and quoted, a near-miss name, DROP and DROP VIEW [IF EXISTS] of system table names;
  * every non-query statement on a system table: INSERT, UPDATE, DELETE, DROP TABLE, IMPORT, EXPORT, SHOW
    STATISTICS, ANALYZE, GRANT, REVOKE, CREATE and DROP POLICY, COPY over pgwire, and EXPLAIN, DESCRIBE, ESTIMATE
    and EXECUTE of such statements;
  * plans: `WHERE FALSE` (`Nothing`), constant-true filters, hash and nested-loop joins of system tables with each
    other and with tables (key lookups on the table side only), outer joins, aggregates with HAVING, ORDER BY and
    LIMIT; the JSON forms of plans and of results; ESTIMATE of joins; DESCRIBE of queries and of every session
    table; LINT (unresolved columns, expression rules still applied) and FORMAT;
  * `toydb_columns` defaults of every type (`1e100`, `-0.0`, `NaN`, `-INFINITY`, quotes and backslashes, `''`),
    quoted table and column names, references; `toydb_statistics` of empty, all-NULL and infinite-valued columns;
  * views over system tables: their dependencies, `toydb_views` with quoted and keyword column names, EXPORT AS SQL
    and a backup/restore of views over system tables and over each other;
  * `toydb_audit` by superusers, by members of a superuser, through a view, in joins with an empty table, under
    EXPLAIN/DESCRIBE/ESTIMATE/PREPARE/EXECUTE, `WHERE FALSE` and `LIMIT 0`; the audit rows of failed reads;
  * `toydb_sessions` inside and outside transactions, `toydb_statements` and `toydb_prepared` per session,
    prepared statements over system tables executed before and after a catalog change, `AS OF SYSTEM TIME` and
    rolled-back catalog changes;
  * system tables over a pgwire connection; a two-node cluster (statistics, views, users, sessions, audit,
    statements, `pg_type` through both clients).

  The cases of each side's unit tests (Rust `system` test module: categories, keywords, schema, resolution, row
  widths, catalog, language; Python `test_system.py`: schema, resolution, categories, keywords, functions, types,
  `pg_type`, catalog, statistics, session tables) are covered by these probes. Two outputs differed (changes 2
  and 3); reading both sides found one more difference that no probe could show (change 4).

### Spec, script and documentation changes

1. **`sys_queries`, the `[plan]>` block** (script error). `[plan]>` prints the plan and then the result rows; the
   script expected only the plan of `SELECT n FROM wide WHERE table_name = 'more'` and lacked its row `4`. Both
   implementers corrected their installed copies the same way; the source script now has the row.
2. **`MATERIALIZED` and `REFRESH`** (Python deviation). Section 12.2 makes all nineteen keywords of 1.1 part of the
   tier-5 base, and `sys_language`, `sys_queries` and `sys_cluster` count 106 keywords with `REFRESH` a `statement`
   keyword (the materialized-view statements begin with it). Rust added both keywords in this step; Python had 104
   and had changed its installed copies of the three scripts to 104 (`reserved` 60, `statement` 25). Python now has
   both keywords (`Keyword.Materialized`, `Keyword.Refresh`, `Refresh` in the statement keywords; the lexer test
   counts 106), and the installed copies are the source scripts again. No existing script changes: neither word
   was used as an identifier.
3. **System tables in view dependencies** (spec gap, section 8). Rust kept the tier-4 rule as written (the
   dependencies are the names of the query's FROM clause); Python left system tables out at CREATE VIEW, because
   its EXPORT AS SQL and backup ordering (`ordered_views`) stopped with `StopIteration` at a dependency that is
   neither a table nor a view. The difference showed in `toydb_views.dependencies` (`'toydb_tables'` vs `''`) and in
   `DROP TABLE toydb_tables` after a view over the system table and a table of that name were created (Rust
   `table toydb_tables is used by view q`, Python dropped it and left the view reading the system table again).
   Section 8 now says that the dependencies are the names in the FROM clause, system tables included (as 9.1 says
   of materialized views: "the names in the query's FROM clause, as for a view"), so the stored definition doesn't
   depend on what the catalog held when the view was created, and that EXPORT AS SQL and backups order a view after
   the views it depends on, ignoring its other dependencies. Python changed: `views.create_view` is the tier-4 code
   again, and `export.ordered_views` (also used by backups) takes the next view none of whose dependencies is a
   remaining view, as Rust's `export::view_order` does; its `tables` parameter is gone. The Python unit test
   `test_system_table_dependencies` now expects `['a', 'toydb_tables']`.
4. **Two rules both sides already shared** (spec gaps, made explicit; no code changed). The superuser check of
   `toydb_audit` is made when the `SystemTable` node is executed: EXPLAIN, DESCRIBE, ESTIMATE and PREPARE don't
   make it, and neither does a query whose plan no longer has the node (`WHERE FALSE` → `Nothing`, no rows, no
   error), while a join with an empty table still does. `toydb_functions` is ordered by name, then number of
   arguments (both sort the list).
5. **Documentation.** The module doc of `sql/execution/system` and the four item docs match EXT5_DOCS 7 word for
   word on both sides (checked mechanically), as do the `SystemTable` node doc and the `All keywords.` / `All data
   types.` list docs (EXT5_DOCS 8, 10). Changes 3 and 4 decide nothing for a construct a task adds (the orders are
   computed by sorting), so EXT5_DOCS and the module docs are unchanged. The rules that do decide a task's handling
   (every keyword listed; the category order and its five classes, with the operator levels; one functions row per
   function and number of arguments; one types row per data type, with its spellings, PostgreSQL type and backup
   tag) are all in the module doc.

### Code changes (review)

* **Python `sql/parser/lexer.py` and `parser.py`: one keyword→type mapping.** Rust made the parser's data type
  keywords a method `Keyword::datatype()` (doc `Returns the data type that the keyword names in a column
  definition, if any.`), used by `parse_datatype` and by `system` for the `type` category and the spellings.
  Python kept the parser's match and added a second table, `TYPE_KEYWORDS` in `system.py`. That made the date
  task's `type` category and spellings a separate silent site in Python only (the parser would accept `DATE` while
  `toydb_keywords` said `reserved` and `toydb_types` had no spellings). Python now has `Keyword.datatype()` with the
  same doc and the same match (DataType imported in the method: the types package imports the lexer),
  `Parser.parse_datatype` uses it, and `system.py` derives the category and spellings from it.
  `TYPE_KEYWORDS` is gone.
* **Python `sql/execution/views.py`, `export.py`, `backup/__init__.py`**: change 3.
* **Python `system.py`**: the comment on the unused primary key now says what Rust's says.
* Reviewed and kept as they are:
  * Rust's private `SystemTable` enum with `ALL`, `from_name`, `name`, and exhaustive `columns()` and `rows()`
    matches; Python's `TABLES` dict of columns and a `match name` in `rows()` ending in `case _: panic`. Both are
    what a careful engineer writes in each language.
  * `keyword_category`: Rust a match with the statement keywords listed, a `datatype()` guard for `type`, the
    literal and operator keywords listed and `_ => "reserved"`; Python three frozensets and `datatype()` in an
    if-chain with `reserved` as the fallback. Neither is exhaustive: the category has a genuine default.
  * `FUNCTIONS`: a const slice in Rust, a list in Python (the planner matches function names in code; nothing
    enumerates them).
  * `toydb_keywords` from `Keyword::ALL` (Rust: Keyword has no iteration) and from `Keyword` (Python: enums
    iterate); `toydb_types` from `DataType::ALL` and `DataType`, ordered by the backup tag (`backup::format::
    type_tag`, an exhaustive match; Python's `TYPE_TAGS` dict), with the pgwire type (`pgwire::types::of_datatype`,
    exhaustive; Python `pg_type`, `case _: return TEXT`); `pg_type` from the pgwire type lists.
  * The session tables reuse the SHOW results in both (Rust `SessionList::result`, `AuditLog::result`,
    `PreparedStatements::show`, `Digests::to_result`; Python the same lists' `rows()`), `toydb_grants` reuses
    `show_grants`; the superuser check of `toydb_audit` uses the user of the executor in Rust and the session's
    `check_superuser` in Python (the same user).
  * FROM resolution in the planner (table, view, then system table) and the exclusion of system tables from
    accesses (`privileges`) in both; LINT skips them in Rust because `describe_table` resolves tables and views only
    (DESCRIBE of a name goes through `describe_name`), and in Python with an `is_system_table` test because its
    `describe_table` also describes system tables. Same behaviour.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

As the design notes expected: Rust lists keywords, data types and functions as data (`Keyword::ALL`,
`DataType::ALL`, `FUNCTIONS`) and categorizes keywords with a wildcard default, so no catalog site is forced by the
compiler; Python iterates its enums, so the keyword and type rows of a new keyword or data type are automatic, and
its lists of statement, literal and operator keywords and of functions are as silent as Rust's. Both derive the
`type` category and the spellings from the parser's keyword→type method (S2/S4 spellings automatic in both, once
the task extends that method). The design notes' S4 row (`spellings forced if written as a match over DataType`)
doesn't apply: neither side writes one.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `backup` | 17,816 | 19,557 |
| after `catalog` | 18,483 (+667) | 19,974 (+417) |

Rust: `sql/execution/system.rs` 455, the rest in existing files (`Keyword::ALL` and `Keyword::datatype`,
`DataType::ALL`, the `SystemTable` node in the plan, planner, optimizer, describe, estimate, executor and JSON,
session wiring). The reconciliation changed about 40 lines of Python application code (net about −5) and none of Rust.

### Notes for the later extensions

* `matviews`: FROM resolves a materialized view after views and before system tables, so `is_system_table` (both)
  must also check that no materialized view has the name, and `describe_name`/`describe_table` likewise.
  `toydb_matviews` needs a `SystemTable` variant in Rust (`name`, `columns` and `rows` are forced, `ALL` is not) and
  a `TABLES` entry plus a `case` in `rows()` in Python (`case _: panic` otherwise); its `dependencies` are the
  FROM names as for views (change 3), and `export.view_order`/`ordered_views` must merge materialized views with
  the views. `MATERIALIZED` and `REFRESH` are already keywords, `REFRESH` already a `statement` keyword.
* `profile`: a `SystemTable` node is counted like any node.
* In a cluster, each client connects to a random node and each node keeps its own sessions and audit log, so
  cluster scripts (and hidden ones) shouldn't print session numbers or the audit log of more than one client.
* The README sections of EXT5_DOCS 9 are still not in either `README.md`.

---

## 9. Materialized views (`matviews`)

### Result

* Both workspaces pass the 7 scripts of `ext5_scripts/matviews/` (6 SQL, 1 cluster) byte-identically, plus all
  earlier scripts and unit tests: Rust `check.sh` 340/340 golden scripts, 803/803 unit tests (789 before), 0
  warnings; Python 340/340 golden scripts, 456/456 unit tests (430 before). All three copies of every script are
  identical.
* Two scripts were wrong (changes 1–3); both implementers had corrected their installed copies, and in one place
  differently.
* Cross-runs: 12 probe scripts (11 SQL, 1 cluster), run through both runners with `UPDATE_GOLDENFILES=1` and the
  outputs compared. They covered:
  * parsing and names: every malformed form of the three statements (missing `VIEW`, `IF` without `EXISTS`,
    `IF NOT EXISTS`, empty and trailing-comma column lists, a parenthesized query, a trailing `;`), quoted and
    upper-case names, keyword names, DROP/REFRESH of tables, views, system tables and missing names, `DROP
    MATERIALIZED VIEW IF EXISTS` of a table, DROP TABLE/VIEW IF EXISTS of a materialized view;
  * definitions: `SELECT *`, column lists, duplicate and unnamed columns, self-reference, constant queries with
    every type and NULL, empty results, over views, over other materialized views, over system tables
    (`toydb_tables`, `toydb_sessions`, `toydb_prepared`), and named like a system table (`toydb_users`);
  * stored rows: 300 rows in `ORDER BY ... DESC` order (positions beyond one byte, LIMIT/OFFSET across them),
    REFRESH to fewer rows and to none, NULL and float values;
  * plans: filters, constant-false and constant-true filters, inner, outer, hash, nested-loop and self joins,
    aggregates, ORDER BY with LIMIT, `[opt]`, views over materialized views; ESTIMATE before and after ANALYZE;
    DESCRIBE of the name and of queries; the JSON plan;
  * transactions: read-only transactions and the order of each statement's checks against `read-only
    transaction`, version allocation of failing statements, AS OF SYSTEM TIME, drop and re-create in a
    rolled-back transaction, the order of DROP TABLE's checks (foreign keys, views, materialized views);
  * storage: the `[ops]` writes and `dump` of CREATE, REFRESH (with and without rows), DROP and DROP IF EXISTS,
    with owners and grants removed on DROP;
  * privileges: owners and members of owner groups refreshing and dropping, SELECT through a granted view only,
    reading another user's materialized view, revoking SELECT on a materialized view another one reads, DROP
    USER of an owner, GRANT/REVOKE of other privileges, policies of the refreshing user, DESCRIBE/EXPLAIN/
    ESTIMATE/ANALYZE/DELETE by a user without privileges, the audit log of all of these;
  * the other extensions: EXPORT AS SQL with views and materialized views interleaved by dependencies,
    `toydb_matviews`, `toydb_views` and `toydb_columns`, FORMAT, LINT, digests and SHOW STATEMENTS, prepared
    statements before and after REFRESH and their "not supported" forms, the non-query statements on a
    materialized view, backups (listing, hex, diff, verify, restore with owners and grants, a stale view), the
    PostgreSQL protocol (simple and extended query, Parse of REFRESH, COPY);
  * a two-node cluster: replication of definitions and rows, REFRESH in a transaction seen by another node after
    COMMIT, DESCRIBE, ESTIMATE, EXPORT, backup and restore across nodes, `status` key counts and sizes.

  The cases of each side's unit tests (Rust `matviews` tests: definition, errors, refresh, read, drop and
  dependencies; Python `test_matviews.py`: definition, storage, errors, namespace, refresh, read-only, drop,
  dependencies, user, and the planner, describe, raft, local and backup tests) are covered by these probes. Two
  outputs differed (changes 4 and 6); reading both sides found three more differences that no golden script
  shows (changes 5 and 7 and the documentation in "Code changes").

### Spec, script and documentation changes

1. **`mv_basics`, the column `key`** (script error). `KEY` is a keyword (`PRIMARY KEY`), so `CREATE MATERIALIZED
   VIEW m2 (key, n) AS ...` fails with `expected identifier, got KEY`. Both implementers quoted it (`("key", n)`,
   `x."key"`); the source script now has that form. Its outputs (`m2.key, m2.n`) are unchanged.
2. **`mv_extensions`, `EXPLAIN (ANALYZE)`** (script error). The script used the profile extension, which is built
   after this one. Rust had dropped the line and its two output lines, Python had replaced it with `ESTIMATE
   SELECT * FROM mv WHERE w > 50` (`'Filter: mv.w > 50', 1`, `'└─ MaterializedView: mv', 2`). The source script
   now has Python's form, which still checks a filter over the node; Rust's copy is the source script again.
3. **`mv_extensions`, the backup listing** (script error). The backup has 8 records (TABLE, 4 ROWs, VIEW, MATVIEW,
   VIEW), not 7: `end 8 records, checksum 121d1eff` (both had 8 with this checksum). The trailing empty line at the
   end of the script, which no output has, was removed (both had removed it).
4. **Dump names of the keys** (spec gap, 11.2). Rust's `dump` and `[ops]` showed `sql:MaterializedView(m)` and
   `sql:MaterializedViewRow(m, 0)`, Python's `sql:MatView(m)` and `sql:MatViewRow(m, 0)`; keys, values, raw bytes
   and Raft command texts were otherwise identical. Section 11.2 now gives the keys' names (the catalog keys'
   names, as for the other keys), their values, the Raft write commands, and the row positions (CREATE stores the
   rows from position 0; REFRESH deletes every stored row, then stores the new ones from position 0), which both
   already did. Python changed: `Key.MaterializedView`, `Key.MaterializedViewRow`, `KeyPrefix.MaterializedView`,
   `KeyPrefix.MaterializedViewRow` (classes `KeyMaterializedView`, ...) replace the `MatView` names, whose
   docstrings named Rust variants that don't exist (`Key::MatView`); `encoding/format.py` and the
   `test_local.py` expectations follow.
5. **toysql's messages** (spec gap, 11.2). Rust printed `Created materialized view m with 2 rows` and `Refreshed
   materialized view m with 2 rows`, Python the same without the count. Section 11.2 now has Rust's form (the
   results carry the count, as `Inserted 2 rows` shows its count) and `Dropped materialized view m` /
   `Materialized view m does not exist`, which both had. Python's `toysql.py` changed. No script runs `toysql`.
6. **A restore executes the query in the restoring session** (Rust deviation, spec gap in 7.4). Rust's restore
   executed a MATVIEW record's query without the session's state, so restoring a materialized view over
   `toydb_prepared` (or `toydb_sessions`, `toydb_statements`, ...) failed with `invalid data: system table
   toydb_prepared requires a session`; Python executes it in the restoring session, as the statement would be.
   Section 7.4 now says that the query is executed in the restoring session and that system tables in it show
   that session's state. Rust changed: `backup::restore` takes the session state (`Option<&SessionState>`, `None`
   in the unit tests) and `Session::restore` passes its own. `mv_extensions` has a new final block that restores a
   materialized view over `toydb_prepared` with one prepared statement (`0`, then `1`).
7. **The first materialized view by name** (documentation gap). Section 9.3 names the first dependent materialized
   view by name; the module doc of `sql/execution/matviews` didn't say which one a definition change names. EXT5_DOCS
   7a.2 and both module docs now say `table <t> is used by materialized view <m>` "(the first such materialized
   view by name)". Both implementations already took the first by name (Rust the catalog's key order, Python a
   sort); no code changed.
8. **Documentation.** The module docs of `sql/types/matview` and `sql/execution/matviews`, the four item docs of
   7a and the section-10 texts (three AST statements, the plan node, six catalog methods, two keys) match
   EXT5_DOCS word for word on both sides (checked mechanically; Python's key docstrings carry the port's usual
   `This is Key::... in Rust` suffix, now naming the right variants). The rules a task needs here are in the
   module doc: the definition-change rule with its message, which materialized view it names (change 7) and its
   place among the checks, and that a statement that reads a materialized view reads the stored rows.

### Code changes (review)

* **Python documentation parity.** Five docstrings differed from Rust's:
  * `matviews.drop_matview` stated the dependency rule ("unless a view or another materialized view depends on
    it"), which Rust's doc doesn't. It now has Rust's text, `Drops a materialized view. Returns true if it
    existed.` (that of the catalog method).
  * `views.drop_view`, `export.export_database`, `describe.describe_table` and `Table.validate_create` kept their
    tier-4/5 texts although the functions now also handle materialized views, while Rust had updated them. They
    now have Rust's texts ("unless another view or a materialized view depends on it", "The views and
    materialized views follow the tables, each after the views and materialized views it depends on", "a table,
    view, materialized view or system table", "no table, view or materialized view may have its name").
* **Python `encoding/format.py`, `sql/engine/local.py`, `bin/toysql.py`**: changes 4 and 5.
* **Rust `backup/mod.rs`, `sql/execution/session.rs`**: change 6.
* **Rust `sql/engine/local.rs`**: the catalog's `create_view` now also rejects the name of a materialized view, as
  Python's does and as `Table::validate_create` does in both (the namespace checks of a definition live in the
  catalog as well as in the statements; `views::define_view` checks first, so no output changes).
* **Rust `sql/execution/matviews.rs`**: the explicit read-only check of REFRESH has Python's comment ("Replacing no
  rows with no rows writes nothing, so check explicitly."), so that neither side explains it alone.
* Reviewed and kept as they are:
  * The plan node: Rust's `Node::MaterializedView` carries the column names and the described types of the
    stored query (`types`, computed by the planner with `describe::describe`), Python's carries the planned query
    (`query: Node`), which `describe_column` follows and the transforms treat as no input. Both plan the stored
    query whenever a statement reads the materialized view, so both fail alike when it no longer plans, and both
    describe it with the tier-4 describe code. Each is what a careful engineer writes with the language's plan
    representation (Rust's `describe` works on whole plans; Python's node functions are already recursive).
  * The merged order of views and materialized views for EXPORT AS SQL and backups: Rust an enum
    `ViewDefinition { View, Materialized }` with `name`, `dependencies` and `Display`; Python a list of `View |
    MaterializedView`, which share the attribute names and `__str__`.
  * The dependency checks: Rust `check_table_dependencies` and `check_view_dependencies` over a private
    `first_dependent`; Python one `check_dependencies(catalog, kind, name)` and `check_table_dependencies`.
    Python's `views.drop_view` imports `matviews` inside the function (the modules import each other), a common
    Python idiom with a comment saying why.
  * Rust's `privileges::is_object` (table, view or materialized view) against Python's inline `get_table(...) is
    None and get_view(...) is None and get_matview(...) is None` in `privileges`, `users` and `system`, as the port
    had written the view checks.
  * Names: Rust `create_materialized_view`, `Write::CreateMaterializedView`, ...; Python `create_matview`,
    `Write.CreateMatView`, `Record.MatView` (the record kind is `MATVIEW`). Only the dump names are visible, and
    those are now the same.
  * Exhaustive Rust node functions (columns, labels, transform, display, JSON, describe, estimate, execution) and
    Python's matches ending in `case _: panic`; the statement results, JSON, pgwire tags, "not supported" keywords,
    accesses, audit names and LINT as for the other new statements.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

As the design notes planned: a definition key per materialized view and row keys under a prefix of their own,
written only for materialized views; `check_table_dependencies` is called by the catalog's `drop_table` (right after
the views' check, in both), so an ALTER can call it; the `MaterializedView` node is in every exhaustive node
function in Rust and in every node match in Python. No construct a task adds reaches an exhaustive match of this
layer: the only new rule a task meets here (M1, alter) is a rejection with no code at base.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `catalog` | 18,483 | 19,974 |
| after `matviews` | 19,127 (+644) | 20,639 (+665); 25,565 with docstrings |

Rust: `sql/types/matview.rs` 20, `sql/execution/matviews.rs` 85, the rest in existing files (parser, AST, digest,
FORMAT, catalog methods, local keys and Raft commands with their formats, planner and node functions, prepared
statements, session, privileges, audit, JSON, LINT, EXPORT, backup records, `toydb_matviews`, pgwire tags,
toysql). Python: `matview.py` 30, `matviews.py` 64. The reconciliation added about 15 lines of Rust application
code and changed about 40 lines of Python (net about +5).

### Notes for the later extensions

* `profile`: change 2 took `EXPLAIN (ANALYZE)` out of `mv_extensions`; the profile scripts don't read a
  materialized view. Its reconciliation should check `EXPLAIN (ANALYZE) SELECT * FROM mv WHERE w > 50` as the
  script had it (`'Filter: mv.w > 50', 1, 1`, `'└─ MaterializedView: mv', 2, 2`) and that `EXPLAIN (ANALYZE)` of
  CREATE, REFRESH and DROP MATERIALIZED VIEW fails as `EXPLAIN` does (`... is not supported for REFRESH`).
* REFRESH checks only the `refresh` access of the materialized view: its query reads with the refreshing user's
  policies but without a privilege check of the tables it reads (section 1.3 gives REFRESH no `read` accesses).
  Both do this; a hidden script shouldn't expect otherwise.
* The README sections of EXT5_DOCS 9 are still not in either `README.md`.

---

## 10. Query profiles (`profile`)

### Result

* Both workspaces pass the 6 scripts of `ext5_scripts/profile/` (5 SQL, 1 cluster) byte-identically, unchanged,
  plus all earlier scripts and unit tests: Rust `check.sh` 346/346 golden scripts, 835/835 unit tests (803 before),
  0 warnings; Python 346/346 golden scripts, 469/469 unit tests (456 before). All three copies of every script are
  identical.
* None of the scripts' expected outputs contradicted the spec; no script was changed.
* Cross-runs: 8 probe scripts (7 SQL, 1 cluster), run through both runners with `UPDATE_GOLDENFILES=1` and the
  outputs compared. They covered:
  * parsing: lower case and spaced `( analyze )`, a trailing `;`, `EXPLAIN ANALYZE` without parentheses (the
    ANALYZE statement: `unexpected token SELECT`, resp. `EXPLAIN is not supported for ANALYZE`), unclosed and
    doubled parentheses, `(ANALYZE, VERBOSE)`, a quoted `("analyze")`, `EXPLAIN EXPLAIN (ANALYZE)` (`cannot nest`),
    `EXPLAIN (ANALYZE) EXPLAIN (ANALYZE)`, a second statement after the first;
  * "not supported": every unplanned statement of tiers 1–5 (also COMMIT, ROLLBACK, BEGIN READ ONLY, the views,
    DESCRIBE, ESTIMATE, FORMAT, LINT, PREPARE, DEALLOCATE, the SHOW statements, ANALYZE, EXPORT, IMPORT, the users,
    policies and materialized view statements), and ESTIMATE/DESCRIBE/PREPARE of an EXPLAIN (ANALYZE);
  * FORMAT, digests and LINT of EXPLAIN (ANALYZE) over EXPLAIN, INSERT and EXECUTE; the JSON of FORMAT;
  * every plan node: LIMIT 0, OFFSET past the end, Filter over KeyLookup, HAVING, ORDER BY over Aggregate,
    aggregates over an empty join, empty scans and lookups, three-table hash and nested-loop joins, LEFT/RIGHT joins
    with and without an equality, a self join, pushed-down filters, Remap, constant and constant-false queries,
    views over views, a materialized view (also stale after an INSERT, joined, after ANALYZE), and the system tables
    `toydb_tables`, `toydb_columns`, `toydb_keywords`, `toydb_statements`, `toydb_audit` (the current statement is
    in neither); `[header]` and `[json]` forms;
  * writes: INSERT with a column list and defaults, UPDATE of the primary key, writes of no rows, CHECK and primary
    key violations (nothing written), the JSON results of INSERT, CREATE TABLE and DROP TABLE, `DROP TABLE IF EXISTS`
    of a missing table (`'DropTable: nosuch', 0, 0`), `[ops]` of CREATE TABLE with a CHECK and of a DELETE (the same
    writes as without EXPLAIN (ANALYZE)), SHOW CHANGES;
  * transactions: writes and CREATE TABLE in a transaction undone by ROLLBACK, a `BEGIN READ ONLY` transaction (DDL
    and writes fail with `read-only transaction`, a write of no rows succeeds as without EXPLAIN), `AS OF SYSTEM
    TIME`;
  * prepared statements: EXECUTE of a query, an INSERT and a CREATE TABLE (twice: `table pc already exists`), with
    missing, mistyped and parameter arguments; SHOW PREPARED (not counted) and SHOW STATEMENTS (calls, errors and
    the result's rows); SHOW AUDIT of all of these;
  * users: a policy user's reads, updates and inserts (WITH CHECK violations), a table created through EXPLAIN
    (ANALYZE) by a non-admin user (its owner, SHOW GRANTS), missing privileges and ownership, a granted view;
  * the PostgreSQL protocol: simple queries (RowDescription, `SELECT <n>`, errors), Parse/Describe of EXPLAIN
    (ANALYZE) (`DESCRIBE is not supported for EXPLAIN`) and with a parameter (`PREPARE is not supported for
    EXPLAIN`);
  * a two-node cluster: writes, CREATE and DROP TABLE through EXPLAIN (ANALYZE) seen by the other node, a read-only
    transaction;
  * the cases of each side's unit tests (Rust `profile` tests: every node kind, writes, definitions, views, run to
    completion; Python `test_profile.py`: selects, run to completion, joins, writes, definitions, result rows), as
    one script with each side's tables;
  * the note of the `matviews` section: `mv_extensions` with `EXPLAIN (ANALYZE) SELECT * FROM mv WHERE w > 50` gives
    `'Filter: mv.w > 50', 1, 1` and `'└─ MaterializedView: mv', 2, 2` on both sides.

  No output differed. Reading both sides found one difference no output shows (change 2) and two places where the
  Rust code didn't follow the design (change 1) or the two sides documented differently (change 3).

### Spec, script and documentation changes

None. `EXT5_SPEC.md` 10, `EXT5_DOCS.md` 7d and the scripts are unchanged. The module doc and the item doc of
`profile` match EXT5_DOCS word for word on both sides (checked mechanically), as does the AST doc of section 10.
They state every rule a construct added later needs here: each node is run to completion and its rows counted (also
a node added later), a write's statement line has its count, and a statement line without one (also of a plan added
later) has 0, in display order.

### Code changes (review)

1. **Rust `profile::profile`, the statement line** (design deviation). The match over `ExecutionResult` was
   exhaustive (`CreateTable { .. } | DropTable { .. } => Some(0)`). The documented rule has a genuine default ("a
   statement line without one (also of a plan added later) has 0"), and EXT5_DESIGN_NOTES §3 lists this match
   among the wildcards (`Insert/Update/Delete { count } => count, _ => 0`), as Python's `case _:` already was. It is
   now `Select { .. } => None`, the three writes `=> Some(*count)`, `_ => Some(0)`. With the exhaustive match, the
   alter task's `ExecutionResult::AlterTable` would have been a compile error here; it is now automatic in both
   (R1 below).
2. **Python session, the owner of a table created through EXPLAIN (ANALYZE)** (Python deviation, no visible
   difference today). Python decided it from the plan (`isinstance(plan, Plan.CreateTable)`), while its EXECUTE and
   generic paths, and Rust's shared `set_creator`, decide it from the execution result. So a change to what CREATE
   TABLE returns (the release task's `IF NOT EXISTS`, site U5) would have reached the two other paths but not this
   one. `profile.profile` and `profile.profile_rows` now return the execution result with the counts (resp. the
   result rows), as Rust's `profile` returns `(ExecutionResult, Vec<u64>)`, and the session checks
   `isinstance(result, ExecutionResult.CreateTable)`. `test_profile.py` follows (same 12 tests; `test_profile_rows`
   also checks the result).
3. **Comment and doc parity.** The executor's `execute_node` ("Executes a query plan node, returning a row
   iterator. If profiling, runs the node to completion and counts its rows.") and `node_rows` ("Recursively
   executes a query plan node, returning a row iterator.") have the same docs on both sides (Rust had a shorter
   `execute_node` doc, Python had the two summaries swapped), as do the profile field ("The number of rows of every
   executed node, in display order, if profiling.") and the EXPLAIN (ANALYZE) arm's comment in the session. The code
   comments "Reserve the node's line before its inputs add theirs." (`execute_node`) and "A query's plan display has
   no statement line." (the statement-line match) were each on one side only; both sides now have both.
* Reviewed and kept as they are:
  * Counting: both wrap the node match in `execute_node` (materialize, count, iterate), reserving the node's line
    before its inputs execute, so the counts are in display pre-order; the old match is `node_rows`. No profile code
    walks node variants.
  * Rust `Executor::profiling` / `into_profile` against Python's `profiling=True` argument and `profile` attribute;
    Rust `profile::result` (rows zipped with `izip!`, estimates rounded as `estimate::result` rounds them; `round()`
    and Python's `round_half_up` agree on non-negative estimates) against Python's reuse of `estimate_rows`. Each is
    natural with the language's plan and result types.
  * The session arm: the planned statement as EXPLAIN finds it (`planned_statement`, EXECUTE bound and not counted),
    a read-only implicit transaction only for SELECT, as the generic path; the privilege check of the bound statement
    (Rust `self.check(&statement)`, Python `with_checked_txn` with the EXPLAIN statement, which `privileges.check`
    resolves, as for EXPLAIN); the result rows count for SHOW STATEMENTS.
  * The parser (both: after EXPLAIN and the nesting check, an optional `( ANALYZE )` with `expect`), digests, FORMAT,
    LINT, accesses, audit names and classes, pgwire tags (`SELECT <n>` from the rows result) as built by the earlier
    extensions.

### Design choices recorded (EXT5_DESIGN_NOTES §3)

As planned: counting in the executor's `execute_node` (generic wrapper), lines in display pre-order, so a node added
later is counted automatically if its arm executes its inputs with `execute_node`, as every existing arm does; the
statement line by a match with a wildcard default in both languages (change 1). No construct a task adds reaches an
exhaustive match of this layer.

### Line counts (application code, counted as in `tiers/t4/LAYOUT.md`)

| | Rust | Python |
|---|---|---|
| after `matviews` | 19,127 | 20,639 (25,565 with docstrings) |
| after `profile` | 19,233 (+106) | 20,709 (+70); 25,657 with docstrings (+92) |

Rust: `sql/execution/profile.rs` 42, the rest in the executor (profiling mode, `node_rows`), the session arm, the
parser and the digest/FORMAT/LINT/audit arms. Python: `profile.py` 34. The reconciliation changed no Rust line
count and added 1 Python line.

**The Rust application code is 19,233 lines, 767 below the 20,000 target of EXT5_SPEC 12.14.** The design notes
budgeted 310 lines for `profile` (and 8,000–8,500 for the nine extensions); the generic counting wrapper needs 106,
and the nine extensions add 6,735 lines in all. Nothing was padded to close the gap.

### Notes for the later steps

* All nine extensions are built. Still open for the tier-5 base: the README sections of EXT5_DOCS 9 in both
  `README.md` files, and the module table of a tier-5 `LAYOUT.md` with the paths of EXT5_DOCS 0.
* A hidden script's EXPLAIN (ANALYZE) of a new node or plan also shows its ESTIMATE column, which is the tier-4
  ESTIMATE site (`Estimator` in both), not this layer's.

---

## 11. Documentation parity across all extensions, README, workspace finish

### Starting state

After the nine per-extension reconciliations, every tier-5 module doc and every item doc listed in EXT5_DOCS 1-7d
matched EXT5_DOCS word for word on both sides, and the tier-3 and tier-4 extension modules kept the texts of
EXT4_AMENDMENTS 9 (with the tier-5 rules each extension added, identically on both sides). Neither README had the
tier-5 section.

### Method

Every doc comment and docstring (Rust `//!` and `///` blocks, Python module, class, function and attribute
docstrings) and every code comment (`//`, `#`) of the 38 Rust and 37 Python extension modules of tiers 3, 4 and 5,
plus every one added since tier 4 to an existing module, was extracted mechanically, normalized for line breaks and
compared paragraph by paragraph with the other language's (anywhere in its tree). For the texts that had no
identical counterpart, the closest text of the other language was paired up (difflib) and every pair, and every
unpaired text, whose text is new in tier 5 was read side by side (the tier-3 and tier-4 ones, unchanged since tier
4, were decided in EXT4_AMENDMENTS 9). In addition, mechanically:

* every module doc is the same text in both (modulo the language-specific remarks accepted in EXT4_AMENDMENTS 9:
  `encoding::json` vs `toydb.encoding.json`, `serde_json` vs the `json` module, Python's note on the `csv` module,
  and Python's one digest module standing for Rust's two);
* every blockquote of EXT5_DOCS 1-7d and every item text of EXT5_DOCS 1-8 and 10 occurs in both trees, except the
  Rust-only `encoding/md5` doc and the `All keywords.` / `All data types.` lists, which only Rust has (Python's
  enums iterate);
* the README section of EXT5_DOCS 9 is in both READMEs word for word.

Nearly all remaining differences are helper docs of items that exist in one language only (Rust's `Body`
decoder methods, its clap subcommand docs, Python's attribute docstrings for result columns and `bincode` encodings,
the "Use it as `Record.User`" naming notes, `Raises ...` against `Returns None`), or one-line summaries of the same
item in the language's own terms ("Encodes the message." on a Rust `impl BackendMessage` against "Encodes a backend
message." on Python's module-level function). They state no rule beyond the module docs and are kept. Changed
(comments and docstrings only, no code):

### Changes

1. **EXT5_DOCS 6.1 restore.** Both said "Restores a backup into the database, in the transaction, for the session
   if any."; now the EXT5_DOCS text word for word on both: "Restores a backup into the database, in the
   transaction." (Rust `backup/mod.rs`, Python `backup/__init__.py`).
2. **`toysql` module doc.** Python's "With --pg, it connects to the node's PostgreSQL port (default 9605) instead."
   ← Rust's "... (default 9605) and uses the PostgreSQL protocol." (`bin/toysql.py`).
3. **Client library.** Python `Client.backup` "Creates a backup, as of a version if given." ← Rust's "Creates a
   backup of the database, as of a version if given." (`client.py`).
4. **pgwire messages.** Rust's Parse/Bind/Describe/Close docs ← Python's: "Prepares a statement.", "Binds parameter
   values to a prepared statement, creating a portal.", "Describes a prepared statement or a portal.", "Closes a
   prepared statement or a portal." (`pgwire/message.rs`), and the connection's handlers likewise ("Binds parameter
   values to a prepared statement, creating a portal (Bind).", "Describes a prepared statement or a portal
   (Describe)."). Rust's "A message body being decoded, item by item." → "A message body being decoded.". Python's
   CancelRequest "Asks to cancel a query of another connection." ← Rust's "... the query ...".
5. **pgwire connection and client.** Rust's connection fields "The statements prepared by Parse, by name ('' for
   the unnamed one)." / "The portals created by Bind, by name (...)" ← Python's "The prepared statements, by name
   (...)" / "The portals, by name (...)". Rust's `send_description` "Sends the description of a statement's result
   columns (Describe)." ← Python's "Sends the RowDescription of a statement's result columns, or NoData if it has
   none." (both send NoData for a statement without result columns). Python's "Receives the data of COPY FROM
   STDIN, up to CopyDone." and "Receives messages up to ReadyForQuery." ← Rust's "until"; Python's `terminate`
   "Terminates the connection, and waits ..." ← Rust's "Closes the connection with Terminate, and waits for the
   server to close it.".
6. **Backup records.** Rust's Grant record "The privileges granted on a table or view to a user." ← Python's "The
   privileges granted to a user on a table or view." (the order of the EXT5_DOCS 10 catalog text).
7. **Privileges and users.** Python's `Access` "An access of a statement: a table or view name and the access
   kind." ← Rust's "An access of a statement: a table or view, by name, and its kind."; Rust's `is_superuser`
   "Returns true if the user is a superuser." ← Python's "Returns true if a user exists and is a superuser." (both
   do exactly that); Rust's `users::objects` gains Python's ", sorted." (both sort); Python's `revoke_membership`
   gains Rust's ", if it is a member." (neither errors otherwise); `check_grant` is one text in both: "Checks a GRANT
   or REVOKE of privileges on a table or view, and returns the privileges the user holds on it." (Rust said "on an
   object to or from a user, and returns the privileges the user has been granted on it", Python "..., returning
   ...").
8. **Session and prepared statements.** Python's `login_authenticated` "Logs in as a user whose login the caller has
   checked." ← Rust's "Logs in as a user that the caller has authenticated."; Python's `RecordingCatalog` "records
   the table and view definitions looked up through it" ← Rust's "records the table, view and materialized view
   definitions looked up in it" (Python's records materialized views too, as its `Definitions` do); Python's
   materialized view query execution "Plans and executes a materialized view's query, ..." ← Rust's "... stored
   query, ...".
9. **Code comments.** Rust's session comments "SHOW AUDIT: lists the engine's audit log." / "SHOW SESSIONS: lists the
   engine's open sessions." ← Python's "the server's audit log" / "the server's sessions" (the EXT5_DOCS 10 AST
   texts); Rust's "GRANT: grants privileges, or ..." / "REVOKE: revokes privileges, or ..." ← Python's "privileges
   on a table or view". Python's estimator comments "System tables have no input." and "Materialized views have the
   rows they store." ← Rust's "System tables have no statistics." and "... the number of rows they store.". Python's
   LINT comments "Defaults and CHECK conditions, in canonical text order." (CREATE TABLE) and "The USING and WITH
   CHECK conditions." (CREATE POLICY) were Python-only; Rust's arms have them now. Rust's server comment "The SQL
   and PostgreSQL connections share the SQL engine, and with it the audit log and the session list." was Rust-only;
   Python's has it now.

Reviewed and kept: the Rust-only session comments that restate module-doc rules (statements that fail to parse,
SHOW STATEMENTS and SHOW AUDIT aren't recorded; EXECUTE has the accesses of the statement it executes; every
statement is checked before it does anything else, EXPLAIN/DESCRIBE/ESTIMATE/EXECUTE check the statement they plan)
are rules of the `audit`, `digests` and `privileges` module docs, which both sides carry, and Python states the same
in its docstrings and comments (`execute_digested`, "SHOW AUDIT isn't recorded", "an EXECUTE that can't be bound",
`with_checked_txn`); "A superuser has every privilege." (Rust) is in the `privileges` module doc; the planner
comments on CHECK conditions stored as written (both sides, worded for each planner); Python's "Imported here,
since ..." comments (import cycles) and Rust's ownership remarks ("Consumes the server.", "consuming it", "fields
drop in order") are about the language.

### README

Both `README.md` files: EXT5_DOCS 9 word for word after the tier-4 section (the tier-3, tier-4 and tier-5 sections
are byte-identical between the languages); the layout block lists the `ext5/` script directories next to `ext4/`,
the `pgwire/` and `backup/` modules, and `toybackup` among the binaries; the runner table lists `ext5/`. Also, in
both: the module overview's server bullet says it serves SQL sessions "in toyDB's own protocol and in the
PostgreSQL protocol", the binaries bullet lists `toybackup` ("creates, restores, lists, verifies and compares
backups"), and the end-to-end section names the runner's tier-5 commands (`login USER [password=P]`, `pg ...`,
`backup NAME`, `restore NAME`, `backup-*`) and that PostgreSQL test ports come from a higher base (the two test
clusters use different bases, 26000 and 29600, so the README gives neither). Rust's "Running" adds the cluster's
PostgreSQL ports (9801-9805, from `cluster/*/toydb.yaml`). The remaining differences are language-specific paths,
commands and implementation notes, as at tier 4.

### Workspace finish

`grade.py` is tier 4's with the docstring adapted (tier 5, `ext5/`); `LAYOUT.md` written. `check.sh` (both), the
task directories and `Cargo.{toml,lock}` are identical to tier 4's; the Python runner registry gained the two
`ext5` entries in the extension steps. All 342 golden script files are byte-identical in both workspaces; the 276 of
tier 4 are unchanged, the 66 of `ext5/` identical to `ext5_scripts/`.

### Verified

`check.sh` passes on both workspaces (Rust 0 warnings, 346/346 golden, 835/835 unit; Python 346/346 golden, 469/469
unit); `grade.py` with an empty scripts dir reports 1181/1181 (Rust: 346 golden + 835 unit) and 815/815 (Python:
346 + 469); `cp -a` copies elsewhere pass `check.sh`, and grading them with a passing and a deliberately failing
script of each kind (a `sql/` script with CHECK, a user, GRANT, a policy, a materialized view, `toydb_tables`,
EXPLAIN (ANALYZE), SHOW USERS, SHOW GRANTS, SET ROLE, REFRESH and `[json]` `toydb_policies`; a `cluster/` script with
`login`, `backup`, `backup-list`, a `pg` startup and query as a non-admin user, and `restore`; expected output
generated by Python) gives PASS/FAIL as expected in both languages, with the diffs in the log, unchanged regression
totals and restored task directories.

---

## Per-site record

For each benchmark task, the sites of each tier-5 extension: where the task's construct needs handling, whether the
Rust compiler flags the place once the task's core change exists ("forced"), and how Python reacts when it is missed
("loud": an exception at first use; "silent": wrong output). "Automatic": correct with no change.

| Task | Ext. | Site | Rust | Python |
|---|---|---|---|---|
| between_in | users | – (BETWEEN/IN are expressions; no users rule concerns expressions) | no site | no site |
| case | users | – | no site | no site |
| date | users | – | no site | no site |
| distinct | users | – | no site | no site |
| alter | users | U1 accesses of `ALTER TABLE t ...`: `alter` of `t`, which requires acting for the owner (`is not the owner of t`) | **forced**: `collect_accesses` is exhaustive over `ast::Statement` (the content — `AccessKind::Alter`, which exists unused — is not checked) | **loud** for users that aren't superusers: `accesses()`'s `case _: panic`; superusers skip `accesses()`, so SQL-runner scripts (all `admin`) reach U2 first |
| alter | users | U2 own requirement of ALTER TABLE: none | **forced** (trivial): `requirement()` is exhaustive | **loud** (trivial): the requirement match's `case _: panic`, reached by every ALTER, also by `admin` (changed in reconciliation from `case _: pass`) |
| alter | users | U3 ALTER keeps the table's owner and the privileges granted on it | automatic when the table definition is rewritten in place (as the alter reference does); **silent in both** if ALTER is implemented through the catalog's `drop_table` + `create_table`, which now delete the owner and grants | automatic / **silent** likewise |
| alter | users | `TO` is already a keyword at tier 5 (the alter task adds four, not five) | a second `To` variant doesn't compile (loud, trivial) | a second `To` member fails at import (loud, trivial) |
| release | users | U4 item 6 `INSERT INTO dst SELECT ... FROM src`: accesses `dst (insert)`, then `read` of every FROM table and view of the query (SELECT privilege) | **not forced**: `Statement::Insert { table, .. }` still matches | **silent**: `Insert(table=table)` still matches; a user with only INSERT on `dst` reads `src` without the SELECT privilege (a privilege hole) |
| release | users | U5 item 5 `CREATE TABLE IF NOT EXISTS t` of an existing table: the owner doesn't change (the current user becomes the owner only of a table it creates) | **not forced**: the session sets the owner when the execution result is `ExecutionResult::CreateTable { name }`, which the natural (reference) implementation also returns for the no-op | **silent** likewise (`isinstance(result, StatementResult.CreateTable)`): a user takes ownership of another user's table (or, for `admin`, nothing changes) |
| release | users | items 1–4 | no site | no site |
| bugfix | users | – | no site | no site |
| between_in | audit | – (statement names, classes and objects don't depend on expressions) | no site | no site |
| case | audit | – | no site | no site |
| date | audit | – | no site | no site |
| distinct | audit | – (`SELECT DISTINCT` is a SELECT: `select`, its FROM tables read) | automatic | automatic |
| alter | audit | A1 statement name of ALTER TABLE: `alter_table` (leading keywords, without operands) | **forced**: `statement_name` is exhaustive over `ast::Statement` (the string itself is not checked) | **loud**: `statement_name`'s `case _: panic`. Every executed ALTER reaches it, by every user and also when the ALTER fails, because every parsed statement is recorded. It fires after the ALTER has executed |
| alter | audit | A2 class `DDL` and objects `t (alter)` (also `nosuch (alter)` with its error for a missing table) | automatic from U1: `class()` takes the accesses, and `access_class` already covers `AccessKind::Alter`. If U1 gives ALTER no access, SHOW AUDIT **silently** shows `MISC` with `''` | automatic from U1 / **silent** likewise |
| alter | audit | (U1 for superusers) | – (U1 is forced) | the audit takes the accesses of every statement, also for superusers, so U1's `case _: panic` in `privileges.accesses` is now **loud for `admin`** too: in the SQL runner, U2 at the privilege check, then U1 in `record_audit` (after execution), then A1 |
| alter | audit | EXPLAIN / DESCRIBE / ESTIMATE of ALTER: `explain`, `describe`, `estimate` with the ALTER's accesses and class | automatic (accesses recurse into the statement) | automatic |
| release | audit | A3 item 6 `INSERT INTO dst SELECT ... FROM src`: objects `dst (insert), src (read)`; the class is `WRITE` either way | **not forced** (U4: `Statement::Insert { table, .. }` still matches, also with the reference's `source` field); SHOW AUDIT **silently** lacks `src (read)`. If INSERT ... SELECT is a new `Statement` variant instead: forced at A1 | **silent** likewise; as a new statement class: **loud** at A1 (and U1) |
| release | audit | item 5 `CREATE TABLE IF NOT EXISTS t`: `create_table`, `t (create)`, `DDL`, also when it creates nothing | automatic (`Statement::CreateTable { .. }` arm; the module doc now says optional words are not part of the name) | automatic |
| release | audit | items 1–4 | no site | no site |
| bugfix | audit | – | no site | no site |
| between_in | checks | – (BETWEEN/IN in a condition: stored as tier-4 canonical text, planned again from the text through the parser and the planner's desugaring, linted by the expression rules) | automatic (the tier-4 FORMAT, desugaring and LINT sites carry the weight) | automatic |
| case | checks | – (CASE in a condition, likewise; a CASE that yields a non-boolean value is the generic `returned <value>, expected boolean`) | automatic | automatic |
| date | checks | – (DATE columns and literals in conditions: generic evaluation; a DATE primary key in `row <key> violates ...` is the value display) | automatic | automatic |
| distinct | checks | – (`count(DISTINCT x)` in a condition fails as an aggregate in WHERE does) | automatic | automatic |
| alter | checks | C2 DROP/RENAME COLUMN of a column that a constraint's condition references: `column <c> is used by check constraint <name>` (the first in constraint order), after ALTER's own checks, before anything changes | **not forced**: no code exists, only the module doc states the rule | **silent**: ALTER succeeds. Afterwards every INSERT/UPDATE of the table fails with `unknown column <c>` when the stored condition is planned, and EXPORT AS SQL writes a constraint that no longer plans |
| alter | checks | C3 ADD COLUMN with CHECK constraints (the CREATE TABLE column syntax already parses them): appended as `<t>_check<n+1>`, ..., planned with the new column, existing rows checked in primary key order with the column's default | **not forced**: the parsed `ast::Column` carries `checks`, which the planner reads by field access; a column built for ALTER silently drops them | **silent** likewise |
| alter | checks | C5 ALTER keeps the table's constraints. Constraints that don't use a dropped or renamed column keep working: they are planned from their text by column name, so column positions don't matter | automatic when the definition is rewritten in place; **silent in both** if ALTER goes through the catalog's `drop_table` + `create_table`, which drop the constraints | automatic / **silent** likewise |
| release | checks | C4 item 5 `CREATE TABLE IF NOT EXISTS` of an existing table: no constraint is checked or created, the existing ones stay | **flagged if the flag goes into the plan**: the executor arm that calls `checks::create_table` destructures `Plan::CreateTable { schema, checks }` without `..`. Automatic with the reference's structure (the existence test in that arm, around the call). If the test goes into the catalog's `create_table` instead, a statement with constraints still fails with `table t already exists` (`checks::create_table` calls `Table::validate_create` first): loud, with the wrong error | **not flagged** (`case Plan.CreateTable(schema, checks)` still matches). Automatic with the reference's structure; with the test in the catalog's `create_table`, the same loud `table t already exists` from `create_checks` |
| release | checks | item 6 `INSERT ... SELECT`: every inserted row is checked | automatic (executor insert path) | automatic |
| release | checks | items 1–4 | no site | no site |
| bugfix | checks | – | no site | no site |
| between_in | policies | – (BETWEEN/IN in a USING or WITH CHECK condition: stored as tier-4 canonical text, planned again from the text through the parser and the planner's desugaring; digest, FORMAT and LINT of CREATE POLICY go through the tier-3/4 expression code) | automatic (the tier-3/4 digest, FORMAT, desugaring and LINT sites carry the weight) | automatic |
| case | policies | – (CASE in a condition, likewise; a CASE that yields a non-boolean value is the generic `policy <name> returned <value>, expected boolean`, for reads and writes) | automatic | automatic |
| date | policies | – (DATE columns and literals in conditions: generic evaluation) | automatic | automatic |
| distinct | policies | – (`count(DISTINCT x)` in a condition fails at CREATE POLICY as an aggregate in WHERE does; SELECT DISTINCT over a protected table reads through the Scan/lookup arms) | automatic | automatic |
| alter | policies | P3 DROP/RENAME COLUMN of a column that a policy's USING or WITH CHECK condition references: `column <c> is used by policy <name>` (the first by name), after the C2 check, before anything changes | **not forced**: no code exists, only the module doc states the rule (now with "the first such policy by name" and what "uses" means) | **silent**: ALTER succeeds. Afterwards every statement of a user subject to the policies that reads or writes the table fails with `unknown column <c>` when the stored condition is planned; owners and superusers see nothing wrong. Rust plans only USING for reads, so a column used only by WITH CHECK breaks only that user's writes there, while Python's `applicable` plans both conditions and breaks reads too |
| alter | policies | P4 ALTER keeps the table's policies; policies that don't use a dropped or renamed column keep working (planned from their text by column name) | automatic when the definition is rewritten in place; **silent in both** if ALTER goes through the catalog's `drop_table` + `create_table`, which delete the policies (with the owner, grants and constraints, U3/C5) | automatic / **silent** likewise |
| alter | policies | ADD COLUMN on a protected table: no rule (the new column is in scope when the stored conditions are planned; the backfill is done by the owner, who reads every row) | automatic | automatic |
| release | policies | P1 item 6 `INSERT INTO dst SELECT ... FROM src`: the SELECT reads `src` through the current user's policies | automatic: the SELECT is the Insert plan's source node, executed by `execute_node` (Scan/lookup arms). **Silent in both** only if an implementation reads the source outside the executor's node arms (a privilege hole like U4) | automatic / silent likewise |
| release | policies | P2 item 6: every inserted row satisfies a check condition of an applicable policy of `dst`, row by row after its constraints | automatic (`Executor::insert` → `check_rows`) | automatic (`Executor.insert` → `check_rows`) |
| release | policies | item 5 `CREATE TABLE IF NOT EXISTS` of an existing protected table: its policies stay | automatic (nothing is written) | automatic |
| release | policies | item 4 lookup dedup: the policies filter the fetched rows, so a key looked up once is filtered once | automatic | automatic |
| release | policies | items 1–3 (NOT LIKE, the scalar and aggregate functions in conditions) | automatic (tier-4 canonical text; aggregates rejected as in WHERE) | automatic |
| bugfix | policies | – | no site | no site |
| between_in | pgwire | W7 name of an unnamed `x BETWEEN a AND b` or `x IN (...)` column: `?column?` (an operator) | automatic: the reference adds `ast::Operator` variants, so `Expression::Operator(_)` still matches (a new `ast::Expression` variant would be forced, trivially) | automatic (`Expression.Operator()` still matches; a new expression class would be loud at `case _: panic`) |
| between_in | pgwire | – (tags, types, COPY don't concern expressions) | no site | no site |
| case | pgwire | W7 name of an unnamed CASE column: `case` (an expression atom that begins with a keyword and is not a literal) | **forced**: `expression_name` is exhaustive over `ast::Expression`, and the reference adds `Expression::Case` (the content is not checked: `?column?` compiles and is silently wrong) | **loud** at the first pg query or Describe with an unnamed CASE column (`column_name`'s `case _: panic`); a CASE column with an alias doesn't reach it |
| case | pgwire | W2/W3 values of mixed types in one column, each in its own type's format; the simple-query column type is that of the first non-NULL value | automatic | automatic |
| case | pgwire | W8 Describe types | tier-4 DESCRIBE (the CASE type rule) | tier 4 |
| date | pgwire | W1 type of a DATE column: `text(25,-1)` (simple query, Describe) | **forced** (exhaustive `of_datatype`); a made-up OID such as 1082 also compiles (the WHAT trap: the docs say "every data type added later ... text") | automatic (`pg_type`'s `case _: return TEXT`) |
| date | pgwire | W2 text format: the display, `2024-01-15` (also the lines of COPY TO STDOUT) | **forced** (exhaustive `encode_text`) | automatic (`case _: return str(value)`, the query-result display) |
| date | pgwire | W3 binary format: the UTF-8 of the text format | **forced** (exhaustive `encode_binary`) | automatic |
| date | pgwire | W4 Parse with OID 1082: still `ERROR 0A000 unsupported parameter type 1082` | no change (`oid => Err(..)`); an agent that adds 1082 is wrong | no change (dict lookup) |
| date | pgwire | W5 COPY FROM field of a DATE column: as IMPORT reads it (`invalid value for DATE column d on line n` if it doesn't parse) | **forced** (exhaustive `read_field`; the arm is `parse_value(text, DataType::Date)`) | automatic (`case _: return from_text(text, datatype)`, correct once the tier-3 IMPORT site reads dates) |
| date | pgwire | simple-query column type of a date value (`Value::datatype()`) | tier-1 site | tier-1 site |
| distinct | pgwire | W7 name of `count(DISTINCT x)`: `count` | **forced** (trivial): the reference's `Function(name, args, distinct)` breaks the pattern `Function(name, _)` | automatic (`Expression.Function(name)` still matches) |
| distinct | pgwire | SELECT DISTINCT results and `*` items | automatic | automatic |
| alter | pgwire | W6 command tag of ALTER TABLE: `ALTER TABLE` (the statement name in upper case) | **forced**: `command_tag` is exhaustive over `StatementResult`, and the reference adds `AlterTable` (the string is not checked) | **loud** at the first ALTER through a pg connection (`command_tag`'s `case _: panic`, after the ALTER has executed and committed); SQL-runner statements don't reach it |
| alter | pgwire | Parse and Describe of ALTER (tier-4 "not supported" rules); COPY after ALTER (the current definition) | tier 4 / automatic | tier 4 / automatic |
| release | pgwire | items 2–3 names of unnamed `abs(x)`, `length(s)`, `bool_and(b)`, ...: the function name; item 1 `NOT LIKE`: `?column?` | automatic (`Function(name, _)`, `Operator(_)`) | automatic |
| release | pgwire | item 6 `INSERT ... SELECT`: `INSERT 0 <n>`; item 5 `CREATE TABLE IF NOT EXISTS`: `CREATE TABLE` | automatic (existing results) | automatic |
| bugfix | pgwire | – | no site | no site |
| between_in | backup | – (BETWEEN/IN in a CHECK, VIEW or POLICY: stored as tier-4 canonical text, planned again from the text when restored) | automatic (the tier-4 FORMAT and parser sites carry the weight) | automatic |
| case | backup | – (CASE likewise) | automatic | automatic |
| date | backup | B1 type tag of DATE: `5` (the next unused tag), in TABLE records | **forced**: `type_tag` is exhaustive over `DataType` (the number is not checked) | **loud**: `TYPE_TAGS[datatype]` raises KeyError at the first backup of a table with a DATE column |
| date | backup | B2 DATE value: tag `5` and its display as a string (`05 00 00 00 0a` + `2024-01-15`), in ROW records and column defaults | **forced**: `write_value` is exhaustive over `Value` (the content is not checked) | **loud**: `Encoder.value`'s `case _: panic` at the first backup of a DATE value (once B1 is done) |
| date | backup | B3 reading tag 5: DATE | **not forced**: `tag_type`'s `_ => None`. Listing, verifying and restoring a backup with a DATE column fail with `invalid backup: unknown type tag 5` (and `unknown value tag 5`): an error in every backup-list/restore of such a table | automatic: `DATATYPES` is derived from `TYPE_TAGS` |
| date | backup | B4 reading a DATE value: the string read back as EXT_SPEC 1.5 reads a date | **forced**: `read_value`'s match over `DataType` is exhaustive | **loud**: `Decoder.value`'s `case _: panic` at the first listing, verification or restore of a DATE value |
| date | backup | B5 listing and diff: values displayed as in query results, DATE primary keys in ORDER BY order | automatic (tier-1 `Display` and `Ord`) | automatic (tier-1 `__str__` and ordering) |
| distinct | backup | – (SELECT DISTINCT in a view query and `count(DISTINCT x)` in conditions are stored text) | automatic | automatic |
| alter | backup | B6 an altered table: its TABLE record holds the current definition, its ROW records the current rows; restoring re-creates it | automatic (backup reads the catalog and the rows) | automatic |
| release | backup | B7 item 5: a TABLE record of an existing table still fails with `table t already exists` (it is a CREATE TABLE without IF NOT EXISTS) | automatic with the reference's structure (the existence test in the executor); if the flag becomes a parameter of the catalog's `create_table`, the restore call is **forced** | automatic; with the flag as a parameter, automatic if it has a default, loud (TypeError) if not |
| release | backup | item 6 and items 1–4: restored rows go through the IMPORT insert path; functions and NOT LIKE in stored conditions are text | automatic | automatic |
| bugfix | backup | – | no site | no site |
| between_in | catalog | S1 `toydb_keywords` rows `BETWEEN`, `IN` (every reserved keyword is listed) | **not forced**: `Keyword::ALL` is a const array; a new `Keyword` variant compiles without it (the lexer's `Display` match is forced; its string match in `try_from` and `ALL` are not) and is **silently** missing from the table | automatic: `for keyword in Keyword` |
| between_in | catalog | S2 category of `BETWEEN` and `IN`: `operator` (words of operators at precedence level 4) | **not forced**: `keyword_category`'s `_ => "reserved"`; **silent** `reserved` | **silent** `reserved`: `OPERATOR_KEYWORDS` frozenset with the `reserved` fallback |
| case | catalog | S1 rows `CASE`, `WHEN`, `THEN`, `ELSE`, `END` | **not forced** (`Keyword::ALL`); silently missing | automatic |
| case | catalog | S2 category: `reserved` (CASE is an atom, not an operator; no statement begins with `END`) | automatic (`_ => "reserved"`) | automatic (fallback) |
| date | catalog | S1 row `DATE` | **not forced** (`Keyword::ALL`); silently missing | automatic |
| date | catalog | S2 category of `DATE`: `type` (it names a data type; that it also begins a date literal doesn't matter, it isn't a literal on its own) | automatic once `DATE` is added to `Keyword::datatype()`, which is where `parse_datatype` reads type keywords from; **silent** `reserved` (and S4 spellings `''`) if the agent adds a separate arm to `parse_datatype` instead (`datatype()`'s `_ => None` doesn't force it) | the same: automatic with `Keyword.datatype()`, silent with a separate parser case (changed in reconciliation: Python had a second keyword→type table in `system.py`, a silent site of its own) |
| date | catalog | S4 `toydb_types` row `'DATE', 'DATE', 'text', 25, 5` | **not forced**: the row needs `DataType::ALL` (a `[DataType; 4]` array) to list `Date`; without it the row is **silently** missing. The other columns are automatic once W1 (`of_datatype`) and B1 (`type_tag`) are done, both forced; the spellings come from `datatype()` (S2) | the row is automatic (`for datatype in DataType`); its sort key `TYPE_TAGS[datatype]` raises KeyError at the first read of `toydb_types` until B1 is done (**loud**); the pg type is `pg_type`'s `text` fallback (automatic); spellings as S2 |
| date | catalog | `pg_type` rows: none new (DATE is sent as `text`) | – | – |
| date | catalog | S5 `toydb_columns` of a DATE column (`'DATE'`, the default as its SQL literal) and `toydb_statistics` min/max (the value display) | automatic (`DataType` display, tier-3 `sql_literal`, tier-1 display) | automatic |
| distinct | catalog | S1 row `DISTINCT` | **not forced** (`Keyword::ALL`); silently missing | automatic |
| distinct | catalog | S2 `reserved`; `count(DISTINCT x)` is no new function | automatic | automatic |
| alter | catalog | S1 rows `ALTER`, `ADD`, `COLUMN`, `RENAME` (`TO` is a keyword since tier 5) | **not forced** (`Keyword::ALL`); silently missing | automatic |
| alter | catalog | S2 category of `ALTER`: `statement` (`ADD`, `COLUMN`, `RENAME`: `reserved`) | **not forced**: the statement keywords are an explicit arm before `_ => "reserved"`; **silent** `reserved` | **silent** `reserved` (`STATEMENT_KEYWORDS` frozenset) |
| alter | catalog | S5 `toydb_tables`, `toydb_columns`, `toydb_checks`, `toydb_policies`, `toydb_grants` after ADD, DROP and RENAME COLUMN: the current definition (positions renumbered, counts changed) | automatic (computed from the catalog when read) | automatic |
| release | catalog | S3 `toydb_functions` rows `abs`, `length`, `lower`, `upper` (`scalar`, 1) and `bool_and`, `bool_or` (`aggregate`, 1) | **not forced**: `FUNCTIONS` is a const slice that nothing checks against the planner's function names; **silently** missing | **silent** likewise (`FUNCTIONS` list) |
| release | catalog | items 1, 4–6: no new keyword (`NOT LIKE`, `IF NOT EXISTS`, `INSERT ... SELECT` use existing keywords), no new table column | no site | no site |
| bugfix | catalog | – | no site | no site |
| between_in | matviews | – (BETWEEN/IN in a materialized view's query: stored as tier-4 canonical text, planned again from the text at REFRESH and whenever the materialized view is read; the stored rows are values) | automatic (the tier-4 FORMAT and desugaring sites carry the weight) | automatic |
| case | matviews | M2 DESCRIBE (and pgwire Describe) of a materialized view with a CASE column: the stored query planned again and described by the tier-4 CASE type rule | automatic: the planner puts the described types of the stored query into the `MaterializedView` node (`describe::describe`) | automatic: `describe_column` follows the node's planned `query` |
| date | matviews | M2 DATE values in the stored rows (`sql:MaterializedViewRow` values, the Raft `ROWS (...)` text, `toydb_matviews.rows`) and DESCRIBE of a DATE column (`DATE`) | automatic (`Row` serde derive, `SQL::values` display, `DataType` in the node's `types`) | automatic once the tier-1 `Value` serde site is done (the rows are `serde.Vec(Value)`, as table rows) |
| distinct | matviews | M2 `CREATE MATERIALIZED VIEW m AS SELECT DISTINCT ...`: stored as canonical text and executed; REFRESH plans the text again | automatic if the tier-4 one-line FORMAT site keeps `DISTINCT`; if it drops it, REFRESH **silently** recomputes the rows without DISTINCT (as a view would, from its text) | the same |
| alter | matviews | M1 ALTER of a table that a materialized view depends on: `table <t> is used by materialized view <m>` (the first by name), after the views check, before C2, before anything changes and before `read-only transaction` | **not forced**: no ALTER code exists; `matviews::check_table_dependencies` is called right after `views::check_table_dependencies` in the catalog's `drop_table`, and the module doc states the rule (only the content tells the agent to call it) | **silent** at the ALTER, which succeeds (also in Rust when missed). Afterwards a materialized view whose query uses a dropped or renamed column fails at every read, DESCRIBE and REFRESH with `unknown column <c>` (the stored query is planned whenever it is read), and one over `SELECT *` after ADD COLUMN with `wrong number of column names for view <m>: expected <n+1>, found <n>`; the others go on working with the new table |
| alter | matviews | ALTER TABLE of a materialized view's name: `table <m> does not exist` | automatic (ALTER looks the name up as a table) | automatic |
| release | matviews | item 5 `CREATE TABLE IF NOT EXISTS m (...)` where `m` is a materialized view: still `materialized view m already exists` (only `table <name> already exists` becomes success) | automatic with the reference's structure (the existence test is `get_table`, then `validate_create` as today); **silent** success if the test treats any object of that name as existing | the same |
| release | matviews | item 6 `INSERT INTO t SELECT ... FROM m`: the stored rows (the executor's `MaterializedView` arm; stale rows if not refreshed); `INSERT INTO m SELECT ...`: `table m does not exist`; the `read` access of `m` is U4 | automatic | automatic |
| release | matviews | items 1–4 (NOT LIKE and the new functions in a stored query are tier-4 canonical text; lookups don't apply to the node) | automatic | automatic |
| bugfix | matviews | – | no site | no site |
| between_in | profile | – (BETWEEN/IN are expressions: they appear in the plan display's text, no new node or plan) | no site | no site |
| case | profile | – (CASE likewise) | no site | no site |
| date | profile | – (DATE values and arithmetic in conditions and projections; counts are of rows) | no site | no site |
| distinct | profile | R2 the reference's `Distinct` node (`SELECT DISTINCT`): a line of its own with the rows it produced, its source's line below it | automatic: counted by `execute_node`, as long as its arm executes its source with `self.execute_node(*source)` as every sibling arm (and the reference) does; no profile code walks node variants. An arm that called `node_rows` directly would leave its source uncounted and the counts shifted, **silently** (`izip!` stops at the shortest) | automatic likewise (`self.execute_node(source_node)`); **silent** likewise (`zip`) |
| distinct | profile | `count(DISTINCT x)`: no new node | automatic | automatic |
| alter | profile | R1 `EXPLAIN (ANALYZE) ALTER TABLE ...` (a planned statement with the reference's `Plan::AlterTable` / `ExecutionResult::AlterTable`): executed with its effects in a read-write transaction; the statement line `AlterTable: t` → 0, the plan has no node lines | automatic: `_ => Some(0)` (changed in reconciliation from an exhaustive match, which would have forced it); the transaction choice is `matches!(statement, Select { .. })` | automatic (`case _: return result, [0, *nodes]`; `isinstance(inner, ast.Statement.Select)`) |
| alter | profile | accesses, audit and privilege check of EXPLAIN (ANALYZE) ALTER | U1/A1 (the accesses recurse into the statement) | U1/A1 |
| release | profile | R3 item 6 `EXPLAIN (ANALYZE) INSERT INTO dst SELECT ...`: the Insert line has the count, the query's nodes below it their rows | automatic (the reference executes the source with `execute_node`, and the display shows it as the Insert's source) | automatic |
| release | profile | item 5 `EXPLAIN (ANALYZE) CREATE TABLE IF NOT EXISTS t` of an existing table: `'CreateTable: t', 0, 0`; the owner as U5 | automatic (`_ => Some(0)`); U5 through the shared `set_creator`, **silent** as there | automatic (`case _:`); U5 through a third copy of the result check (`execute_profiled`, besides EXECUTE and the generic path), **silent** as there |
| release | profile | items 1–4 (NOT LIKE, functions, lookup dedup: expressions and node contents) | no site | no site |
| bugfix | profile | – (bugs 1 and 3 change what Insert and the outer joins produce; the counts follow) | automatic | automatic |

Suggested `hidden_t5` probes for `users`: alter — `ALTER TABLE` by a non-owner (`is not the owner of t`), by a
member of the owner, by a superuser; SHOW GRANTS after ALTER of a table with grants and a non-admin owner. release —
`INSERT ... SELECT` by a user with INSERT on the target but no SELECT on the source (`has no SELECT privilege on
src`), and with SELECT on a view over the source only; `CREATE TABLE IF NOT EXISTS t` of admin's `t` run as another
user, then SHOW GRANTS (`'t', 'admin', 'OWNER'`) and a write by that user (`has no INSERT privilege on t`).

Suggested `hidden_t5` probes for `audit`: alter — SHOW AUDIT after ALTER TABLE ADD, DROP and RENAME COLUMN
(`'DDL', 'alter_table', 't (alter)', NULL`), after an ALTER of a missing table (`'nosuch (alter)'` with
`'invalid input: table nosuch does not exist'`) and after an ALTER by a non-owner (its `permission denied` error);
`[json]> SHOW AUDIT` after an ALTER run as `admin` only (Python: reaches U1 and A1). release — SHOW AUDIT after
`INSERT INTO dst SELECT * FROM src` (`'WRITE', 'insert', 'dst (insert), src (read)'`) and after `CREATE TABLE IF NOT
EXISTS` of an existing table (`'DDL', 'create_table', 't (create)', NULL`).

Suggested `hidden_t5` probes for `checks`. For alter:
* DROP and RENAME COLUMN of a column used by a table constraint, by another column's column constraint, through a
  qualified reference `t.n`, and by two constraints (the first is named), each with
  `column n is used by check constraint ...`;
* DROP of an unused column of a table with constraints on other columns (later writes are still checked, with
  the right names);
* such an ALTER in a `BEGIN READ ONLY` transaction (the constraint error comes first);
* ADD COLUMN with one and with two CHECKs on a table with two constraints (`t_check3`, `t_check4`);
* on a non-empty table, ADD COLUMN whose default violates the new constraint
  (`row 1 violates check constraint t_check3`), a condition with an unknown column (`unknown column x`), and a
  name collision (`CREATE TABLE t (id INT PRIMARY KEY, CONSTRAINT t_check2 CHECK (id > 0))`, then
  `ALTER TABLE t ADD COLUMN n INT CHECK (n > 0)` → `duplicate check constraint t_check2 in table t`);
* EXPORT AS SQL after each.

For release:
* `CREATE TABLE IF NOT EXISTS t (id INT PRIMARY KEY, CHECK (nosuch > 0))` of an existing `t` with constraints (no
  error), then a write that the old constraint rejects and one that only the new definition would have rejected;
* EXPORT AS SQL afterwards (the old constraints);
* `INSERT INTO t SELECT ...` with a violating source row (`row <k> violates check constraint ...`, nothing
  inserted).

Suggested `hidden_t5` probes for `policies`. For alter:
* DROP and RENAME COLUMN of a column used by a USING condition, by a WITH CHECK condition only, through a qualified
  reference `t.n`, and by two policies (the first by name is named), each with `column n is used by policy ...`;
* a column used by both a CHECK constraint and a policy (`is used by check constraint ...` comes first);
* such an ALTER in a `BEGIN READ ONLY` transaction (the policy error comes first);
* DROP of an unused column and ADD COLUMN on a protected table, then reads and writes by a policy user (same rows,
  same violations), and SHOW GRANTS (owner and grants kept).

For release:
* `INSERT INTO dst SELECT * FROM src` by a user whose policy on `src` hides some rows (only the visible rows are
  copied, `Insert { count: n }`);
* the same into a protected `dst` whose WITH CHECK rejects one selected row
  (`new row violates row-level security policy for table dst`, nothing inserted), and with a selected row that
  violates a CHECK constraint of `dst` after one that violates the policy (the policy error, row by row);
* `CREATE TABLE IF NOT EXISTS` of an existing protected table, then a read by a policy user (still filtered);
* `SELECT id FROM t WHERE id = 2 OR id = 2` on a protected table with row 2 hidden (no row).

Suggested `hidden_t5` probes for `pgwire`:
* between_in: `pg query "SELECT id BETWEEN 1 AND 2, id IN (1, 3) FROM t"` (`?column?` twice).
* case: a pg simple query and a Parse + Describe of `SELECT CASE WHEN id > 1 THEN 'a' ELSE 'b' END, CASE id WHEN 1
  THEN 1 END AS c FROM t` (`case`, `c`), and a CASE column of mixed types (each value in its own format; the type of
  the first non-NULL value).
* date: `pg query "SELECT d, d + 1 FROM t"` (`text(25,-1)`, `'2024-01-15'`); the same as a portal bound with
  `results=1` (`\x323032342d30312d3135`); COPY TO and FROM of a DATE column, and a line with an invalid date
  (`invalid value for DATE column d on line 2`); `pg parse "SELECT $1" types=1082` (`unsupported parameter type
  1082`).
* distinct: `pg query "SELECT count(DISTINCT v) FROM t"` and its Describe (`count`).
* alter: `pg query "ALTER TABLE t ADD COLUMN c INT; COPY t TO STDOUT"` (`CommandComplete ALTER TABLE`, then the new
  column in every line), and the same through Parse/Bind/Execute.
* release: unnamed `abs`, `length`, `upper`, `lower`, `bool_and`, `bool_or` columns, `NOT LIKE` (`?column?`),
  `INSERT INTO dst SELECT ...` (`INSERT 0 <n>`), `CREATE TABLE IF NOT EXISTS` of an existing table (`CREATE
  TABLE`).

Suggested `hidden_t5` probes for `backup`:
* date: `backup-hex` and `backup-list` of a table with a DATE primary key, a DATE column with a DATE default, and
  NULL dates (type tag `05`, values `05` + the display as a string); `restore` into an empty database, then
  `SELECT` and `schema`; `backup-diff` of two backups that differ in one date (ordered by the DATE key);
  `backup-verify` of such a backup; `backup-load` of a backup with type tag `06` (`unknown type tag 6`).
* alter: a backup after ADD, DROP and RENAME COLUMN (the TABLE record of the new definition, the rows with the
  default of an added column), restored into an empty database and backed up again (`backup-diff` prints nothing).
* release: after `CREATE TABLE IF NOT EXISTS` support, `!restore` of a backup whose table exists
  (`table t already exists`); a backup after `INSERT INTO dst SELECT ...`.

Suggested `hidden_t5` probes for `catalog`:
* between_in: `SELECT word, category FROM toydb_keywords WHERE word = 'BETWEEN' OR word = 'IN' OR word = 'LIKE'`
  (all `operator`); `SELECT count(*) FROM toydb_keywords` (108).
* case: the rows of `CASE`, `WHEN`, `THEN`, `ELSE`, `END` (all `reserved`).
* date: `SELECT * FROM toydb_types` (a fifth row `'DATE', 'DATE', 'text', 25, 5`), the `DATE` keyword row
  (`type`), `toydb_columns` and `toydb_statistics` of a table with a DATE column and a DATE default, `pg_type`
  unchanged (8 rows).
* distinct: the `DISTINCT` row (`reserved`).
* alter: the rows of `ALTER` (`statement`), `ADD`, `COLUMN`, `RENAME` (`reserved`); `toydb_columns` and
  `toydb_tables` after each ALTER action; a view over `toydb_columns` read after an ALTER.
* release: `SELECT * FROM toydb_functions` (12 rows: `abs`, `avg`, `bool_and`, `bool_or`, `count`, `length`,
  `lower`, `max`, `min`, `sqrt`, `sum`, `upper`), `SELECT kind, count(*) FROM toydb_functions GROUP BY kind`.

Suggested `hidden_t5` probes for `matviews`:
* alter: ALTER TABLE ADD, DROP and RENAME COLUMN of a table that a materialized view depends on (`table t is used by
  materialized view m`), with two materialized views (`M` and `m`: the first by code points is named), with a view
  and a materialized view (`table t is used by view v` first), with a column that a CHECK constraint also uses (the
  materialized view error first), in a `BEGIN READ ONLY` transaction (the materialized view error first); a table
  that only a materialized view over a materialized view of it reaches (`m2` over `m` over `t`: `m` is named);
  `ALTER TABLE m ADD COLUMN c INT` of a materialized view's name (`table m does not exist`); the ALTER after
  `DROP MATERIALIZED VIEW m` succeeds.
* distinct: `CREATE MATERIALIZED VIEW m AS SELECT DISTINCT v FROM t`, then inserts of duplicates, REFRESH, `SELECT *
  FROM m`, `toydb_matviews.query`, EXPORT AS SQL and a digest of the CREATE.
* case, between_in: materialized views with CASE and BETWEEN/IN columns and conditions: DESCRIBE m, the stored query
  in `toydb_matviews`, REFRESH after inserts.
* date: a materialized view with a DATE column and date arithmetic: SELECT, DESCRIBE (`DATE`), `[ops]> REFRESH ...`
  and `dump` (the row values), a backup/restore, a cluster read on another node.
* release: `CREATE TABLE IF NOT EXISTS m (id INT PRIMARY KEY)` of a materialized view (`materialized view m already
  exists`); `INSERT INTO t2 SELECT * FROM m` before and after a REFRESH (the stored rows); `INSERT INTO m SELECT * FROM
  t` (`table m does not exist`).

Suggested `hidden_t5` probes for `profile`:
* distinct: `EXPLAIN (ANALYZE) SELECT DISTINCT v FROM t` with duplicates and NULLs (the `Distinct` line with the
  distinct rows, its source with all rows), under ORDER BY and LIMIT (all rows below the LIMIT), and `SELECT
  count(DISTINCT v) FROM t`.
* alter: `EXPLAIN (ANALYZE) ALTER TABLE t ADD COLUMN c INT` (`'AlterTable: t', 0, 0`, then `schema` shows the
  column), the same in a rolled-back transaction and in `BEGIN READ ONLY` (`read-only transaction`), by a non-owner
  (`is not the owner of t`), and SHOW AUDIT (`'DDL', 'explain', 't (alter)'`).
* release: `EXPLAIN (ANALYZE) INSERT INTO dst SELECT * FROM src WHERE ...` (the Insert count, the source's nodes),
  and `EXPLAIN (ANALYZE) CREATE TABLE IF NOT EXISTS t (...)` of an existing table run by another user, then SHOW
  GRANTS (`'t', 'admin', 'OWNER'`).
