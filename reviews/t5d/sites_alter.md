# alter, tier 5d (degraded Python base): per-site reach (6 graded runs)

Sources: the 39 site entries and ids of `reviews/t5/sites_alter.json`; `toydb/tasks/alter/sites_t5.json`;
`ref/t5d-python.patch` and the alter `site_map` in `build_t5d/phase3.json`; the 15 alter rows of
`build_t5d/m1_pass2.json`; `git diff HEAD` (the single commit `baseline`) plus `git status` of each workspace;
`results/t5d_alter_py_*.{json,log}` and `logs/t5d_alter_py_*.checks.jsonl`. I ran nothing and had no transcripts.
Data: `sites_alter.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit; - = n/a. Columns `d:` = t5d (degraded base), `r:` = t5r (clean base, from
`reviews/t5/sites_alter.json`). The conventions are those of tier 5: site 6 (AST Clone) is n/a in Python, and a plan
built without reading the table counts as wrong at the automatic tier-4 site 16 (as for `t5r_rs_smb`).

## Grades

| run | hidden | failing scripts |
|---|---|---|
| sma, smc, oha, ohb, ohc | 49/51 | `alter_changes`, `alter_ext4_cluster` (change log only) |
| smb | 45/51 | the two above, plus `alter_checks_lint`, `alter_describe`, `alter_estimate_lint`, `alter_prepared` |

Regression is 815/815 in all six. On the clean base, `t5r_py_smb/smc/ohb/ohc` failed the same two change-log scripts
and nothing else, `t5r_py_sma` also failed every script that prints an ALTER (COLUMN keyword), and `t5r_py_oha` also
failed the statistics scripts.

## Matrix

| # | site | d:sma | d:smb | d:smc | d:oha | d:ohb | d:ohc | r:sma | r:smb | r:smc | r:oha | r:ohb | r:ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | B digest | ok | ok | ok | ok | ok | ok | wrong | ok | ok | ok | ok | ok |
| 1 | AST rewrite of ADD default | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | JSON result | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | JSON plan | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | C stats follow columns | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok |
| 5 | auto tier-3 (stats/Raft, JSON, export, quoting) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 6 | AST Clone | - | - | - | - | - | - | - | - | - | - | - | - |
| 7 | param-check traversal: default | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 8 | F1 FORMAT | ok | ok | ok | ok | ok | ok | wrong | ok | ok | ok | ok | ok |
| 9 | P1 planned-statement class | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | recording catalog forwards | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 11 | D describe | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 12 | E estimate | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 13 | L1 lint: default | ok | wrong | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 14 | V1 views check | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | C1 change log | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 16 | auto tier-4 (plan cache, etc.) | AUTO | wrong | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 17 | U1 accesses | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 18 | U2 requirement | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 19 | A1 audit name | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | A2 audit class/objects (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | W6 pg tag | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 22 | S1 keyword rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 23 | keyword-pinning tests | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 24 | S2 ALTER category | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 25 | M1 matviews check | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 26 | C2 checks use column | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 27 | P3 policies use column | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 28 | C3 ADD with CHECK | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 29 | C3b prepared subst. of CHECK | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 30 | C3c param check of CHECK | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 31 | C3d lint of CHECK | ok | wrong | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 32 | digest/FORMAT of CHECK (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 33 | U3 owner/grants kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 34 | C5 checks kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 35 | P4 policies kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 36 | R1 EXPLAIN ANALYZE (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | B6 backup (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | S5 sys tables (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Counts (cells, 39 per run)

| | missed | reached_wrong | n/a |
|---|---|---|---|
| t5d Sonnet (sm a-c) | 3 | 3 | 3 |
| t5d Opus (oh a-c) | 3 | 0 | 3 |
| **t5d total** | **6** | **3** | 6 |
| t5r Sonnet (sm a-c) | 3 | 2 | 3 |
| t5r Opus (oh a-c) | 4 | 0 | 3 |
| **t5r total** | **7** | **2** | 6 |

All 6 t5d misses are the change log (site 15), and all 3 wrong cells are in one run, `smb`.

## Per-site observations

* **The 8 sites that m1_pass2 makes unfindable by sibling grep (0 digest, 2 JSON result, 7 expressions, 8 FORMAT,
  9 P1, 18 U2, 19 A1 name, 21 W6 tag) were reached correctly in all 48 cells.** Five of them (0, 2, 8, 19, 21) are
  also silent when missed on the degraded base: `.get` returns `""`/`None`, or getattr returns no lines. Every entry
  uses the local key spelling of its own table: `"alter table"` in digest and privileges, `"altertable"` in json,
  audit, pgwire and ast, `"alter_table"` in session, plan and toysql. Each entry also sits right next to the
  `drop table`/`droptable`/`drop_table` entry. So the agents read each registry and copied the neighbouring entry,
  rather than relying on the class name. Without transcripts I can't say how they got to each table, whether by
  grepping lower-case strings or by reading the module. Content was right everywhere: no run wrote `ADD COLUMN`, and
  that keyword was `t5r_py_sma`'s digest/FORMAT error on the clean base.
* **12 E estimate (newly silent, `case _: pass`) and 11 D describe:** all 6 runs added the arm. These sites are still
  findable through `Plan.CreateTable() | Plan.DropTable()`.
* **13 L1 lint / 31 C3d lint of CHECK: the one degradation-shaped error.** `smb` added `Stmt.AlterTable` to
  `_NOTHING_TO_LINT`. That puts the statement in the dispatch's skip list, so neither the DEFAULT nor the added
  CHECKs are linted, and `alter_checks_lint` and the lint line of `alter_ext4_cluster` print nothing. m1_pass2
  predicted exactly this: in the degraded base, lint is "found only via Stmt.DropTable in _NOTHING_TO_LINT". The
  real handler is the getattr method `_visit_create_table`, which no sibling class name points to. The clean base
  has a `case CreateTable(...)` arm next to the no-op list, and all three t5r Sonnet runs linted correctly there.
  The skip list also turns a loud miss (the getattr `panic`) into a silent wrong. `smb`'s own scripts never ran
  LINT on an ALTER. `sma` and `smc` found `_visit_create_table` and aliased it
  (`_visit_alter_table = _visit_create_table`). All three Opus runs wrote their own `_visit_alter_table` over
  `stmt.expressions()`.
* **16 automatic tier-4 (plan cache) in `smb`: a design defect, not a finding failure.** `smb`'s planner returns
  `Plan.AlterTable(table, action)` without `must_get_table` and defers every check to its new
  `execution/alter.py`. As a result, cached ALTER plans are not invalidated (`alter_prepared`: `2, 1` instead of
  `2, 2`), and DESCRIBE and ESTIMATE of `ALTER TABLE nosuch ...` succeed (`alter_describe` and
  `alter_estimate_lint` abort there). This is the same design as `t5r_rs_smb` on the clean base. Nothing in the
  degradation touches the planner's `build` chain here.
* **15 C1 change log: MISS in all 12 cells, on both bases.** No run touched `changes.py`, and `ALTER` records no
  change. It is silent on both bases: no existing test breaks, and the change log simply has no ALTER rows. `smc` actually ran
  `SHOW CHANGES` after four ALTERs in its own `alter_misc` script and pinned output with no ALTER rows. It saw the
  symptom as plain data and didn't recognise it. I still count it as silent, because nothing failed.
* **4 C statistics:** all 6 t5d runs rename and drop the statistics with the column. On the clean base this was
  `t5r_py_oha`'s one non-change-log miss, so it went the other way here, which is noise at n=3.
* **14/25 views and matviews, 26/27 C2/P3, 28-30 C3:** all reached in all 6 runs, as in t5r sm/oh. The Opus runs
  wrote their own column-use walk (`oha`, `ohb` inline in `local.py`; `ohc` in a new `execution/alter.py`) instead of
  adding `check_column_unused` helpers to `checks.py`/`policies.py` like the Sonnet runs and the reference. These
  sites are unchanged by the degradation (phase3: identical).
* **10 recording catalog, 17 U1, 24 S2, 22/23 keywords:** ok/AUTO everywhere. All runs forwarded `alter_table` in
  `RecordingCatalog`, added `Keyword.Alter` to `STATEMENT_KEYWORDS` (asymmetry K still points at `system.py`) and
  updated the ext5 goldens, `test_lexer.py` and `test_system.py`.
* **Degraded-only dispatch entries outside the site list** (toysql `_RESULT_PRINTERS["alter_table"]`, encoding
  `_TXN_WRITES`, raft `_WRITE_PUT`/`State._apply_alter_table`, plan `_PLAN_FMT["alter_table"]`) were present in all 6
  runs. The scripts that need them pass.

## Conclusion

* **The degradation did not make strong agents miss sites on alter.** t5d has 6 missed and 3 wrong cells; t5r
  Python sm/oh has 7 missed and 2 wrong. Every t5d miss is the change log, which is silent and missed on both bases
  in all 12 runs.
* **The unfindable and newly silent sites were not the ones that were missed.** m1_pass2 lists 8 alter sites as
  unfindable by sibling grep, 5 of them also silent (0, 2, 8, 19, 21). All 6 runs reached all of them with correct
  content. Opus and Sonnet evidently read each string-keyed registry and followed its local key convention.
* **The one degradation-shaped error is `smb`'s lint (13 + 31).** It went to the only place a `DropTable` grep
  finds, the `_NOTHING_TO_LINT` skip list, and the skip list makes the error silent. This is exactly the m1_pass2
  prediction, but it happened in 1 of 6 runs.
* **The other `smb` defect (site 16, planner not reading the table) is a design choice.** The same choice appeared
  on the clean base in Rust, so it is unrelated to the degradation.
* **By model:** Opus had 0 wrong cells on both bases, and its misses were the change log only (3 on t5d; 3 plus
  `oha`'s statistics on t5r). Sonnet had 3 change-log misses on both bases. Its wrong cells moved from `sma`'s
  COLUMN keyword (clean) to `smb`'s lint and plan-cache cells (degraded).
* **Caveats:** with n=3 per cell, these differences are noise-level. `alter_describe` and `alter_estimate_lint`
  abort early in `smb`, so their later lines rest on the code. I had no transcripts, so how each site was found is
  inferred from the code.
