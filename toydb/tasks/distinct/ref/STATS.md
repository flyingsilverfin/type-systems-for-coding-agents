# distinct — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/distinct/rust` / `refs/distinct/python`; the task script
directory is excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included).

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/execution/aggregator.rs` | 21 | 7 |
| `src/sql/execution/executor.rs` | 10 | 1 |
| `src/sql/parser/ast.rs` | 8 | 5 |
| `src/sql/parser/lexer.rs` | 3 | 0 |
| `src/sql/parser/parser.rs` | 15 | 7 |
| `src/sql/planner/optimizer.rs` | 2 | 1 |
| `src/sql/planner/plan.rs` | 50 | 20 |
| `src/sql/planner/planner.rs` | 150 | 34 |
| **Total (8 files)** | **259** | **75** |

All application code; no unit tests added or changed.

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/execution/aggregator.py` | 25 | 2 |
| `toydb/sql/execution/executor.py` | 29 | 4 |
| `toydb/sql/parser/ast.py` | 14 | 1 |
| `toydb/sql/parser/lexer.py` | 1 | 0 |
| `toydb/sql/parser/parser.py` | 14 | 7 |
| `toydb/sql/planner/optimizer.py` | 2 | 1 |
| `toydb/sql/planner/plan.py` | 68 | 13 |
| `toydb/sql/planner/planner.py` | 138 | 19 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 |
| **Total (9 files)** | **292** | **48** |

Application code only (`toydb/`): 8 files, 291 added, 47 removed. Tests: 1 file, 1 added, 1 removed (the pinned
keyword count 66 → 67, which SPEC.md permits).

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 11/11 | 210/210 |
| Python reference | 1/1 | 11/11 | 247/247 |
| Rust base | 0/1 | 0/11 | 210/210 |
| Python base | 0/1 | 0/11 | 247/247 |

Each reference also passes the other reference's own task scripts (5 scripts each).

# Tier 2

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/distinct/rust` / `refs/distinct/python`; `-x task` excludes both
task script directories, `src/sql/testscripts/task` + `tests/scripts/task` resp. `tests/sql/testscripts/task` +
`tests/e2e/scripts/task`, and nothing else). Lines are raw diff `+`/`-` lines. The tier-1 hunks applied unchanged
(all touched files are byte-identical in tiers 1 and 2). "Tier-1 file set" = the files the tier-1 patch touches.

## Rust

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `src/sql/execution/aggregator.rs` | 21 | 7 | yes |
| `src/sql/execution/executor.rs` | 10 | 1 | yes |
| `src/sql/parser/ast.rs` | 8 | 5 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | yes |
| `src/sql/parser/parser.rs` | 15 | 7 | yes |
| `src/sql/planner/optimizer.rs` | 2 | 1 | yes |
| `src/sql/planner/plan.rs` | 54 | 20 | yes (tier 1: 50 / 20) |
| `src/sql/planner/planner.rs` | 150 | 34 | yes |
| `docs/sql.md` | 6 | 2 | no (docs exist only at tier 2) |
| **Total (9 files)** | **269** | **77** | |

Outside the tier-1 file set: 1 file, 6 added / 2 removed, all documentation (`DISTINCT` in the keyword list, a
paragraph on DISTINCT aggregates, `SELECT [ DISTINCT ]` in the synopsis with a bullet on its semantics and the ORDER
BY rule). Application code: 263 / 75 (tier 1: 259 / 75). The only application change against tier 1 is in
`plan.rs`: `Node::Distinct` is declared after `Values` (last) instead of alphabetically after `Aggregate`, with a
4-line comment, so that the derived bincode variant indexes of the existing nodes (sent to the client in EXPLAIN
results) stay unchanged and match the Python port. The derived serde carries `Node::Distinct` and the DISTINCT flag
of `Aggregate` through `StatementResult::Explain(Plan)`; nothing else at tier 2 needs to change.

## Python

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 25 | 2 | yes |
| `toydb/sql/execution/executor.py` | 29 | 4 | yes |
| `toydb/sql/parser/ast.py` | 14 | 1 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | yes |
| `toydb/sql/parser/parser.py` | 14 | 7 | yes |
| `toydb/sql/planner/optimizer.py` | 2 | 1 | yes |
| `toydb/sql/planner/plan.py` | 68 | 13 | yes |
| `toydb/sql/planner/planner.py` | 138 | 19 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | yes |
| `tests/sql/planner/test_planner.py` | 33 | 2 | no (exists at tier 1, untouched there) |
| **Total (10 files)** | **325** | **50** | |

Outside the tier-1 file set: 1 file, 33 added / 2 removed, all unit tests (plan display of `Distinct` and of
DISTINCT aggregates, Bincode roundtrips of a SELECT DISTINCT and a DISTINCT-aggregate plan, and the exact encodings
of `Node.Distinct` and of a DISTINCT aggregate, produced by Rust's derived bincode). Application code: 291 / 47,
the same counts as tier 1; the only difference is a reworded 2-line comment in `Node.serialize` (`Distinct` is now
also last in Rust). The tier-1 reference already contained the hand-written serde (`Node.Distinct` as variant 14,
`Aggregate` as a tuple variant with the flag) that tier 2 needs and tier 1 never exercises.

## Grading (`tiers/t2/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 12/12 | 3/3 | 296/296 |
| Python reference | 12/12 | 3/3 | 325/325 |
| Rust base | 0/12 | 0/3 | 296/296 |
| Python base | 0/12 | 0/3 | 325/325 |
| Rust tier-1 reference (tier-2 base + `t1-rust.patch` only) | 12/12 | 3/3 | 296/296 |
| Python tier-1 reference (tier-2 base + `t1-python.patch` only) | 12/12 | 3/3 | 325/325 |
| Python tier-1-only mutants (Node serde missing / Aggregate flag not serialized / both) | 12/12 | 0/3 | 325/325 |

# Tier 3

Patches: `t3-rust.patch`, `t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t3/`; base = `rust` / `python`, ref = `refs/distinct/rust` / `refs/distinct/python`; `-x task` excludes both
task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-2 patch applied
with offsets; with fuzz in `ast.rs` (2 hunks, fuzz 1), `parser.rs` (1 hunk, fuzz 1), `planner.rs` (1 hunk, fuzz 2)
and `planner.py` (1 hunk, fuzz 2), all inspected and correct. Its one rejected hunk, the Python keyword count, was
re-applied by hand as 75 → 76. The patches reproduce the refs exactly from the base (checked). "vs tier-2-only" is
the diff from the tier-2 patch applied to the tier-3 base.

## Rust

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `src/sql/execution/aggregator.rs` | 21 | 7 | 0 / 0 | yes |
| `src/sql/execution/executor.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 15 | 7 | 0 / 0 | yes |
| `src/sql/planner/optimizer.rs` | 2 | 1 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 54 | 20 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 150 | 34 | 0 / 0 | yes |
| `docs/sql.md` | 6 | 2 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 34 | 20 | +26 / -15 (`Statement::desugar` passes `distinct`, `Expression::transform` passes the function flag) | yes |
| `src/sql/parser/digest.rs` | 22 | 5 | +22 / -5 (20 / 5 printer + precedence, 1 test case of 2 lines) | no |
| `src/sql/json.rs` | 30 | 6 | +30 / -6 (13 / 6 node arm + aggregate templates, 17 unit test) | no |
| **Total (11 files)** | **347** | **103** | **+78 / -26** | |

Application code (`src/` outside test modules): 10 files, 322 added / 101 removed (tier 2: 263 / 75). Tests: 2
files, 19 added (1 digest case, the `json::tests::distinct` test). Docs: 6 / 2 (unchanged from tier 2). Outside the
tier-2 file set: 2 files, 52 added / 11 removed (33 / 11 application code, 19 tests). The tier-3 changes are exactly
the sites of the 13 compile errors of the tier-2-only build.

## Python

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 25 | 2 | 0 / 0 | yes |
| `toydb/sql/execution/executor.py` | 29 | 4 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 14 | 7 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 2 | 1 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 68 | 13 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 138 | 19 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (75 → 76) | yes |
| `tests/sql/planner/test_planner.py` | 33 | 2 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 16 | 3 | +2 / -2 (`transform` keeps the flag) | yes |
| `toydb/sql/execution/digest.py` | 4 | 3 | +4 / -3 | no |
| `toydb/sql/execution/json.py` | 6 | 2 | +6 / -2 | no |
| `tests/sql/execution/test_digest.py` | 4 | 0 | +4 / -0 | no |
| `tests/sql/execution/test_json.py` | 8 | 0 | +8 / -0 | no |
| **Total (14 files)** | **349** | **57** | **+24 / -7** | |

Application code (`toydb/`): 10 files, 303 added / 54 removed (tier 2: 291 / 47). Tests: 4 files, 46 added / 3
removed. Outside the tier-2 file set: 4 files, 22 added / 5 removed (10 / 5 application code, 12 tests). No change
was needed in `Planner.desugar`, because it copies statements with `dataclasses.replace`.

## Grading (`tiers/t3/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (4 sql + 1 cluster) | regression |
|---|---|---|---|---|
| Rust reference | 12/12 | 3/3 | 5/5 | 481/481 |
| Python reference | 12/12 | 3/3 | 5/5 | 406/406 |
| Rust tier-2-only | build fails (13 errors) | – | 0/5 | not run |
| Python tier-2-only | 5/12 (silent wrong output) | 0/3 | 0/5 (4 runtime errors, 1 silent) | 405/406 (the tier-2 patch's own `test_display`) |
| Rust base | – | – | 0/5 | 479/479 |
| Python base | – | – | 0/5 | 406/406 |

# Tier 4

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/distinct/rust` / `refs/distinct/python`; `-x task` excludes both
task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-3 patch applied
with offsets and fuzz (inspected) except for hunks re-placed by hand with unchanged content (Rust: 3 `ast.rs` hunks,
the SELECT one now in `Statement::transform_expressions`, which tier 4 made the body of `desugar`; 2 `digest.rs`, all 3
lexer, 1 parser (`parse_select_clause` now expects SELECT), 1 `plan.rs` (`Distinct` after tier 4's `View`), 3
`planner.rs`; Python: 2 `plan.py` serde hunks (`Distinct` is variant 15), 1 each in `digest.py`, `json.py`,
`parser.py`, `lexer.py`, the 4 `test_planner.py` hunks, and the keyword count 87 → 88). The patches reproduce the refs
exactly from the base (checked). "vs tier-3-only" is the diff from the adapted tier-3 patch applied to the tier-4 base.

## Rust

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `docs/sql.md` | 6 | 2 | 0 / 0 | yes |
| `src/sql/execution/aggregator.rs` | 21 | 7 | 0 / 0 | yes |
| `src/sql/execution/executor.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/json.rs` | 30 | 6 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 22 | 5 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 14 | 6 | 0 / 0 (tier 3: 15 / 7; tier 4's `parse_select_clause` has no empty-list return) | yes |
| `src/sql/planner/optimizer.rs` | 2 | 1 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 54 | 20 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 150 | 34 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 45 | 21 | +11 / -1 (`collect_expressions` destructures `distinct: _`) | yes |
| `src/sql/parser/format.rs` | 23 | 4 | +23 / -4 (19 / 4 application, 4 test: 1 statement, 1 round-trip, 1 expression case) | no |
| `src/sql/planner/describe.rs` | 30 | 9 | +30 / -9 (14 / 9 application: 2 node arms, aggregate patterns; 16 test: 4 aggregate cases, 1 query) | no |
| `src/sql/planner/estimate.rs` | 14 | 1 | +14 / -1 (6 / 1 application: node estimate, statistics tracing; 8 test: 1 statement case, 1 view check) | no |
| `src/sql/execution/lint.rs` | 13 | 2 | +13 / -2 (`distinct: _` in `Linter::statement`, `Function(_, args, _)`) | no |
| **Total (15 files)** | **437** | **119** | **+91 / -17** | |

Application code (`src/` outside test modules): 14 files, 384 added / 117 removed (tier 3: 322 / 101). Tests: 5
files, 47 added (tier 3: 19). Docs: 6 / 2 (unchanged). Outside the tier-3 file set: 4 files, 52 / 16 application code
and 28 test lines; with `ast.rs`, the 63 / 17 application lines of the tier-4 changes are exactly the sites of the 19
compile errors of the tier-3-only build.

## Python

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 25 | 2 | 0 / 0 | yes |
| `toydb/sql/execution/digest.py` | 4 | 3 | 0 / 0 | yes |
| `toydb/sql/execution/executor.py` | 29 | 4 | 0 / 0 | yes |
| `toydb/sql/execution/json.py` | 6 | 2 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 16 | 3 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 13 | 6 | 0 / 0 (tier 3: 14 / 7) | yes |
| `toydb/sql/planner/optimizer.py` | 2 | 1 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 68 | 13 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 138 | 19 | 0 / 0 | yes |
| `tests/sql/execution/test_digest.py` | 4 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_json.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (87 → 88) | yes |
| `tests/sql/planner/test_planner.py` | 33 | 2 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 4 | 3 | +4 / -3 | no |
| `toydb/sql/planner/describe.py` | 2 | 1 | +2 / -1 | no |
| `toydb/sql/planner/estimate.py` | 7 | 1 | +7 / -1 | no |
| `tests/sql/parser/test_format.py` | 5 | 0 | +5 / -0 | no |
| `tests/sql/planner/test_describe.py` | 6 | 0 | +6 / -0 | no |
| `tests/sql/planner/test_estimate.py` | 2 | 0 | +2 / -0 | no |
| **Total (20 files)** | **374** | **61** | **+26 / -5** | |

Application code (`toydb/`): 13 files, 315 added / 58 removed (tier 3: 303 / 54). Tests: 7 files, 59 added / 3
removed (tier 3: 46 / 3). Outside the tier-3 file set: 6 files, 13 / 5 application code and 13 test lines. No change
was needed in lint (attribute reads, positional `Function(_, args)`), in the statement traversals
(`dataclasses.replace`, attribute reads) or in describe's aggregate functions (class patterns).

## Grading (`tiers/t4/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (4 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | regression |
|---|---|---|---|---|---|
| Rust reference | 12/12 | 3/3 | 5/5 | 7/7 | 820/820 |
| Python reference | 12/12 | 3/3 | 5/5 | 7/7 | 551/551 |
| Rust tier-3-only | build fails (19 errors in `format.rs` ×2, `describe.rs` ×12, `estimate.rs` ×2, `lint.rs` ×2, `ast.rs`) | | | 0/7 | – |
| Python tier-3-only | 12/12 | 3/3 | 5/5 | 0/7 (4 silently wrong output, 3 runtime errors) | 551/551 |
| Rust base | – | – | – | 0/7 | 810/810 |
| Python base | – | – | – | 0/7 | 551/551 |

# Tier 5

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/distinct/rust` / `refs/distinct/python`; `-x task` excludes both
task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-4 patch applied
with offsets and fuzz (inspected) except for hunks re-placed by hand with unchanged content (Rust: 1 `format.rs` test
hunk, the `planner.rs` import; Python: the `executor.py` imports, the 2 `plan.py` serde hunks (`Distinct` is variant 17
at tier 5), 2 `test_planner.py` hunks and the expected encoding `\x05\x11...`, 1 `test_estimate.py` hunk, and the
keyword count 106 → 107). The patches reproduce the refs exactly from the base (checked). "vs tier-4-only" is the
diff from the adapted tier-4 patch applied to the tier-5 base.

## Rust

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `docs/sql.md` | 6 | 2 | 0 / 0 | yes |
| `src/sql/execution/aggregator.rs` | 21 | 7 | 0 / 0 | yes |
| `src/sql/execution/executor.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/execution/lint.rs` | 13 | 2 | 0 / 0 | yes |
| `src/sql/json.rs` | 30 | 6 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 45 | 21 | 0 / 0 | yes |
| `src/sql/parser/digest.rs` | 22 | 5 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 23 | 4 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 14 | 6 | 0 / 0 | yes |
| `src/sql/planner/describe.rs` | 30 | 9 | 0 / 0 | yes |
| `src/sql/planner/estimate.rs` | 14 | 1 | 0 / 0 | yes |
| `src/sql/planner/optimizer.rs` | 2 | 1 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 54 | 20 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 150 | 34 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 5 | 1 | +2 / -1 (`Keyword::ALL`: the `Distinct` entry, length 106 → 107) | yes |
| `src/pgwire/connection.rs` | 2 | 1 | +2 / -1 (1 / 1 application: `Function(name, _, _)` in `expression_name`; 1 test: a `names` case) | no |
| `src/sql/execution/system.rs` | 1 | 0 | +1 / -0 (test: a `keyword_category` case) | no |
| `src/sql/testscripts/ext5/sys_language` | 2 | 1 | +2 / -1 (the `DISTINCT` row, `'reserved', 62`) | no |
| `src/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 (106 → 107) | no |
| `tests/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 (106 → 107) | no |
| **Total (20 files)** | **446** | **124** | **+9 / -5** | |

Application code (`src/` outside test modules): 15 files, 387 added / 119 removed (tier 4: 384 / 117). Tests: 7 files,
49 added (tier 4: 47). Docs: 6 / 2 (unchanged). Golden scripts: 3 files, 4 / 3 (the keyword-pinning tier-5 scripts,
which SPEC.md allows updating). The tier-5 application change is 3 / 2 lines: the site of the one compile error of the
tier-4-only build (`connection.rs`) and the silent `Keyword::ALL` entry.

## Python

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 25 | 2 | 0 / 0 | yes |
| `toydb/sql/execution/digest.py` | 4 | 3 | 0 / 0 | yes |
| `toydb/sql/execution/executor.py` | 29 | 4 | 0 / 0 | yes |
| `toydb/sql/execution/json.py` | 6 | 2 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 16 | 3 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 4 | 3 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 13 | 6 | 0 / 0 | yes |
| `toydb/sql/planner/describe.py` | 2 | 1 | 0 / 0 | yes |
| `toydb/sql/planner/estimate.py` | 7 | 1 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 2 | 1 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 68 | 13 | 0 / 0 (`Distinct` serialized as 17, bound 18) | yes |
| `toydb/sql/planner/planner.py` | 138 | 19 | 0 / 0 | yes |
| `tests/sql/execution/test_digest.py` | 4 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_json.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_format.py` | 5 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (106 → 107) | yes |
| `tests/sql/planner/test_describe.py` | 6 | 0 | 0 / 0 | yes |
| `tests/sql/planner/test_estimate.py` | 2 | 0 | 0 / 0 | yes |
| `tests/sql/planner/test_planner.py` | 33 | 2 | 0 / 0 (encoding `\x05\x11...`) | yes |
| `tests/pgwire/test_connection.py` | 10 | 0 | +10 / -0 (`test_column_names_distinct`) | no |
| `tests/sql/execution/test_system.py` | 1 | 0 | +1 / -0 (a category case) | no |
| `tests/sql/testscripts/ext5/sys_language` | 2 | 1 | +2 / -1 | no |
| `tests/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/e2e/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (25 files)** | **389** | **64** | **+15 / -3** | |

Application code (`toydb/`): 13 files, 315 added / 58 removed, unchanged from tier 4: **no tier-5 application change**
(W7 and S1 are automatic). Tests: 9 files, 70 added / 3 removed (tier 4: 59 / 3). Golden scripts: 3 files, 4 / 3,
byte-identical to Rust's.

## Grading (`tiers/t5/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (4 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | hidden_t5 (10 sql + 1 cluster) | regression |
|---|---|---|---|---|---|---|
| Rust reference | 12/12 | 3/3 | 5/5 | 7/7 | 11/11 | 1193/1193 |
| Python reference | 12/12 | 3/3 | 5/5 | 7/7 | 11/11 | 816/816 |
| Rust tier-4-only | build fails (1 × E0023 in `pgwire/connection.rs`) | | | | 0/11 | – |
| Python tier-4-only | 12/12 | 3/3 | 5/5 | 7/7 | 11/11 | 810/815 (`ext5/sys_language`, `ext5/sys_queries`, `ext5/sys_cluster` + 2 aggregate unit tests) |
| Rust base | – | – | – | – | 0/11 | 1181/1181 |
| Python base | – | – | – | – | 0/11 | 815/815 |
