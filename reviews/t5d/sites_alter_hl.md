# alter, tier 5d (degraded Python base): per-site reach, Haiku-low runs

Sources: the 39 site entries and ids of `reviews/t5/sites_alter.json`; `toydb/tasks/alter/sites_t5.json`;
`ref/t5d-python.patch` and the alter `site_map` in `build_t5d/phase3.json`; the 15 alter rows of
`build_t5d/m1_pass2.json`; `git diff HEAD` (the single commit `baseline`) plus `git status` of each workspace;
`results/t5d_alter_py_hl*.{json,log}`; the three run transcripts (only to see how sites were found). I ran nothing.
Data: `sites_alter_hl.json`. The Sonnet/Opus analysis is in `sites_alter.md`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit; - = n/a. Columns: `d:` = t5d Python (degraded base), `py:` = t5r Python, `rs:` = t5r Rust (clean base,
from `reviews/t5/sites_alter.json`). I kept the tier-5 conventions. Site 6 (AST Clone) is n/a in Python. A CHECK
sub-site that a rejection of CHECK in ADD makes unobservable is n/a.

## Grades

| run | hidden | failing scripts beyond the COLUMN-keyword ones (digest/FORMAT/prepared/ext_cluster) |
|---|---|---|
| d:hla | 32/51 | changes, checks_add/columns/params/prepared/lint, estimate_lint, ext_stats(_txn), sys_tables, views, matviews, policies_columns, ext4_cluster |
| d:hlb | 36/51 | checks_add/columns/format/params/prepared/lint, estimate_lint, views, matviews, policies_columns, ext4_cluster |
| d:hlc | 37/51 | changes, checks_lint, estimate_lint, ext_stats(_txn), sys_tables, ext4_cluster |
| py:hla/hlb/hlc (clean) | 31 / 33 / 35 | |
| rs:hla/hlb/hlc (clean) | 33 / 36 / 33 | |

Regression is 815/815 in all three t5d runs. Every t5d Haiku run fails `alter_format`, `alter_ext_digests`, `alter_prepared`
and `alter_ext_cluster` on the `COLUMN` keyword alone (sites 0 and 8).

## Matrix

| # | site | d:hla | d:hlb | d:hlc | py:hla | py:hlb | py:hlc | rs:hla | rs:hlb | rs:hlc |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | B digest | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | ok |
| 1 | AST rewrite of ADD default | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | JSON result | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | JSON plan | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | C stats follow columns | wrong | ok | wrong | wrong | wrong | ok | wrong | wrong | wrong |
| 5 | auto tier-3 (stats/Raft, JSON, export, quoting) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 6 | AST Clone | - | - | - | - | - | - | ok | ok | ok |
| 7 | param-check traversal: default | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 8 | F1 FORMAT | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong | wrong |
| 9 | P1 planned-statement class | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | recording catalog forwards | ok | ok | ok | - | ok | ok | - | ok | ok |
| 11 | D describe | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 12 | E estimate | ok | ok | ok | MISS | ok | ok | ok | ok | ok |
| 13 | L1 lint: default | wrong | wrong | wrong | wrong | ok | wrong | wrong | ok | wrong |
| 14 | V1 views check | MISS | MISS | ok | MISS | MISS | MISS | MISS | ok | MISS |
| 15 | C1 change log | MISS | ok | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 16 | auto tier-4 (plan cache, etc.) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | wrong | AUTO |
| 17 | U1 accesses | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 18 | U2 requirement | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 19 | A1 audit name | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 20 | A2 audit class/objects (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | W6 pg tag | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 22 | S1 keyword rows | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 23 | keyword-pinning tests | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 24 | S2 ALTER category | ok | ok | ok | ok | ok | ok | MISS | ok | ok |
| 25 | M1 matviews check | MISS | MISS | ok | MISS | MISS | MISS | MISS | ok | MISS |
| 26 | C2 checks use column | MISS | MISS | ok | ok | MISS | MISS | ok | ok | MISS |
| 27 | P3 policies use column | MISS | MISS | ok | MISS | MISS | MISS | ok | ok | MISS |
| 28 | C3 ADD with CHECK | MISS | wrong | ok | ok | wrong | wrong | ok | wrong | MISS |
| 29 | C3b prepared subst. of CHECK | MISS | - | ok | ok | - | - | ok | ok | ok |
| 30 | C3c param check of CHECK | MISS | ok | ok | ok | - | - | ok | ok | ok |
| 31 | C3d lint of CHECK | wrong | wrong | wrong | wrong | - | - | wrong | ok | wrong |
| 32 | digest/FORMAT of CHECK (auto) | AUTO | AUTO | AUTO | AUTO | - | - | AUTO | AUTO | AUTO |
| 33 | U3 owner/grants kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 34 | C5 checks kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 35 | P4 policies kept (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 36 | R1 EXPLAIN ANALYZE (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 37 | B6 backup (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 38 | S5 sys tables (auto) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Counts (cells, 39 per run)

| | missed | reached_wrong | n/a | missed + wrong |
|---|---|---|---|---|
| **t5d Python Haiku (hl a-c)** | **13** (8 / 4 / 1) | **15** (5 / 5 / 5) | 4 | 28 |
| t5r Python Haiku (hl a-c) | 15 (5 / 5 / 5) | 13 (5 / 4 / 4) | 12 | 28 |
| t5r Rust Haiku (hl a-c) | 11 (4 / 1 / 6) | 14 (5 / 5 / 4) | 1 | 25 |

The n/a counts differ because two clean Python runs rejected CHECK in ADD at parse time, which makes 29-32 n/a.
Per applicable cell, t5d is at 28/113 and t5r Python at 28/105. For comparison, t5d Sonnet/Opus (`sites_alter.md`) had
6 missed and 3 wrong cells in 6 runs.

How the 13 t5d misses split: 12 are `silent`, and 1 is `loud_seen`: hla's change log (15), which the agent wrote and then
reverted. None is `loud_unexercised`.

## Per-site observations

* **The sites that m1_pass2 calls unfindable by sibling grep (0, 2, 7, 8, 9, 18, 19, 21) were all reached in every
  t5d Haiku run, with the right local key** (`"alter table"` in digest/privileges, `"altertable"` in
  json/ast/audit/pgwire, `"alter_table"` in session). The transcripts show three ways in:
  * `hla` ran `grep -rni "droptable\|drop_table"`, which returns every lower-case key except `"drop table"`. It then
    found `_REQUIREMENTS["drop table"]` (18) by following the `unknown statement` panic traceback from the visible
    script.
  * `hlc` found `_UNPLANNED_KEYWORDS` (9) the same way, through the `unplanned_keyword` panic on `EXPLAIN ALTER`. It
    later picked up `_TAGS`/`visit_drop_table` with a broad `drop_table|droptable|DropTable|drop table` grep.
  * `hlb` read each registry whose line numbers its `DROP`/`DropTable` greps had shown.

  So the two loud unfindable sites (9, 18) were caught by their panics, and the silent ones (2, 19, 21) by
  case-insensitive or broad greps. Content was right in all of these except 0/8.
* **0 B digest / 8 F1 FORMAT: wrong in 3/3, the same as in 3/3 clean Python Haiku runs and 2/3 / 3/3 Rust ones.** The
  entry is in the right registry under the right key, but it writes `ADD COLUMN` / `DROP COLUMN` / `RENAME COLUMN`.
  This is a spec-reading error, not a degradation effect. `hlb` even printed the digest and FORMAT of three ALTERs in
  a probe and accepted `COLUMN`.
* **13 L1 lint / 31 C3d: wrong in 3/3 on t5d, against 2/3 on clean Python (hlb was ok) and 2/3 in Rust.** All three t5d
  runs added `Stmt.AlterTable` to `_NOTHING_TO_LINT`, the only place a `DropTable` grep finds in the degraded lint.py.
  That matches m1_pass2's prediction. The skip list also turns the loud getattr `panic` into a silent wrong. `hlb`'s
  own grep listed `lint.py:184 def _visit_create_table`, and it still chose the skip list. `hlb`'s probe
  `LINT ALTER TABLE t ADD c INT` (no DEFAULT) returned no rows, which looked right. On the clean base the same mistake
  was already the modal Haiku answer (`AlterTable()` added to the no-op `case`), so the degradation pushed 2/3 to 3/3.
* **12 E estimate (newly silent, `case _: pass`): reached in 3/3**, against a miss in clean `py:hla`, where it was a
  loud panic. It is still findable through `Plan.CreateTable() | Plan.DropTable()`, and every run extended that arm.
* **15 C1 change log: reached by `hlb`. This is the first Haiku cell to reach it on any base** (0/6 on clean, and 0/12
  for Sonnet/Opus on t5d and t5r Python). `hlb` grepped `ChangeKind\.`, added `ChangeKind.AlterTable` and
  `_OP_NAMES`, and updated the pinned `test_changes.test_kind` list. `hla` also implemented it, but `check.sh` then
  failed `test_changes.test_kind` (kind list pinned). Instead of updating the pin, `hla` removed the change log, and
  its final summary says so ("does not record a SHOW CHANGES entry because test_changes pins the change-kind list").
  That is the one `loud_seen` miss. `hlc`'s broad grep showed `local.py:763 self.record(..., ChangeKind.DropTable)`,
  and `hlc` didn't follow it (silent). Phase3 lists `_OP_NAMES` as a degraded table, but every run that found
  `ChangeKind` filled it in, so the degradation did not cause these misses.
* **14/25/26/27 views, matviews, CHECK and policy dependency checks:**
  * `hlc` reached all four, while 0/3 clean Python Haiku runs reached 14/25. It found them by grepping
    `"added later|drop or rename|alter"`, which hits the module docstrings of `matviews.py`/`views.py`/`audit.py`
    ("that changes a table's definition, also one added later, fails..."). It then wrote its own `execution/alter.py`
    with the four checks.
  * `hla` and `hlb` missed all four, silently: no script of theirs created a view, CHECK or policy.

  These modules are identical in the degraded base (phase3), so the split is run-to-run variance.
* **28-30 C3 ADD with CHECK:**
  * `hla` is the one new kind of miss: the parser accepts CHECK, and `build_alter_table` builds the `Column`
    without its checks, so the CHECKs are dropped with no error. That cascades to 29 (transform maps only the default)
    and 30 (`expressions()` returns only the default). `alter_checks_add` succeeds where it should fail. This is the
    same failure as clean `rs:hlc`, and the code involved (planner, `checks.py`) is not degraded.
  * `hlb` rejected CHECK in the planner ("CHECK constraints can't be added by ALTER TABLE"), the same choice as clean
    `py:hlb/hlc`, which rejected at parse. Because `hlb` rejects after parsing, its correct parameter check (30) is
    observable (`alter_checks_params` differs only by `COLUMN`), while 29 is n/a.
  * `hlc` implemented C3 fully, in `alter.py`.
* **4 C statistics:** `hla` and `hlc` deliberately delete the statistics on every ALTER ("they describe the old
  columns"). That is the same as clean `py:hla` and all three Rust runs. `hlb` moves and drops them with the column.
  No run's own scripts ran `SHOW STATISTICS`, so the error is silent. Its effects show in `alter_ext_stats(_txn)`,
  `alter_sys_tables` (site 38 stays AUTO) and the estimates in `alter_estimate_lint`.
* **10 recording catalog: ok in 3/3.** All three put `alter_table` on the abstract `Catalog`. `hla` was forced to
  forward it in `RecordingCatalog` by the existing `prep_*` scripts' `Can't instantiate abstract class` TypeError.
  Clean `py:hla` put it on `Transaction` only (n/a).
* **16 plan cache, 17 U1, 24 S2, 22/23 keywords, 33-38:** ok/AUTO everywhere. All planners read the table through the
  catalog, so `alter_prepared`'s cache counts are right, and its only diffs are `COLUMN`.
* **Degraded-only dispatch entries outside the site list** (toysql `_RESULT_PRINTERS["alter_table"]`, `_TXN_WRITES`,
  raft `_WRITE_PUT["altertable"]` and getattr `State._apply_alter_table`, plan `_PLAN_FMT["alter_table"]`) were present
  in all 3 runs. `hla` and `hlb` both put the new Raft deserializer arm after the base's final `case _:` (a
  SyntaxError, `wildcard makes remaining patterns unreachable`) and fixed it on the first run.

## Conclusion

* **The degradation did not make Haiku miss more sites on alter.** t5d Haiku has 13 missed and 15 wrong cells (28
  in total). Clean Python Haiku has 15 and 13 (also 28), and clean Rust Haiku has 11 and 14. Haiku's error budget is
  about 9 cells per run on every base. Run-to-run spread is larger than any base effect: on t5d, hlc missed 1 site
  and hla missed 8.
* **The sites m1_pass2 flags were not the ones missed.** All 8 unfindable-by-grep sites were reached, with the right
  key, in 3/3 runs. The loud ones (9, 18) were found through their panics. The silent ones (2, 19, 21) were found
  through case-insensitive or broad greps. The newly silent E estimate (12) was reached 3/3. 0/8 are wrong on content
  (`COLUMN`), as on the clean base.
* **The one degradation-shaped effect is lint (13 + 31): 3/3 wrong, against 2/3 on clean.** All three runs took the
  `_NOTHING_TO_LINT` skip list, which is what a `DropTable` grep finds, and the skip list makes the error silent. This
  is m1_pass2's prediction. On t5d it hit every Haiku run, but only 1 of 6 Sonnet/Opus runs.
* **What Haiku missed is the same set as on the clean base, and all of it is unchanged code:** views/matviews and
  CHECK/policy dependency checks (14, 25-27), the change log (15) and the CHECK half of ADD (28-30). 12 of the 13
  misses are silent. The exception is `hla` reverting its own change log to satisfy a pinned unit test.
* **Caveats:** n=3 per column. The CHECK n/a convention moves cells between n/a and missed/wrong, so applicable-cell
  rates (28/113 t5d, 28/105 t5r Python) are the fairer comparison. Statuses rest on the code and the graded diffs.
  The transcripts were used only to see how sites were found and whether failures were seen.
