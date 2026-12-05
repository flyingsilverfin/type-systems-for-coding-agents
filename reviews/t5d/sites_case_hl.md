# case, tier 5d (degraded Python base): per-site reach, Haiku-low runs

Sources: the 23 sites and ids of `reviews/t5/sites_case.json`; `toydb/tasks/case/sites_t5.json`;
`ref/t5d-python.patch` and the `case` `site_map` in `build_t5d/phase3.json`; the 8 `case` rows of
`build_t5d/m1_pass2.json`; `git diff HEAD` (the single commit `baseline`) plus `git status` of each workspace, including the
agents' own task scripts; `results/t5d_case_py_hl*.{json,log}`. I read the three run transcripts (agents
`acdb2ce8…` = hla, `af275dd2…` = hlb, `aaeadfec…` = hlc) only to see how each agent searched. Nothing was executed. Data:
`sites_case_hl.json`.

Cells: ok = reached correctly; AUTO = the base handles it with no edit; wrong = edited, wrong content; MISS = no
relevant edit; - = n/a. Columns `d:` = t5d (degraded base), `r:py` / `r:rs` = t5r Python / Rust on the clean base, from
`reviews/t5/sites_case.json`. `flag` F = `rust_compiler_flags`. *(derived)* rows have no code of their own. `(MISS)` or
`(wrong)` there means an upstream site breaks them, and they are left out of the totals.

## Matrix

| # | site | flag | d:hla | d:hlb | d:hlc | r:py_hla | r:py_hlb | r:py_hlc | r:rs_hla | r:rs_hlb | r:rs_hlc |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | ast_transform | F | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 1 | digest_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | precedence_atom | F | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 3 | json_expr_writer | F | MISS | MISS | MISS | MISS | ok | ok | wrong | ok | ok |
| 4 | json_values_etc *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | format_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | views_prepared *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 7 | describe_type | F | MISS | MISS | MISS | MISS | ok | wrong | ok | wrong | ok |
| 8 | describe_nullable | F | MISS | MISS | MISS | MISS | ok | wrong | ok | ok | ok |
| 9 | lint_traversal | F | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | lint_rules_simple_form |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | lint_const_estimate_changes *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | W7_pg_name | F | wrong | ok | MISS | wrong | ok | ok | wrong | wrong | wrong |
| 13 | S1_keyword_rows |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 14 | pinned_keyword_tests |  | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | S2_category *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 16 | W2W3_pg_values *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 17 | W8_pg_describe *(derived)* |  | (MISS) | (MISS) | (MISS) | (MISS) | AUTO | (wrong) | AUTO | (wrong) | AUTO |
| 18 | C_checks *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 19 | P_policies *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | M_matviews *(derived)* |  | (MISS) | (MISS) | (MISS) | (MISS) | AUTO | (wrong) | AUTO | (wrong) | AUTO |
| 21 | B_backups *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | LINT_conditions *(derived)* |  | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) |

Totals over the 12 own (non-derived) sites, 3 runs per cell:

| | missed | of which site 10 | reached_wrong | missed+wrong excl. site 10 |
|---|---|---|---|---|
| **t5d Python Haiku** | **13** | 3 | **1** | **11** (sites 3×3, 7×3, 8×3, 12 missed; 12 wrong) |
| t5r Python Haiku | 6 | 3 | 3 | **6** (sites 3, 7, 8 missed; 7, 8, 12 wrong) |
| t5r Rust Haiku | 3 | 3 | 5 | **5** (sites 3, 7, 12×3 wrong) |

Grades (hidden, 37): t5d hla/hlb/hlc 25/25/25, failing the same 12 scripts (`case_describe`, `case_json_plans`,
`case_json_queries`, `case_lint`, `case_lint_conditions`, `case_matviews`, `case_pg_describe`, `case_pg_names`,
`case_prepared`, `case_ext_cluster`, `case_pg_cluster`, `case_view_cluster`). For comparison, t5r Python hl scored
24/34/28 and t5r Rust hl 28/28/32. Regression was 815/815 in all three t5d runs. Every t5d run said `STATUS: done` with
a green `check.sh`.

## Per-site observations

* **0 AST, 1 digest, 5 formatter, 9 lint `operands`: 3/3 ok, as on both clean bases.** m1_pass2 rates all four findable
  and loud (each has an `isinstance(..., Function)` sibling next to a panic). The transcripts show how each run found
  them. **hla** followed a LINT panic traceback to `operands`, then ran `grep -rn "unknown expression"` over `toydb/`.
  **hlb** ran one `grep -rn "unknown expression\|Expr.Function\|..."` over `toydb/`, which listed digest, format, lint and
  pgwire together. **hlc** also followed the LINT traceback, then ran `grep -rn "unknown expression" toydb/sql`.
* **2 precedence, 13 S1:** automatic on the Python base (`format.precedence` returns 11 for any non-`Operator`; Enum
  iteration), as on t5r Python.
* **3 JSON expression writer: t5d MISS 3/3; t5r Python MISS 1/3 (hla); t5r Rust 1 wrong.** m1_pass2 rates this site
  **unfindable and silent** on t5d: `_EXPRESSIONS` is keyed `"like"`, and `.get` gives `None`, so JSON EXPLAIN writes
  `"expr":null` instead of panicking. None of the three transcripts ever opens or greps `execution/json.py`. Each search
  above keys on the panic string or the `Function` sibling, and json.py has neither. No run wrote a `[json]` EXPLAIN in
  its own scripts, and the sites are silent anyway, so `missed_how` = silent. On the clean base the same site panics
  (`unknown expression in EXPLAIN JSON`), which is how t5r hlb and hlc reached it.
* **7 describe type: t5d MISS 3/3; t5r Python 1 MISS + 1 stub (`return None`) + 1 ok; t5r Rust 1 wrong.** This is the
  other **unfindable + silent** site: `_EXPRESSION_TYPERS` is keyed `"like"`, and `.get` gives `None`, which means NULL
  type with no crash. No run executed `DESCRIBE` or a pg Describe. On t5d `case_pg_values` passes even in the runs that
  missed site 7, while on the clean base t5r hla's identical miss panicked at Describe and killed the pg connection.
* **8 describe nullability: t5d MISS 3/3; t5r Python 1 MISS + 1 stub (`return True`).** m1_pass2 calls it findable (the
  `E.Like` entry in `describe._BINARY_OPERATORS`) but silent (falls through to `return False`). **hlb is the only run
  that saw it:** it printed `describe.py` lines 370–423, the `_BINARY_OPERATORS` tuple and all of `is_nullable`, and
  grepped `E\.` in describe.py, while it was surveying expression consumers. It never edited the file. Nothing failed,
  so it counts as silent, not loud_seen. Findable did not mean found here, because no failure pointed back at the code
  hlb had read.
* **10 lint rules: MISS 9/9 across all Haiku runs** (silent on every base). Each lint diff is only the `operands` arm.
* **12 W7 pg column name: t5d hla wrong, hlb ok, hlc MISS; t5r Python hla wrong; t5r Rust 3/3 wrong.** hla found the
  `column_name` panic through its `unknown expression` grep, read `_UNNAMED`, and added `Expr.Case` there, so the column
  is named `?column?`. That is the same mistake as t5r py_hla and all three Rust runs (mutant M2). hlb returned `'case'`.
  `case_pg_names` still fails there, but only on Describe types (via site 7). hlc's grep was limited to `toydb/sql`, so
  `toydb/pgwire/connection.py:676` never appeared, and its scripts ran no pg step, so `missed_how` = loud_unexercised.
  This miss comes from how far the grep reached, not from the degradation: m1 rates site 12 findable and loud on t5d.
* **14 pinned keyword tests:** in all three runs the four files are identical to the reference
  (`sys_language`, `sys_queries`, `sys_cluster`, `test_lexer.py`), regenerated after `check.sh` flagged them.
* **4, 6, 11, 15, 16, 18, 19, 21:** AUTO, as on t5r. Their scripts pass, or fail only through an upstream site
  (`case_prepared` and `case_json_queries` through sites 3/7/8).
* **17 pg Describe, 20 matview DESCRIBE:** `(MISS)` 3/3 through sites 7/8. pg Describe shows `text(25,-1)` for every
  CASE column, and DESCRIBE shows `NULL, FALSE`. On t5r Python this happened in hla (panic) and hlc (stub values).
* **22 LINT of conditions:** `(MISS)` 3/3 through site 10.

## Conclusion

* **Yes, the degradation made Haiku miss more sites.** Outside site 10, the bad cells went from 6 on clean Python
  and 5 on Rust to **11 on t5d**. Misses went from 3 (t5r Python) and 0 (Rust) to 10.
* **Almost all of the increase is on the m1_pass2 unfindable+silent sites 3 and 7, plus the findable-but-silent
  site 8.** These were 9/9 MISS on t5d. On t5r Python the same sites had 3 misses, 2 stubs and 4 ok, and Rust reached
  all of them (2 wrong). The findable+loud sites (0, 1, 5, 9) were 9/9 ok.
* **Mechanism:** all three Haiku runs built their site list from panics, through a LINT traceback and
  `grep "unknown expression"`. That search finds every panic-default dispatcher and none of the permissive ones. On the
  clean base sites 3/7/8 also panic, so the same strategy reaches them. On t5d they return None or False, so the
  strategy is blind to them and no test ever turns red.
* **The one remaining new miss (hlc W7) is a grep-scope accident** (`toydb/sql` only) on a findable, loud site.
  hla's `_UNNAMED` mistake also happens on both clean bases.
* **Effect on outcome:** all three t5d runs scored 25/37, against 24–34 on t5r Python. Every run reported done with
  a green `check.sh`. The silent defaults turned what would have been crashes into wrong-but-quiet output.
* **Caveat:** n = 3. t5r py_hla already showed the full 3/7/8 miss pattern on the clean base, so part of the effect is
  Haiku's baseline. On t5d it became 3/3 instead of 1/3.
