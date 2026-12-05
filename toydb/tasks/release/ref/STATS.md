# release — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/release/rust` / `refs/release/python`; the task script
directory is excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included). Both patches apply
with `patch -p1` inside a copy of the base workspace and reproduce the reference exactly (verified).

The older `author-t1-*.patch` files in this directory are the task author's own scratch implementation from
which the hidden scripts' expected outputs were first generated (see NOTES.md); they are kept for reference and
are not the reconciled references.

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/execution/aggregator.rs` | 15 | 0 |
| `src/sql/execution/executor.rs` | 14 | 3 |
| `src/sql/parser/ast.rs` | 14 | 2 |
| `src/sql/parser/lexer.rs` | 4 | 0 |
| `src/sql/parser/parser.rs` | 41 | 4 |
| `src/sql/planner/optimizer.rs` | 19 | 2 |
| `src/sql/planner/plan.rs` | 15 | 7 |
| `src/sql/planner/planner.rs` | 56 | 18 |
| `src/sql/types/expression.rs` | 52 | 2 |
| **Total (9 files)** | **230** | **38** |

All application code; no unit tests added or changed.

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/execution/aggregator.py` | 37 | 1 |
| `toydb/sql/execution/executor.py` | 15 | 2 |
| `toydb/sql/parser/ast.py` | 40 | 2 |
| `toydb/sql/parser/parser.py` | 71 | 14 |
| `toydb/sql/planner/optimizer.py` | 8 | 2 |
| `toydb/sql/planner/plan.py` | 48 | 8 |
| `toydb/sql/planner/planner.py` | 41 | 13 |
| `toydb/sql/types/expression.py` | 112 | 4 |
| `tests/sql/parser/test_parser.py` | 6 | 5 |
| `tests/sql/types/test_expression.py` | 1 | 1 |
| **Total (10 files)** | **379** | **52** |

Application code only (`toydb/`): 8 files, 372 added, 46 removed. Tests: 2 files, 7 added, 6 removed. These are
only the pinned expectations SPEC.md permits to update: the five AST debug dumps of `CREATE TABLE` / `INSERT`
(`, if_not_exists: false`; `values: [...]` → `source: Values([...])`) plus the `if_not_exists=False` field of one
expected AST object, and the out-of-range Expression variant tag in the bincode test (`\x14` → `\x18`, since
four variants were appended after `Like`).

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 12/12 | 210/210 |
| Python reference | 1/1 | 12/12 | 247/247 |
| Rust base | 0/1 | 0/12 | 210/210 |
| Python base | 0/1 | 0/12 | 247/247 |

Each reference also passes the other reference's own task scripts (7 Rust scripts, 7 Python scripts).

# Tier 2

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/release/rust` / `refs/release/python`). `-x task` excludes both
task script directories (`src/sql/testscripts/task` + `tests/scripts/task`, resp. `tests/sql/testscripts/task` +
`tests/e2e/scripts/task`) and nothing else. Lines are raw diff `+`/`-` lines. The tier-1 hunks applied unchanged,
since every file they touch is byte-identical in tiers 1 and 2. "Tier-1 file set" = the files the tier-1 patch
touches. Both patches apply with `patch -p1` to a copy of the base and reproduce the reference exactly (verified).

## Rust

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `src/sql/execution/aggregator.rs` | 15 | 0 | yes |
| `src/sql/execution/executor.rs` | 14 | 3 | yes |
| `src/sql/parser/ast.rs` | 14 | 2 | yes |
| `src/sql/parser/lexer.rs` | 4 | 0 | yes |
| `src/sql/parser/parser.rs` | 41 | 4 | yes |
| `src/sql/planner/optimizer.rs` | 19 | 2 | yes |
| `src/sql/planner/plan.rs` | 19 | 8 | yes (tier 1: 15 / 7) |
| `src/sql/planner/planner.rs` | 56 | 18 | yes |
| `src/sql/types/expression.rs` | 52 | 2 | yes |
| `docs/sql.md` | 37 | 15 | no (docs exist only at tier 2) |
| **Total (10 files)** | **271** | **54** | |

Outside the tier-1 file set: 1 file, 37 added / 15 removed, all documentation: `NOT LIKE` under string operators
and in the precedence table (whose 11 rows were re-padded), `abs`/`length`/`lower`/`upper`, `BOOL_AND`/`BOOL_OR`,
`CREATE TABLE [ IF NOT EXISTS ]`, and `INSERT ... { VALUES ... | select_statement }` with a bullet and an example.
Application code: 234 / 39 (tier 1: 230 / 38). The only application change against tier 1 is in `plan.rs`:
`Aggregate::BoolAnd`/`BoolOr` are declared after `Sum` (last) instead of alphabetically after `Average`, with a
3-line comment. This keeps the derived bincode variant indexes of the existing aggregates, which EXPLAIN results
send to the client, unchanged and equal to the Python port's. The derived serde carries the new expression
variants (Raft scan filters, EXPLAIN), the new aggregates and `Plan::CreateTable.if_not_exists`. Nothing else at
tier 2 needs to change.

## Python

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 37 | 1 | yes |
| `toydb/sql/execution/executor.py` | 15 | 2 | yes |
| `toydb/sql/parser/ast.py` | 40 | 2 | yes |
| `toydb/sql/parser/parser.py` | 71 | 14 | yes |
| `toydb/sql/planner/optimizer.py` | 8 | 2 | yes |
| `toydb/sql/planner/plan.py` | 48 | 8 | yes |
| `toydb/sql/planner/planner.py` | 41 | 13 | yes |
| `toydb/sql/types/expression.py` | 112 | 4 | yes |
| `tests/sql/parser/test_parser.py` | 6 | 5 | yes |
| `tests/sql/types/test_expression.py` | 15 | 1 | yes (tier 1: 1 / 1) |
| `tests/sql/planner/test_planner.py` | 58 | 2 | no (exists at tier 1, untouched there) |
| **Total (11 files)** | **451** | **54** | |

Outside the tier-1 file set: 1 file, 58 added / 2 removed, all unit tests. They cover the plan display of
CREATE TABLE IF NOT EXISTS, INSERT ... SELECT, BOOL aggregates and a deduplicated index lookup, Bincode roundtrips
of plans using every item, and the exact encodings of `CreateTable` with and without the flag and of a
`BoolAnd`/`BoolOr` aggregate node. Within the tier-1 file set, `test_expression.py` gains 14 lines (7 expression
rows with Display, Debug and bincode). All hex values were produced by Rust's derived bincode. Application code
(`toydb/`): 372 / 46, identical to tier 1. The tier-1 reference already contained the hand-written serde that
tier 2 needs and tier 1 never exercises: the `Expression` arms, `_AGGREGATES`, and the `CreateTable` flag.

## Grading (`tiers/t2/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 296/296 |
| Python reference | 13/13 | 3/3 | 325/325 |
| Rust base | 0/13 | 0/3 | 296/296 |
| Python base | 0/13 | 0/3 | 325/325 |
| Rust tier-1 reference (tier-2 base + `t1-rust.patch` only) | 13/13 | 3/3 | 296/296 |
| Python tier-1 reference (tier-2 base + `t1-python.patch` only) | 13/13 | 3/3 | 325/325 |
| Python tier-1 mutants without one serde (expression / aggregate / CreateTable flag / none) | 13/13 | 0/3 each | 325, 325, 324, 324 of 325 |
| Python catalog-flag mutant, Raft engine untouched | 13/13 | 0/3 | 319/325 |
| Rust catalog-flag mutant, flag ignored in `raft.rs` | 13/13 | 0/3 | 296/296 |

# Tier 3

Patches: `t3-rust.patch`, `t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t3/`; base = `rust` / `python`, ref = `refs/release/rust` / `refs/release/python`; `-x task` excludes both
task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-2 patch
applied with offsets and fuzz in Rust (`ast.rs` 1 hunk, `planner.rs` 1 hunk); in Python two hunks were rejected and
re-applied by hand (`planner.py`'s `build` match, which the tier-3 base runs on `self.desugar(statement)`, and a
comment in `executor.py`, whose `insert` uses the tier-3 `build_row`). The patches reproduce the refs exactly from
the base (checked). "vs tier-2-only" is the diff from the tier-2 patch applied to the tier-3 base.

## Rust

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `src/sql/execution/aggregator.rs` | 15 | 0 | 0 / 0 | yes |
| `src/sql/execution/executor.rs` | 14 | 3 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 4 | 0 | 0 / 0 | yes |
| `src/sql/planner/optimizer.rs` | 19 | 2 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 19 | 8 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 52 | 2 | 0 / 0 | yes |
| `docs/sql.md` | 37 | 15 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 41 | 4 | +1 / -1 (builds `NotLike`) | yes |
| `src/sql/planner/planner.rs` | 58 | 18 | +2 / -0 (`NotLike` arm) | yes |
| `src/sql/parser/ast.rs` | 45 | 13 | +31 / -11 (`NotLike` + traversals + lowering; `Statement::desugar` for both fields; `InsertSource::desugar`) | yes |
| `src/sql/parser/digest.rs` | 24 | 8 | +24 / -8 (16 / 8 printer: IF NOT EXISTS, INSERT source, NOT LIKE + level; 8 test lines = 6 cases) | no |
| `src/sql/json.rs` | 24 | 1 | +24 / -1 (8 / 1 writer: 4 function arms, 2 aggregate arms, `CreateTable { .. }`; 16 unit test lines) | no |
| **Total (12 files)** | **352** | **74** | **+82 / -21** | |

Application code (`src/` outside test modules): 11 files, 291 added / 59 removed (tier 2: 234 / 39). Tests: 2 files,
24 added (6 digest cases, 2 JSON assertions in the existing `expressions` test). Docs: 37 / 15 (unchanged from tier
2). Outside the tier-2 file set: 2 files, 48 added / 9 removed (24 / 9 application code, 24 tests). Against
tier-2-only, the application changes are the seven places of the 11 compile errors (`json.rs` 3, `ast.rs`
`Statement::desugar` 2, `digest.rs` 2) plus the `NotLike` operator (AST, traversals, lowering, parser, planner arm,
digest arm and level), which nothing forces.

## Python

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `toydb/sql/execution/aggregator.py` | 37 | 1 | 0 / 0 | yes |
| `toydb/sql/execution/executor.py` | 15 | 2 | 0 / 0 | yes |
| `toydb/sql/planner/optimizer.py` | 8 | 2 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 48 | 8 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 112 | 4 | 0 / 0 | yes |
| `tests/sql/parser/test_parser.py` | 6 | 5 | 0 / 0 | yes |
| `tests/sql/planner/test_planner.py` | 58 | 2 | 0 / 0 | yes |
| `tests/sql/types/test_expression.py` | 15 | 1 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 69 | 14 | +1 / -3 (builds `NotLike`) | yes |
| `toydb/sql/parser/ast.py` | 55 | 2 | +15 / -0 (`NotLike` class, registration, 3 traversals) | yes |
| `toydb/sql/planner/planner.py` | 58 | 20 | +17 / -7 (`desugar`: NOT LIKE lowering, INSERT source; `build_expression` case) | yes |
| `toydb/sql/execution/digest.py` | 16 | 5 | +16 / -5 (IF NOT EXISTS, INSERT source, NOT LIKE + level) | no |
| `toydb/sql/execution/json.py` | 13 | 0 | +13 / -0 (4 function and 2 aggregate cases) | no |
| `tests/sql/execution/test_digest.py` | 12 | 0 | +12 / -0 (6 cases) | no |
| `tests/sql/execution/test_json.py` | 18 | 0 | +18 / -0 (3 expression, 2 plan cases) | no |
| **Total (15 files)** | **540** | **66** | **+92 / -15** | |

Application code (`toydb/`): 10 files, 431 added / 58 removed (tier 2: 372 / 46). Tests: 5 files, 109 added / 8
removed (tier 2: 79 / 8). Outside the tier-2 file set: 4 files, 59 added / 5 removed (29 / 5 application code, 30
tests).

## Grading (`tiers/t3/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 485/485 |
| Python reference | 13/13 | 3/3 | 6/6 | 406/406 |
| Rust tier-2-only | build fails (11 errors) | – | 0/6 | not run |
| Python tier-2-only | 2/13 (runtime error) | 0/3 | 0/6 | 313/406 |
| Rust base | – | – | 0/6 | 479/479 |
| Python base | – | – | 0/6 | 406/406 |
| Rust mutants RM1 / RM2 / RM3 (NOT LIKE in the parser / INSERT source not desugared / digest ignores IF NOT EXISTS) | – | – | 2/6, 5/6, 3/6 | 481, 485, 484 of 485 (only the ref's own new cases) |
| Python mutants PM1 / PM2 / PM2b / PM3 / PM5 (NOT LIKE in the parser / base `json.py` / no aggregate JSON / digest drops IF NOT EXISTS / tier-2-only `desugar`) | – | – | 2/6, 3/6, 3/6, 3/6, 6/6 | 405, 406, 405, 405, 406 of 406 (only the ref's own new cases) |

# release — reference solution stats (tier 4)

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/release/rust` / `refs/release/python`; `-x task` excludes both
task script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines, comments and blank
lines included; "app"/"test" split Rust lines at the file's `#[cfg(test)] mod` and Python lines by `toydb/` vs
`tests/`. Both patches apply with `patch -p1` inside a copy of the base workspace and reproduce the reference exactly
(verified). The tier-3 patch applied with offsets and fuzz (inspected) except for the re-placed hunks
(`../NOTES_t4.md`, step 1). "Tier 3" gives the same file's numbers in `t3-*.patch`; "vs tier-3-only" is the diff
from the adapted tier-3 patch applied to the tier-4 base (the tier-3-only snapshot of step 3) to the reference.

## Rust

| File | Added | Removed | Tier 3 | vs tier-3-only |
|---|---|---|---|---|
| `src/sql/planner/planner.rs` | 58 | 18 | 58 / 18 | – |
| `src/sql/parser/ast.rs` | 52 | 14 | 45 / 13 | 13 / 7 (`Clone` on `InsertSource`, `collect_expressions`, `transform_expressions` through `InsertSource::transform_expressions`, which replaces the tier-3 `InsertSource::desugar`) |
| `src/sql/types/expression.rs` | 52 | 2 | 52 / 2 | – |
| `src/sql/parser/parser.rs` | 41 | 4 | 41 / 4 | – (IF NOT EXISTS re-placed into `parse_create_table`) |
| `docs/sql.md` | 37 | 15 | 37 / 15 | – |
| `src/sql/planner/describe.rs` | 36 | 3 | **new at tier 4** | 36 / 3 (22 / 3 app: 4 functions in `datatype` and `nullable`, 2 aggregates in `aggregate_datatype` and `aggregate_nullable`; 14 test cases) |
| `src/sql/parser/format.rs` | 26 | 7 | **new at tier 4** | 26 / 7 (18 / 7 app: NOT LIKE, IF NOT EXISTS, INSERT source, import; 8 test: 3 statement and 2 round-trip cases) |
| `src/sql/json.rs` | 24 | 1 | 24 / 1 | – |
| `src/sql/parser/digest.rs` | 24 | 8 | 24 / 8 | – (import re-placed) |
| `src/sql/execution/lint.rs` | 20 | 5 | **new at tier 4** | 20 / 5 (13 / 5 app: INSERT source, `NotLike` in `operands` and in the LIKE rule; 7 test: 2 cases) |
| `src/sql/planner/optimizer.rs` | 19 | 2 | 19 / 2 | – |
| `src/sql/planner/plan.rs` | 19 | 8 | 19 / 8 | – |
| `src/sql/execution/aggregator.rs` | 15 | 0 | 15 / 0 | – |
| `src/sql/execution/executor.rs` | 14 | 3 | 14 / 3 | – |
| `src/sql/parser/lexer.rs` | 4 | 0 | 4 / 0 | – |
| **Total (15 files)** | **441** | **90** | 352 / 74 (12 files) | **95 / 22** in 4 files |

Application code (`src/` outside test modules): 14 files, 351 added / 75 removed (tier 3: 291 / 59). Tests: 5 files,
53 / 0 (tier 3: 24 / 0). Docs: 37 / 15 (unchanged). Beyond tier 3-only: application code 66 / 22 in 4 files
(`describe.rs` 22 / 3, `format.rs` 18 / 7, `lint.rs` 13 / 5, `ast.rs` 13 / 7), all at the 11 compile-error places
except the `transform_expressions` arm (site 16, caught by existing tests) and the one-line LIKE rule arm (site 21,
silent); tests 29. Unit tests 530 → 557 (6 tier-3, 21 tier-4).

## Python

| File | Added | Removed | Tier 3 | vs tier-3-only |
|---|---|---|---|---|
| `toydb/sql/types/expression.py` | 112 | 4 | 112 / 4 | – |
| `toydb/sql/parser/parser.py` | 69 | 14 | 69 / 14 | – (IF NOT EXISTS re-placed) |
| `toydb/sql/parser/ast.py` | 59 | 4 | 55 / 2 | 4 / 2 (`Statement.expressions`: both sources) |
| `tests/sql/planner/test_planner.py` | 58 | 2 | 58 / 2 | – (4 hunks re-placed) |
| `toydb/sql/planner/planner.py` | 58 | 20 | 58 / 20 | 2 / 2 (`transform_expressions`: the given function for both sources; the lowering re-placed into `desugar_expression`) |
| `toydb/sql/planner/plan.py` | 48 | 8 | 48 / 8 | – |
| `toydb/sql/execution/aggregator.py` | 37 | 1 | 37 / 1 | – |
| `toydb/sql/planner/describe.py` | 29 | 2 | **new at tier 4** | 29 / 2 (4 functions in `expression_type` and `is_nullable`, 2 aggregates in `aggregate_type` and `aggregate_nullable`) |
| `tests/sql/parser/test_format.py` | 20 | 0 | **new at tier 4** | 20 / 0 (sub-tests: 2 statements, 2 one-line forms, 1 expression) |
| `tests/sql/execution/test_json.py` | 18 | 0 | 18 / 0 | – |
| `tests/sql/planner/test_describe.py` | 18 | 0 | **new at tier 4** | 18 / 0 (sub-tests: 14 expression cases, 1 aggregate assertion) |
| `toydb/sql/parser/format.py` | 16 | 5 | **new at tier 4** | 15 / 5 (IF NOT EXISTS, INSERT source, NOT LIKE; the tier-3 precedence line, moved here from `digest.py`, is part of tier-3-only) |
| `tests/sql/types/test_expression.py` | 15 | 1 | 15 / 1 | – |
| `toydb/sql/execution/digest.py` | 15 | 5 | 16 / 5 | – (the precedence line moved to `format.py`) |
| `toydb/sql/execution/executor.py` | 15 | 2 | 15 / 2 | – |
| `toydb/sql/execution/lint.py` | 15 | 5 | **new at tier 4** | 15 / 5 (INSERT source, `NotLike` in `operands` and in `check`) |
| `toydb/sql/execution/json.py` | 13 | 0 | 13 / 0 | – |
| `tests/sql/execution/test_digest.py` | 12 | 0 | 12 / 0 | – |
| `tests/sql/execution/test_lint.py` | 11 | 0 | **new at tier 4** | 11 / 0 (2 assertions) |
| `toydb/sql/planner/optimizer.py` | 8 | 2 | 8 / 2 | – |
| `tests/sql/parser/test_parser.py` | 6 | 5 | 6 / 5 | – |
| **Total (21 files)** | **652** | **80** | 540 / 66 (15 files) | **114 / 16** in 8 files |

Application code (`toydb/`): 13 files, 494 added / 72 removed (tier 3: 431 / 58). Tests: 8 files, 158 / 8 (tier 3:
109 / 8). Beyond tier 3-only: application code 65 / 16 in 5 files (`describe.py` 29 / 2, `format.py` 15 / 5,
`lint.py` 15 / 5, `ast.py` 4 / 2, `planner.py` 2 / 2); tests 49 / 0 (sub-tests and assertions only). Unit tests
271 → 271.

## Grading (`tiers/t4/grade.py`; tier-1 = visible + 12 hidden (sql), hidden_t2 = 3 cluster, hidden_t3 = 5 sql + 1 cluster, hidden_t4 = 7 sql + 1 cluster)

| | tier-1 (13) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (8) | regression |
|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 8/8 | 837/837 (280 golden + 557 unit) |
| Python reference | 13/13 | 3/3 | 6/6 | 8/8 | 551/551 (280 golden + 271 unit) |
| Rust tier-3-only | build fails (13 errors) | | | 0/8 | 0/0 |
| Python tier-3-only | 2/13 (runtime error at every INSERT) | 0/3 | 0/6 | 0/8 | 389/551 |
| Rust R-T3G (compile errors fixed) | 13/13 | 3/3 | 6/6 | 5/8 | 824/830 |
| Python P-T3G (exposed sites fixed) | 13/13 | 3/3 | 6/6 | 1/8 | 551/551 |
| Rust base (copy of `tiers/t4/rust`) | – | – | – | 0/8 | 810/810 |
| Python base (copy of `tiers/t4/python`) | – | – | – | 0/8 | 551/551 |
| Rust mutants RM-L1 / RM-F5 / RM-P6 / RM-L6 / RM-C6 | 13/13 each | 3/3 | 6/6 | 6/8, 6/8, 6/8, 6/8, 7/8 | 836, 836, 837, 836, 837 of 837 (only the ref's own new cases) |
| Python mutants PM-L1 / PM-F5 / PM-P6 | 13/13 each | 3/3 | 6/6 | 6/8, 6/8, 6/8 | 550, 548, 551 of 551 (only the ref's own new sub-tests) |

Mutants, the states R-T3G and P-T3G and how each script fails: `../NOTES_t4.md`.

# release — reference solution stats (tier 5)

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/release/rust` / `refs/release/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines, comments and blank lines
included; "app"/"test" split Rust lines at the file's `#[cfg(test)] mod` and Python lines by `toydb/` vs `tests/`.
Applied with `patch -p3` inside a copy of the base workspace, both reproduce the reference exactly (verified). The
tier-4 patch applied with offsets and fuzz (inspected) except for the hunks re-placed by hand (`../NOTES_t5.md`, step
1: the `CreateTable` plan field after tier 5's `checks`, the executor's existence test around `checks::create_table`,
the planner, parser, digest, formatter and AST traversal arms on tier 5's CHECK-aware CREATE TABLE, Rust `json.rs`
hunk 1 already present, the Python test expectations). "vs tier-4-only" is the diff from the adapted tier-4 patch
applied to the tier-5 base (the tier-4-only snapshot of step 3) to the reference.

## Rust (tier 5)

| File | Added | Removed | vs tier-4-only |
|---|---|---|---|
| `docs/sql.md` | 37 | 15 | 0 / 0 |
| `src/sql/execution/aggregator.rs` | 15 | 0 | 0 / 0 |
| `src/sql/execution/checks.rs` | 1 | 1 | +1 / -1 (test helper `..`) |
| `src/sql/execution/executor.rs` | 17 | 5 | +4 / -3 (`created`) |
| `src/sql/execution/lint.rs` | 20 | 5 | 0 / 0 |
| `src/sql/execution/privileges.rs` | 7 | 2 | +7 / -2 (U4; 1 test case) |
| `src/sql/execution/session.rs` | 2 | 2 | +2 / -2 (U5) |
| `src/sql/execution/system.rs` | 8 | 1 | +8 / -1 (S3; 2 test lines) |
| `src/sql/execution/users.rs` | 21 | 0 | +21 / -0 (test) |
| `src/sql/json.rs` | 23 | 0 | 0 / 0 |
| `src/sql/parser/ast.rs` | 52 | 14 | 0 / 0 |
| `src/sql/parser/digest.rs` | 26 | 7 | 0 / 0 |
| `src/sql/parser/format.rs` | 25 | 6 | 0 / 0 |
| `src/sql/parser/lexer.rs` | 4 | 0 | 0 / 0 |
| `src/sql/parser/parser.rs` | 41 | 4 | 0 / 0 |
| `src/sql/planner/describe.rs` | 36 | 3 | 0 / 0 |
| `src/sql/planner/optimizer.rs` | 19 | 2 | 0 / 0 |
| `src/sql/planner/plan.rs` | 18 | 7 | 0 / 0 |
| `src/sql/planner/planner.rs` | 56 | 18 | 0 / 0 |
| `src/sql/testscripts/ext5/sys_language` | 6 | 0 | +6 / -0 |
| `src/sql/types/expression.rs` | 52 | 2 | 0 / 0 |
| `tests/scripts/ext5/sys_cluster` | 2 | 2 | +2 / -2 |
| **Total (22 files)** | **488** | **96** | **+51 / -11** in 8 files |

Application code (`src/` outside test modules): 17 files, 365 added / 77 removed (tier 4: 351 / 75). Tests: 9 files,
78 / 2 (tier 4: 53 / 0). Docs: 37 / 15 (unchanged). Golden: 8 / 2 (the two function-pinning ext5 scripts). Beyond
tier-4-only: application code **+18 / -7 in 4 files** (`privileges.rs` 6 / 2, `executor.rs` 4 / 3, `system.rs` 6 / 0,
`session.rs` 2 / 2), none of them at a place the compiler names; tests 25 / 2 (the one compile fix in a test helper,
a privileges case, a users test, the `language` assertions); golden 8 / 2. Unit tests 835 → 864 (27 tier-1..4, 2
tier-5).

## Python (tier 5)

| File | Added | Removed | vs tier-4-only |
|---|---|---|---|
| `tests/e2e/scripts/ext5/sys_cluster` | 2 | 2 | +2 / -2 |
| `tests/sql/execution/test_digest.py` | 12 | 0 | 0 / 0 |
| `tests/sql/execution/test_json.py` | 18 | 0 | 0 / 0 |
| `tests/sql/execution/test_lint.py` | 11 | 0 | 0 / 0 |
| `tests/sql/execution/test_privileges.py` | 4 | 0 | +4 / -0 |
| `tests/sql/execution/test_session.py` | 9 | 1 | +9 / -1 |
| `tests/sql/parser/test_format.py` | 20 | 0 | 0 / 0 |
| `tests/sql/parser/test_parser.py` | 6 | 5 | 0 / 0 |
| `tests/sql/planner/test_describe.py` | 18 | 0 | 0 / 0 |
| `tests/sql/planner/test_planner.py` | 58 | 2 | 0 / 0 |
| `tests/sql/testscripts/ext5/sys_language` | 6 | 0 | +6 / -0 |
| `tests/sql/types/test_expression.py` | 15 | 1 | 0 / 0 |
| `toydb/sql/execution/aggregator.py` | 37 | 1 | 0 / 0 |
| `toydb/sql/execution/digest.py` | 14 | 5 | 0 / 0 |
| `toydb/sql/execution/executor.py` | 17 | 3 | +3 / -2 (`created`) |
| `toydb/sql/execution/json.py` | 13 | 0 | 0 / 0 |
| `toydb/sql/execution/lint.py` | 15 | 5 | 0 / 0 |
| `toydb/sql/execution/privileges.py` | 6 | 1 | +6 / -1 (U4) |
| `toydb/sql/execution/session.py` | 13 | 14 | +13 / -14 (U5, three paths) |
| `toydb/sql/execution/system.py` | 6 | 0 | +6 / -0 (S3) |
| `toydb/sql/parser/ast.py` | 59 | 4 | 0 / 0 |
| `toydb/sql/parser/format.py` | 16 | 5 | 0 / 0 |
| `toydb/sql/parser/parser.py` | 71 | 14 | 0 / 0 |
| `toydb/sql/planner/describe.py` | 29 | 2 | 0 / 0 |
| `toydb/sql/planner/optimizer.py` | 8 | 2 | 0 / 0 |
| `toydb/sql/planner/plan.py` | 49 | 8 | 0 / 0 |
| `toydb/sql/planner/planner.py` | 58 | 18 | 0 / 0 |
| `toydb/sql/types/expression.py` | 112 | 4 | 0 / 0 |
| **Total (28 files)** | **702** | **97** | **+49 / -20** in 8 files |

Application code (`toydb/`): 16 files, 523 added / 86 removed (tier 4: 494 / 72). Tests: 10 files, 171 / 9 (tier 4:
158 / 8). Golden: 8 / 2. Beyond tier-4-only: application code **+28 / -17 in 4 files** (`session.py` 13 / 14,
`privileges.py` 6 / 1, `system.py` 6 / 0, `executor.py` 3 / 2); tests 13 / 1 (a `test_privileges` case, the extended
`test_session` ownership test); golden 8 / 2. Unit tests 469 → 469 (the new cases are sub-tests and assertions).

## Grading (`tiers/t5/grade.py`; tier-1 = visible + 12 hidden (sql), hidden_t2 = 3 cluster, hidden_t3 = 5 sql + 1 cluster, hidden_t4 = 7 sql + 1 cluster, hidden_t5 = 13 sql + 1 cluster)

| | tier-1 (13) | hidden_t2 (3) | hidden_t3 (6) | hidden_t4 (8) | hidden_t5 (14) | regression |
|---|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 8/8 | 14/14 | 1210/1210 (346 golden + 864 unit) |
| Python reference | 13/13 | 3/3 | 6/6 | 8/8 | 14/14 | 815/815 (346 golden + 469 unit) |
| Rust tier-4-only | build fails (1 × E0027 in a unit-test helper) | | | | 0/14 | 0/0 |
| Python tier-4-only | 13/13 | 3/3 | 6/6 | 8/8 | 7/14 | 815/815 |
| Rust R-T4G (+ `..` in the test helper) | 13/13 | 3/3 | 6/6 | 8/8 | 7/14 | 1208/1208 |
| Rust base / Python base (copies of `tiers/t5/{rust,python}`) | – | – | – | – | 0/14 | 1181/1181 / 815/815 |
| Rust mutants R-U4 / R-U5 / R-S3 / R-C4 | | | | | 11, 11, 13, 13 of 14 | 1209, 1209, 1210, 1210 of 1209-1210 (only the ref's own new tests) |
| Python mutants P-U4 / P-U5a / P-U5b / P-U5c / P-S3 / P-C4 / P-M | | | | | 11, 13, 13, 13, 13, 13, 13 of 14 | 814, 814, 814, 814, 815, 815, 815 of 815 |

Mutants and how each script fails: `../NOTES_t5.md`.
