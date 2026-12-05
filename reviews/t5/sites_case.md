# Tier 5 per-site reach: case

Sources: `toydb/tasks/case/sites_t5.json` (23 sites, ids 0-22), the per-site record in `EXT5_AMENDMENTS.md` and
`NOTES_t5.md`, the reference patches `ref/t5-{rust,python}.patch`, each run's `git diff HEAD` (the `baseline` commit)
plus its untracked files, and the failing-script diffs in `results/t5r_case_*.log`. Nothing was built or executed.

Legend: `ok` = edit present and correct; `AUTO` = correct with no edit (base handles it in this language); `wrong` =
edited (Rust: in every case the compiler forced the edit) but the content is wrong; `MISS` = no relevant edit.
`flag` F = `rust_compiler_flags`. Rows marked *(derived)* have no code of their own (they hold through other sites).
For these, `(wrong)`/`(MISS)` means the site's behaviour is broken by the upstream site named in the JSON note. They
are **not** counted again in the headline numbers. When a derived site's script fails only because an unrelated
upstream site panics or prints wrong output (for example `case_prepared` through JSON/DESCRIBE, or `case_pg_values`
dying at Describe), the derived site is still `AUTO`, and the note says so.

## Matrix

| # | site | flag | rs_hla | rs_hlb | rs_hlc | rs_sma | rs_smb | rs_smc | rs_oha | rs_ohb | rs_ohc | py_hla | py_hlb | py_hlc | py_sma | py_smb | py_smc | py_oha | py_ohb | py_ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | ast_transform | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 1 | digest_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 2 | precedence_atom | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 3 | json_expr_writer | F | wrong | ok | ok | ok | ok | ok | ok | ok | ok | MISS | ok | ok | ok | ok | MISS | ok | ok | ok |
| 4 | json_values_etc *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | format_printer | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | views_prepared *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 7 | describe_type | F | ok | wrong | ok | wrong | ok | ok | ok | ok | ok | MISS | ok | wrong | ok | MISS | MISS | ok | ok | ok |
| 8 | describe_nullable | F | ok | ok | ok | wrong | ok | ok | ok | ok | ok | MISS | ok | wrong | ok | MISS | MISS | ok | ok | ok |
| 9 | lint_traversal | F | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 10 | lint_rules_simple_form |  | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS | MISS |
| 11 | lint_const_estimate_changes *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | W7_pg_name | F | wrong | wrong | wrong | ok | ok | wrong | ok | ok | ok | wrong | ok | ok | wrong | ok | ok | ok | ok | ok |
| 13 | S1_keyword_rows |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 14 | pinned_keyword_tests |  | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 15 | S2_category *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 16 | W2W3_pg_values *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 17 | W8_pg_describe *(derived)* |  | AUTO | (wrong) | AUTO | (wrong) | AUTO | AUTO | AUTO | AUTO | AUTO | (MISS) | AUTO | (wrong) | AUTO | (MISS) | (MISS) | AUTO | AUTO | AUTO |
| 18 | C_checks *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 19 | P_policies *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | M_matviews *(derived)* |  | AUTO | (wrong) | AUTO | (wrong) | AUTO | AUTO | AUTO | AUTO | AUTO | (MISS) | AUTO | (wrong) | AUTO | (MISS) | (MISS) | AUTO | AUTO | AUTO |
| 21 | B_backups *(derived)* |  | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | LINT_conditions *(derived)* |  | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) | (MISS) |

Headline counts over the 12 own (non-derived) sites per run (9 runs per language):

| | missed | reached_wrong | missed+wrong, excl. lint-rules site 10 |
|---|---|---|---|
| Rust hl (Haiku-low) | 3 | 5 | 5 |
| Rust sm (Sonnet-medium) | 3 | 3 | 3 |
| Rust oh (Opus-high) | 3 | 0 | 0 |
| **Rust total** | **9** (all site 10) | **8** | **8** |
| Python hl | 6 | 3 | 6 |
| Python sm | 8 | 1 | 6 |
| Python oh | 3 | 0 | 0 |
| **Python total** | **17** (9 site 10, 8 loud plan-side sites) | **4** | **12** |

Derived breakage (not in the totals above): site 22 (LINT of conditions) is broken in 18/18 through site 10. Sites
17 (pg Describe) and 20 (matview DESCRIBE) are broken in Rust hlb and sma (wrong), in Python hlc (wrong) and in
Python hla, smb and smc (missed), all through describe (sites 7/8).

## Per-site observations

* **0 AST transform, 1 digest printer, 5 formatter, 9 lint traversal: 18/18 ok.** Rust: compiler-forced in every
  run. Python: loud at first use (AssertionError or the `case _: panic`), and every script with a CASE goes through
  these, so no run could miss them. Each traversal uses written order (operand, WHEN/THEN, ELSE). `case_digests`,
  `case_format`, `case_views`, `case_checks`, `case_policies` and `case_backup` pass in all 18 runs.
* **2 precedence:** Rust 9/9 ok (forced). Python automatic (`format.py` `case _: return 11`).
* **3 JSON expression writer:** Rust 8 ok, 1 wrong. In **rs_hla** the edit was forced, but the agent invented a
  shape (`{"op":"CASE","operand":..,"branches":[{when,then}],"default":..}`) instead of the base convention
  (`op` template with `_` + `args`), so `case_json_plans`, `case_json_queries`, `case_ext_cluster` and `case_prepared`
  fail. Python: 7 ok, **2 missed (py_hla, py_smc)**. `json.py` is untouched, and `expression_to_json`'s `case _:
  panic` fires at the first EXPLAIN with a non-folded CASE in JSON. Neither run wrote a test with `[json]`/EXPLAIN
  (py_hla wrote no scripts, py_smc only an e2e dir).
* **7 describe type / 8 nullability:** Rust: forced in 9/9, but the content is wrong in 2. **rs_hlb** type does not
  skip NULL constants (`THEN NULL` gives an unknown type), and its nullability is correct. **rs_sma** wrote stubs
  (`Case { .. } => None` / `=> true`). Python: **3 missed (py_hla, py_smb, py_smc)**: `describe.py` is untouched, so
  `expression_type` panics at the first DESCRIBE, pg Describe, or LINT over a view with a CASE column. **py_hlc**
  wrote the same stubs as rs_sma (`return None` / `return True`): reached, wrong. The four runs that went wrong or
  missed (py_hla, py_hlc, py_smb, py_smc) had no DESCRIBE in their own tests (py_hla and py_hlc wrote no scripts at
  all). Every Python miss (sites 3, 7, 8) is on the **plan-expression side** (`types/expression` consumers). Every
  Python run reached every AST-side site.
* **10 lint rules through the simple form: missed 18/18.** No run made `null_comparison`/`type_mismatch` apply to
  each `x = vi`. Each lint diff is only the traversal arm (Rust `operands`, Python `operands`). This is the tier-4
  silent site (NOTES_t4 #19: the rule test ends in `_ => return` / `case _: return None`). The compiler cannot see it,
  and Python has no panic for it. It alone is why `case_lint`, `case_lint_conditions` (site 22) and
  `case_view_cluster` (lint lines + the change-log warning count) fail in all 18 runs, including all six Opus runs.
* **12 W7 pg column name `case`:** Rust: forced in 9/9, **content wrong in 4** (rs_hla, rs_hlb, rs_hlc, rs_smc).
  Each added `Case { .. }` to the existing `?column?` arm, which is exactly mutant M2 of NOTES_t5. Python: reached
  9/9 (the `case _: panic` site), **wrong in 2** (py_hla, py_sma), with the same `| ast.Expression.Case()` in the
  `?column?` group. No agent ran a pg query in its own tests, so the content was never checked. rs_sma, py_hlc,
  py_smb and py_smc have W7 right, but `case_pg_names`/`case_pg_cluster` fail at the Parse+Describe step through
  describe (sites 7/8).
* **13 S1 `Keyword::ALL`:** Rust **9/9 reached, despite being silent and unflagged.** Python is automatic. A likely
  reason, not verified because no transcripts were read: the array is the next item after `impl Display for
  Keyword`, whose exhaustive match the compiler forces, three lines above `pub const ALL: [Keyword; 106]`. So this
  silent site sits right next to a forced one.
* **14 pinned keyword tests:** 18/18 updated, byte-identical to the reference. Python: visible goldens went red at
  once (asymmetry K). Rust: they fail only after S1, which every run did.
* **15 S2 category, 16 pg values, 18 CHECK, 19 policies, 21 backups, 4 JSON values, 6 views/prepared, 11 lint
  constness/estimate/change log:** automatic and intact in 18/18. Some of their scripts fail only through upstream
  sites: `case_pg_values` dies at the Describe panic in py_hla/smb/smc, and `case_prepared` fails through sites 3/7/8.
* **17 W8 pg Describe, 20 matview DESCRIBE:** they inherit sites 7/8 (see the derived breakage above).
* **22 LINT of CHECK/POLICY conditions:** inherits site 10, so it is broken in 18/18.

## Conclusion

* **Site finding.** In Rust, finding the sites was not the problem. The compiler forced all 9 flagged sites in every
  run, and the one silent tier-5 site, `Keyword::ALL`, was found 9/9 (probably because it sits next to the forced
  `Display` match). The only Rust misses are the 9 at site 10. That site is invisible to both languages, and every
  model in both languages missed it.
* **Python** missed 8 sites that are *loud* in Python (JSON ×2, describe type ×3, describe nullability ×3), all on
  the plan-expression side, and only in hl/sm runs whose own tests never ran EXPLAIN-JSON or DESCRIBE. At ~20k lines,
  a loud-at-use site behaves like a silent one when the agent's tests don't reach it.
* **Content.** Rust's failures are content at forced sites: 8 wrong (W7 `?column?` ×4, describe stubs or a NULL slip
  ×3, an invented JSON shape ×1). The compiler said *where*, not *what*. Python has 4 wrong (W7 ×2, describe stubs
  ×2).
* **By model.** Opus-high: 0 missed besides site 10 and 0 wrong, in both languages. Sonnet-medium: Rust 3 wrong
  (sma's describe stubs, smc's W7), Python 5 missed + 1 wrong. Haiku-low: Rust 5 wrong, Python 3 missed (all in py_hla)
  + 3 wrong.
* **Net.** Excluding the universal site 10, Rust has 8 bad cells, all wrong content at sites the compiler found.
  Python has 12: 8 misses and 4 wrong. The compiler turned misses into wrong content, which roughly halves the
  failures for the weaker models, and makes no difference for Opus.
* **Uncertainty:** derived-site status uses only the scripts and the code. I did not run any mutant to confirm that
  a derived script has no second cause after the first panic (Python scripts stop at the first panic, so the lines
  after it were never checked).
