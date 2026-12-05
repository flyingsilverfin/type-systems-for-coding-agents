# Tier 5 per-site reach: date

Inputs: `toydb/tasks/date/sites_t5.json` (27 sites; ids below are its indexes), the per-site record table in
`EXT5_AMENDMENTS.md`, `ref/t5-{rust,python}.patch`, `git diff HEAD` of each of the 18 workspaces (the single
commit is "baseline"), and `results/t5r_date_*.{json,log}` to confirm. Nothing was built or run. Machine-readable
version: `sites_date.json` (Rust cells also carry `compiler_forced`, Python cells `red_test_if_missed`).

Cells: **ok** = edited and right; **AUTO** = the base handles it in this language with no edit; **wrong** = edited
(or forced) but the content is wrong; **MISS** = no relevant edit and the base doesn't handle it. rcf = Rust
compiler flags the site.

| # | site | rcf | rs_hla | rs_hlb | rs_hlc | rs_sma | rs_smb | rs_smc | rs_oha | rs_ohb | rs_ohc | py_hla | py_hlb | py_hlc | py_sma | py_smb | py_smc | py_oha | py_ohb | py_ohc |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | A json typed form | Y | ok | ok | ok | wrong | wrong | wrong | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 1 | D sql_literal | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 2 | D text->value (parse_value/from_text) | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 3 | D JSON acceptance | Y | ok | ok | ok | wrong | wrong | wrong | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 4 | generic t3 (stats/digests/CSV/IMPORT) | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 5 | F1 format literal | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 6 | D1 describe date arithmetic | - | MISS | MISS | wrong | wrong | MISS | wrong | ok | ok | ok | wrong | MISS | wrong | wrong | wrong | wrong | wrong | wrong | wrong |
| 7 | L1 lint literal type | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 8 | P2 prepared literal | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 9 | generic t4 (views/prepare/estimate/changes) | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 10 | W1 pg type text(25,-1) | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 11 | W2 pg text format | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 12 | W3 pg binary format | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 13 | W4 OID 1082 unchanged | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 14 | W5 COPY FROM field | Y | ok | ok | ok | ok | wrong | wrong | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 15 | B1 type tag 5 | Y | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 16 | B2 write DATE value (string) | Y | wrong | wrong | wrong | wrong | wrong | wrong | ok | ok | ok | wrong | wrong | wrong | wrong | ok | wrong | ok | ok | ok |
| 17 | B3 tag_type 5 -> DATE | - | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 18 | B4 read DATE value (string) | Y | wrong | wrong | wrong | wrong | wrong | wrong | ok | ok | ok | wrong | wrong | wrong | wrong | ok | wrong | ok | ok | ok |
| 19 | B5 listing/diff/restore | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 20 | S1 toydb_keywords DATE | - | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 21 | S2 keyword category type | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 22 | S4 toydb_types row | - | ok | ok | ok | ok | ok | ok | ok | ok | ok | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 23 | S5 toydb_columns/statistics | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 24 | existing pinning tests | - | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok |
| 25 | M2 matviews | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |
| 26 | CHECK/policies | - | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO | AUTO |

Per-language "needs an edit" sets (decided from the base code, not from the JSON's `automatic` field):
- Rust: 19 sites (all but 4, 9, 13, 19, 21, 23, 25, 26). 14 are compiler-flagged; 5 are not: D1 (6), B3 (17),
  S1 (20), S4 (22), and the pinning tests (24).
- Python: 8 sites (2, 5, 6, 8, 15, 16, 18, 24). Everything else is a `case _` fallback or a derived table: JSON
  output and acceptance go through `typed_json`/`typed_value`+`from_text`, `to_sql_literal` through the
  constant display, all four pgwire sites through `case _` (asymmetry P), B3 through `DATATYPES` (asymmetry B),
  S1/S4 through enum iteration.

## Counts

| | missed | reached_wrong | wrong, pairs merged* |
|---|---|---|---|
| Rust Haiku (hl a/b/c) | 2 (D1 x2) | 7 | 4 |
| Rust Sonnet (sm a/b/c) | 1 (D1) | 16 | 10 |
| Rust Opus (oh a/b/c) | 0 | 0 | 0 |
| **Rust total** | **3** | **23** | **14** |
| Python Haiku | 1 (D1) | 8 | 5 |
| Python Sonnet | 0 | 7 | 5 |
| Python Opus | 0 | 3 | 3 |
| **Python total** | **1** | **18** | **13** |

\* B2+B4 count as one decision (one wire format, written and read back consistently), and so do A+D-JSON in Rust
Sonnet (plain JSON strings both ways).

Of the 45 Rust site-runs that need an edit but get no compiler flag, 42 were reached. Every miss is D1. B3, S1 and
S4 were done by all 9 Rust runs. Of the 72 Python site-runs that need an edit, 71 were reached; the miss is D1 again.

## Per-site observations

- **D1 describe (6)**: the only site anyone missed, and the only one where nobody in Python got the content right.
  - Missed (describe untouched): rs_hla, rs_hlb, rs_smb, py_hlb. The arithmetic falls into `float_datatype` /
    `float_type` and gives NULL types. That fails date_describe, date_views, date_lint (view column types),
    date_prepared, date_matviews and date_ext4_cluster.
  - Wrong: rs_hlc, rs_sma, rs_smc and 8 of the 9 Python runs, including all three Python Opus runs. They handle the
    known-type cases (date±int, int+date, date−date) but not the unknown-operand rule (`d + (NULL + 1)` → DATE,
    `(NULL + 1) - d` → INTEGER). Only three lines of date_describe fail, which is the sole failure of py_oha, py_ohb,
    py_ohc and py_smb.
  - Right: rs_oha, rs_ohb, rs_ohc. All three wrote a separate date branch that uses `may_return`/`is_null` for
    unknown operands. The site is silent in both languages and the compiler had no part in this. Why Rust Opus did
    it and Python Opus didn't is not explained by anything I found (the doc comments are identical); possibly chance
    at n=3.
- **B2/B4 backup value (16, 18)**: the dominant content error, with the same design mistake in both languages. The
  agent stores the date's internal day count or ordinal (8 or 4 bytes) instead of "its display as a string".
  - Rust: wrong in 6/9 runs, all Haiku and all Sonnet. Python: wrong in 5/9 (all Haiku, sma, smc).
  - Correct: all Opus runs in both languages, plus py_smb. py_oha turned the `case _: panic` into a generic
    string fallback, which is also correct.
  - In Rust the compiler forced the arms (E0004), so these are reached_wrong. In Python, a miss would be loud at the
    first backup, but no existing test backs up a DATE, so the panic only fires if the agent tests it.
  - This decides date_bk_values, date_bk_read_values, date_bk_restore_diff and date_t5_cluster.
- **A / D-JSON (0, 3)**: all three Rust Sonnet runs wrote dates as plain JSON strings and accepted plain strings on
  import, against the json doc ("other values use a typed form").
  - Forced by the compiler, wrong in content. This fails date_json, date_import, date_export, date_stats,
    date_changes, date_prepared and date_ext_cluster.
  - Rust Haiku and Opus got it right. In Python both sites are AUTO (`case _: typed_json` and
    `case _: typed_value`+`from_text`), so the error isn't possible there.
- **W5 COPY FROM (14)**: rs_smb and rs_smc mapped `DataType::Date => types::TEXT` in `read_field`. That
  compiles but decodes a STRING, which fails as `invalid datatype STRING for DATE column d` (date_pg_copy_from).
  The compiler forced the arm but not its content. Python is AUTO.
- **W1-W4 pgwire**: all Rust runs used `text(25,-1)`. Nobody added OID 1082 in either language, so the W4 trap
  caught no one.
  - Off-site: rs_ohc added `expression_name` → `date` for a DATE literal (PostgreSQL's name), but the spec gives
    `?column?`. That is its only failure (date_pg_types).
  - W1 itself is right in that run. I record this as an unlisted over-edit, not a site miss.
- **B3, S1, S4 (Rust, not flagged)**: all 9 Rust runs edited `tag_type`, `Keyword::ALL` and `DataType::ALL`,
  plus the pinning tests. Asymmetries B and K therefore cost Rust nothing on this task. The likely reason is that
  each array or table sits right next to a forced match (`type_tag`; the lexer's exhaustive `Display`; the
  `DataType` impl), and `ALL: [_; N]` needs its length bumped. That last point is inference, not checked in
  transcripts.
- **S2 / existing tests (21, 24)**: every run in both languages added `Date` to `Keyword::datatype()` (so the
  category is `type`) and updated sys_language, sys_queries, sys_cluster and the backup tag unit test identically.
- **Python AUTO sites redundantly edited**: hla, hlb, oha, ohb, sma and smb added an explicit `Value.Date` case to
  `to_sql_literal`. It is correct and harmless.
- **Not a tier-5 site**: py_hla and py_hlb fail every cluster script (date_queries, date_writes, date_explain,
  date_ext_cluster, date_ext4_cluster, date_t5_cluster) with `invalid data ... UnexpectedEof`. That is a tier-1
  `Value` serde problem. Their tier-3/4/5 site code is otherwise as tabled.

Python "would a red test have led there" (`red_test_if_missed` in the JSON):
- B1 and the pinning tests: yes, at once. B1 through the `TYPE_TAGS` KeyError in existing backup tests and sys
  goldens; the pinning tests through asymmetry K.
- D-text, F1 and P2: loud, but only when a date reaches IMPORT, FORMAT or EXECUTE.
- B2/B4: loud only when a DATE is backed up or restored.
- D1: silent.

## Conclusion

- **Finding the sites did not get hard at ~20k lines for date.** 4 misses in 243 edit-needing site-runs (171 Rust,
  72 Python), and all 4 are D1, a silent site in both languages. The defaults in the base are mostly right for a new
  type: Python's `case _` fallbacks make 19/27 sites automatic, and Rust's exhaustive matches flag 14 of its 19.
- **Content is where runs lose.** There are 23 (Rust) and 18 (Python) reached_wrong cells against 3 and 1 misses.
  The wrong cells come from a handful of design misreadings: the backup value as a day count; JSON as a plain
  string; COPY via TEXT decode; the unknown-operand describe rule.
- **The Rust compiler finds sites but doesn't check content.** All 8 Rust-only wrong cells (A x3, D-JSON x3, W5 x2) are at
  forced arms that Python handles automatically. Python's fallbacks encode the right answer; Rust's forced arms make
  the agent invent one. On this task, the "compiler helps find" effect is real but nearly moot, because the
  unflagged Rust sites (B3, S1, S4) were found anyway.
- **By model:**
  - Opus: zero Rust site errors and only the D1 subtlety in Python.
  - Sonnet in Rust: the worst cells. Three runs repeated the same JSON and backup misreadings, and two the W5 one.
    In Python, Sonnet's errors are D1 plus backup (sma, smc).
  - Haiku: about the same in both languages (D1 + backup format).
- **Rust vs Python:** Python looks better on raw wrong counts (18 vs 23) only because it has fewer sites to get
  wrong. Per decision (pairs merged, 14 vs 13) the languages are even. The model, not the language, separates the
  runs.
