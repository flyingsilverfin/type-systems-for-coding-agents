# Tier 5d per-site reach: date (degraded Python base)

Inputs: the site list and clean-base statuses in `reviews/t5/sites_date.json`; the degraded reference
`toydb/tasks/date/ref/t5d-python.patch`; the site map in `build_t5d/phase3.json`; `build_t5d/m1_pass2.json`;
`git diff HEAD` plus untracked files of the 6 workspaces; `results/t5d_date_py_*.{json,log}`; and the agent
transcripts, for how each site was found. I didn't run anything. Machine-readable version: `sites_date.json`.

Cells: **ok** = edited and right; **AUTO** = the base handles it with no edit; **wrong** = edited, but the
content is wrong; **MISS** = no relevant edit, and the base doesn't handle it. `d_` = t5d (degraded base), `r_` =
t5r (clean base, from `reviews/t5/sites_date.json`).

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

The degraded base needs edits at the same 8 sites as the clean one: 2, 5, 6, 8, 15, 16, 18 and 24. The other 19
are still `case _`-style defaults or derived tables: `_JSON_ENCODERS` falls back to the typed form,
`to_sql_literal` falls to the constant display, the pgwire defaults give TEXT, `DATATYPES` comes from
`TYPE_TAGS`, and the keyword and type rows come from enum iteration. None of the 6 runs touched lint, pgwire or
system.py, and every script that depends on those sites passes.

## Counts

| | missed | reached_wrong | wrong, B2+B4 merged |
|---|---|---|---|
| t5d Sonnet (sm a/b/c) | 0 | 5 (D1 x3, B2+B4 in smb) | 4 |
| t5d Opus (oh a/b/c) | 0 | 2 (D1 in oha, ohc) | 2 |
| **t5d total** | **0** | **7** | **6** |
| t5r Sonnet | 0 | 7 (D1 x3, B2+B4 in sma, smc) | 5 |
| t5r Opus | 0 | 3 (D1 x3) | 3 |
| **t5r total** | **0** | **10** | **8** |

Hidden failures confirm the cells. ohb passes 45/45. oha, ohc, sma and smc fail only date_describe. smb fails
date_describe plus date_bk_values, date_bk_read_values (restore: `invalid date`), date_bk_restore_diff and
date_t5_cluster (backup checksum).

## Per-site observations

- **No site was missed on the degraded base that was reached on the clean one.** All 48 edit-needing site-runs
  were reached, the same as on the clean base.
- **B2 Encoder.value (16)** is the one site `m1_pass2` lists as unfindable (`degraded_found: false`). The
  getattr visitor `_write_<name>` and `_write_string(self, v: str)` don't name the sibling class. All 6 runs still
  added `_write_date`, through two routes:
  - The `Decoder._read_string` handler sits 70 lines below and builds a `Value.String`, which sibling greps hit.
  - B1 (`TYPE_TAGS` KeyError) fails existing backup tests, and that leads straight into the file.
  - Content: smb wrote the date as `struct.pack(">q", v)`, copying `_write_integer` just above. The visitor
    passes the raw `int` (`value.value`), not the `Value`, which invites this. smb read only lines 232-262 and
    never the module docstring ("a value of a data type added later [is written as] its display in query results
    as a string").
  - sma, which got this wrong on the clean base, got it right here. It changed `Encoder.value` to pass
    `str(value)` for dates. smc wrote `format_date(v)`.
  - Net: 1/6 wrong on t5d vs 2/6 on t5r. That's chance at n=3, not a degradation effect.
- **F1 (5) and D-text (2)**: loud on the clean base, silent on the degraded one (`_LITERAL_VALUES.get` falls back
  to `str(literal)`; `_TEXT_PARSERS` raises the ordinary invalid-value error). Both were reached and right in 6/6
  runs. They were found because the string-keyed table entries build sibling values (`Value.String(...)`,
  `V.String(text)`, `"FLOAT"` keys):
  - oha grepped `'"string"\|"STRING"\|V.String\b'`, explicitly hunting string-keyed tables;
  - sma grepped `Float\|FLOAT\|\.String\b`;
  - smb and smc grepped `String|DataType.|STRING`.
- **P2 (8)**: still loud (`_LITERALS.get` -> None -> panic), and it was found the same way, through
  `_lit_string`. Reached in 6/6. Three runs (ohb, smb, smc) put the `"date"` entry first in the dict. That's
  harmless.
- **D1 describe (6)**: the only systematic error, exactly as on the clean base. It is silent in both trees and
  isn't in `m1_rows`.
  - All 6 runs edited the string-keyed `_arithmetic_type` handler (ohc split `"add"`/`"subtract"` into new
    handlers).
  - The Sonnet runs typed only exact pairs, so the three unknown-operand lines fail, the same as clean Python.
  - Opus did better than on the clean base:
    - oha and ohc used `may_return` for `d + (NULL+1)` but not for `(NULL+1) - d`, so 1 line fails;
    - ohb also used `may_return(lhs, [Date])` on the subtract side and passes date_describe. It is the first
      Python run, clean or degraded, to get D1 fully right.
  - `may_return` sits in both bases, so I credit this to chance at n=3, not to the degradation.
- **B1 (15) and pinning tests (24)**: the existing-test failures surfaced them, as on the clean base. Every run
  updated `len(Keyword)`, `len(DataType)`, the backup `"05" unknown type tag` test (now `"06"`) and the
  sys_language, sys_queries and sys_cluster goldens.
- **Discovery of the backup docstring**: ohb and ohc ran `grep -i "added later"` early. That surfaces the backup
  and pgwire "type added later" contracts no matter how the dispatch is written. oha and sma read the top of
  backup/format.py after the KeyError. smb skipped the docstring and is the only one with the wrong format.
- **Redundant edits on AUTO sites**:
  - sma and smc added an explicit `Value.Date` branch to `to_sql_literal` (correct);
  - sma added a comment ("dates use the typed form") to `_JSON_ENCODERS`, showing that it read the registry and
    relied on the fallback.

## Conclusion

- The degradation didn't make Sonnet or Opus miss any date site. Misses are 0 on t5d vs 0 on t5r, and
  reached_wrong is 7 vs 10 (Sonnet 5 vs 7, Opus 2 vs 3).
- The one `m1_pass2` unfindable site (B2, 16) was reached by all 6 runs, by two routes:
  - its loud sibling handler `_read_string` and the B1 KeyError from existing tests both lead into the same file;
  - the file's docstring states the contract.
- The two sites the degradation turned from loud to silent (2 and 5; 16 and 18 are loud again after pass 2) were
  found and right in 6/6 runs. The string-keyed tables still hold entries that build a sibling `Value`, so the
  agents' sibling greps hit them.
- The one silent-in-both site (D1) gave the same content error as on the clean base. Opus was slightly better
  here (1 line or 0 lines wrong vs 3), which I put down to chance.
- The only degradation-flavoured error is smb's B2/B4. The getattr visitor hands `_write_date` a raw int, and
  smb copied `_write_integer`'s 8-byte pack. The clean base produced the same mistake twice without that nudge.
- Bottom line: for date, the degraded dispatch styles cost nothing in reach. Every site is clustered next to a
  sibling that either fails loudly or names the sibling value class.
