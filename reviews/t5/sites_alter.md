# Tier 5 per-site reach: alter

18 graded runs (Rust/Python x Haiku-low, Sonnet-medium, Opus-high x a/b/c), 39 site entries from
`toydb/tasks/alter/sites_t5.json` (ids are list indices; entry 5 and 16 bundle the automatic tier-3/tier-4 sites).
I classified each cell from the agent's `git diff HEAD` (the only commit is "baseline") plus untracked files, and then
checked it against the failing-script diffs in `results/t5r_alter_*.log`. JSON: `sites_alter.json`. Rust cells also
carry `compiler_forced`. Python cells carry `visible_red`, which is true where the visible `alter_table` script or an
existing test goes red if the site is missed: digest, U1, U2, A1 (all panic for admin), the recording catalog (ABC
instantiation) and the keyword tables (asymmetry K).

Legend: ok = reached and correct; AUTO = the base handles it with no edit; wrong = edited (or forced) but the content
is wrong; MISS = no relevant edit; - = n/a. "rs flag" = `rust_compiler_flags`.

| id | site | rs flag | rs_hla | rs_hlb | rs_hlc | rs_sma | rs_smb | rs_smc | rs_oha | rs_ohb | rs_ohc | py_hla | py_hlb | py_hlc | py_sma | py_smb | py_smc | py_oha | py_ohb | py_ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | B digest | Y | wrong | wrong | ok | ok | ok | ok | ok | ok | ok | wrong | wrong | wrong | wrong | ok | ok | ok | ok | ok |
| 1 | AST rewrite of ADD default | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | JSON result | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | JSON plan | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | C stats follow columns |  | wrong | wrong | wrong | ok | ok | ok | ok | ok | ok | wrong | wrong | ok | ok | ok | ok | MISS | ok | ok |
| 5 | auto tier-3 (stats/Raft, JSON, export, quoting) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 6 | AST Clone | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | - | - | - | - | - | - | - | - | - |
| 7 | param-check traversal: default | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 8 | F1 FORMAT | Y | wrong | wrong | wrong | ok | ok | ok | ok | ok | ok | wrong | wrong | wrong | wrong | ok | ok | ok | ok | ok |
| 9 | P1 planned-statement class | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | recording catalog forwards | Y | - | ok | ok | ok | ok | ok | - | ok | ok | - | ok | ok | ok | ok | ok | ok | ok | ok |
| 11 | D describe | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 12 | E estimate | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | ok | ok | ok | ok |
| 13 | L1 lint: default | Y | wrong | ok | wrong | ok | ok | ok | ok | ok | ok | wrong | ok | wrong | ok | ok | ok | ok | ok | ok |
| 14 | V1 views check |  | MISS | ok | MISS | ok | ok | ok | ok | ok | ok | MISS | MISS | MISS | ok | ok | ok | ok | ok | ok |
| 15 | C1 change log |  | MISS | MISS | MISS | ok | ok | ok | MISS | MISS | ok | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 16 | auto tier-4 (plan cache, etc.) |  | AUTO | wrong | AUTO | AUTO | wrong | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 17 | U1 accesses | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 18 | U2 requirement | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 19 | A1 audit name | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | A2 audit class/objects (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | W6 pg tag | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 22 | S1 keyword rows |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 23 | keyword-pinning tests |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 24 | S2 ALTER category |  | MISS | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 25 | M1 matviews check |  | MISS | ok | MISS | ok | ok | ok | ok | ok | ok | MISS | MISS | MISS | ok | ok | ok | ok | ok | ok |
| 26 | C2 checks use column |  | ok | ok | MISS | ok | ok | ok | ok | ok | ok | ok | MISS | MISS | ok | ok | ok | ok | ok | ok |
| 27 | P3 policies use column |  | ok | ok | MISS | ok | ok | ok | ok | ok | ok | MISS | MISS | MISS | ok | ok | ok | ok | ok | ok |
| 28 | C3 ADD with CHECK |  | ok | wrong | MISS | ok | ok | ok | ok | ok | ok | ok | wrong | wrong | ok | ok | ok | ok | ok | ok |
| 29 | C3b prepared subst. of CHECK |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | - | - | ok | ok | ok | ok | ok | ok |
| 30 | C3c param check of CHECK |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | - | - | ok | ok | ok | ok | ok | ok |
| 31 | C3d lint of CHECK |  | wrong | ok | wrong | ok | ok | ok | ok | ok | ok | wrong | - | - | ok | ok | ok | ok | ok | ok |
| 32 | digest/FORMAT of CHECK (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | - | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 33 | U3 owner/grants kept (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 34 | C5 checks kept (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 35 | P4 policies kept (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 36 | R1 EXPLAIN ANALYZE (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | B6 backup (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | S5 sys tables (auto) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Headline counts (cells, of 39 per run)

| | missed | reached_wrong | n/a |
|---|---|---|---|
| Rust Haiku (hl a-c) | 11 | 14 | 1 |
| Rust Sonnet (sm a-c) | 0 | 1 | 0 |
| Rust Opus (oh a-c) | 2 | 0 | 1 |
| **Rust total** | **13** | **15** | 2 |
| Python Haiku | 15 | 13 | 12 |
| Python Sonnet | 3 | 2 | 3 |
| Python Opus | 4 | 0 | 3 |
| **Python total** | **22** | **15** | 18 |

Split by `rust_compiler_flags`:
* **Flagged sites:** Rust has 0 missed and 7 wrong. Python has 1 missed and 10 wrong.
* **Unflagged sites:** Rust has 13 missed and 8 wrong. Python has 21 missed and 5 wrong.
* **Without the change log (site 15):** Rust has 8 missed and Python 13, all but one (py_oha stats) by Haiku.

## Per-site observations

* **15 C1 change log** is the dominant miss: all 9 Python runs and 5/9 Rust runs (all three Haiku, rs_oha, rs_ohb).
  It is silent in both languages: no existing test breaks, and an ALTER simply records nothing. Only the Sonnet Rust
  runs and rs_ohc added `Change::AlterTable` to `changes.rs` and called `record` in `local.rs`. No Python run
  touched `changes.py`. This one site accounts for 9 of Python's 22 misses and makes every Python run fail
  `alter_changes` and `alter_ext4_cluster`. It is the only miss in rs_hlb, rs_oha, rs_ohb, py_ohb, py_ohc, py_sma, py_smb and py_smc.
* **14 V1 views / 25 M1 matviews** were always missed together, and only by Haiku: rs_hla, rs_hlc and all three
  Python Haiku runs. rs_hlb is the one Haiku run that found them, by calling `views::` and
  `matviews::check_table_dependencies` from its own `execution/alter.rs`.
* **26 C2 / 27 P3** (column used by a CHECK or a policy) were missed only by Haiku:
  * Rust: rs_hlc missed both.
  * Python: py_hlb and py_hlc missed both, and py_hla missed P3 only. py_hla wrote a CHECK-only
    `check_column_unused`.
  * rs_hla's `alter_checks_columns` failure comes from its missing views check, not from C2.
* **28 C3 ADD COLUMN with CHECK** went wrong in three different ways, all in Haiku runs:
  * rs_hlc fell into the documented trap. Its planner builds `Column` field by field, so the parsed CHECKs are
    silently dropped: missed.
  * py_hlb and py_hlc deliberately rejected CHECK in ADD: `parse_create_table_column(allow_check=False)` and
    `"CHECK constraints can't be added to column"`. These are reached_wrong. I marked their dependent sites 29-32 n/a
    rather than counting the same decision four more times. py_hlb's transform and `expressions()` also leave out
    `checks`.
  * rs_hlb handles CHECK but plans the conditions before the NOT NULL-default row check, so the first error is wrong.
* **0 B digest / 8 F1 FORMAT:** writing `ADD COLUMN` / `DROP COLUMN` / `RENAME COLUMN` instead of leaving COLUMN
  out is the main content error, and it shows up in both languages.
  * Digest wrong: rs_hla, rs_hlb, py_hla, py_hlb, py_hlc, py_sma.
  * FORMAT wrong: those six runs plus rs_hlc, whose digest is right but whose FORMAT is wrong.
  * In Rust the arms are compiler-forced. Only the string is wrong, and it fails up to 8 hidden scripts per run (every script that prints an ALTER).
* **13 L1 / 31 C3d lint:**
  * rs_hla, rs_hlc, py_hla and py_hlc put ALTER in the no-op arm, so neither the DEFAULT nor the CHECKs are linted.
    In Rust that arm is compiler-forced, and the agent answered with `| AlterTable { .. }`.
  * In py_hlc I counted only 13, because its CHECKs never reach lint (n/a for 31).
  * Everyone else either reused the CreateTable arm (Python) or chained `default.iter().chain(&column.checks)` (Rust).
* **4 C statistics:**
  * Three Rust Haiku runs and py_hla deliberately delete the whole statistics key on ALTER (reached_wrong).
  * py_hlb computes statistics for the added column (wrong).
  * py_oha never touched statistics, so they stay keyed by the old names: missed. This is the only non-change-log
    miss by a non-Haiku model.
* **12 E estimate:** py_hla left `estimate.py` alone. Its `case _: panic` fires on ESTIMATE and EXPLAIN ANALYZE of
  ALTER, which also fails `alter_audit_names`, `alter_profile` and `alter_prepared`. In Rust this arm is
  compiler-forced, so it is the one Haiku miss that the Rust compiler prevented on this task.
* **24 S2 ALTER category:** rs_hla is the only miss. Once its `Keyword::ALL` entries made `sys_language` red, it
  regenerated the golden with `'ALTER', 'reserved'`. All 9 Python runs added `Keyword.Alter` to
  `STATEMENT_KEYWORDS`, which is asymmetry K: their goldens went red at once and pointed at `system.py`. S1 (22) was
  done by all Rust runs even though it is not forced, and all 18 runs updated the keyword-pinning tests (23).
* **10 recording catalog:** rs_hla, rs_oha and py_hla put `alter_table` on the Transaction trait/class, so the
  recording catalog is never involved. I marked those cells n/a. Every other run forwarded the method, which is
  compiler-forced in Rust.
* **16 automatic tier-4:** rs_hlb and rs_smb build the ALTER plan without reading the table, deferring every check to
  execution. Two things follow, and I count both as a design defect at this automatic site:
  * Cached ALTER plans are not invalidated. `alter_prepared` shows plans `2, 1` instead of `2, 2`.
  * DESCRIBE and ESTIMATE of `ALTER TABLE nosuch ...` succeed. Those two scripts abort there, so the describe (11)
    and estimate (12) arms themselves are right.
* **Forced Rust sites:** these are 0-3, 6-13 and 17-21. They have no misses by construction, and their content was
  right except digest, FORMAT and lint above. U1 (`AccessKind::Alter`), U2, A1, W6 and JSON were correct in all 18
  runs.
* **Automatic sites:** 5, 20 and 32-38 held in every run where they were reachable. py_hla's `alter_profile` and the
  `toydb_statistics` part of `alter_sys_tables` fail through sites 12 and 4, not through R1 or S5.

## Conclusion

* **Finding sites does get hard again at ~19k lines, but only for Haiku and the change log.** Sonnet and Opus missed
  just 9 cells across their 12 runs. Eight of those are the change log, and the ninth is py_oha's
  statistics. Haiku missed 26, spread over views, matviews, C2, P3, C3, statistics, estimate and category.
* **The compiler removes misses but not content errors.** On compiler-flagged sites Rust had 0 misses against
  Python's 1 (py_hla estimate). Wrong content was about the same in both languages: 7 vs 10 cells, mostly the
  COLUMN-keyword digest/FORMAT and the no-op lint arm. A forced arm gets reached, then filled with a plausible wrong
  answer.
* **The unflagged sites carry the difference, and there Rust did slightly better.** Rust missed 13, Python 21.
  Without the change log the gap is 8 vs 13. That comes mostly from rs_hlb finding the views, matviews, C2 and P3
  checks that every Python Haiku run missed. With n=3 per cell this is weak evidence, not a language effect I would
  claim.
* **The change log is silent in both languages and the clearest finding-failure.** Rust Sonnet found it 3/3 and
  Python Sonnet 0/3. Opus found it in 1/3 Rust runs and 0/3 Python runs. Nothing visible points to it in either
  language, and I can't explain the Rust/Python difference from the code.
* **Asymmetry K showed up as expected.** rs_hla is the only S2 miss, and every Python run got S2 right.
* **By model:**
  * Opus: no wrong content at all. Its misses are only the change log (5 of 6 runs) plus py_oha's statistics.
  * Sonnet: near-perfect in Rust (only rs_smb's plan-cache design defect). In Python: three change-log misses, plus
    py_sma's COLUMN keyword (wrong).
  * Haiku: both missed and wrong in both languages, about equally (Rust 11 missed / 14 wrong, Python 15 / 13).

Caveats: several failing scripts abort at the first unexpected success, for example `alter_views`, `alter_matviews`,
`alter_describe` and `alter_checks_add`. Later lines of those scripts are unverified for those runs, and the cells
there rest on the code. Sites 29-30 in rs_hlc and py_hla are judged from the code only, because C3 hides them (rs_hlc)
or because they pass.
