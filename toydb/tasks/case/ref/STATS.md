# case — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/case/rust` / `refs/case/python`; the task script directory is
excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included).

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/parser/ast.rs` | 30 | 0 |
| `src/sql/parser/lexer.rs` | 15 | 0 |
| `src/sql/parser/parser.rs` | 42 | 0 |
| `src/sql/planner/planner.rs` | 15 | 0 |
| `src/sql/types/expression.rs` | 94 | 10 |
| **Total (5 files)** | **196** | **10** |

All application code; no unit tests added or changed.

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/parser/ast.py` | 43 | 0 |
| `toydb/sql/parser/lexer.py` | 5 | 0 |
| `toydb/sql/parser/parser.py` | 33 | 0 |
| `toydb/sql/planner/optimizer.py` | 5 | 0 |
| `toydb/sql/planner/planner.py` | 6 | 0 |
| `toydb/sql/types/expression.py` | 119 | 4 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 |
| **Total (7 files)** | **212** | **5** |

Application code only (`toydb/`): 6 files, 211 added, 4 removed (`optimizer.py` is a comment-only change).
Tests: 1 file, 1 added, 1 removed (the pinned keyword count 66 → 71, which SPEC.md permits).

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 12/12 | 210/210 |
| Python reference | 1/1 | 12/12 | 247/247 |
| Rust base | 0/1 | 0/12 | 210/210 |
| Python base | 0/1 | 0/12 | 247/247 |

Each reference also passes the other reference's own task scripts (10 Rust scripts, 7 Python scripts).

# Tier 2

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/case/rust` / `refs/case/python`; `-x task` excludes both task
script directories, `src/sql/testscripts/task` + `tests/scripts/task` resp. `tests/sql/testscripts/task` +
`tests/e2e/scripts/task`, and nothing else). Lines are raw diff `+`/`-` lines. The tier-1 hunks applied unchanged
(all touched files are byte-identical in tiers 1 and 2). "Tier-1 file set" = the files the tier-1 patch touches.

## Rust

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `src/sql/parser/ast.rs` | 30 | 0 | yes |
| `src/sql/parser/lexer.rs` | 15 | 0 | yes |
| `src/sql/parser/parser.rs` | 42 | 0 | yes |
| `src/sql/planner/planner.rs` | 15 | 0 | yes |
| `src/sql/types/expression.rs` | 94 | 10 | yes |
| `docs/sql.md` | 20 | 3 | no (docs exist only at tier 2) |
| **Total (6 files)** | **216** | **13** | |

Outside the tier-1 file set: 1 file, 20 added / 3 removed, all documentation (keyword list, expression list, a
"Conditional expressions" section, a precedence note). Application code: identical to tier 1 (196 / 10); the
derived serde carries the new variant through `Read::Scan` and `Explain(Plan)`.

## Python

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `toydb/sql/parser/ast.py` | 43 | 0 | yes |
| `toydb/sql/parser/lexer.py` | 5 | 0 | yes |
| `toydb/sql/parser/parser.py` | 33 | 0 | yes |
| `toydb/sql/planner/optimizer.py` | 5 | 0 | yes |
| `toydb/sql/planner/planner.py` | 6 | 0 | yes |
| `toydb/sql/types/expression.py` | 119 | 4 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | yes |
| `tests/sql/types/test_expression.py` | 23 | 1 | no (exists at tier 1, untouched there) |
| **Total (8 files)** | **235** | **6** | |

Outside the tier-1 file set: 1 file, 23 added / 1 removed, all unit tests (both CASE forms in the encoding/format
tables with Rust-derived bincode and Debug, and the unknown-variant probe moved from `\x14`, now `Case`, to `\x15`).
Application code: identical to tier 1 (211 / 4), because the tier-1 reference already contained the hand-written
`Case` serde (`serialize`, `deserialize`, `_VARIANTS`) that tier 2 needs and tier 1 never exercises.

## Grading (`tiers/t2/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 296/296 |
| Python reference | 13/13 | 3/3 | 325/325 |
| Rust base | 0/13 | 0/3 | 296/296 |
| Python base | 0/13 | 0/3 | 325/325 |
| Python tier-1-only mutants (serde missing / not in `_VARIANTS` / deserialize missing) | 13/13 | 0/3 | 325/325 |

# Tier 3

Patches: `t3-rust.patch`, `t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t3/`; base = `rust` / `python`, ref = `refs/case/rust` / `refs/case/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-2 patch applied
with offsets and fuzz 1 in three lexer hunks per language (the new keywords still land in alphabetical order next to
the 9 extension keywords); its one rejected hunk, the Python keyword count, was re-applied by hand as 75 → 80. The
patches reproduce the refs exactly from the base (checked). "vs tier-2-only" is the diff from the tier-2 patch
applied to the tier-3 base.

## Rust

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `src/sql/parser/lexer.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 42 | 0 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 94 | 10 | 0 / 0 | yes |
| `docs/sql.md` | 20 | 3 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 38 | 0 | +8 / -0 (`transform` arm) | yes |
| `src/sql/parser/digest.rs` | 21 | 1 | +21 / -1 (17 / 1 printer + precedence, 4 test cases) | no |
| `src/sql/json.rs` | 45 | 0 | +45 / -0 (21 writer arm, 24 unit test) | no |
| **Total (8 files)** | **290** | **14** | **+74 / -1** | |

Application code (`src/` outside test modules): 7 files, 242 added / 11 removed (tier 2: 196 / 10). Tests: 2 files,
28 added (4 digest cases, 2 JSON cases). Docs: 20 / 3 (unchanged from tier 2). Outside the tier-2 file set: 2 files,
66 added / 1 removed (38 / 1 application code, 28 tests). All four tier-3 sites are the four E0004 errors of the
tier-2-only build.

## Python

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 33 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 6 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 119 | 4 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (75 → 80) | yes |
| `tests/sql/types/test_expression.py` | 23 | 1 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 50 | 0 | +7 / -0 (`transform` case) | yes |
| `toydb/sql/execution/digest.py` | 11 | 0 | +11 / -0 (printer; precedence needed nothing) | no |
| `toydb/sql/execution/json.py` | 11 | 0 | +11 / -0 | no |
| `tests/sql/execution/test_digest.py` | 13 | 0 | +13 / -0 | no |
| `tests/sql/execution/test_json.py` | 8 | 0 | +8 / -0 | no |
| **Total (12 files)** | **285** | **6** | **+50 / -0** | |

Application code (`toydb/`): 8 files, 240 added / 4 removed (tier 2: 211 / 4). Tests: 4 files, 45 added / 2
removed. Outside the tier-2 file set: 4 files, 43 added (22 application code, 21 tests).

## Grading (`tiers/t3/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (4 sql + 1 cluster) | regression |
|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 5/5 | 483/483 |
| Python reference | 13/13 | 3/3 | 5/5 | 406/406 |
| Rust tier-2-only | build fails (4 × E0004) | – | 0/5 | not run |
| Python tier-2-only | 0/13 (runtime error) | 0/3 | 0/5 | 406/406 |
| Rust base | – | – | 0/5 | 479/479 |
| Python base | – | – | 0/5 | 406/406 |

# Tier 4

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/case/rust` / `refs/case/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-3 patch applied
with offsets and fuzz except for hunks re-placed by hand with unchanged content (Rust: 9 lexer hunks, 3 `ast.rs`
traversal hunks and the `digest.rs` precedence hunk, whose context gained tier 4's keywords and
`Expression::Parameter`; Python: the 5 `ast.py` hunks, 3 lexer hunks, and the keyword count 87 → 92). The patches
reproduce the refs exactly from the base (checked). "vs tier-3-only" is the diff from the adapted tier-3 patch
applied to the tier-4 base.

## Rust

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `docs/sql.md` | 20 | 3 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 42 | 0 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 38 | 0 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 21 | 1 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 94 | 10 | 0 / 0 | yes |
| `src/sql/json.rs` | 45 | 0 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 19 | 0 | +19 / -0 | no |
| `src/sql/planner/describe.rs` | 26 | 0 | +26 / -0 | no |
| `src/sql/execution/lint.rs` | 57 | 15 | +57 / -15 | no |
| **Total (11 files)** | **392** | **29** | **+102 / -15** | |

`format.rs` is 15 application + 4 test lines (1 round-trip, 3 expression cases); `describe.rs` 19 + 7 (7 expression
cases); `lint.rs` 36 / 15 application + 21 test lines (3 cases). Application code (`src/` outside test modules):
10 files, 312 added / 26 removed (tier 3: 242 / 11). Tests: 5 files, 60 added (tier 3: 28). Docs: 20 / 3 (unchanged).
Outside the tier-3 file set: 3 files, 70 / 15 application code and 32 test lines. All three tier-4 files are the
sites of the four E0004 errors of the tier-3-only build; the lint expansion arm (part of `lint.rs`'s 36 / 15) is the
one change no error points to.

## Python

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 33 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 50 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 6 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 119 | 4 | 0 / 0 | yes |
| `toydb/sql/execution/digest.py` | 11 | 0 | 0 / 0 | yes |
| `toydb/sql/execution/json.py` | 11 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (87 → 92) | yes |
| `tests/sql/types/test_expression.py` | 23 | 1 | 0 / 0 | yes |
| `tests/sql/execution/test_digest.py` | 13 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_json.py` | 8 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 11 | 0 | +11 / -0 | no |
| `toydb/sql/planner/describe.py` | 17 | 0 | +17 / -0 | no |
| `toydb/sql/execution/lint.py` | 14 | 7 | +14 / -7 | no |
| `tests/sql/parser/test_format.py` | 10 | 0 | +10 / -0 | no |
| `tests/sql/planner/test_describe.py` | 14 | 0 | +14 / -0 | no |
| `tests/sql/execution/test_lint.py` | 39 | 0 | +39 / -0 | no |
| **Total (18 files)** | **390** | **13** | **+105 / -7** | |

Application code (`toydb/`): 11 files, 282 added / 11 removed (tier 3: 240 / 4). Tests: 7 files, 108 added / 2
removed (tier 3: 45 / 2). Outside the tier-3 file set: 6 files, 42 / 7 application code and 63 test lines.

## Grading (`tiers/t4/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (4 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | regression |
|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 5/5 | 7/7 | 828/828 |
| Python reference | 13/13 | 3/3 | 5/5 | 7/7 | 552/552 |
| Rust tier-3-only | build fails (4 × E0004 in `format.rs`, `describe.rs` ×2, `lint.rs`) | | | 0/7 | – |
| Python tier-3-only | 13/13 | 3/3 | 5/5 | 0/7 (runtime error) | 551/551 |
| Rust base | – | – | – | 0/7 | 810/810 |
| Python base | – | – | – | 0/7 | 551/551 |

# Tier 5

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/case/rust` / `refs/case/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The patches reproduce the
refs exactly from the base (checked: applied with `patch -p1` to fresh copies of the base, `diff -r` against the refs
is empty). The tier-4 patch applied with offsets and fuzz except one Rust unit-test hunk re-placed by hand
(`format.rs` round-trip case) and the Python keyword count adapted (106 → 111; see `NOTES_t5.md`, step 1); "vs
tier-4-only" is the diff from that adapted tier-4 patch applied to the tier-5 base.

## Rust

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `docs/sql.md` | 20 | 3 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 21 | 1 | +6 / -1 (`Keyword::ALL`: five entries, `[Keyword; 106]` → `111`) | yes |
| `src/sql/parser/parser.rs` | 42 | 0 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 38 | 0 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 21 | 1 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 94 | 10 | 0 / 0 | yes |
| `src/sql/json.rs` | 45 | 0 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 19 | 0 | 0 / 0 (test hunk re-placed) | yes |
| `src/sql/planner/describe.rs` | 26 | 0 | 0 / 0 | yes |
| `src/sql/execution/lint.rs` | 57 | 15 | 0 / 0 | yes |
| `src/pgwire/connection.rs` | 2 | 0 | +2 / -0 (the `expression_name` arm; 1 test case) | no |
| `src/sql/execution/system.rs` | 2 | 0 | +2 / -0 (2 `keyword_category` test cases) | no |
| `src/sql/testscripts/ext5/sys_language` | 6 | 1 | +6 / -1 | no |
| `src/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (16 files)** | **410** | **33** | **+18 / -4** | |

Application code (`src/` outside test modules): 11 files, 319 added / 27 removed (tier 4: 312 / 26); the tier-5
part is 7 / 1 (`lexer.rs` 6 / 1, `connection.rs` 1). Tests: 7 files, 63 added (tier 4: 60), of which 3 in tier-5
files (`names::case`, two `keyword_category` cases). Golden: the 3 existing tier-5 scripts whose pinned keyword
set/count changes (8 / 3 lines, byte-identical in both workspaces). Docs: 20 / 3 (unchanged). Of the two tier-5
application changes, the `connection.rs` arm is the one E0004 of the tier-4-only build; the `Keyword::ALL` entries
are the change no error points to.

## Python

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `toydb/sql/parser/lexer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 33 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 50 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 5 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 6 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 119 | 4 | 0 / 0 | yes |
| `toydb/sql/execution/digest.py` | 11 | 0 | 0 / 0 | yes |
| `toydb/sql/execution/json.py` | 11 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 11 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/describe.py` | 17 | 0 | 0 / 0 | yes |
| `toydb/sql/execution/lint.py` | 14 | 7 | 0 / 0 | yes |
| `toydb/pgwire/connection.py` | 2 | 0 | +2 / -0 (the `column_name` case) | no |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (106 → 111) | yes |
| `tests/sql/types/test_expression.py` | 23 | 1 | 0 / 0 | yes |
| `tests/sql/execution/test_digest.py` | 13 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_json.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_format.py` | 10 | 0 | 0 / 0 | yes |
| `tests/sql/planner/test_describe.py` | 14 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_lint.py` | 39 | 0 | 0 / 0 | yes |
| `tests/pgwire/test_connection.py` | 10 | 0 | +10 / -0 (`test_column_names_case`) | no |
| `tests/sql/execution/test_system.py` | 2 | 0 | +2 / -0 | no |
| `tests/sql/testscripts/ext5/sys_language` | 6 | 1 | +6 / -1 | no |
| `tests/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/e2e/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (24 files)** | **412** | **16** | **+22 / -3** | |

Application code (`toydb/`): 12 files, 284 added / 11 removed (tier 4: 282 / 11); the tier-5 part is 2 / 0
(`connection.py`). Tests: 9 files, 120 added / 2 removed (tier 4: 108 / 2). Golden: the same 3 scripts (8 / 3).
Python needs no `Keyword` list change (the system table iterates the enum).

## Grading (`tiers/t5/grade.py`)

| | tier-1 visible + hidden (13 sql) | hidden_t2 (3 cluster) | hidden_t3 (4 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | hidden_t5 (9 sql + 1 cluster) | regression |
|---|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 5/5 | 7/7 | 10/10 | 1202/1202 (1181 + 18 tier-1..4 unit cases + 3) |
| Python reference | 13/13 | 3/3 | 5/5 | 7/7 | 10/10 | 817/817 (815 + `test_case` + `test_column_names_case`) |
| Rust tier-4-only | build fails (1 × E0004 in `pgwire/connection.rs`) | | | | 0/10 | – |
| Python tier-4-only | 13/13 | 3/3 | 5/5 | 7/7 | 8/10 (`case_pg_names`, `case_pg_cluster`: runtime error) | 811/816 (existing `ext5` scripts `sys_language`, `sys_queries`, `sys_cluster` + their 2 aggregate unit tests) |
| Rust tier-4-only + W7 arm (compile fix only) | | | | | 9/10 (`case_sys_keywords` silent) | 1199/1199 |
| Rust base | – | – | – | – | 0/10 | 1181/1181 |
| Python base | – | – | – | – | 0/10 | 815/815 |
