# Tier 5d per-site reach: distinct

Data: `sites_distinct.json` (same directory). The 32 site ids are those of `reviews/t5/sites_distinct.json`.
The statuses come from each workspace's `git diff HEAD` (the single commit "baseline"), its untracked test scripts,
and the failing-script diffs in `results/t5d_distinct_py_*.log`. I found no agent transcripts for these runs (or
for the t5r runs), so "how found" is inferred from the code alone.

Cells: `ok` = edited correctly, `AUTO` = no edit needed with this run's design, `wrong` = edited but the content is
wrong, `MISS` = needed an edit and got none. No site is n/a in any run. The t5r columns are the clean-base Python
runs, read from `reviews/t5/sites_distinct.json`.

Grades (hidden passed/37): t5d sma 35, smb 37, smc 35, oha 37, ohb 37, ohc 37. Both failures are
`distinct_json_aggregates` and `distinct_ext_cluster`, in sma and smc. Clean t5r: sma/smb/smc 37, oha 37, ohb 35,
ohc 37.

| id | site | t5d sma | t5d smb | t5d smc | t5d oha | t5d ohb | t5d ohc | t5r sma | t5r smb | t5r smc | t5r oha | t5r ohb | t5r ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | stmt rewrite keeps Select.distinct | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 1 | expr rewrite keeps Function DISTINCT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | digest SELECT DISTINCT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | digest f(DISTINCT x) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 4 | digest/format precedence | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | JSON node distinct | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | JSON aggregate op | wrong | ok | wrong | ok | ok | ok | ok | ok | ok | ok | wrong | ok |
| 7 | t3 generic (JSON results, quoting, stats) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | F1 format SELECT DISTINCT | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 9 | F2 format f(DISTINCT x) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | views/prepared/lint text (via F1/F2) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 11 | collect_expressions | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | prepared substitution | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 13 | D1 describe Distinct node | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 14 | D2 describe DISTINCT aggregates | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | E1 estimate Distinct node | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | E2 column stats through Distinct | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 17 | estimate DISTINCT aggregates | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 18 | lint operands | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 19 | t4 generic views/changes | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | W7 pgwire name | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | S1 toydb_keywords row | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | keyword-pinning goldens | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 23 | S2 category reserved | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | R2 profile | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 25 | M2 matviews | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | P policies | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 27 | C checks | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 28 | B backups | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 29 | W pgwire results | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 30 | U/A privileges/audit | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 31 | S system tables | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

Designs (t5d): all 6 runs put `Function.distinct` and a `.distinct` flag on the aggregate classes. Node.Distinct
has a width/columns field in 5 runs (sma, smb `columns_`, smc, ohb, ohc), and only `source` in oha. Nobody used a
wrapper class, so D2 (14) stays automatic in all 6. That is the trap that bit clean py_hlb.

## Per-site observations

* **Nothing reached on the clean base was missed on the degraded one.** 0 MISS in 6 t5d runs, the same as the
  6 clean t5r sm/oh runs.
* **5 JSON node writer** (unfindable in m1: getattr visitor `_json_<snake>`, handler `_json_filter(self, node: Any)`,
  loud). 6/6 added `_json_distinct`, written exactly like the reference and placed directly above `_json_filter`.
  None of the 5 runs with a width/columns field leaked it into the JSON. That is the content error of clean
  py_hlb/hlc and Rust hla/hlc/smb.
* **13 D1 describe** (unfindable in m1 and made **silent** by the degradation: the string-keyed `_COLUMN_DESCRIBERS`
  defaults to `(None, True)`). 6/6 added `"distinct": _describe_source_column`. sma and smb put it right after
  `"filter"`. oha, ohb, ohc and smc put it alphabetically before `"filter"`, like the reference. This is the one
  site where degradation turned a loud miss into a silent one, and every run still found it. Only sma, oha, ohb and ohc
  had their own scripts that ran DESCRIBE on a Distinct plan. smb and smc wrote no scripts of their own and
  still made the edit, so they found it by reading.
* **15 E1 estimate** (unfindable in m1: `_rows_<snake>` getattr visitor, loud). 6/6 added `_rows_distinct`. Four
  runs (sma, smb, smc, oha) joined the existing `_rows_order = ... = _rows_passthrough` alias chain. ohb and ohc
  wrote a `min(source rows, product of group counts)` handler, as clean ohc did. It passes because of
  POSTRUN_AMENDMENTS 4.
* **16 E2** (findable through the `Node.Filter` isinstance tuple). 6/6 added `Node.Distinct` to the tuple.
* **2/3 digest, 8/9 format, 1 AST rewrite.** 6/6 edited correctly, and the edits are nearly identical. m1 has these
  findable through `format_select(select: ast.Select)` and the `Expression.Function` isinstance branches.
* **6 JSON aggregate op: the only non-ok cells.** **sma and smc are `reached_wrong`**: they emit `count(DISTINCT _)`.
  But `"op"` is the plan display with operands replaced by `_` (json.py header), and their own `Aggregate.format`
  displays `distinct ` in lowercase. The edit copies, word for word, the `distinct = "DISTINCT " if ... else ""` line
  they had just written in digest.py and format.py. sma's own `distinct_tools` script pinned the uppercase JSON as
  its golden, so the run saw the output and accepted it. This is not a degradation effect: `aggregate_to_json`
  is the same one-liner on both bases (phase3 site map: "same two-line change"), and m1 rates it findable on both.
  Clean t5r Sonnet got it right 3/3. Clean ohb got this site wrong in a different way (a separate `"distinct"` key).
* **Generic/automatic sites** (0, 4, 7, 10-12, 14, 17-21, 23-31) needed no edit in any run. 24: every
  `_visit_distinct` calls `self.execute_node`. 0: `Planner.transform_expressions` still uses `dataclasses.replace`.
  22: all 6 updated sys_language, sys_queries, sys_cluster and test_lexer (62, 107).
* **Off-list permissive-default traps** (tier-1 sites, not in sites_t5): `_NUM_COLUMNS` defaults to 0 and
  `Node.serialize` to `case _: pass`. All 6 added both, and all cluster scripts pass. Clean py_hlc missed serialize.

## Counts

| | missed | reached_wrong |
|---|---|---|
| t5d Python Sonnet | 0 | 2 (sma 6, smc 6) |
| t5d Python Opus | 0 | 0 |
| **t5d total (6 runs)** | **0** | **2** |
| t5r Python Sonnet | 0 | 0 |
| t5r Python Opus | 0 | 1 (ohb 6) |
| **t5r total (6 runs)** | **0** | **1** |

## Conclusion

* For distinct, the degradation did **not** make Sonnet or Opus miss any site: 0 misses in 6 runs, as on the
  clean base.
* All 3 sites that m1_pass2 rates unfindable by a sibling grep (5 JSON node, 13 D1, 15 E1) were reached correctly
  in 6/6 runs. That includes D1, the one site the degradation made silent (permissive `(None, True)` default).
* The likely reason is that each of these sites sits in a short, self-describing dispatch table or visitor
  class (`_COLUMN_DESCRIBERS`, `_NodeEncoder._json_*`, `Estimator._rows_*`), right next to sibling entries for
  Filter, Order and Limit. An agent that opens the file sees where Distinct belongs. Grep findability
  underestimates reach when the file is read rather than grepped.
* The only losses are content: 2 Sonnet runs wrote uppercase `DISTINCT` in the JSON aggregate op, at a site whose
  code is the same on both bases. This is not attributable to the degradation (clean Sonnet 0/3, clean Opus ohb 1/3
  on the same site).
* Net: t5d 2 wrong / 0 missed vs t5r 1 wrong / 0 missed. The difference is within run-to-run noise.
* Caveat: without transcripts, the claim "found by reading" is inferred from where the edits sit and from the
  absence of tests that would have exercised the site. smb and smc wrote no scripts of their own.
