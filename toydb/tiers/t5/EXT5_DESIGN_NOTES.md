# Tier-5 extension layers — design notes for experimenters (never shown to agents)

Companion to `EXT5_SPEC.md` (language-neutral specification, the source of all user-facing text), `EXT5_DOCS.md`
(the doc-comment and README texts both implementations must carry — the only tier-5 text agents see) and
`ext5_scripts/<id>/{sql,cluster}/` (66 golden scripts: 57 SQL-runner scripts, 9 cluster scripts, 5,427 lines).
Nothing is implemented yet. These notes say what the tier-5 base must contain, where each of the six feature tasks
has to reach into the tier-5 layers, what the mechanical handling there is, which of those places the Rust compiler
flags, and how Python fails when one is missed.

## 1. The question and how the layers were chosen

Tier 4's finding: types tell an agent WHERE a change must land, not WHAT to write there; at tier 4 Python agents
found the sites the Rust compiler flags by grepping for a sibling variant, and nearly all failures (both languages)
were at sites with subtle semantic rules (lint through expansions, DESCRIBE typing of date arithmetic, the ALTER
view-dependency check). Tier 5 asks whether **finding** the sites gets hard again when there are many more of them,
spread across more modules and binaries. To separate WHERE from WHAT, every tier-5 rule that concerns a construct a
task adds is **mechanical**: once the site is found, its handling follows directly from the layer's documented rule
and the construct's definition — a type tag ("the next unused tag": DATE is 5), a type mapping ("a data type added
later is sent as `text`"), a text form ("as displayed in query results"), a statement name ("leading keywords":
`alter_table` / `ALTER TABLE`), an access kind ("a statement that changes a table's definition has the `alter`
access, which requires ownership; its audit class is DDL"), a keyword category ("an operator word at precedence level
4 is `operator`"), a name ("an atom beginning with a keyword is named by the keyword": `case`), a list entry (a
function's name, kind and arity), a rejection ("no statement may drop or rename a column that a constraint uses").
None needs the judgment that tier 4's lint and DESCRIBE needed. Where an abbreviation (BETWEEN, IN, NOT LIKE, simple
CASE) is involved, no tier-5 rule looks through its expansion.

The layers are the protocol, storage/backup, security, catalog and tooling subsystems a SQL database grows next to
its query engine — modules a developer working on the SQL core would not naturally open:

| § | id | Extension | Where it lives (Rust; Python mirrors) | Reached through |
|---|---|---|---|---|
| 2 | `users` | users, membership, login, ownership, privileges (access function shared with audit) | `sql/types/user`, `sql/execution/{privileges,users}`, `encoding/md5`, catalog keys/Raft commands, server/client login, `toysql --user` | SQL, client protocol, `toysql`, `toybackup` |
| 3 | `audit` | audit log (class from accesses), session list | `sql/execution/audit`, engine-level shared state | `SHOW AUDIT`, `SHOW SESSIONS`, `toydb_audit` |
| 4 | `checks` | CHECK constraints (table and column), enforcement, dependency rule | `sql/types/check`, `sql/execution/checks`, executor write paths, EXPORT AS SQL | `CREATE TABLE`, every write |
| 5 | `policies` | row-level security (USING / WITH CHECK) | `sql/types/policy`, `sql/execution/policies`, executor reads and writes, EXPORT | `CREATE/DROP POLICY`, every read |
| 6 | `pgwire` | PostgreSQL protocol 3.0 server (startup/MD5, simple & extended query, COPY), client library | `pgwire/{mod,message,types,connection,client}`, server listener, `toysql --pg` | port `listen_pg`, runners' `pg` |
| 7 | `backup` | binary backup format, create (as of), restore, list, verify, diff | `backup/{mod,format}`, `bin/toybackup`, client requests | `toybackup`, runners' `backup*` |
| 8 | `catalog` | 18 system tables (catalog, sessions, audit, language, `pg_type`) | `sql/execution/system`, planner FROM resolution, `Node::SystemTable` | `SELECT ... FROM toydb_*` |
| 9 | `matviews` | materialized views with stored rows and dependencies | `sql/types/matview`, `sql/execution/matviews`, planner, `Node::MaterializedView`, backup record | `CREATE/REFRESH/DROP MATERIALIZED VIEW` |
| 10 | `profile` | `EXPLAIN (ANALYZE)`: executed plan with estimated and actual rows | `sql/execution/profile`, executor profiling mode | `EXPLAIN (ANALYZE)` |

The ids name the script directories. **Build order = the table order** (an extension may use those above it;
`matviews` adds a record kind to `backup` and a table to `catalog`).

### Rejected and replaced candidates

* **Feature-usage telemetry** (counters per SQL construct, CockroachDB-style): it would give every task — between_in
  included — an AST-walk site, but no naming rule for constructs added later was both natural and unambiguous
  (`CASE` with and without ELSE, IN lists of any length, `-x` vs `a - b`); naming would have become a WHAT judgment.
* **EXPLAIN ANALYZE with lazy counting**: the counts would depend on iterator laziness and on how the nested loop
  join clones its right input (differs between natural Rust and Python code). Kept as `profile`, but with the rule
  "every node runs to completion before its parent reads its rows", which is deterministic in both languages.
* **Result cache** keyed by digest: high risk of changing existing results under MVCC snapshots; no task sites.
* **COPY as a SQL keyword**: the release task's hidden scripts use a table named `copy`; COPY is therefore a
  command of the PostgreSQL connection, recognized by its first word, not a toydb keyword (§6.6).
* **COMMENT ON COLUMN**: needs `COLUMN` as a keyword, which the alter task introduces; dropped.
* **PostgreSQL OIDs for types added later** (date → 1082): not derivable from the docs; the rule "every data type
  added later is sent as text (OID 25)" is mechanical. A Parse with OID 1082 stays `unsupported parameter type`.
* **Schema-diff/migration generator emitting ALTER TABLE**: whether a generator should use ALTER once it exists is a
  judgment; replaced by a record-level `toybackup diff`.
* **Plaintext / SCRAM passwords**: plaintext is not what a careful engineer stores; SCRAM salts would make backup
  bytes nondeterministic. MD5 (PostgreSQL's `md5` + md5(password + user)) is deterministic and real.

## 2. Size

Bottom-up estimate of **Rust application code** (non-blank, non-comment lines outside test modules, measured like
tiers 1–4), including the wiring each new statement needs in existing files (lexer, AST, parser, desugar/traversals,
digest, FORMAT, LINT, JSON, "not supported", session, toysql — about 45–55 lines per statement at tier 4's rate):

| Extension | New modules | Existing files | Total |
|---|---|---|---|
| users (8 statements, MD5, login on both protocols, ownership, storage, Raft) | user 50, privileges 290, users 280, md5 90 = 710 | lexer/AST/parser/digest/format/lint/JSON/session/toysql 430, local engine keys+methods+owners 150, Raft commands 160, encoding/format 30, error 10, server/client login 60 = 840 | **1,550** |
| audit (2 statements, log, sessions) | audit 220 | statements 70, engine/session/server plumbing 75 = 145 | **365** |
| checks (table + column constraints) | check 20, checks 230 = 250 | parser/AST/digest/format/lint 130, executor 30, storage+Raft 100, EXPORT 25 = 285 | **535** |
| policies (2 statements, USING / WITH CHECK) | policy 25, policies 260 = 285 | statements 160, executor+export 60, storage+Raft 100, drop hooks 20 = 340 | **625** |
| pgwire (server, COPY, client, `toysql --pg`) | mod 50, message 420, types 240, connection 900, client 350 = 1,960 | server listener + config 40, session API 30, toysql 60 = 130 | **2,090** |
| backup (format, list, verify, diff, as-of, restore, bin) | format 615, mod 350, toybackup 190 = 1,155 | client requests + session entry 70 | **1,225** |
| catalog (18 system tables) | system 600 | `Keyword::ALL`, `DataType::ALL` 35, planner 25, `Node::SystemTable` in every node function 80, optimizer 10 = 150 | **750** |
| matviews (3 statements, stored rows) | matview 25, matviews 160 = 185 | statements 165, storage+Raft 130, planner + node 90, EXPORT 25, backup/catalog 50 = 460 | **645** |
| profile | profile 160 | parser/AST 25, executor profiling mode 80, session 30, digest/format/lint 15 = 150 | **310** |
| **Total** | | | **≈ 8,100** |

With tier 4's 12,498 lines this puts the Rust application code at about **20,600** lines. Caveat from tier 4: its
design estimated 4,200 lines and the base came in at 2,428 (0.58×); the estimate above is bottom-up per message,
record, table and statement and should be much closer, but if the built base lands below 7,500 lines, the cheapest
real additions are: column-level privileges (~300), `SET`/`SHOW` of PostgreSQL client settings with ParameterStatus
(~150), LISTEN/NOTIFY over pgwire (~300). Python will be larger (hand-written serde of the new keys, records, Raft
commands and results; tier 4: Python ≈ 0.93× Rust, tier 3 ≈ 1.2×), except MD5 (stdlib `hashlib`).

## 3. Building the tier-5 base fairly

Write each layer the way a strong engineer would, following the existing code and the idioms accepted at tiers 3
and 4 (`tiers/t3/EXT_AMENDMENTS.md`, `tiers/t4/EXT4_AMENDMENTS.md`). Natural choices that decide whether a site is
compiler-flagged — **record in the reconciliation record which one each implementation made**:

* **Rust, exhaustive where every variant has its own output** (as `unplanned_keyword`, `transform_expressions`, the
  tier-3 JSON writers, `Plan::optimize` do): the access function over `ast::Statement` (no-access statements grouped
  in one arm); the audit statement-name function over `ast::Statement`; the pgwire type map over `DataType`
  (`Option<DataType>`, `None` → text); the pgwire text and binary encoders over `Value`; the COPY field decoder over
  `DataType`; the command tag over `StatementResult`; the backup type-tag and value writers over `DataType`/`Value`;
  the system-table row producers; `Node::SystemTable` / `Node::MaterializedView` in every exhaustive node function.
* **Rust, wildcards where there is a genuine default**: decoding by number (`match tag { 1 => .., 4 => .., t =>
  errdata!(..) }` for backup type/value tags; `match oid { 16 => .., _ => Err(unsupported) }` for parameter OIDs);
  the keyword category (`... => "operator", _ => "reserved"`); the pgwire column-naming function
  (`Column(..) => name, Function(name, ..) => name, _ => "?column?"`); the profile statement-line count
  (`Insert/Update/Delete { count } => count, _ => 0`). Destructuring with `..` where one field matters
  (`Statement::Insert { table, .. }` in the access function — VALUES holds no table names).
* **Rust, lists that are data**: `Keyword::ALL` (Keyword has no iteration; a const array next to the enum, doc `All
  keywords.`), the functions table of `toydb_functions` (the planner matches function names in code and can't be
  enumerated), `DataType::ALL`. No `strum`, no build scripts, no macros invented for this.
* **Python**: the port's conventions — `match` with `case _: panic(...)` where Rust is exhaustive, generic fallbacks
  where Rust has a wildcard, `dataclasses.replace`, hand-written serde with appended variant tags, `for k in
  Keyword` / `for t in DataType` (enums iterate), dicts/sets for keyword categories with a default, `hashlib.md5`,
  `zlib.crc32` (stdlib) where Rust hand-writes MD5 and CRC-32. No try/except around encoders; no reflection over
  dataclass fields.
* **Both**:
  * Accesses (`privileges::accesses`) are one function used by the privilege check and the audit log.
  * CHECK constraints: stored as canonical text in their own key (the `Table` encoding must not change), planned
    from text and evaluated in the executor's insert/update paths before `txn.insert`/`txn.update`. The column
    dependency rule and the add-column rule have **no implementation at base** (no statement drops, renames or adds
    columns); they exist only as documented rules. Do not add an unused helper for them.
  * Policies: applied in the executor where table rows are read (Scan/KeyLookup/IndexLookup arms, policy before the
    pushed-down filter) and in EXPORT; WITH CHECK next to the CHECK constraints. Not as a Transaction wrapper
    (`commit(self)` makes that unnatural).
  * Materialized views: definition key + row keys of their own; the dependency function is used by DROP TABLE/DROP
    VIEW at base (as tier-4 views' is), so ALTER can call it.
  * pgwire: Describe types via tier-4 DESCRIBE; simple-query types from the first non-NULL value; column names from
    the AST select list; statement splitting at `;` tokens (the lexer needs token positions, or the connection
    re-lexes per statement).
  * Profile: counting in the executor's `execute_node` (generic wrapper: materialize, count, iterate), lines zipped
    with the plan display in pre-order — so a node added later is counted automatically.
  * Restore: apply records through the catalog/executor paths with the statements' checks (privileges as admin).

## 4. Per task: the tier-5 sites

"Forced (Rust)": a careful tier-5 base (§3) makes the place a compile error once the task's core change exists.
"Loud (Python)": a run-time exception at first use (`case _: panic`, KeyError); "silent": wrong output, no error.
"Automatic": correct with no change. The tier-1..4 sites (`tasks/*/NOTES_t4.md`, `tiers/t4/EXT4_DESIGN_NOTES.md` §4)
are unchanged and come on top; where a tier-5 layer reuses a tier-3/4 function (formatter text for stored conditions
and queries, tier-3 SQL literals and text parsing, tier-4 DESCRIBE, tier-4 value→literal binding), the tier-5 site is
automatic and the earlier site carries the weight.

Site ids: **U** users/privileges, **A** audit, **C** checks, **P** policies, **W** pgwire, **B** backup, **S** system
tables, **M** materialized views, **R** profile.

### between_in (control for small work: BETWEEN/IN are lowered before planning)

| Site | Mechanical handling | Rust | Python |
|---|---|---|---|
| S1 `toydb_keywords` rows | `BETWEEN`, `IN` appear (every reserved keyword is listed) | not forced (`Keyword::ALL` array) | automatic (Enum iteration) |
| S2 keyword category | both `operator` (operator words at precedence level 4, as the task defines BETWEEN/IN) | not forced (wildcard to `reserved`) | silent (`reserved`) |
| W7 pgwire column name | an operator → `?column?` | automatic | automatic |
| U/A/C/P/B/M/R | conditions are stored as tier-4 canonical text; accesses come from FROM | automatic | automatic |

Two Rust sites, one Python site, both non-forced. between_in stays the small control: its construct lives entirely
in the parser and the expression language, and no tier-5 layer has a rule about expressions as such.

### case

| Site | Mechanical handling | Rust | Python |
|---|---|---|---|
| S1 `toydb_keywords` rows | `CASE`, `WHEN`, `THEN`, `ELSE`, `END` | not forced | automatic |
| S2 category | `reserved` (CASE is an atom, not an operator: the default) | automatic | automatic |
| W7 pgwire column name | an unnamed CASE column is named `case` ("an expression atom that begins with a keyword and is not a literal") | **not forced** (`_ => "?column?"`) | **silent** (`?column?`) |
| W2/W3 values of mixed types | each value in its own type's format, column type of the first non-NULL value | automatic | automatic |
| W8 Describe types | tier-4 DESCRIBE (the tier-4 CASE "choice" rule) | (tier 4) | (tier 4) |
| M2 / R | rows stored / counted generically | automatic | automatic |

### date

| Site | Mechanical handling | Rust | Python |
|---|---|---|---|
| W1 pgwire type of `DATE` | `text`, OID 25, size -1 ("every data type added later") | **forced** (exhaustive over `DataType`) | loud (`case _: panic`) — automatic if the port wrote a `text` fallback; record which |
| W2 text format of a date | its display, `2024-01-15` | forced if the encoder lists `Value` variants (natural); automatic with a `value => value.to_string()` arm | loud / automatic likewise |
| W3 binary format | UTF-8 of the text format | forced / automatic as W2 | loud / automatic |
| W4 parameter OID 1082 | no change: still `ERROR 0A000 unsupported parameter type 1082` (no OID maps to DATE) | – | – (a WHAT trap: an agent who "adds date support" here is wrong) |
| W5 COPY FROM field of a DATE column | read as IMPORT reads it (EXT_SPEC 1.5 → the tier-3 date text parser) | **forced** (exhaustive over `DataType`) | loud |
| B1 backup type tag | `DATE` → 5 ("next unused tag") | **forced** | loud |
| B2 backup value | tag 5 + the display as a string (`05 00 00 00 0a "2024-01-15"`) | **forced** | loud |
| B3 read type tag 5 | → DATE | **not forced** (`t => errdata!`) | loud (only when a backup with a DATE column is restored/listed) |
| B4 read value tag 5 | → parse the text as a date | **not forced** | loud likewise |
| B5 list / diff | values displayed; keys ordered by ORDER BY | automatic | automatic |
| S1 / S2 keyword | `DATE`, category `type` (names a data type; also begins a literal, but `type` comes first) | not forced / not forced | automatic / silent |
| S4 `toydb_types` row | `'DATE', 'DATE', 'text', 25, 5` | not forced (`DataType::ALL`); spellings forced if written as a match over `DataType`, automatic if derived from the parser's keyword→type function | row automatic (Enum iteration); spellings loud (dict KeyError) or silent; record which |
| `pg_type` | no new row (DATE is sent as text) | – | – |
| M2 materialized rows, policies, checks | values stored and evaluated as everywhere | automatic (serde derive) | automatic (tier-1 `Value` serde) |
| (tier-4 reuse) Describe types in pgwire Describe, restore through SQL literals | tier-4 describe arithmetic, tier-3 `sql_literal` | (earlier tiers) | (earlier tiers) |

Up to eleven sites in four modules and a binary's format: five forced and two not forced in Rust; in Python mostly
loud, at first use (a FORMAT-free workflow: the first `pg` query with a date column, the first backup of a table
with a DATE column, the first COPY into one).

### distinct

| Site | Mechanical handling | Rust | Python |
|---|---|---|---|
| S1 keyword row | `DISTINCT` | not forced | automatic |
| S2 category | `reserved` (default) | automatic | automatic |
| W7 name of `count(DISTINCT x)` | a function call → `count` | **forced** if the AST call gains a field (the tier-4 ref changed `Function(name, args)` to `Function(name, args, distinct)`); trivial arm | automatic (class patterns with fewer positional sub-patterns still match) |
| R Distinct node in profiles | counted like any node | automatic (generic counting) — forced if the base walks node variants; record which | automatic / loud likewise |
| M2 materialized SELECT DISTINCT | planned and executed normally | automatic | automatic |

distinct is the second task with a thin tier-5 surface: SELECT DISTINCT and DISTINCT aggregates are query-engine
internals, and none of the protocol, storage, security or catalog layers has a rule about them beyond the keyword
list and PostgreSQL's naming of aggregate columns. This is a finding of the design, not an omission: every attempt to
give distinct a tier-5 rule (updatable views, telemetry) either changed existing behaviour or needed judgment.

### alter

| Site | Mechanical handling | Rust | Python |
|---|---|---|---|
| U1 accesses of ALTER TABLE | `alter` of the table → requires ownership | **forced** (exhaustive over `ast::Statement`) | loud (`case _: panic` on every ALTER) |
| A1 audit statement name | `alter_table`; class DDL (from U1) | **forced** | loud |
| W6 pgwire command tag | `ALTER TABLE` (statement name in upper case) | **forced** (exhaustive over `StatementResult`, the task adds `AlterTable`) | loud |
| C2 checks: DROP/RENAME COLUMN used by a constraint | `column <c> is used by check constraint <name>`, after ALTER's own checks, before the policies' and changes | **not forced** | **silent** (ALTER succeeds; later writes fail with `unknown column` when the stored condition is planned) |
| C3 checks: ADD COLUMN with CHECK (column constraint syntax of CREATE TABLE) | added as `<t>_check<n+1>`..., existing rows checked with their new value | **not forced** (the parsed column's CHECK list is silently ignored) | **silent** |
| P3 policies: DROP/RENAME COLUMN used by a policy | `column <c> is used by policy <name>` | **not forced** | **silent** (then reads by policy users fail) |
| M1 materialized views: ALTER of a table an MV depends on | `table <t> is used by materialized view <m>`, after the views check | **not forced** (a second catalog besides tier-4's views) | **silent** |
| S1 / S2 keywords | `ALTER`, `ADD`, `COLUMN`, `RENAME` (`TO` exists since tier 5); `ALTER` category `statement` | not forced | automatic / silent |
| R1 profile statement line | `AlterTable: t` → 0 ("a plan without a count") | automatic (`_ => 0`) | automatic |
| S5 `toydb_columns`, backup TABLE records, `SHOW GRANTS` | read the current definition | automatic | automatic |

Ten sites; three forced in Rust, four not forced in both languages (C2, C3, P3, M1 — all mechanical rejections or
copies of an existing rule, unlike tier 4's subtle view-dependency question of check *order*: the docs now state the
order explicitly). Note the **keyword overlap**: tier 5 makes `TO` reserved (GRANT ... TO); the alter task's lexer
change is four keywords at tier 5, and its "five new keywords" sentence is slightly inaccurate there. No alter hidden
script uses `to` as an identifier.

### release

| Item | Site | Mechanical handling | Rust | Python |
|---|---|---|---|---|
| 2 ABS, LENGTH, UPPER, LOWER | S3 `toydb_functions` | four rows `scalar`, 1 | **not forced** (a list) | **silent** |
| 3 BOOL_AND, BOOL_OR | S3 | two rows `aggregate`, 1 | **not forced** | **silent** |
| 5 IF NOT EXISTS | C4 checks | a CREATE TABLE that doesn't create a table creates no constraints (and the existing table's stay) | **not forced** | silent (or a confusing `duplicate check constraint`) |
| 6 INSERT ... SELECT | U1 accesses | `read` of every FROM table of the SELECT → SELECT privilege, audit objects `dst (insert), src (read)` | **not forced** (`Insert { table, .. }`) | **silent** (a privilege hole) |
| 6 | C1/P2 enforcement, W6 tag, R counts | executor insert path, `INSERT 0 n`, Insert line count | automatic | automatic |
| 1 NOT LIKE, 4 lookup dedup | – | pgwire `?column?`; KeyLookup counts | automatic | automatic |

Release's tier-5 sites are all non-forced and all small: they test whether an agent that implemented six features
goes looking for the lists and classifications that mention functions and statements.

### bugfix (control)

No tier-5 site is needed. The tier-5 scripts join the regression suite and keep the bugfix constraints
(`tasks/bugfix/NOTES*.md`), checked script by script: no INSERT/IMPORT naming every column out of table order (all
column lists are proper subsets or in table order); no `OR` with a constant NULL operand; no executed outer join with
NULL/NaN join keys on the outer side (the outer joins in `policy_statements`, `prof_joins`, `sys_security`,
`sys_views_stats` have non-NULL keys on the outer side or no keys); no table with two foreign keys to the same table
(`bk_values`' `r` references `r` and `v`, one each).

## 5. Summary matrix

| Task | users/audit | checks | policies | pgwire | backup | catalog | matviews | profile | Not forced in Rust |
|---|---|---|---|---|---|---|---|---|---|
| between_in | – | – | – | – | – | keywords, category | – | – | both |
| case | – | – | – | column name | – | keywords | – | – | both |
| date | – | – | – | type, text, binary, COPY | 2 writers, 2 readers | keyword, category, types row (+spellings) | – | – | readers, keyword, category, types row |
| distinct | – | – | – | aggregate name (forced) | – | keyword | – | (generic) | keyword |
| alter | access, statement name | drop/rename, add column | drop/rename | tag | – | keywords, category | definition change | (`_ => 0`) | checks ×2, policies, matviews, keywords |
| release | INSERT…SELECT reads | IF NOT EXISTS | – | – | – | functions | – | – | all |

Python's characteristic failure modes: **loud** for new variants that reach an exhaustive tier-5 match (date in
pgwire/backup/COPY, alter's statement and result), **silent** for lists and classifications (keywords, categories,
functions, types row in Rust) and for every cross-module rule no type connects (alter's four dependency/constraint
rules, release's INSERT…SELECT accesses and IF NOT EXISTS) — those are silent in both languages.

## 6. Hidden-script probes for `hidden_t5` (suggestions)

* **between_in**: `SELECT word, category FROM toydb_keywords WHERE word IN ('BETWEEN', 'IN', 'LIKE')`; a pg query
  with an unnamed BETWEEN column (`?column?`).
* **case**: pg simple query and Describe with unnamed CASE columns (`case`), with mixed result types (each value in
  its own format; type of the first non-NULL value); keywords.
* **date**: pg query of DATE columns and date expressions (`text(25,-1)`, `'2024-01-15'`), binary results; COPY TO/FROM
  of a DATE column (and an invalid date line → `invalid value for DATE column d on line n`); Parse with OID 1082 →
  `unsupported parameter type 1082`; backup-hex of a one-row DATE table (tag 5 + text), restore, backup-list, diff;
  `toydb_types` / `toydb_keywords` rows. Avoid date *arithmetic* in pgwire Describe (tier-4 describe site).
* **distinct**: pg names of `count(DISTINCT x)`; EXPLAIN (ANALYZE) of SELECT DISTINCT (counts); materialized view of
  a SELECT DISTINCT; keyword row.
* **alter**: ALTER by a non-owner (`is not the owner of t`), by a member of the owner; `SHOW AUDIT` (`DDL`,
  `alter_table`, `t (alter)`); pg `CommandComplete ALTER TABLE`; DROP/RENAME COLUMN used by a CHECK, by a policy (USING
  and WITH CHECK), by nothing; ADD COLUMN with column CHECK constraints on empty and non-empty tables (names,
  violations by existing rows); ALTER of a table a materialized view depends on; keywords and `ALTER`'s category;
  `toydb_columns` after each action; backup after ALTER.
* **release**: `toydb_functions` rows; INSERT … SELECT without SELECT privilege on the source (`has no SELECT
  privilege on src`), audit objects; CREATE TABLE IF NOT EXISTS with CHECK constraints on an existing table (the old
  constraints stay, no error); INSERT … SELECT into a table with CHECKs and WITH CHECK policies.

## 7. How the expected outputs were produced, and residual risk

No tier-5 code exists. Every part of a script that doesn't involve a tier-5 extension — query results, plan displays
(also below `SystemTable`/`MaterializedView`-analogous `View` nodes), ESTIMATE numbers, EXPORT lines, error messages
of existing statements, digests, transaction versions, value display — was checked by running the corresponding
base statements on a scratch copy of the tier-4 Python workspace with its SQL runner (`View`-node plans stood in for
the plan shapes of `SystemTable` and `MaterializedView`, which the spec defines to be optimized alike). The tier-5
outputs were derived by hand from EXT5_SPEC; backup bytes, CRCs and the MD5 password hashes were computed with a
scratch encoder written from §7.1 (Python `struct`, `zlib.crc32`, `hashlib.md5`), not with any implementation.

Residual risk, in decreasing order: audit `seq` and session numbers in long scripts (every statement that parses
counts; `SHOW AUDIT` doesn't); MVCC versions counted across failing implicit statements; the pgwire runner's
printing conventions (they are test code and must be implemented exactly as §6.8 says); profile row counts under the
"run to completion" rule; the order of a failing statement's checks where several apply (each is stated in the
spec, but implementations tend to differ there — compare tier 4's post-run amendments). The first implementation in
each language should be run against the scripts and every disagreement resolved against EXT5_SPEC, not by
regenerating; record changes in an `EXT5_AMENDMENTS.md`.

## 8. Notes on the specification choices

* **Keywords** (19 new, 106 in all): `AUDIT CHECK CONSTRAINT GRANT GRANTS MATERIALIZED PASSWORD POLICY REFRESH RESET
  REVOKE ROLE SESSIONS SUPERUSER TO USER USERS USING WITH`. Checked against every existing golden script, every
  task's visible and hidden (t1–t4) scripts and the bugfix probes: none uses them as an identifier (`owner` and
  `copy` are used, so neither became a keyword; `column` is avoided because the alter task adds it).
* **Visible rules.** Every rule a task needs is in a module doc of EXT5_DOCS, stated generically ("a data type added
  later", "a statement added later that changes a table's definition", "a part of an existing statement added later
  (a query in place of a VALUES list)", "a CREATE TABLE that doesn't create a table", "an expression atom that begins
  with a keyword", "an operator added later at one of those levels", "a function added later"). Some of these
  phrasings point at a task's construct as tier 4's did ("a query in place of the VALUES of an INSERT"); they state
  the rule, not where it is implemented.
* **No dead code for future statements**: the CHECK/policy column-dependency rules and the add-column rule have no
  base implementation; the materialized-view dependency function is used by DROP TABLE/VIEW at base. The pgwire
  type map has an explicit `text` row for unknown types because simple-query columns without values need it.
* **Determinism**: no session numbers in cluster scripts (the test cluster's readiness polling opens connections);
  one client per cluster audit script (the log is per node); BackendKeyData and MD5 salts are not printed.
