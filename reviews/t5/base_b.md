# Tier-5 review: base_b — the BASE code of backup, catalog, matviews, profile (+ per-site table, line counts, scripts)

Scope: `tiers/t5/{rust,python}` (base, not refs/runs) for the extensions backup, catalog, matviews and profile;
the per-site tables of `EXT5_AMENDMENTS.md` ("Per-site record") and `EXT5_DESIGN_NOTES.md` §4/§5 for the six tasks,
checked against the code by compile experiments; the line counts and golden-script identity of `LAYOUT.md`.
All work in `reviews/t5/scratch_base_b/` (copies of both bases; deleted at the end).

## Findings

| id | class | sev | tasks / langs | affects agents-saw? | summary |
|---|---|---|---|---|---|
| B1 | C | med | between_in, case, date, distinct, alter / both | yes (base + visible regression) | In Python a task's core keyword change automatically changes `toydb_keywords` (enum iteration) and turns three existing ext5 goldens red (`sys_language`, `sys_queries`, `sys_cluster`), which leads the agent into `system.py`, where the silent S2 category sites are. In Rust a missed `Keyword::ALL` keeps `check.sh` green. The per-site table scores S2 "silent in both" without this beacon. |
| B2 | C | low-med | between_in, alter / Rust harder | yes | Grep visibility of S2: Rust `keyword_category` uses `use Keyword::*` with bare names, so `grep Keyword::Drop` finds nothing in `system.rs` (alter's `statement` category), and `Keyword::Like` finds only a `#[test_case]` line in its test module. Python's `Keyword.Drop` / `Keyword.Like` hit `STATEMENT_KEYWORDS` / `OPERATOR_KEYWORDS` in `system.py` directly. |
| B3 | C (+D doc) | low-med | release (U5) / Python harder | yes | Python's session checks "make the creator the owner" in three inline copies (`session.py:220` EXPLAIN (ANALYZE), `:347` EXECUTE, `:523` generic). Rust has one `set_creator` helper (`session.rs:801`) that all three paths call. Three hidden scripts (`release_owner_kept`, `_execute`, `_profile`) each test one path. The per-site row also says the reference returns `CreateTable { name }` for the no-op, but both refs add a `created` field, and Rust then flags its one site at compile time (E0027, verified). |
| B4 | D (doc) | low | case, date (interpretation) / both | no (experimenter docs) | `EXT5_DESIGN_NOTES.md` §4/§5 are stale against the built code in about 8 cells: case W7, date W1/W2/W3/W5/B3/B4/S2/S4, and the §5 "not forced in Rust" column. The AMENDMENTS per-site table matches the code in every cell I checked, so use it, not the design notes, to interpret results. |
| B5 | C | low | distinct, case, between_in (matviews scripts) / both | yes | CREATE MATERIALIZED VIEW: Rust re-parses and executes the stored canonical text (`matviews.rs` `execute_query` parses `view.query`). Python executes the in-memory AST (`matviews.py` `create_matview` → `execute(txn, query, …)`). With a correct tier-4 FORMAT both give the same result (probed). With a buggy FORMAT (for example DISTINCT dropped), Rust stores wrong rows at CREATE but Python only at REFRESH, so different hidden lines fail per language. |
| B6 | D | low | none | yes (module doc) | The backup module doc (EXT5_DOCS 6.1, both languages) and EXT5_SPEC §7's intro list what a backup holds ("… the views, the grants and the policies") without materialized views, although MATVIEW records (kind 9) are written and restored. |
| B7 | C | low | none | yes | Minor structural divergences in backup. The superuser check is in `backup::create/restore` in Rust but in `Session.backup/restore` in Python. The USER record's empty-name check is inline in Python's `backup.apply` but in `users::create_stored_user` in Rust, and Rust's catalog `list_users` excludes admin while Python's includes it (and `records()` filters it). Behaviour is identical. |

No A or E findings in my scope. No test fault and no base correctness bug was found in backup, catalog, matviews or
profile: every probe gave byte-identical output in both languages, and the outputs agree with EXT5_SPEC as far as I
re-derived them.

## Details

### B1 — Python's automatic keyword rows are also a failing-test beacon (C, med)

* Python: `system.py` lists keywords with `for keyword in Keyword`. Adding `Keyword.Between`/`In` (the lexer core
  change) changes the `toydb_keywords` rows, the 106 count and the per-category counts, which the existing goldens
  `ext5/sys_language`, `ext5/sys_queries` and `ext5/sys_cluster` pin. `check.sh` fails and points the agent at
  `toydb_keywords`, right next to `keyword_category` and its frozensets (S2, silent).
* Rust: `toydb_keywords` comes from `Keyword::ALL` (`lexer.rs:437`, `[Keyword; 106]`). If an agent misses it, nothing
  turns red.
* Recorded but not weighed: `tasks/between_in/NOTES_t5.md:70`. A tier-4-only Rust implementation passes regression
  1204/1204, while the tier-4-only Python one gets 813/818 (the three sys_* goldens fail). The Rust mutant that misses
  only S2 fails `ext5/sys_language` (`:156`), but one that misses S1 and S2 gets no signal at all.
* For date, the Python beacon is louder: `toydb_types` sorts by `TYPE_TAGS[datatype]` and raises KeyError
  (`system.py:449`) at the first read, which `sys_language` does.
* Effect: the S1/S2 hidden scripts (`between_in_sys_*`, `alter_sys_*`, `case_sys_keywords`, `date_sys_*`,
  `distinct_sys_keywords`) compare a Rust condition with no signal against a Python condition with a failing visible
  test. This doesn't make the tests wrong; it should be stated when the S1/S2 results are compared across languages.

### B2 — Rust's keyword categories are harder to find by grep (C, low-med)

```
[rs] Keyword::Like\b  -> sql/execution/system.rs (test_case line 608 only) sql/parser/parser.rs
[py] Keyword\.Like\b  -> sql/execution/system.py (OPERATOR_KEYWORDS, :207) sql/parser/parser.py
[rs] Keyword::Drop\b  -> sql/parser/parser.rs
[py] Keyword\.Drop\b  -> sql/execution/system.py (STATEMENT_KEYWORDS) sql/parser/parser.py
```

`rust/src/sql/execution/system.rs:343-353` is `use Keyword::*; match keyword { Analyze | Begin | … | Update =>
"statement", …, And | Or | Not | Like | Is => "operator", _ => "reserved" }`. The idiom is natural, but for alter's
`ALTER → statement` the natural sibling grep finds nothing in Rust and finds the site in Python. This compounds B1.

### B3 — release U5: three copies in Python, one helper in Rust (C, low-med; per-site doc inaccuracy)

* Python `toydb/sql/execution/session.py:220` (`execute_profiled`: `isinstance(result, ExecutionResult.CreateTable)`),
  `:347` and `:523` (`isinstance(result, StatementResult.CreateTable)`).
* Rust `src/sql/execution/session.rs:374` (EXPLAIN (ANALYZE)), `:796` (`execute_plan`, used by EXECUTE and the generic
  path) and `:801-806` `fn set_creator`.
* The Python release ref factors them into a new `set_creator` method (`ref/t5-python.patch`, session.py hunks
  -217/-341/-517). The hidden scripts `release_owner_kept`, `release_owner_kept_execute` and
  `release_owner_kept_profile` test one path each, so a Python agent who fixes one or two paths loses whole scripts.
  A Rust agent's single fix covers all three.
* The per-site record (AMENDMENTS, release/users U5) says "not forced: the session sets the owner when the execution
  result is `ExecutionResult::CreateTable { name }`, which the natural (reference) implementation also returns for
  the no-op". Both references add `created`: Rust `ExecutionResult::CreateTable { name, created }`, and NOTES_t5
  row 35. Compile check on a base copy with only that field added:

  ```
  src/sql/execution/executor.rs:89:17: error[E0063]: missing field `created` in initializer of `ExecutionResult`
  src/sql/execution/session.rs:1018:13: error[E0027]: pattern does not mention field `created`
  src/sql/execution/session.rs:802:16: error[E0027]: pattern does not mention field `created`
  ```

  The site is therefore unforced by the core change but forced by the reference's own design, while Python's three
  `isinstance` checks stay silent. The amendments do record "a third copy of the result check" as a fact, but not
  the asymmetry it creates.

### B4 — `EXT5_DESIGN_NOTES.md` §4/§5 disagree with the built code (D, low, experimenter-only)

Compile experiments on a base copy (minimal core change, `cargo check --lib`; error lists kept until cleanup):

| Experiment | Tier-5 sites the compiler flags |
|---|---|
| date: `DataType::Date`, `Value::Date(i32)` | `backup/format.rs:452` `type_tag` (B1), `:488` `write_value` (B2), `:527` `read_value` (B4); `pgwire/types.rs:85` `of_datatype` (W1), `:103`/`:118` `encode_text`/`encode_binary` (W2/W3); `pgwire/connection.rs:977` `read_field` (W5). Not flagged: `tag_type` (B3), `system.rs` (S1/S2/S4), `DataType::ALL` |
| alter: `Statement::AlterTable`, `Plan::AlterTable`, `ExecutionResult::AlterTable`, `StatementResult::AlterTable` | `privileges.rs:126` `collect_accesses` (U1), `:238` `requirement` (U2), `audit.rs:85` `statement_name` (A1), `pgwire/connection.rs:759` `command_tag` (W6). Not flagged: `profile.rs` (`_ => Some(0)`, R1 automatic), checks/policies/matviews (C2/C3/P3/M1: no code) |
| case: `Expression::Case` | `pgwire/connection.rs:830` (W7, forced) |
| distinct: `Function(String, Vec<Expression>, bool)` | `pgwire/connection.rs:832` (W7, forced); nothing in profile |
| between_in: `Keyword::Between`; release: `Insert { …, source }` | only the lexer's `Display` match; `privileges.rs` `Insert { table, .. }` not flagged (U4) |

All of this matches the AMENDMENTS per-site record. Python was checked by reading the matches:

* `privileges.accesses`, `requirement`, `audit.statement_name` and `connection.command_tag`/`column_name` end in
  `case _: panic`, so they are loud.
* `pgwire/types.pg_type`, `encode_text` and `encode_binary` have fallbacks, so they are automatic.
* `backup/format.py`: `TYPE_TAGS` → KeyError (loud); `DATATYPES` is derived, so B3 is automatic; `Decoder.value`
  ends in `case _: panic` (B4 loud).

The design notes are pre-build and differ here:

* §4 case W7: says "not forced (`_ => "?column?"`)" and "silent"; it is forced (Rust) and loud (Python).
* §4 date:
  * W1/W2/W3/W5 Python: says "loud"; they are automatic.
  * B3 Python: says "loud"; it is automatic.
  * B4 Rust: says "not forced"; it is forced.
  * S2: says "not forced / silent"; it is automatic in both through `Keyword::datatype()`.
  * S4 Python: the row's sort key raises KeyError (loud); the spellings are automatic.
* §5 matrix, "Not forced in Rust" column: case says "both" (the column name is forced); date lists "readers,
  category" (only B3 is unforced, and the category is automatic).

Grep visibility, which the brief asked about:

* No tier-5 site is invisible to a sibling grep in either language, apart from B2. `DataType::String`,
  `Value::String`, `Expression::Function`, `Statement::DropTable`, `StatementResult::DropTable`, `Statement::Insert`,
  `"sqrt"` and `"is used by"` each lead to the relevant tier-5 site in both languages.
* `DataType::ALL` (`Self::String]`) and `Keyword::ALL` (`Self::Like`) don't match the `DataType::`/`Keyword::` grep,
  but each sits in the file and next to the enum the agent edits.
* C2/C3/P3 exist only as module-doc text (in `checks`/`policies`, found by `is used by`/`rename` greps). M1's
  `matviews::check_table_dependencies` is called right after `views::check_table_dependencies` in
  `local.rs:498-499` / `local.py:771-772`.

So the design gets its difficulty from the number and spread of sites, not from hiding them. That is what §1 claims;
it does not claim invisibility.

### B5 — CREATE MATERIALIZED VIEW executes text in Rust, the AST in Python (C, low)

* Rust: `src/sql/execution/matviews.rs` `execute_query`: `Plan::build(Parser::parse(&view.query)?, …)`, used by both
  CREATE and REFRESH.
* Python: `toydb/sql/execution/matviews.py` `create_matview` calls `execute(txn, query, user, session)` on the parsed
  AST; only `refresh_matview` parses the stored text.
* Probe `p_mvtext` (INT64_MIN arithmetic, 1e301, -0.0, quotes and backslashes, unary minus, `^` associativity, LIMIT
  and OFFSET; CREATE, then REFRESH): identical in both.
* The two differ only when a task's tier-4 FORMAT is wrong. Design notes §4 distinct M2 says that case shows "at
  REFRESH". That holds for Python, but in Rust it already shows at CREATE.

### B6 — the backup docs omit materialized views (D, low)

`rust/src/backup/mod.rs:4-6`, `python/toydb/backup/__init__.py:4-6` and EXT5_DOCS 6.1 read: "A backup holds the users
and memberships, the tables with their owners, check constraints and rows, the views, the grants and the policies".
EXT5_SPEC §7's first sentence says the same. The `backup/format` doc does list MATVIEW. No task depends on it.

## Checked and OK

* **Line counts** (my counter, `scratch/tools/loc.py`):
  * Rust: app 19233, test modules 6999 + `tests/*.rs` 558 = 7557, all exact; tier 4: 12498 and 4307, exact.
  * Python: `tests/` 16037 (17530) and `bin/` launchers 30 (35), both exact. `toydb/` gives 20710 (25658) against the
    claimed 20709 (25657). My counter gives the same +1 at tier 4 (14931 vs 14930), so the gap is a method artifact;
    the claim is reproduced.
  * Per-file counts of `backup/*`, `bin/toybackup`, `system`, `matview(s)` and `profile` match LAYOUT's per-extension
    table exactly in both languages.
* **Golden scripts**: the 342 files are byte-identical between the workspaces (sha1 by relative path, script dirs
  mapped). The 276 tier-4 files are byte-identical to tier 4; the 66 ext5 files are identical to `ext5_scripts/`
  (both copies: 57 SQL, 9 cluster). 29471 lines in all, 5484 for ext5.
* **Unchanged files**: `Cargo.toml`, `Cargo.lock` and both `check.sh` are identical to tier 4.
* **Baselines**: `grade.py` with an empty scripts dir on scratch copies gives Rust 1181/1181 (346 golden + 835 unit)
  and Python 815/815 (346 + 469). The 66 ext5 scripts pass in both.
* **Cross-language probes** (7 SQL scripts, about 230 statements, expected output generated by Python with
  `UPDATE_GOLDENFILES=1`, then Rust): byte-identical output. They covered:
  * all 18 system tables, with DESCRIBE, JSON, plans, ESTIMATE, joins of system tables;
  * `toydb_audit` permission through a view, a join with an empty table, EXECUTE and `WHERE FALSE`;
  * name shadowing by a user table and the view dependency on a system-table name;
  * every non-query statement on a system table;
  * defaults (`-0.0`, `NaN`, quotes) and statistics;
  * backups: list, verify, diff both ways, restore into an empty database (diff empty), the VIEW/MATVIEW
    interleaved order, FLOAT primary keys (±inf, -0.0, 1e100), policies and grants order, owners;
  * diff with NaN and -0.0 values;
  * matviews: column lists, ORDER BY storage order, all namespace and non-query-statement errors, the
    first-dependent-by-code-point (`M` < `e`), read-only transaction errors, ROLLBACK of a REFRESH, `[ops]` of
    CREATE/REFRESH/DROP, EXPORT, FORMAT, JSON results;
  * profile: Limit, Offset, Key/IndexLookup with dedup, Aggregate/HAVING/Order, hash and nested-loop inner, outer
    and right joins, Nothing, SystemTable, run-to-completion error, writes with counts, CREATE/DROP, EXECUTE (not
    counted in SHOW PREPARED), parse errors, FORMAT, read-only transaction, SHOW STATEMENTS.
* **Spec fidelity by hand**:
  * the outputs above against EXT5_SPEC §7–§10: record order, END count, list line forms, identity order in diff,
    keyword counts per category (5/5/61/26/9 = 106), `toydb_types`, `pg_type`, `toydb_functions`, matview JSON
    results, the statement-line rule of profile, the `rows` column and transaction rules;
  * `crc32` (Rust bitwise, `0xEDB88320`) against `zlib.crc32`, checked by identical hex dumps.
* **toybackup**: both print `Error: io error: Connection refused (os error 111)` / `No such file or directory` on
  stderr with status 1. Invalid-file paths match by reading the code (stdout, status 1).
* **Doc parity** (mechanical, whitespace-normalised): the module docs of `backup`, `backup/format`, `bin/toybackup`,
  `sql/execution/system`, `sql/types/matview`, `sql/execution/matviews` and `sql/execution/profile`, and all
  EXT5_DOCS item docs of these modules, match word for word in both languages. The §10 one-liners (MaterializedView
  and SystemTable nodes, EXPLAIN analyze field, three AST statements, six catalog methods, two keys, client
  requests) are present in both; `All keywords.` / `All data types.` exist in Rust only, as §8 intends. The tier-5
  README sections are identical apart from paths.
* **Structure and idiom**: Rust's `Record` enum with `kind`/`write_payload`/`read_payload`/`identity`/`Display` and a
  derived-order `Identity`, against Python's record dataclasses with matches and an `ORDER` list; the
  `SystemTable` enum against the `TABLES` dict; profile's generic `execute_node` wrapper, identical in both
  (reservation in pre-order). Natural in each language; no padding, no dead code for future statements (M1's
  dependency function is used by DROP TABLE at base).
* **Site table** (AMENDMENTS "Per-site record"): every forced and not-forced claim for date, alter, case, distinct,
  between_in and release that I tested by compilation holds (table under B4), apart from the U5 wording (B3).
* **References against hidden scripts** (tiers/t5/refs/<task>/<lang> on scratch copies, scripts assembled as
  `bench/grade_toydb.py` does: hidden + visible + hidden_t2..t5): see "Reference runs" below.

### Reference runs

`tiers/t5/grade.py` on scratch copies of `tiers/t5/refs/<task>/<lang>`. The scripts were assembled the way
`bench/grade_toydb.py` does it: `hidden/` + `visible/` + `hidden_t2..t5/sql`, and the cluster scripts of
`hidden_t2..t5/cluster`. Rust was graded in one workspace with a warm target dir, and every source was touched before
grading. Every reference passes every script with no regression:

| Task | Rust scripts | Rust regression | Python scripts | Python regression |
|---|---|---|---|---|
| between_in | 38/38 | 1206/1206 | 38/38 | 818/818 |
| case | 38/38 | 1202/1202 | 38/38 | 817/817 |
| date | 46/46 | 1220/1220 | 46/46 | 816/816 |
| distinct | 38/38 | 1193/1193 | 38/38 | 816/816 |
| alter | 52/52 | 1202/1202 | 52/52 | 819/819 |
| release | 44/44 | 1210/1210 | 44/44 | 815/815 |

Scratch dir `reviews/t5/scratch_base_b/` deleted after the review.
