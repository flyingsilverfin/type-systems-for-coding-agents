# between_in — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/between_in/rust` / `refs/between_in/python`; the task script
directory is excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included).

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/parser/lexer.rs` | 7 | 0 |
| `src/sql/parser/parser.rs` | 155 | 10 |
| **Total (2 files)** | **162** | **10** |

All application code; no unit tests added (the base has no parser unit tests).

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/parser/lexer.py` | 2 | 0 |
| `toydb/sql/parser/parser.py` | 173 | 9 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 |
| `tests/sql/parser/test_parser.py` | 190 | 0 |
| **Total (4 files)** | **366** | **10** |

Application code only (`toydb/`): 2 files, 175 added, 9 removed. Tests: 2 files, 191 added, 1 removed (the
pinned keyword count 66 → 68, parser cases for BETWEEN/IN, and `test_peek_second`).

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 13/13 | 210/210 |
| Python reference | 1/1 | 13/13 | 248/248 |

# Tier 2

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/between_in/rust` / `refs/between_in/python`; `-x task` excludes
both task script directories, `src/sql/testscripts/task` + `tests/scripts/task` resp.
`tests/sql/testscripts/task` + `tests/e2e/scripts/task`, and nothing else). Lines are raw diff `+`/`-` lines.
The tier-1 hunks applied unchanged (all touched files are byte-identical in tiers 1 and 2).

## Rust

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `src/sql/parser/lexer.rs` | 7 | 0 | yes |
| `src/sql/parser/parser.rs` | 155 | 10 | yes |
| `docs/sql.md` | 29 | 13 | no (docs exist only at tier 2) |
| **Total (3 files)** | **191** | **23** | |

Outside the tier-1 file set: 1 file, 29 added / 13 removed, all documentation (keyword list, BETWEEN/IN in the
comparison operators section, precedence table, re-aligned). Application code: identical to tier 1 (162 / 10).

## Python

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 2 | 0 | yes |
| `toydb/sql/parser/parser.py` | 173 | 9 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | yes |
| `tests/sql/parser/test_parser.py` | 190 | 0 | yes |
| **Total (4 files)** | **366** | **10** | |

Outside the tier-1 file set: 0 files, 0 lines (identical to the tier-1 patch).

## Grading (`tiers/t2/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 14/14 | 3/3 | 296/296 |
| Python reference | 14/14 | 3/3 | 326/326 |
| Rust base | 0/14 | 0/3 | 296/296 |
| Python base | 0/14 | 0/3 | 325/325 |

# Tier 3

Patches: `t3-rust.patch`, `t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t3/`; base = `rust` / `python`, ref = `refs/between_in/rust` / `refs/between_in/python`; `-x task` excludes
both task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-2 patch
applied with 3 Rust and 2 Python lexer/test hunks re-placed by hand (the tier-3 lexer has the 9 extension keywords,
so `In` goes after `Import` and the Python keyword count is 75 → 77); the patches reproduce the refs exactly from
the base (checked). "vs tier-2-only" is the diff from the tier-2 patch applied to the tier-3 base.

## Rust

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `src/sql/parser/lexer.rs` | 7 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 141 | 10 | +9 / -23 (builds AST nodes; expansion moved to `ast.rs`) | yes |
| `docs/sql.md` | 29 | 13 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 70 | 4 | +70 / -4 | no |
| `src/sql/parser/digest.rs` | 45 | 1 | +45 / -1 | no |
| `src/sql/planner/planner.rs` | 8 | 0 | +8 / -0 | no |
| **Total (6 files)** | **300** | **28** | **+132 / -28** | |

`digest.rs` is 28 / 1 application code and 17 test lines (digest unit test cases); everything else is application
code or docs. Application code: 5 files, 254 added / 15 removed (tier 2: 162 / 10). Outside the tier-2 file set: 3
files, 123 added / 5 removed, all application code except the 17 test lines.

## Python

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 165 | 9 | +9 / -17 (builds AST nodes; expansion moved to the planner) | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (75 → 77) | yes |
| `tests/sql/parser/test_parser.py` | 190 | 0 | +23 / -23 (AST dumps of the new nodes) | yes |
| `toydb/sql/parser/ast.py` | 71 | 0 | +71 / -0 | no |
| `toydb/sql/planner/planner.py` | 61 | 13 | +61 / -13 | no |
| `toydb/sql/execution/digest.py` | 14 | 0 | +14 / -0 | no |
| `tests/sql/execution/test_digest.py` | 17 | 0 | +17 / -0 | no |
| `tests/sql/planner/test_planner.py` | 31 | 0 | +31 / -0 | no |
| **Total (9 files)** | **552** | **23** | **+226 / -53** | |

Application code (`toydb/`): 5 files, 313 added / 22 removed (tier 2: 175 / 9). Tests: 4 files, 239 added / 1
removed. Outside the tier-2 file set: 5 files, 194 added / 13 removed (146 / 13 application code, 48 tests).

## Grading (`tiers/t3/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|
| Rust reference | 14/14 | 3/3 | 6/6 | 496/496 |
| Python reference | 14/14 | 3/3 | 6/6 | 408/408 |
| Rust tier-2-only | 14/14 | 3/3 | 0/6 | 479/479 |
| Python tier-2-only | 14/14 | 3/3 | 0/6 | 407/407 |
| Rust base | – | – | 0/6 | 479/479 |
| Python base | – | – | 0/6 | 406/406 |

# Tier 4

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/between_in/rust` / `refs/between_in/python`; `-x task` excludes
both task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-3
patch applied with 1 Rust and 3 Python hunks re-placed by hand (Rust `parse_column_default`, after tier 4's
`parse_drop`; Python keyword count 87 → 89, the `precedence` hunk into `parser/format.py` where tier 4 moved the
function, and the `desugar` hunk into tier 4's `desugar_expression`); the patches reproduce the refs exactly from
the base (checked). "vs tier-3-only" is the diff from the adapted tier-3 patch applied to the tier-4 base.

## Rust

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `docs/sql.md` | 29 | 13 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 7 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 141 | 10 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 70 | 4 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 45 | 1 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 8 | 0 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 25 | 0 | +25 / -0 | no |
| `src/sql/execution/lint.rs` | 49 | 13 | +49 / -13 | no |
| **Total (8 files)** | **374** | **41** | **+74 / -13** | |

`format.rs` is 19 application + 6 test lines (4 formatter test cases); `lint.rs` 36 / 13 application + 13 test lines
(2 lint test cases); `digest.rs` as at tier 3 (28 / 1 application, 17 test). Application code: 7 files, 309 added /
28 removed (tier 3: 254 / 15). Outside the tier-3 file set: 2 files, 55 / 13 application code and 19 test lines.

## Python

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 165 | 9 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 71 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 60 | 15 | 0 / 0 (tier 3: 61 / 13; re-placed into `desugar_expression`) | yes |
| `toydb/sql/execution/digest.py` | 10 | 0 | 0 / 0 (tier 3: 14; `precedence` moved) | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (87 → 89) | yes |
| `tests/sql/parser/test_parser.py` | 190 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_digest.py` | 17 | 0 | 0 / 0 | yes |
| `tests/sql/planner/test_planner.py` | 31 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 14 | 0 | +10 / -0 (the other 4 are the tier-3 `precedence` lines) | no |
| `toydb/sql/execution/lint.py` | 26 | 7 | +26 / -7 | no |
| `tests/sql/parser/test_format.py` | 18 | 0 | +18 / -0 | no |
| `tests/sql/execution/test_lint.py` | 21 | 0 | +21 / -0 | no |
| **Total (13 files)** | **626** | **32** | **+75 / -7** | |

Application code (`toydb/`): 7 files, 348 added / 31 removed (tier 3: 313 / 22). Tests: 6 files, 278 added / 1
removed. Outside the tier-3 file set: 4 files, 40 / 7 application code (the 4 relocated `precedence` lines
included), 39 test lines.

## Grading (`tiers/t4/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (5 sql + 1 cluster) | hidden_t4 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|---|
| Rust reference | 14/14 | 3/3 | 6/6 | 6/6 | 833/833 |
| Python reference | 14/14 | 3/3 | 6/6 | 6/6 | 554/554 |
| Rust tier-3-only | build fails (E0004 in `format.rs`, `lint.rs`) | | | 0/6 | – |
| Python tier-3-only | 14/14 | 3/3 | 6/6 | 0/6 | 553/553 |
| Rust base | – | – | – | 0/6 | 810/810 |
| Python base | – | – | – | 0/6 | 551/551 |

# Tier 5

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/between_in/rust` / `refs/between_in/python`; `-x task` excludes
both task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The patches
reproduce the refs exactly from the base (checked: applied with `patch -p1` to fresh copies of the base, `diff -r`
against the refs is empty). The tier-4 patch applied with 2 Rust and 2 Python hunks re-placed by hand and one Python
unit-test expectation adapted (see `NOTES_t5.md`, step 1); "vs tier-4-only" is the diff from that adapted tier-4
patch applied to the tier-5 base.

## Rust

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `docs/sql.md` | 29 | 13 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 10 | 1 | +3 / -1 (`Keyword::ALL`: two entries, `[Keyword; 106]` → `108`) | yes |
| `src/sql/parser/parser.rs` | 141 | 10 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 70 | 4 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 45 | 1 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 8 | 0 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 25 | 0 | 0 / 0 (test hunks re-placed) | yes |
| `src/sql/execution/lint.rs` | 49 | 13 | 0 / 0 | yes |
| `src/sql/execution/system.rs` | 3 | 1 | +3 / -1 (`keyword_category` arm; 2 test cases) | no |
| `src/sql/testscripts/ext5/sys_language` | 5 | 1 | +5 / -1 | no |
| `src/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (12 files)** | **387** | **46** | **+13 / -5** | |

Application code: 8 files, 313 added / 30 removed (tier 4: 309 / 28); the tier-5 part is 4 / 2 (`lexer.rs` 3 / 1,
`system.rs` 1 / 1). Tests: 2 unit test cases (`system.rs`) and 3 existing tier-5 golden scripts whose pinned
keyword set/count changes (7 / 3 lines, byte-identical in both workspaces).

## Python

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 165 | 9 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 71 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 60 | 15 | 0 / 0 (`lower` re-placed after tier 5's `transform_expressions`) | yes |
| `toydb/sql/execution/digest.py` | 10 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 14 | 0 | 0 / 0 | yes |
| `toydb/sql/execution/lint.py` | 26 | 7 | 0 / 0 | yes |
| `toydb/sql/execution/system.py` | 1 | 1 | +1 / -1 (`OPERATOR_KEYWORDS`) | no |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (106 → 108) | yes |
| `tests/sql/parser/test_parser.py` | 190 | 0 | 0 / 0 (one expectation adapted to tier 5's `checks` fields) | yes |
| `tests/sql/execution/test_digest.py` | 17 | 0 | 0 / 0 | yes |
| `tests/sql/planner/test_planner.py` | 31 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_format.py` | 18 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_lint.py` | 21 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_system.py` | 2 | 0 | +2 / -0 | no |
| `tests/sql/testscripts/ext5/sys_language` | 5 | 1 | +5 / -1 | no |
| `tests/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/e2e/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (18 files)** | **636** | **36** | **+10 / -4** | |

Application code (`toydb/`): 8 files, 349 added / 32 removed (tier 4: 348 / 31); the tier-5 part is 1 / 1
(`system.py`). Tests: 10 files, 287 added / 4 removed.

## Grading (`tiers/t5/grade.py`)

| | tier-1 visible + hidden (14 sql) | hidden_t2 (3 cluster) | hidden_t3 (5 sql + 1 cluster) | hidden_t4 (5 sql + 1 cluster) | hidden_t5 (8 sql + 1 cluster) | regression |
|---|---|---|---|---|---|---|
| Rust reference | 14/14 | 3/3 | 6/6 | 6/6 | 9/9 | 1206/1206 (1181 + 23 tier-1..4 unit cases + 2) |
| Python reference | 14/14 | 3/3 | 6/6 | 6/6 | 9/9 | 818/818 (815 + 3 tier-1..4 unit tests) |
| Rust tier-4-only | 14/14 | 3/3 | 6/6 | 6/6 | 7/9 (`sys_keywords`, `sys_categories` silent) | 1204/1204 |
| Python tier-4-only | 14/14 | 3/3 | 6/6 | 6/6 | 8/9 (`sys_categories` silent) | 813/818 (existing `ext5` scripts `sys_language`, `sys_queries`, `sys_cluster` + their 2 aggregate unit tests) |
| Rust base (copy of `tiers/t5/rust`) | – | – | – | – | 0/9 | 1181/1181 |
| Python base (copy of `tiers/t5/python`) | – | – | – | – | 0/9 | 815/815 |
| Rust mutant: ref without the `keyword_category` arm (S2 missed) | | | | | 8/9 (`sys_categories`) | 1203/1206 (`ext5/sys_language` + the ref's 2 new unit cases) |
