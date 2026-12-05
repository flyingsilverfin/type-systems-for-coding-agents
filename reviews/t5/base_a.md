# Tier-5 review: base_a (BASE code: users, audit, checks, policies, pgwire)

Scope: `tiers/t5/rust` and `tiers/t5/python`, the extensions users, audit, checks, policies and pgwire. I checked
fidelity to EXT5_SPEC/EXT5_AMENDMENTS, behavioural equivalence (13 differential probe scripts, run in both bases and
diffed), structural parallelism, doc parity with EXT5_DOCS, idiom, the baselines, and three run workspaces.

Summary: the two bases agree almost everywhere. Ten of the 13 probes (about 800 commands) gave byte-identical output.
The other three differ only in places that no ext5 script and no hidden_t5 script exercises, plus node randomness in a
cluster probe. No finding means a run has to be redone, and none affects any hidden expected line. The asymmetries
that matter for reading the results are already recorded in EXT5_AMENDMENTS (C5). I add three small ones (C6, C7,
C8).

## Findings

| id | class | sev | tasks / langs | affects agents-saw? | summary |
|---|---|---|---|---|---|
| C1 | C (E) | low | none (contrived) / both | no (no script) | The audit `objects` are computed **after** execution in Python and **before** it in Rust. They differ for `CREATE [MATERIALIZED] VIEW toydb_x AS SELECT ... FROM toydb_x`: Python records an extra `toydb_x (read)` |
| C2 | E | low | none / both | no | A view (or matview) named like a system table, whose query reads that system table, refers to itself once it is created. SELECT from it gives a **stack overflow that aborts the Rust test process**; Python gives `Error: maximum recursion depth exceeded`, which is not a toydb error and is not audited |
| C3 | C (B) | low | date (COPY) / both | no | COPY FROM STDIN with invalid data: Python parses the data inside the implicit read-write txn, so it allocates an MVCC version. Rust parses before it begins the txn, so it allocates none. Visible in versions, `[ops]` and Raft `status`; no script prints any of these after a failing COPY |
| C4 | C | low | none / test code | no | Runner error for a `pg` command without a connection: Rust `no open PostgreSQL connection`, Python `no PostgreSQL connection`. No script uses it |
| C5 | C | med (recorded) | date, distinct, release / Python easier | yes | Python pgwire `case _:` fallbacks make date W1/W2/W3/W5 **automatic in Python but forced (edits needed) in Rust**, including the OID-1082 WHAT trap, which only Rust agents can fall into. distinct W7 and release C4 lean the same way. Recorded in AMENDMENTS 6 and the per-site record; not a fault, but read the date pgwire results with it in mind |
| C6 | C | low | alter (C3) / Rust easier | yes | ADD COLUMN constraint naming: Rust's private `checks::add(.., None, ..)` already generates `<t>_check<n+1>` and checks for duplicates. Python's `add_check` needs an explicit name, so the agent writes the naming |
| C7 | C | low | release (U5) / Rust easier | yes | The ownership-on-create hook is one helper in Rust (`Session::set_creator`, 2 callers) but three inline `isinstance(result, ...CreateTable)` checks in Python. Adding a field to `ExecutionResult::CreateTable` would also force the Rust pattern |
| C8 | C | low (recorded) | alter (P3 after-effects) / both | yes | Python plans the USING and WITH CHECK conditions together (`policies.applicable`); Rust plans only the one it needs. This shows only after an agent has missed P3, and hidden tests test the rejection itself |

## Details

### C1: the audit objects use the catalog at different times

* Rust `sql/execution/session.rs:110-128` computes `audit_entry()`, and with it `privileges::accesses`, before
  `execute_statement`.
* Python `sql/execution/session.py:101-111,129-155` calls `record_audit()`, and with it `accesses()`, after the
  statement has executed.
* `is_system_table()` depends on the catalog (`system.rs:289`: a name is a system table only if no table, view or
  matview has that name). So a statement that creates the shadowing object reads differently before and after.
* Probe `audit2` diff:
  ```
  < 13, 'admin', 'DDL', 'create_view', 'toydb_users (create), toydb_users (read)', NULL      (Python)
  > 13, 'admin', 'DDL', 'create_view', 'toydb_users (create)', NULL                          (Rust)
  ```
  The same happens for CREATE MATERIALIZED VIEW.
* EXT5_SPEC 3.2 says "the accesses of the statement as parsed (and bound)", so Rust is right.
* I looked for other statements whose accesses depend on the catalog: ANALYZE, EXPORT AS SQL, EXECUTE binding. None of
  them changes the catalog it reads, so this is the only case I could make differ.
* Also: Rust aborts the statement if `audit_entry` errors (`?`, before execution), while Python's `accesses()`
  swallows every `Error` into `[]`. The two agree for unbindable EXECUTEs (probed: `EXECUTE p ($1)`, wrong arguments,
  unknown names all give `MISC ''` in both).

### C2: a view named like a system table refers to itself

`CREATE VIEW toydb_users AS SELECT name FROM toydb_users` succeeds: at creation the name in FROM resolves to the system
table. Afterwards the view shadows the system table (EXT5_SPEC 8: system tables are resolved after tables and views),
so `SELECT * FROM toydb_users` recurses:

* Rust: `thread 'sql::tests::task::audit2' has overflowed its stack ... SIGABRT`, which kills the whole test binary.
* Python: `Error: maximum recursion depth exceeded`. This is a RecursionError, not a toydb error, so the statement is
  not recorded in the audit log.

This belongs to the catalog extension and is outside every task. I report it because it crashes the Rust process.

### C3: COPY FROM STDIN version allocation

* Rust `session.rs:159-184` (`copy_from`) runs `receive(&table)`, which parses the rows (`connection.rs` `copy_rows`),
  before `with_txn(false, ..)`.
* Python `pgwire/connection.py:532-548` (`copy_in`) parses the rows (`read_copy_data`) inside `insert(txn)`, under
  `with_checked_txn(False, ...)`.
* Probe `pg4`: after 8 COPYs with invalid data, `SHOW SESSIONS` inside a BEGIN shows `txn` `'20'` in Python and
  `'12'` in Rust.
* EXT5_SPEC 6.6 says COPY FROM has "the transaction ... of IMPORT INTO". An IMPORT with bad data fails inside its
  read-write txn (version allocated), so Python follows the letter more closely, but the spec doesn't pin it.
* I grepped every ext5 script and every hidden_t5 script with `pg copy` (pgwire/pg_copy, date_pg_copy_from,
  date_t5_cluster). None prints a version, `[ops]`, `dump` or `status` after a failing COPY, so grading is unaffected.

### C4: different runner messages

`rust/src/sql/mod.rs:263` and `rust/tests/tests.rs:205` say `no open PostgreSQL connection`;
`python/tests/pgwire/runner.py:94` says `no PostgreSQL connection`. The spec only says "a runner error". No script
uses the message.

### C5: Python's pgwire fallbacks (recorded)

* Rust is exhaustive in four places: `pgwire/types.rs` `of_datatype` (`Some(String) | None => TEXT`), `encode_text`,
  `encode_binary`, and `connection.rs` `read_field`.
* Python ends the same four functions in `case _:`. `types.py` `pg_type` returns TEXT, `encode_text` returns
  `str(value)`, `encode_binary` returns `encode_text(..).encode()`, and `connection.py` `read_field` returns
  `from_text(..)`.
* For DATE, Python is correct with no edit. Rust needs four arms, and an agent can write OID 1082 there, the WHAT trap
  of design notes §4.
* Design notes §3 asks Python for `case _: panic` "where Rust is exhaustive". AMENDMENTS 6 ("Design choices") records
  the deviation and justifies it as implementing the documented default literally. It also matches the tier-3 Python
  formats, where `date/sites_t5.json` marks the JSON and SQL-literal sites "Python automatic".
* Related cases, both recorded: distinct W7, where Rust's `Function(name, _)` breaks once the reference adds a field
  but Python's class pattern doesn't; and release C4 (`Plan::CreateTable { schema, checks }` without `..` in Rust,
  positional in Python).
* This is not a fault. For interpretation: pgwire DATE failures can happen only in Rust, and Rust's compiler points
  at the four places.

### C6: naming of an added column's constraints (alter C3)

* Rust `sql/execution/checks.rs:70-85`, `fn add(table, checks, name: Option<String>, condition)`: given `None`, it
  names the constraint `format!("{}_check{}", table.name, checks.len() + 1)` (the C3 rule exactly), then checks the
  empty name and duplicates and plans the condition. `add_check` (used by restore) passes `Some(name)`.
* Python `checks.py:60-69`, `add_check(catalog, table, check)`: takes a named `Check`; the naming lives inline in
  `create_checks` (`enumerate(checks, start=1)`).
* In the references, Rust's `add_column` calls `add::<C>(table, &mut checks, None, condition)`. Python's
  `add_column_checks` re-implements the naming and the duplicate check in 5 lines.
* The site is mechanical in both, but Rust has slightly less to write. The helper is natural, not planted: restore
  and CREATE TABLE share it.

### C7: ownership hook sites (release U5)

* Rust `session.rs:801-806` has one helper, `fn set_creator(result: &ExecutionResult, ..)` with
  `if let ExecutionResult::CreateTable { name } = result`. Two callers: `execute_plan` (also used for EXECUTE) and
  EXPLAIN (ANALYZE) (`session.rs:374`).
* Python `session.py:220, 347, 523` has three inline `isinstance(result, ...CreateTable)` checks.
* A release agent that makes IF NOT EXISTS return the CreateTable result for a table that already exists must fix one
  place in Rust and three in Python, unless it fixes the result itself.
* If the agent adds a field to the Rust variant, the `if let` without `..` stops compiling, so the place is flagged.
  Python's `isinstance` stays silent.
* The per-site record says U5 is "silent in both", which is true for the reference's approach.

### C8: Python plans both policy conditions (recorded)

* Python `policies.py:84-104`, `applicable()`: plans both conditions of each applicable policy, and the executor
  caches them per plan.
* Rust `policies.rs:90-140`, `plan_using` / `plan_checks`: plans only the condition the operation needs.
* With a valid catalog the output is identical (probe `pol1`). The two differ only if a stored condition no longer
  plans, which can only happen after an alter agent missed P3; the per-site record notes this. Hidden scripts test the
  `column c is used by policy p` rejection, not what follows.

## Checked and OK

* **Baselines** (scratch `cp -a` copies, `nice`, `-j 4`):
  * Rust `check.sh`: `build: ok (0 warnings)`, golden 346/346, unit 835/835, `check: OK`.
  * Python `check.sh`: golden 346/346, unit 469/469, `check: OK`.
  * `grade.py rust` with an empty scripts dir: `regression: 1181/1181 passed (golden 346/346, unit 835/835)`.
  * `grade.py python` with an empty scripts dir: `regression: 815/815 passed (golden 346/346, unit 469/469)`.
* **Run workspaces**. I extracted the first (baseline) commit of `t5r_alter_rs_smb`, `t5r_date_py_ohc` and
  `t5r_case_rs_hla` and diffed it against `tiers/t5/<lang>` (excluding `target/` and `.git`):
  * the only differences are `TASK.md`, `README.md`, the instrumented `check.sh`, `.gitignore` (replaced by
    `target/ __pycache__/`), the visible task script, and the empty cluster task dir, which git drops and `check.sh`
    recreates;
  * `README.md` is byte-identical to `tiers/t2/<lang>/README.md` (no `ext5` mention);
  * `TASK.md` = SPEC.md + SPEC_t5.md (date only) + the HOW text, exactly as `make_run_toydb.make(tier="t5",
    readme_from="t2")` builds it;
  * the visible scripts are byte-identical to `tasks/<task>/visible/`;
  * the `check.sh` diff is only the `_bench` timing lines.
* **Doc parity**. A script (`tools/docs.py`) compared every module doc in scope with the EXT5_DOCS blockquotes, word for
  word after whitespace normalization. It covered user, privileges, users, audit, check, checks, policy, policies,
  pgwire mod/message/types/connection/client, and Rust md5: all identical in both languages. Every listed item doc is
  present in both; the one my regex missed (the User fields) I checked by hand. The `toysql` messages of 11.2 are in
  both. No one-language comment states a rule or points at a task site; every "added later" text is a module doc.
* **Behavioural equivalence**. Each probe was generated in Python with `UPDATE_GOLDENFILES=1`, then in Rust with the
  same `!` markers, and the outputs were diffed. Byte-identical:
  * `users1`: CREATE/DROP USER check orders, read-only no-op GRANT/REVOKE, membership cycles incl. admin, SET/RESET
    ROLE, the 11.1 parser errors, SHOW AUDIT SINCE errors, raw `dump` of the user keys and MD5 hashes;
  * `audit1`: class and objects of every existing and new statement, dedup, system-table reads, EXPLAIN/DESCRIBE/
    ESTIMATE/EXECUTE, failing statements, SHOW SESSIONS with txn and executed across prefixes;
  * `checks1`: naming, duplicate and empty names, planning errors, qualifiers, the order against `already exists`,
    read-only and the NULL/type/PK/reference checks, non-boolean and evaluation errors, UPDATE key display, FORMAT,
    LINT, EXPORT AS SQL quoting, `toydb_checks`, `[ops]` of DROP TABLE;
  * `pol1`: CREATE/DROP POLICY check orders, read filtering through scan, key and index lookups, views, joins,
    aggregates, EXPORT; WITH CHECK on INSERT/UPDATE/IMPORT; applicability through membership; non-boolean and error
    policies; DROP USER in use;
  * `pg2`, `pg3`, `pg5`:
    * startup;
    * simple query: splitting, EmptyQuery, every command tag, column naming and typing;
    * extended query: Bind check order, every 22P02/22003/22P03/22021 case, int2/int4 ranges, float words,
      binary formats, max_rows, completed portals, Close, skip until Sync, Describe of non-describable statements;
    * a non-superuser's privilege-check order;
  * `txn1`: serialization conflicts, rollback of users and grants, version allocation of failing statements, `[ops]`
    of the new keys;
  * `notsup`: EXPLAIN / EXPLAIN (ANALYZE) / DESCRIBE / ESTIMATE / PREPARE / FORMAT / LINT of all 18 new statements,
    with digests.

  `pg1` (C4), `pg4` (C3) and `audit2` (C1) differ only as reported above. `cl1` (cluster: login edge cases, dropped
  login user, ownership by a dropped user, replicated users and grants) differs only where the runner's random node
  choice changes per-node audit and session lists, and in the Raft term. No hidden_t5 cluster script reads the audit
  log or sessions with more than one client (grep).
* **Structure and idiom**:
  * Rust is exhaustive over `ast::Statement` in `collect_accesses`, `requirement` and `statement_name`, over
    `StatementResult` in `command_tag`, over `ast::Expression` in `expression_name`, and over `DataType`/`Value` in
    pgwire;
  * the wildcards have genuine defaults: `result_rows` `_ => None`, OID decoding `oid => Err`, `access_class` over
    AccessKind;
  * Python uses `case _: panic` in `accesses`, `check`, `statement_name`, `command_tag` and `column_name`;
  * the helper sets match except as noted in C6/C7; `add_check` exists in both and is used by restore, so it isn't
    dead code for a task;
  * the Python-only `check_membership` and Rust-only `collect_reads` / `is_object` are not on any task path;
  * no Python-only helper makes a site easier to find.
* **Design goal**: within these five layers, every task site is mechanical once found.
  * U1/A1/W6 for alter are a string or an existing enum value: `AccessKind::Alter` already exists, `alter_table`,
    `ALTER TABLE`.
  * W1/W2/W3/W5 for date and W7 for case/distinct follow from stated text rules.
  * U4/A3 for release reuse the SELECT access code.
  * C2/P3 need a short column-usage function, but `Expression::contains` exists in both ASTs, and the docs fix the
    message and the order: after the statement's own checks, checks before policies, first in constraint order / by
    name.
  * C3 and C4 are fully specified in the `checks` module doc; U5 is in the `sql/types/user` module doc.
  * What stays hard is finding the sites. The non-forced sites (U4/U5/A3/C2/C3/C4/P3) have nothing to point at them in
    either language beyond the module docs, which is the intended tier-5 test.
