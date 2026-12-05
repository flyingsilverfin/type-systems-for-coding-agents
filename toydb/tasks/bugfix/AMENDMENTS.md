# bugfix — amendments after independent verification (2026-11-17)

Verification was done on fresh copies of `tiers/t1/rust` and `tiers/t1/python` (`cp -a`, then `patch -p1` with
`inject/t1-*.patch`). `tiers/t1/rust`, `tiers/t1/python`, `toydb/rust` and `toydb/python` were not modified.
`inject/` and `visible/` are unchanged.

## What was verified (and held)

* Both patches apply cleanly (no fuzz, no offsets). The patched copies are identical to
  `tiers/t1/refs/bugfix/{rust,python}-buggy`. The four base sites are byte-identical to upstream `toydb/rust`.
* `./check.sh` is green on both buggy copies: Rust 130/130 golden + 80/80 unit, 0 warnings. Python 130/130 golden +
  117/117 unit.
* `grade.py` on hidden + visible: base Rust and base Python 10/10, buggy Rust and buggy Python 0/10. Regression
  210/210 (Rust) and 247/247 (Python) in all four.
* Single-bug variants (base plus one file of the patch), both languages: each hidden script fails only for its own
  bug, the visible script fails for every bug, and there are no regressions. The results are the same in both
  languages and match the table in NOTES.md.
* Equivalence: every script was re-run on both buggy copies with `UPDATE_GOLDENFILES=1`. Wherever a command's
  success or failure differed from the script, its `!>` prefix was flipped and the script was run again, until it
  ran through. The resulting buggy outputs are byte-identical between Rust and Python for all 10 scripts, including
  which commands flip. The base outputs regenerated in both languages are byte-identical to the committed scripts.
* Every expected output in `hidden/` and `visible/` was checked by hand against SQL three-valued logic,
  outer-join semantics, the FK rules and the validation order in `Table::validate_row`. No errors were found.

## Changes

1. **SPEC.md, bug 1: the Report's claim about partial column lists was false.** It said "Column lists that leave out
   at least one column work correctly". On the buggy code, a partial list whose row has exactly as many values as
   the table has columns takes the same faulty fast path. With `CREATE TABLE q (id INT PRIMARY KEY, name STRING)`,
   `INSERT INTO q (id) VALUES (3, 'z')` succeeds and stores `3, 'z'`. The base rejects it with
   `column and value counts do not match`, which is what the Expected behaviour section already requires.
   * The Report sentence now ends "... work correctly when each row has one value per listed column."
   * A third symptom bullet was added for that `INSERT INTO q (id) VALUES (3, 'z')` example (verified on base and
     buggy, both languages).
2. **hidden/insert_column_order: the case above was not pinned.** A fix that, for example, only rearranges full
   column lists in the planner would have left it broken and still passed. Added
   `!> INSERT INTO person (id, age) VALUES (9, 'Hal', 'h', 90)`, expecting
   `Error: invalid input: column and value counts do not match`. The script now has 17 commands. It passes on both
   bases. It fails on both buggy copies and on the bug-1-only variants (the new command alone also fails there). It
   still fails only for bug 1.
3. **SPEC.md, bug 3: the first Expected behaviour bullet overstated what the base does.** It said that
   `l LEFT JOIN r ON p` returns every `l` row for any `p`. On the base, FilterPushdown moves ON conjuncts that refer
   only to `l` into `l`'s scan, which drops `l` rows. For example,
   `emp e LEFT JOIN dept d ON e.dept_id = d.id AND e.id > 2` returns only rows 3 and 4, and
   `... LEFT JOIN dept d ON e.id = 1` returns only `e.id = 1`. WHERE over an outer join is similarly non-standard
   (NOTES.md already lists both as deliberately untested). Since the base is the reference fix and SPEC also
   requires existing behaviour and golden scripts to stay unchanged, an agent following the old bullet literally
   could have chased an unfixable contradiction. A bullet was added that limits the report to ON conditions in which
   each AND-part refers to a column of `r`. ON conditions with an `l`-only part, and WHERE over an outer join, keep
   their current behaviour. No hidden output changes.
4. **NOTES.md** updated to match: the bug 1 effect (the table-width partial-list case), the `insert_column_order`
   contents, and a pointer from "Things the hidden scripts deliberately avoid" to the new SPEC scope.

## Final matrix (`grade.py`, hidden + visible, after the changes)

| workspace | scripts | regression |
|---|---|---|
| base Rust | 10/10 | 210/210 |
| base Python | 10/10 | 247/247 |
| buggy Rust | 0/10 | 210/210 |
| buggy Python | 0/10 | 247/247 |
| bug 1 only (Rust, Python) | fail: bugfix, insert_column_constraints, insert_column_order | clean |
| bug 2 only (Rust, Python) | fail: bugfix, or_null_filters, or_null_select, or_null_writes | clean |
| bug 3 only (Rust, Python) | fail: bugfix, outer_join_null_keys, outer_join_null_keys_queries | clean |
| bug 4 only (Rust, Python) | fail: bugfix, delete_multiple_references, update_multiple_references | clean |
