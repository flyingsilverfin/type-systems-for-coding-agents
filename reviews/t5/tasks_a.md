# Tier-5 review: date, release, distinct (reviewer tasks_a)

Scope: the hidden_t5 scripts of `date` (17), `release` (14) and `distinct` (11), plus the hidden, visible and
hidden_t2..t4 scripts that `bench/grade_toydb.py` adds at tier 5. Each line was re-derived from what the agents saw:
the run TASK.md (`runs/t5r_<task>_rs_hla/TASK.md` = SPEC + addendum), the tier-2 README (md5 of the run READMEs
matches `tiers/t2/<lang>/README.md`), the tier-5 base code and its docs, and the visible script. Both references
were graded with `tiers/t5/grade.py` on scratch copies. The Rust sites were checked by mutating the references.

## Findings

| id | class | sev | tasks/langs | affects agents-saw? | summary |
|---|---|---|---|---|---|
| F1 | C | med | release / Python | yes | U5 ("IF NOT EXISTS keeps the owner") is one shared `set_creator` in Rust but three separate `isinstance(..., CreateTable)` checks in the Python session. A Python agent has to find three sites where a Rust agent finds one. This is base structure, not something the language forces. `release_owner_kept_execute` and `_profile` exist only because of the Python copies. |
| F2 | C | low | date / Rust | yes | B3: Rust writes the reverse tag table `tag_type` by hand (`_ => None`, not flagged by the compiler). Python derives `DATATYPES` from `TYPE_TAGS`, so B3 is automatic there. EXT5_AMENDMENTS §backup records and keeps this ("what a careful engineer writes"), but Rust could just as idiomatically derive it from `DataType::ALL`. It costs Rust 4 hidden_t5 scripts when missed. |
| F3 | D | low | all three | no (grading metadata only) | The `sites_t5.json` fields `automatic` and `python_if_missed` are inconsistent: Python-automatic sites are labelled `python_if_missed: "silent"`, and `automatic` sometimes means "Python automatic" and sometimes "both languages automatic". Per-site analysis from these files would be wrong. Nothing reads them yet. |
| F4 | – (obs.) | – | date, both | – | Not an A/B, but it decides grades. The tier-4 line `date_describe` "unknown operand" (`d + (NULL + 1)` → DATE, `(NULL + 1) - d` → INTEGER) is the only failure of `t5r_date_py_oha`. It is also among the failures of `rs_sma`, `py_hla`, `py_sma` and `rs_hla`. Tier-4 POSTRUN_AMENDMENTS already ruled it C (agent fault), and I agree. Tier-5 analysis should use the per-script hidden_t5 results, not overall pass/fail. |

**I found no A and no B in the hidden_t5 scripts of these three tasks, and I agree with PRERUN_AUDIT.md.** Its one B
(the plain `SELECT DISTINCT ... LIMIT 1` in `distinct_profile` that relied on streaming) is correctly removed: the
diff against `tiers/t5/prerun_audit_backup/` shows exactly that line pair and its comment. I found no new B in the
hidden_t2..t4 scripts as they apply at tier 5 either; their tier-4 post-run amendments are in place.

## Details

### F1: Python U5 is three sites (release)

`tiers/t5/python/toydb/sql/execution/session.py`:
- line 220, `execute_profiled`, checks `isinstance(result, ExecutionResult.CreateTable)`;
- line 347, the EXECUTE path, checks `isinstance(result, StatementResult.CreateTable)`;
- line 523, the generic path, checks `isinstance(result, StatementResult.CreateTable)`.

Each of these calls `self.set_owner`. Rust has a single `fn set_creator` (`session.rs:801`), which `execute_plan`
(line 796, used by the plain statement path and by EXECUTE) and the profile path (line 374) both call.

EXT5_AMENDMENTS (code change 2 at about line 1254) unified *what* the Python paths check (the execution result) but
kept three copies. NOTES_t5 for release states the consequence: the mutants P-U5a/b/c each fail exactly one of
`release_owner_kept`, `_execute` and `_profile`, while R-U5 in Rust fails all three at once. So the Python agent has
three places to find; the Rust agent has one, and one edit there passes all three scripts.

This is the "site-finding" quantity the tier measures, and it is set by base structure, not by the language. Options:
- refactor Python to one helper (would invalidate the release Python runs);
- record the asymmetry and weight the three scripts as one site in the analysis (no rerun needed).

A data point: `t5r_release_py_hla` passed all three anyway.

### F2: Rust B3 hand-written reverse table (date)

- Rust: `backup/format.rs` `tag_type` is `match tag { 1..=4 => .., _ => None }`.
- Python: `backup/format.py` derives `DATATYPES` from `TYPE_TAGS`.

Verified by mutation: removing only `5 => Some(DataType::Date)` from the Rust reference compiles cleanly (`cargo
check --lib`, no warnings). The amendments recorded this as intended (EXT5_AMENDMENTS about lines 829 and 846, and
row 1520). I list it only because it is a structural Rust/Python asymmetry that decides 4 of the 17 date hidden_t5
scripts (`date_bk_read_type`, `date_bk_read_values`, `date_bk_restore_diff`, `date_t5_cluster`). Keep it, but name it
in the analysis.

### F3: sites_t5.json labels

Examples:
- date W1–W5 (Python automatic): `automatic: true`, `python_if_missed: "silent"`.
- date B3 and S1 (Python automatic): `automatic: false`, `python_if_missed: "silent"`.
- distinct W7 (Python automatic, Rust forced): `automatic: false`.
- distinct S1 (Python automatic): `python_if_missed: "existing test"`.

The vocabulary has no "automatic" value for Python and no per-language `automatic`. The notes in the same entries
and the NOTES_t5 tables are right. Fix the JSON before anyone computes per-site statistics from it.

### Site columns (`rust_compiler_flags`) verified by mutation

All mutations were done on scratch copies of the references with warm targets, using `cargo check --lib`.

- **date**:
  - Deleting the 7 flagged arms (`of_datatype`, `encode_text`, `encode_binary`, `read_field`, `type_tag`,
    `write_value`, `read_value`) gives exactly 7 × E0004, at `backup/format.rs:453/490/529`,
    `pgwire/connection.rs:977` and `pgwire/types.rs:85/103/118`.
  - Deleting the 3 unflagged changes (`tag_type` 5, `DataType::ALL`, `Keyword::ALL`) compiles cleanly.
- **release**:
  - Reverting the privileges `Insert` arm, `set_creator`'s `created: true` and the 6 `FUNCTIONS` rows (all
    `rcf=false`) compiles cleanly.
  - C4 (`rcf=true`): dropping `if_not_exists` from the executor's `Plan::CreateTable` pattern gives E0027. This
    holds only for designs that add a field to `Plan::CreateTable`, as the notes say.
- **distinct**:
  - Reverting W7 to `Function(name, _)` gives E0023 at `pgwire/connection.rs:832`.
  - Removing `Distinct` from `Keyword::ALL` compiles cleanly.

The tier-5 files touched by each reference patch all map to listed sites, and no touched site is missing:
- date: Rust `pgwire/{types,connection}.rs`, `backup/format.rs`, `value.rs` ALL, `lexer.rs` ALL, plus tests and
  ext5 scripts; Python `backup/format.py` only.
- release: `privileges`, `executor` + `session`, `system`.
- distinct: Rust `pgwire/connection.rs` and `lexer` ALL; Python none.

Every hidden_t5 script is listed under a tier-5 site, and every listed script exists.

## Checked and OK

- **Patches = refs.** `diff -ruN` of base vs ref (timestamps stripped) equals `tasks/<task>/ref/t5-<lang>.patch`
  for all 6 refs.
- **Reference grades** (`grade.py`, full hidden + visible + hidden_t2..t5 set, as `grade_toydb.py` combines them):

  | ref | scripts | regression | ok |
  |---|---|---|---|
  | date Rust | 46/46 | 1220/1220 | true |
  | date Python | 46/46 | 816/816 | true |
  | release Rust | 44/44 | 1210/1210 | true |
  | release Python | 44/44 | 815/815 | true |
  | distinct Rust | 38/38 | 1193/1193 | true |
  | distinct Python | 38/38 | 816/816 | true |

  There are no regression failures, and both languages pass the same expected files, so their script output is
  byte-identical.
- **Doc parity.** The module docs that decide the tested lines are identical in both bases after normalising
  whitespace: `pgwire/types`, `pgwire/connection`, `backup/format`, `backup/mod`, `system`, `privileges`,
  `types/user`, `checks`, `policies`, `profile`, `matviews`, `audit`, `estimate`, `describe`.
- **date**, each line traced to its source:
  - text 25 / -1 ("every data type added later"); text = display; binary = UTF-8; OID 1082 unsupported (the
    explicit OID list); COPY field "as IMPORT reads it"; `?column?` for the DATE literal (SPEC calls it a literal;
    the doc excludes literals);
  - tag 5 ("next unused"); value = display as a string; `toydb_types` sorted by tag (`system.rs:536`); spellings from
    `Keyword::datatype()` (the base `parse_datatype` uses it, so the natural port reaches it);
  - category `type`; `toydb_columns.default_value` via tier-3 `sql_literal`; statistics display;
  - CHECK and policy text via tier-4 canonical text; the policy evaluated row by row ("Plans don't change"), so
    bob's `d = '2024-01-14'` on an indexed column errors;
  - all date arithmetic recomputed (e.g. 45, -2912808, 238, 366, 301, 248).
- **release**:
  - accesses in text order, target first; dst insert and dst read both listed; `nosuch (read)` recorded but
    unchecked, system tables skipped (the base `collect_reads` precedent, reached by recursing into the query);
  - the privilege check comes before planning (`1 / 0`); the audit classes and sequence numbers;
  - the owner is kept (user doc); the CHECKs of an existing table are ignored (checks doc plus SPEC "exactly the
    error ... today");
  - CHECKs of all rows before key and NULL checks; each row's CHECK, then its policy (`n * 6` → policy error);
  - pgwire names and tags (`CREATE TABLE` for a no-op, by "every other result ... statement's name"); `INSERT 0 0`
    on re-execute; Describe `NoData`;
  - backup record counts 7 and 13; matview/view IF NOT EXISTS errors (SPEC: only "table ... already exists"
    becomes success);
  - profile counts and estimates (the Insert estimate was fixed at tier 4: `release_estimate`).
- **distinct**:
  - profile estimates: every Distinct input ≤ the product of its column groups, so the "input" reading and the
    "min(rows, groups)" reading agree on every line (recomputed);
  - row counts; the plan positions from SPEC_t2;
  - pgwire names and types, and binary rows; audit seq 1–17 and the count(DISTINCT) values 8/10/17; CHECK and
    policy errors as in WHERE; backup and matview stored text;
  - the matview-before-view order in `distinct_backup` (base behaviour; the doc is loose about it).
- **Agent results so far**, 8 graded in scope:
  - The date backup failures of `rs_hla`, `rs_sma`, `py_hla` and `py_sma` are agents writing the date as an 8-byte
    day count, against the `backup/format` doc ("its display in query results as a string"). These are legitimate
    failures.
  - `release_rs_hla` missed U5 and S3, as designed (silent).
  - `release_py_hla` passed every release hidden_t5 script.

  None of the failures turns on an A or B line.

The scratch directory `reviews/t5/scratch_tasks_a/` was deleted after the runs.
