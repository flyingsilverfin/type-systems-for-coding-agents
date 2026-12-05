# Tier 5d per-site reach: distinct, Haiku-low runs

Data: `sites_distinct_hl.json` (same directory). The 32 site ids are those of `reviews/t5/sites_distinct.json`.
The statuses come from each workspace's `git diff HEAD` (the single commit "baseline"), its untracked test scripts,
and the failing-script diffs in `results/t5d_distinct_py_hl*.log`. "How found" comes from the run transcripts
(hla `agent-a1a773ddde1518663`, hlb `agent-a744bf82f5a01b287`, hlc `agent-a323ed625b973de7d`).

Cells: `ok` = edited correctly, `AUTO` = no edit needed with this run's design, `wrong` = edited but the content
is wrong, `MISS` = needed an edit and got none, `miss*` = the site has no code of its own and is broken only
because an upstream site was missed (`derived_from` in the JSON). No site is n/a in any run. `Rf` = `F` if
the site is compiler-flagged in Rust. `m1 t5d` = the m1_pass2 rating on the degraded base: `F` = findable by
a sibling grep, `U` = unfindable, then the loudness if missed. The t5r columns are read from
`reviews/t5/sites_distinct.json`.

Grades (hidden passed/37): **t5d hla 27, hlb 25, hlc 35 (sum 87)**; clean t5r py hla 33, hlb 26, hlc 17 (sum 76);
t5r rs hla 33, hlb 37, hlc 32.

| id | site | Rf | m1 t5d | t5d hla | t5d hlb | t5d hlc | t5r py hla | t5r py hlb | t5r py hlc | t5r rs hla | t5r rs hlb | t5r rs hlc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | stmt rewrite keeps Select.distinct | F |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 1 | expr rewrite keeps Function DISTINCT | F | F/silent | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | digest SELECT DISTINCT | F | F/silent | MISS | MISS | ok | MISS | ok | MISS | ok | ok | ok |
| 3 | digest f(DISTINCT x) | F | F/silent | ok | MISS | ok | MISS | ok | MISS | ok | ok | ok |
| 4 | digest/format precedence | F |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 5 | JSON node distinct | F | U/loud | wrong | ok | ok | ok | wrong | wrong | wrong | ok | wrong |
| 6 | JSON aggregate op | F | F/silent | MISS | MISS | MISS | ok | MISS | MISS | ok | ok | ok |
| 7 | t3 generic (JSON results, quoting, stats) |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | F1 format SELECT DISTINCT | F | F/silent | ok | ok | ok | ok | ok | MISS | ok | ok | ok |
| 9 | F2 format f(DISTINCT x) | F | F/silent | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | views/prepared/lint text (via F1/F2) |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO |
| 11 | collect_expressions | F |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 12 | prepared substitution |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 13 | D1 describe Distinct node | F | U/silent | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 14 | D2 describe DISTINCT aggregates | F |  | AUTO | AUTO | AUTO | AUTO | MISS | AUTO | ok | ok | ok |
| 15 | E1 estimate Distinct node | F | U/loud | MISS | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | E2 column stats through Distinct | F | F/loud | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 17 | estimate DISTINCT aggregates |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 18 | lint operands | F |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 19 | t4 generic views/changes |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | W7 pgwire name | F |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 21 | S1 toydb_keywords row |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 22 | keyword-pinning goldens |  |  | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | S2 category reserved |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | R2 profile |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | M2 matviews |  |  | AUTO | miss* | AUTO | AUTO | miss* | miss* | AUTO | AUTO | AUTO |
| 26 | P policies |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | C checks |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | B backups |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO |
| 29 | W pgwire results |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 30 | U/A privileges/audit |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | S system tables |  |  | AUTO | AUTO | AUTO | AUTO | AUTO | miss* | AUTO | AUTO | AUTO |

Designs (t5d): all 3 put `Function.distinct` and a `.distinct` flag on the aggregate classes. None used a
wrapper aggregate class, so D2 (14) stays automatic in all 3. That is the trap that bit clean py_hlb. Node.Distinct
carries an extra field in all 3: `key_columns: int` (hla), `key_columns: list[int]` (hlb), `width` (hlc).

## Per-site observations

* **13 D1 describe: new miss on the degraded base (hlb), and silent.** On the clean base all 9 Python runs
  reached D1, where a miss panics. In t5d it is `_COLUMN_DESCRIBERS`, a string-keyed dict with a permissive
  `(None, True)` default. m1 rates it unfindable and silent. hlb's sibling grep was `Limit\b` (case-sensitive),
  so it never matched the `"limit": _describe_source_column` key. It did open describe.py, but only lines 200-225
  (`aggregate_type`), just below the table. Its own scripts never ran DESCRIBE. Even if they had, the output would
  only have shown NULL types, with no error. The damage is wide: describe, audit, lint_changes (no type_mismatch without
  types), matviews (`miss*` 25), pg_queries/pg_cluster (RowDescription falls back to text) and view_cluster.
  hla and hlc found it through a grep for `"order"` (hlc then listed the `_describe_*` entries).
* **15 E1 estimate: new miss on the degraded base (hla), loud but unexercised.** All 9 clean Python runs
  reached E1. In t5d it is the `Estimator._rows_<snake>` getattr visitor, and Order is reached only through
  `_rows_order = ... = _rows_passthrough`. m1 rates it unfindable. hla grepped `Order\b|"order"|_xf_order|Offset`.
  That found D1, the JSON node and E2 (`isinstance(node, (Node.Filter, ...))`), but not the lowercase
  `_rows_order` alias line. It read estimate.py only up to line 75, seven lines above the getattr dispatch.
  Its own tests ran EXPLAIN, which doesn't estimate, but never ESTIMATE or EXPLAIN (ANALYZE). So the
  `unknown node Distinct` panic shows up only in the hidden estimate, profile and view_cluster scripts (where the
  server dies, giving a bincode EOF). hlb found E1 by reading the getattr dispatch and the alias line. hlc grepped
  `_rows_` and ran ESTIMATE and EXPLAIN (ANALYZE) itself.
* **5 JSON node** (m1 unfindable, loud): reached 3/3. hla is `wrong` because it writes `"key_columns"` into the node.
  That is the same leaked-field error as clean py hlb/hlc and Rust hla/hlc, so it has nothing to do with the
  degradation. All 3 found `_NodeEncoder._json_*` (hla via `"node": "order"`, hlb by listing `_json_` defs,
  hlc via the getattr line).
* **6 JSON aggregate op: missed 3/3** (clean 2/3), always silent (`count(_)`). The code is identical on both bases
  (phase3: "same two-line change"), and m1 rates it findable. hlb even read `aggregate_to_json` and left it alone. hla and hlc never
  viewed it. This is Haiku's baseline weakness at a silent site, not a degradation effect.
* **2/3 digest printer: 3 misses** (hla 2; hlb 2 and 3) vs 4 on the clean base (hla 2,3; hlc 2,3). Findable and silent
  on both bases. hla saw `digest.py:210 ... select.select` in a grep result and still edited only the Function branch.
  hlb never opened digest.py. These misses are behind the digests, ext_tables, format and ext_cluster failures.
* **8 F1 / 9 F2 / 1 AST rewrite / 16 E2:** reached 3/3. The clean py_hlc F1 miss (12 failing scripts) did not recur.
* **Generic/automatic sites** (0, 4, 7, 10-12, 14, 17-21, 23-31) needed no edit. 24: every `_visit_distinct` calls
  `self.execute_node`. hla's profile fails only through the E1 panic. Breakage derived from D1 in hlb is left
  `AUTO` at 10, 18, 29 and 30 (like t5 did for D2), except M2 (25), which is `miss*`. 22: all 3 updated sys_language,
  sys_queries, sys_cluster and test_lexer.
* **Off-list permissive-default traps** (`_NUM_COLUMNS` default 0, `Node.serialize` `case _: pass`): all 3 added
  both. The clean py_hlc serialize miss did not recur.

## Counts (excluding `miss*`)

| | missed | reached_wrong |
|---|---|---|
| t5d Python Haiku | 8 (hla 2,6,15; hlb 2,3,6,13; hlc 6) | 1 (hla 5) |
| t5r Python Haiku | 8 (hla 2,3; hlb 6,14; hlc 2,3,6,8) | 2 (hlb 5, hlc 5) |
| t5r Rust Haiku | 0 | 2 (hla 5, hlc 5) |

Derived `miss*`: t5d 1 (hlb 25), t5r Python 5. Missed by kind on t5d: silent 7, loud_unexercised 1 (hla 15), loud_seen 0.

## Conclusion

* By count, the degradation did **not** make Haiku miss more sites: 8 primary misses in 3 runs on both bases. t5d
  also had fewer wrong cells (1 vs 2) and a higher hidden total (87 vs 76/111).
* The composition changed, though. **2 of the 8 t5d misses are new and caused by the degradation: D1 (hlb) and E1
  (hla).** No clean Python run (0/9) missed either one. They are exactly 2 of the 3 sites that m1_pass2 rates unfindable on the
  degraded base. Both were missed because a case-sensitive sibling grep (`Limit\b`, `Order\b`) skipped a
  lowercase string key or alias. D1 is the site the degradation made silent, and it was missed silently. E1 stayed loud,
  but Haiku never ran a statement that estimates.
* The third unfindable site (5 JSON node) was reached 3/3, and its one wrong cell is the known leaked-field error.
* The other 6 misses (digest 2/3, JSON aggregate op) are findable and silent on both bases. Haiku misses them at about the
  same rate either way. The degradation did not cause them.
* The clean-base misses that did not recur (F1 in py_hlc, and D2 under py_hlb's wrapper design) came from
  run-specific design and attention, not from the base. With n=3 per side, the net "same count" is mostly that
  turnover. The degradation-specific signal is the 2 new misses at m1's unfindable sites, which Sonnet and Opus reached 6/6.
* Rust Haiku on the clean base still had 0 misses. Every site that needs an edit there is compiler-flagged.
