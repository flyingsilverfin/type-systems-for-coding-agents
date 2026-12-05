# case, tier 5d (degraded Python base): per-site reach (6 graded runs)

Sources: the 23 sites and ids of `reviews/t5/sites_case.json`; `toydb/tasks/case/sites_t5.json`;
`ref/t5d-python.patch` and the `case` `site_map` in `build_t5d/phase3.json`; the 8 `case` rows of
`build_t5d/m1_pass2.json`; `git diff HEAD` (the single commit `baseline`) plus `git status` of each workspace, including the
agents' own task scripts; `results/t5d_case_py_*.{json,log}` and `logs/t5d_case_py_*.checks.jsonl`. I had no
transcripts. I ran one thing: `check.sh` on a scratch copy of `sma`, to see why its three logged checks all failed. The
final tree passes (350/350 golden, 469/469 unit), so sma changed code after its last check. That run appended a line
to `logs/t5d_case_py_sma.checks.jsonl` (the log path in `check.sh` is absolute). I removed that line and deleted the
copy. Data: `sites_case.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit; - = n/a. Columns `d:` = t5d (degraded base), `r:` = t5r (clean base, from `reviews/t5/sites_case.json`).
`flag` F = `rust_compiler_flags`. *(derived)* rows have no code of their own. `(MISS)` there means an upstream site
breaks them (named in the JSON note), and they are not counted in the totals. As in tier 5, a derived site whose
script fails only because of an upstream site stays AUTO (for example `case_prepared` through JSON/describe).

## Matrix

| # | site | flag | d:sma | d:smb | d:smc | d:oha | d:ohb | d:ohc | r:sma | r:smb | r:smc | r:oha | r:ohb | r:ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | ast_transform | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 1 | digest_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | precedence_atom | F | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 3 | json_expr_writer | F | MISS | ok | ok | ok | ok | MISS | ok | ok | MISS | ok | ok | ok |
| 4 | json_values_etc *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | format_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | views_prepared *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 7 | describe_type | F | MISS | MISS | MISS | ok | ok | ok | ok | MISS | MISS | ok | ok | ok |
| 8 | describe_nullable | F | MISS | ok | wrong | ok | ok | ok | ok | MISS | MISS | ok | ok | ok |
| 9 | lint_traversal | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | lint_rules_simple_form |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | lint_const_estimate_changes *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | W7_pg_name | F | wrong | ok | MISS | ok | ok | ok | wrong | ok | ok | ok | ok | ok |
| 13 | S1_keyword_rows |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 14 | pinned_keyword_tests |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | S2_category *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 16 | W2W3_pg_values *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 17 | W8_pg_describe *(derived)* |  | (MISS) | (MISS) | (MISS) | AUTO | AUTO | AUTO | AUTO | (MISS) | (MISS) | AUTO | AUTO | AUTO |
| 18 | C_checks *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 19 | P_policies *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | M_matviews *(derived)* |  | (MISS) | (MISS) | (MISS) | AUTO | AUTO | AUTO | AUTO | (MISS) | (MISS) | AUTO | AUTO | AUTO |
| 21 | B_backups *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | LINT_conditions *(derived)* |  | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) |

Totals over the 12 own (non-derived) sites, 3 runs per cell:

| | missed | of which site 10 | reached_wrong | missed+wrong excl. site 10 |
|---|---|---|---|---|
| t5d Sonnet-medium | 9 | 3 | 2 | **8** (sites 3, 7×3, 8, 12 missed; 8, 12 wrong) |
| t5r Sonnet-medium | 8 | 3 | 1 | **6** (sites 3, 7×2, 8×2 missed; 12 wrong) |
| t5d Opus-high | 4 | 3 | 0 | **1** (site 3 in ohc) |
| t5r Opus-high | 3 | 3 | 0 | **0** |
| **t5d total** | **13** | 6 | **2** | **9** |
| **t5r total** | **11** | 6 | **1** | **6** |

Grades (hidden, 37): oha 34, ohb 34, ohc 30, smb 28, smc 28, sma 25. Regression 815/815 in all six. `case_lint`,
`case_lint_conditions` and `case_view_cluster` fail in all six (site 10). In oha and ohb nothing else fails.

## Per-site observations

* **0 AST transform/walk/collect, 1 digest printer, 5 formatter, 9 lint `operands`: 6/6 ok, as on the clean base.**
  m1_pass2 rates all four findable (sibling `Function` is still an `isinstance(..., Function)` branch next to the
  panic) and loud. Each run put its `isinstance(..., Case)` branch right next to the `Function` branch. That fits
  grepping or reading the `Function` sibling, but with no transcripts I can't confirm it.
* **2 precedence:** automatic on both bases (`format.precedence`: non-`Operator` returns 11).
* **3 JSON expression writer: t5d MISS in sma and ohc; t5r MISS in smc only.** m1_pass2 rates this site **unfindable and
  silent** on t5d: `_EXPRESSIONS` is keyed `"like"` (lowercase `type(expr).__name__`), and `.get` gives `None`, so the
  plan writes `"expr":null` instead of panicking. That is what the two misses show (`{"expr":null,"alias":null}`,
  `{"op":"_ * _","args":[{"constant":2},null]}`). Neither run wrote a `[json]` EXPLAIN (ohc had a text EXPLAIN only),
  so `missed_how` = silent. **`t5d_ohc` is the only Opus miss outside site 10 on either base.** The four runs that
  reached it all added a `"case": _case_op` entry under `"like"`. smc and oha then had their own `[json]` EXPLAIN pass.
* **7 describe type: t5d MISS 3/3 Sonnet (t5r: 2/3), Opus 3/3 ok.** This is the other **unfindable + silent** site in
  m1_pass2: `_EXPRESSION_TYPERS` is keyed `"like"`, its handler is typed `Expression` (not `E.Like`), and `.get`
  gives `None`, so the type is NULL instead of a panic. On the clean base the same miss panicked at the first
  DESCRIBE/pg Describe and killed the pg connection (`case_pg_values` died with it). On t5d it is quiet:
  `case_pg_values` passes, and pg columns just come out as `text(25,-1)`. smc's own script `case_misc` has
  `DESCRIBE SELECT CASE WHEN v > 1 THEN 1 END ...` and **records `NULL, NULL, TRUE` as the expected output**. So the
  wrong type was on its screen and accepted, which the permissive default allows. I mark it silent, since nothing
  failed.
* **8 describe nullability: t5d sma MISS, smc wrong (`return True` stub), smb ok; t5r smb/smc MISS.** m1_pass2: findable
  (`E.Like` in the `is_nullable` isinstance chain) but silent (falls through to `return False`). **smb and smc found
  `is_nullable` but not the typer table above it in the same file.** That is exactly the m1 split between site 8 (findable)
  and site 7 (unfindable). smc's stub makes every CASE nullable (`'band', NULL, TRUE` where `FALSE` is expected). The
  `return True` is the same stub pattern as `t5r_py_hlc`.
* **10 lint rules: MISS 12/12,** as on the clean base (silent on both). Each lint diff is only the `operands` arm.
* **12 W7 pg column name: t5d sma wrong, smc MISS; t5r sma wrong.** sma added `Expr.Case` to the module-level
  `_UNNAMED` tuple, so the column is named `?column?`. This is the same mistake as t5r sma and mutant M2, here via the
  tuple rather than a match group. smc left `connection.py` untouched. The site is still loud on t5d (`column_name`
  panics, and m1 rates it findable via `Expr.Function`), and every pg script dies with `no PostgreSQL connection`.
  smc's own scripts have no pg step, so `missed_how` = loud_unexercised. smc reached the same `Function` sibling in
  three other modules. This miss is not caused by the degradation.
* **13 S1, 14 pinned tests, 15 S2, 16 pg values, 18 CHECK, 19 policies, 21 backups, 4, 6, 11:** as on t5r. The
  four keyword-pinning test files are byte-identical to the reference in all six runs. Every derived-site script
  passes, except where an upstream site breaks it (`case_prepared` via sites 3/7/8, `case_json_queries` via site 3).
* **17 pg Describe, 20 matview DESCRIBE:** `(MISS)` in all three t5d Sonnet runs through site 7 (NULL types). On t5r
  this happened in smb and smc.
* **22 LINT of conditions:** `(MISS)` 12/12 through site 10.
* **How sites were found:** no transcripts. In each run, the new code sits right next to the sibling the m1 study
  names (`Function` for AST/digest/format/lint/W7, `"like"` for JSON/typers, the `E.Is`/`_BINARY_OPERATORS` arms for
  nullability). The one piece of process evidence is smc's own golden, which baked in the silent NULL type.

## Conclusion

* **Did the degradation make strong agents miss sites?** Slightly. Opus-high went from 0 to 1 miss outside site 10:
  ohc's JSON writer. That is its first miss outside site 10 on either base. Sonnet-medium went from 6 to 8 bad cells.
  Its describe-type misses went from 2/3 to 3/3, and two new kinds of miss appeared (sma's JSON, smc's W7).
* **Were these the sites m1_pass2 calls unfindable or silent?** Yes, apart from one miss. All 6 new misses at sites
  3 and 7 are on the two sites m1_pass2 rates **unfindable + silent** (string-keyed `"like"` tables, `.get` → None).
  Site 8 (findable, silent) got 1 miss + 1 stub. Not one of the findable-and-loud sites (0, 1, 5, 9) was missed. The
  exception is smc's W7 (findable, loud, unexercised), which looks like run noise.
* **The silent defaults changed how misses show.** On the clean base, the describe misses panicked and took down pg
  connections. On t5d the same misses give NULL types and `"expr":null`, and smc wrote the wrong type into its own
  golden.
* **Caveat:** n = 3 per model, no transcripts. The Opus effect is a single cell, and sm's +2 is within the
  per-run spread (t5r sm runs had 1-3 bad cells each, t5d sm runs 1-4).
