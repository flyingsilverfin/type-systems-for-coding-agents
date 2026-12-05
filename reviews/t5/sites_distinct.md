# Tier 5 per-site reach: distinct

Data: `sites_distinct.json` (same directory). There are 32 sites (ids = indexes in `toydb/tasks/distinct/sites_t5.json`) and 18 runs.
Each status comes from the agent's `git diff HEAD` (the single commit "baseline") and the failing-script diffs in
`results/t5r_distinct_*.log`.

Cells: `ok` = edited correctly, `AUTO` = no edit needed in this language with this run's design, `wrong` = edited but
the content is wrong, `MISS` = needed an edit and got none, `miss*` = the site has no code of its own and is broken
only because an upstream site was missed (`derived_from` in the JSON). `Rf` = `F` if the site is
compiler-flagged in Rust. None of these sites is n/a in any run.

Grades (hidden passed/37): rs hla 33, hlb 37, hlc 32, sma 35, smb 33, smc 37, oha/ohb/ohc 37;
py hla 33, hlb 26, hlc 17, sma/smb/smc 37, oha 37, ohb 35, ohc 37.

| id | site | Rf | rs hla | rs hlb | rs hlc | rs sma | rs smb | rs smc | rs oha | rs ohb | rs ohc | py hla | py hlb | py hlc | py sma | py smb | py smc | py oha | py ohb | py ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | stmt rewrite keeps Select.distinct | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 1 | expr rewrite keeps Function DISTINCT | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | digest SELECT DISTINCT | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | MISS | ok | ok | ok | ok | ok | ok |
| 3 | digest f(DISTINCT x) | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | MISS | ok | ok | ok | ok | ok | ok |
| 4 | digest/format precedence | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | JSON node distinct | F | wrong | ok | wrong | ok | wrong | ok | ok | ok | ok | ok | wrong | wrong | ok | ok | ok | ok | ok | ok |
| 6 | JSON aggregate op | F | ok | ok | ok | wrong | ok | ok | ok | ok | ok | ok | MISS | MISS | ok | ok | ok | ok | wrong | ok |
| 7 | t3 generic (JSON results, quoting, stats) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | F1 format SELECT DISTINCT | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | ok | ok |
| 9 | F2 format f(DISTINCT x) | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | views/prepared/lint text (via F1/F2) |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 11 | collect_expressions | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | prepared substitution |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 13 | D1 describe Distinct node | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 14 | D2 describe DISTINCT aggregates | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | MISS | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | E1 estimate Distinct node | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | E2 column stats through Distinct | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 17 | estimate DISTINCT aggregates |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 18 | lint operands | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 19 | t4 generic views/changes |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | W7 pgwire name | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | S1 toydb_keywords row |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | keyword-pinning goldens |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | S2 category reserved |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | R2 profile |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | M2 matviews |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | miss* | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | P policies |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | C checks |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | B backups |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 29 | W pgwire results |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 30 | U/A privileges/audit |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | S system tables |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

## Design choices that changed which sites exist

* **Rust: all 9 runs used an `Aggregate::Distinct(Box<Aggregate>)` wrapper**, not the reference's tuple flag. On
  Expression, 6 runs used a 3-field `Function` (sma ordered it `(name, bool, args)`). hla and smc used an
  `Expression::Distinct(Box)` wrapper around the argument, and hlb used an `Expression::DistinctFunction` variant.
  Every design adds a field or variant to an exhaustively matched type, so **every compiler-flagged site was flagged
  in every Rust run** (`forced: true` for all 16 flagged sites x 9 runs). For example, the W7 pgwire name match
  (`connection.rs:829`) has no wildcard, so all 9 runs edited it.
* **5 of the 9 Rust runs gave `Node::Distinct` an extra `width`/`columns` field** (hla, hlb, hlc, sma, smb), and 3 of
  those wrote it into the JSON node (hla, hlc, smb). In Python, 6 runs added such a field (hla, hlb, hlc, ohb, sma,
  smb), and 2 wrote it (hlb, hlc).
* **Python hlb used a `DistinctAggregate` wrapper class** (the Rust design ported over). That makes D2 (describe types
  of DISTINCT aggregates) an edit site. It is automatic only under the flag-on-the-class design. The other 8 Python
  runs put a flag on the aggregate classes, and D2 stayed automatic for them.

## Per-site observations

* **0 statement rewrite.** Rust edited it in 9/9 (forced: the `Select {..}` patterns have no `..`). Python handles
  it automatically in 9/9: no run touched `Planner.transform_expressions`, and `dataclasses.replace` keeps the flag.
* **1 expression rewrite.** Rust: 9/9, forced. Python: 9/9 edited `Function(name, args, distinct)` in
  `ast.py` `transform`, although nothing would have gone red if they hadn't.
* **2/3 digest printer.** Rust: 9/9, forced. **Python: missed by hla and hlc** (Haiku), whose `digest.py` is
  untouched. Every DISTINCT statement digests as its plain form (`'SELECT count(n), count(n), count(n) FROM t'`), and
  digests collide: `SELECT sum(?)` is counted 2 times. This is silent: digests, ext_tables, format and ext_cluster
  fail, and no visible test touches it.
* **5 JSON node.** **wrong in Rust hla, hlc and smb, and in Python hlb and hlc.** The agent's extra
  `width`/`columns` field is written as a JSON key. SPEC says the node has no parameters, because its display line
  shows none. In Rust the compiler forced the arm, and the destructuring `{ source, width }` invited writing the
  field. This one site is behind json_plans, json_aggregates, prepared and ext_cluster failing in the three Rust
  runs (their only failures apart from rs_hlc's off-site `distinct_queries`).
* **6 JSON aggregate op.** **wrong in Rust sma** (`count(DISTINCT _)`, uppercase) **and Python ohb** (`count(_)` plus
  a separate `"distinct": true` key). **Missed in Python hlb** (no edit: the `case _: panic` is loud, but
  only on an `EXPLAIN [json]` the agent never ran) **and Python hlc** (silent: `count(_)`).
* **8 F1 SELECT line.** **Python hlc missed it**: `format_select` is unchanged, while its F2 edit in the same file was
  made. Nothing else in this task cascades as far. Views, matviews (REFRESH recomputes duplicates), backups,
  toydb_views/toydb_prepared, the change log, profile, policies, audit and estimate-over-view all lose DISTINCT
  silently (12 of the 20 failing scripts). Rust: 9/9 (forced).
* **9 F2, 13 D1, 15 E1, 16 E2.** These were reached correctly in all 18 runs. In Python, D1, E1 and E2 are loud if
  missed, but nothing visible exercises them, so they were found by reading or by the agent's own tests. Python hla
  and smb gave E1 its own `estimate_node` arm. hlb, hlc, oha, ohb, sma and smc added `Distinct` to the Order-style
  pass-through. ohc (Rust and Python) used `min(input, product of groups)`, which passes because of
  POSTRUN_AMENDMENTS 4.
* **14 D2.** Rust 9/9 (forced by the new `Aggregate::Distinct` variant). Python is automatic in 8. **In hlb it was missed
  and is loud**: `describe.py` `aggregate_type` panics `unknown aggregate DistinctAggregate(...)`. That one panic kills
  describe, lint_changes, matviews, prepared, pg_names, pg_queries, pg_cluster, view_cluster and ext_cluster
  (server threads die, so pg connections close). The W7 and W-results sites themselves are automatic and were left
  `AUTO`, because only the D2 panic breaks their scripts. M2 is marked `miss*`, because matview column types are
  described via D2.
* **21/22 keywords.** All 9 Rust runs added `Keyword::ALL` (not forced, silently missable) and correctly regenerated
  sys_language/sys_queries/sys_cluster (`'DISTINCT', 'reserved'`, 62, 107). All 9 Python runs did the same (there it
  is automatic, and the goldens went red: asymmetry K). Neither language had a miss, so K made no difference
  here. A plausible reason for Rust: `ALL: [Keyword; 106]` sits directly below the `Display` match, which the
  compiler forces. That is inferred, since transcripts were not read.
* **24 R2 profile.** Every Distinct arm in all 18 runs executes its source with `self.execute_node`, so profile counts
  are right. The only profile failure, Python hlc's, comes from the view text (F1).
* **Generic/derived sites** (7, 10, 12, 17, 19, 23, 25-31) need no edit in either language. The only breakages are
  derived from misses: from F1 in Python hlc (10, 25, 28, 31) and from D2 in Python hlb (25).
* **Off-site failures** (not in sites_t5): Rust hlc fails `distinct_queries`, because of aggregator content
  (the error value order of SUM(DISTINCT) over strings: 'X' vs 'x'). Python hlc never added `Node.Distinct` to
  `plan.py` `serialize`, so every cluster EXPLAIN of SELECT DISTINCT fails with a bincode EOF (distinct_explain,
  queries, writes, ext_cluster). This is a tier-1 site, loud only in cluster tests.

## Counts (excluding `miss*` derived cells)

| | missed | reached_wrong |
|---|---|---|
| Rust Haiku | 0 | 2 (hla 5, hlc 5) |
| Rust Sonnet | 0 | 2 (sma 6, smb 5) |
| Rust Opus | 0 | 0 |
| Python Haiku | 8 (hla 2,3; hlb 6,14; hlc 2,3,6,8) | 2 (hlb 5, hlc 5) |
| Python Sonnet | 0 | 0 |
| Python Opus | 0 | 1 (ohb 6) |
| **Rust total** | **0** | **4** |
| **Python total** | **8** | **3** |

Derived `miss*` cells: 5, all Python Haiku (hlc 10, 25, 28, 31; hlb 25).

## Conclusion

* **Finding the sites got hard again at 20k lines only for Python Haiku.** All 8 primary misses are Python Haiku, in 3
  of 3 runs: the digest printer twice, the JSON aggregate twice, F1 once, D2 once. Python Sonnet and Opus reached
  every site (6/6 runs).
* **Rust had no misses in 9 runs.** Every site that needs an edit is compiler-flagged under every design the agents
  chose, except S1, which all found anyway. For this task, the compiler handed Rust the full site list.
* **What remained in Rust was content at forced sites**: 4 wrong cells (Haiku 2, Sonnet 2, Opus 0). Three are the same
  error: a planner-internal `width`/`columns` field leaked into the JSON node writer. The compiler forced that arm
  and the destructuring pattern displayed the field. The fourth is an uppercase JSON op. "Content not checked" is
  where Rust lost points.
* **Python's failures split into site-finding (8) and content (3).** The worst run, py_hlc (17/37), compounds misses
  that are silent in Python (F1, digest, JSON aggregate) plus an off-list serialization miss. py_hlb shows a
  Python-specific trap: choosing a wrapper design silently turns an automatic site into an edit site, and only a
  runtime panic says so.
* **By model:** Opus 1 wrong total (Python ohb), Sonnet 2 wrong (both Rust), Haiku 2 wrong + 0 missed in Rust vs
  2 wrong + 8 missed in Python. The language gap is entirely in Haiku's site-finding, which matches the earlier
  weak-model finding ("types tell you where, not what").
* **Uncertain:** I did not read the transcripts, so how agents found S1 and the loud Python sites (D1/E1/E2) is
  inferred from the code alone. W7 in Python hlb is marked AUTO, but it cannot be confirmed from the outputs,
  because the D2 panic closes the connection first.
