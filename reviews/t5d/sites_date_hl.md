# Tier 5d per-site reach: date, Haiku-low (Python, degraded base)

Inputs: the 27 sites and ids of `reviews/t5/sites_date.json`, the degraded reference `toydb/tasks/date/ref/t5d-python.patch`
and its site map in `build_t5d/phase3.json`, the date rows of `build_t5d/m1_pass2.json`, `git diff HEAD` (commit
"baseline") and the untracked files of `runs/t5d_date_py_hl{a,b,c}`, `results/t5d_date_py_hl*.{json,log}`, and the three
run transcripts (read only to see how each agent searched). Nothing was built or run. Machine-readable version:
`sites_date_hl.json`.

Cells: **ok** = edited and right; **AUTO** = the base handles it with no edit; **wrong** = edited, wrong content;
**MISS** = no relevant edit. The t5r columns are copied from `reviews/t5/sites_date.json`.

| # | site | t5d hla | t5d hlb | t5d hlc | t5r py_hla | t5r py_hlb | t5r py_hlc | t5r rs_hla | t5r rs_hlb | t5r rs_hlc |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | A json typed form | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 1 | D sql_literal | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 2 | D text->value (parse_value/from_text) | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | D JSON acceptance | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 4 | generic t3 (stats/digests/CSV/IMPORT) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | F1 format literal | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | D1 describe date arithmetic | wrong | MISS | wrong | wrong | MISS | wrong | MISS | MISS | wrong |
| 7 | L1 lint literal type | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 8 | P2 prepared literal | ok | MISS | ok | ok | ok | ok | ok | ok | ok |
| 9 | generic t4 (views/prepare/estimate/changes) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 10 | W1 pg type text(25,-1) | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 11 | W2 pg text format | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 12 | W3 pg binary format | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 13 | W4 OID 1082 unchanged | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 14 | W5 COPY FROM field | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 15 | B1 type tag 5 | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | B2 write DATE value (string) | wrong | wrong | ok | wrong | wrong | wrong | wrong | wrong | wrong |
| 17 | B3 tag_type 5 -> DATE | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 18 | B4 read DATE value (string) | wrong | wrong | ok | wrong | wrong | wrong | wrong | wrong | wrong |
| 19 | B5 listing/diff/restore | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | S1 toydb_keywords DATE | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 21 | S2 keyword category type | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | S4 toydb_types row | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | ok | ok | ok |
| 23 | S5 toydb_columns/statistics | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | existing pinning tests | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 25 | M2 matviews | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | CHECK/policies | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

Hidden scripts: hla 40/45 (bk_values, bk_read_values, bk_restore_diff, describe, t5_cluster), hlb 34/45 (those five
plus changes, lint, matviews, prepared, views, ext4_cluster), hlc 44/45 (describe only). Regression 815/815 in all three.

The degraded base keeps the same Python edit-needed set as the clean base: 2, 5, 6, 8, 15, 16, 18, 24. Every AUTO
site was confirmed AUTO on the degraded base, both from the code (permissive fallbacks in json/pgwire/read_field,
`DATATYPES` derived from `TYPE_TAGS`, enum iteration for S1/S4) and by the hidden scripts that cover it passing in all
three runs (date_json, date_import, date_export, date_pg_*, date_bk_read_type, date_sys_*).

## Counts

| | missed | reached_wrong | wrong, B2+B4 merged |
|---|---|---|---|
| t5d Python Haiku (hl a/b/c) | 2 (D1 hlb, P2 hlb) | 6 (hla: D1, B2, B4; hlb: B2, B4; hlc: D1) | 4 |
| t5r Python Haiku | 1 (D1 hlb) | 8 | 5 |
| t5r Rust Haiku | 2 (D1 hla, hlb) | 7 | 4 |

Of the 24 Python site-runs that need an edit, 22 were reached (t5r Python Haiku: 23 of 24).

## Per-site observations

- **P2 prepared literal (8): the only new miss, in hlb.** `prepared.py` is untouched, so EXECUTE with a DATE
  argument panics with `unknown value Date(...)`. That fails date_prepared, date_changes and date_ext4_cluster.
  - The site is still loud on the degraded base (`_LITERALS.get` gives None, then a panic) and m1 marks it findable
    (`ast.Literal.String` in `_lit_string`).
  - hlb's early `grep -rln Float` listed `prepared.py` (tool call 5), but the agent never opened it. Its later grep
    for `Literal\.(String|Float)` (call 30) was cut by `| head -20` before it reached `prepared.py`.
  - None of hlb's probe scripts PREPAREs or EXECUTEs, and no existing test runs EXECUTE with a date. So the miss is
    `loud_unexercised`.
  - The grep would have matched the clean base's `ast.Literal.String(s)` arm too. This is a search accident (output
    truncation, no tier-4 probe), not an effect of the degradation's renaming.
  - hla and hlc found it the way m1 predicts: hla by reading `prepared.py` after a Literal grep (calls 21, 25), hlc
    from `grep -rn Literal` (call 9, read at 24).
- **D1 describe (6)**: same pattern as the clean base.
  - hlb missed it (silent; `describe.py` never opened), exactly as t5r py_hlb did.
  - hla and hlc handle date±int, int+date and date−date for known types, but not the unknown-operand rule. Only
    three lines of date_describe fail, as in t5r.
  - On the degraded base, arithmetic dispatches through the string-keyed `_EXPRESSION_TYPERS` table. hla
    re-pointed the "add" and "subtract" keys to new handlers; hlc patched `_arithmetic_type`, as the reference does.
  - hlc found the site late (call 93), by grepping DESCRIBE/ESTIMATE in the test scripts.
- **B2/B4 backup value (16, 18): better than on the clean base.** hla and hlb store an 8-byte `toordinal()`, the
  same design error as all three t5r Haiku runs in both languages. Restore then fails with `invalid date ordinal`.
  - hlc writes `isoformat()` as a string and parses it back, which is correct. It is the first Haiku run on either
    base to get this right.
  - hlc's transcript shows it read the module docstring ("a value of a data type added later: its display ... as a
    string") and updated that docstring alongside the code (calls 36-38).
  - m1 lists B2 as **unfindable** by grep on the degraded base: `_write_string(self, v: str)` has no String token,
    and dispatch goes through a getattr visitor. All three runs still reached it, because it sits beside `TYPE_TAGS`.
    hla and hlc grepped for `TYPE_TAGS` or the backup module. hlb followed the existing-test `KeyError:
    <DataType.Date: 4>` traceback from `check.sh` (call 36) into `backup/format.py`, then read the
    `_write_*`/`_read_*` handlers.
- **D text→value (2) and F1 format literal (5)**: the degradation turned both from loud into **silent** (permissive
  `.get` defaults), but all three runs reached both and got them right. They were found next to the sibling entries
  in the string-keyed tables (`"STRING": _parse_str`, `"string": lambda ...`), as m1 predicts.
- **B1 and the pinning tests (15, 24)**: reached by all three. Existing tests fail at once through the `TYPE_TAGS`
  KeyError and the sys goldens.
- **D sql_literal (1)**: AUTO. hla and hlb again added a redundant explicit `DATE 'iso'` branch, which is correct
  and harmless, as their t5r counterparts did.
- **Not a tier-5 site**: hlb's date_ext4_cluster also reports `UnexpectedEof` at an EXECUTE. That follows from the
  P2 panic on the server side. No cluster-wide serde failure of the t5r py_hla/py_hlb kind shows up here: hla and hlc
  pass every cluster script except hla's date_t5_cluster, which fails on backup.

## Conclusion

- **Haiku missed one more site on the degraded base than on the clean one (2 vs 1), but the extra miss is not
  attributable to the degradation.** The new miss is P2 in hlb.
  - m1 rates P2 findable and loud on both bases, and the agent's grep would have matched it on either base.
  - It was lost to a truncated `head -20` and the lack of any EXECUTE probe (`loud_unexercised`).
- **The sites the degradation made unfindable or silent were all reached by all three runs.** These are B2
  (unfindable by grep), and D text→value and F1 (silent defaults). Haiku found them next to sibling table entries, by
  following an existing-test traceback, and by reading the backup module.
- **The D1 miss is the same silent site, in the same repeat (b), as on the clean base.**
- **reached_wrong fell from 8 to 6** (5 to 4 with B2+B4 merged). hlc got the backup wire format right, from the
  module docstring. That is one run at n=3, more likely chance than a degradation effect.
- **Net: at n=3 the degraded base shows no measurable site-reach penalty for Haiku on date.** Python Haiku on t5d
  (2 missed, 6 wrong) is level with Rust Haiku on the clean base (2 missed, 7 wrong).
