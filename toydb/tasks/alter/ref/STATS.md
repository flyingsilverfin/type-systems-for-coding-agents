# alter — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/alter/rust` / `refs/alter/python`; the task script
directory is excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included). Both patches apply
with `patch -p1` inside a copy of the base workspace and reproduce the reference exactly.

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/engine/engine.rs` | 7 | 3 |
| `src/sql/engine/local.rs` | 138 | 5 |
| `src/sql/execution/executor.rs` | 7 | 0 |
| `src/sql/execution/session.rs` | 2 | 0 |
| `src/sql/parser/ast.rs` | 24 | 1 |
| `src/sql/parser/lexer.rs` | 15 | 0 |
| `src/sql/parser/parser.rs` | 28 | 1 |
| `src/sql/planner/plan.rs` | 8 | 2 |
| `src/sql/planner/planner.rs` | 46 | 20 |
| `src/sql/types/mod.rs` | 1 | 1 |
| `src/sql/types/schema.rs` | 20 | 2 |
| **Total (11 files)** | **296** | **35** |

All application code; no unit tests added.

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/engine/engine.py` | 22 | 3 |
| `toydb/sql/engine/local.py` | 103 | 3 |
| `toydb/sql/execution/executor.py` | 21 | 1 |
| `toydb/sql/execution/session.py` | 18 | 1 |
| `toydb/sql/parser/ast.py` | 56 | 0 |
| `toydb/sql/parser/lexer.py` | 5 | 0 |
| `toydb/sql/parser/parser.py` | 25 | 1 |
| `toydb/sql/planner/__init__.py` | 11 | 2 |
| `toydb/sql/planner/plan.py` | 96 | 3 |
| `toydb/sql/planner/planner.py` | 53 | 21 |
| `toydb/sql/types/schema.py` | 3 | 2 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 |
| `tests/sql/parser/test_parser.py` | 40 | 0 |
| `tests/sql/planner/test_planner.py` | 19 | 1 |
| **Total (14 files)** | **473** | **39** |

Application code only (`toydb/`): 11 files, 413 added, 37 removed. Tests: 3 files, 60 added, 2 removed (the
pinned keyword count 66 → 71, which SPEC.md allows; a new `test_alter_table` parser test; planner test cases).

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 12/12 | 210/210 |
| Python reference | 1/1 | 12/12 | 248/248 (247 + the reference's own `test_alter_table`) |
| base Rust | 0/1 | 0/12 | 210/210 |
| base Python | 0/1 | 0/12 | 247/247 |

# alter — reference solution stats (tier 2)

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/alter/rust` / `refs/alter/python`; both task script directories,
`src/sql/testscripts/task` and `tests/scripts/task` (Rust) / `tests/sql/testscripts/task` and
`tests/e2e/scripts/task` (Python), are excluded by `-x task`). Lines are raw diff `+`/`-` lines (comments and blank
lines included). Both patches apply with `patch -p1` inside a copy of the base workspace and reproduce the
reference exactly (verified). "Tier 1" gives the same file's numbers in `t1-*.patch`.

## Rust

| File | Added | Removed | In tier-1 file set | Tier 1 |
|---|---|---|---|---|
| `src/sql/engine/local.rs` | 138 | 5 | yes | 138 / 5 |
| `src/sql/types/schema.rs` | 74 | 30 | yes | 20 / 2 |
| `src/sql/planner/planner.rs` | 46 | 20 | yes | 46 / 20 |
| `src/sql/parser/parser.rs` | 28 | 1 | yes | 28 / 1 |
| `src/sql/parser/ast.rs` | 24 | 1 | yes | 24 / 1 |
| `src/sql/parser/lexer.rs` | 15 | 0 | yes | 15 / 0 |
| `src/sql/planner/plan.rs` | 9 | 2 | yes | 8 / 2 |
| `src/sql/engine/engine.rs` | 7 | 3 | yes | 7 / 3 |
| `src/sql/execution/executor.rs` | 7 | 0 | yes | 7 / 0 |
| `src/sql/execution/session.rs` | 4 | 0 | yes | 2 / 0 |
| `src/sql/types/mod.rs` | 1 | 1 | yes | 1 / 1 |
| `src/sql/engine/raft.rs` | 15 | 1 | **no** | - |
| `src/encoding/format.rs` | 5 | 1 | **no** | - |
| `src/bin/toysql.rs` | 1 | 0 | **no** | - |
| `docs/sql.md` | 36 | 1 | **no** (docs exist only at tier 2) | - |
| `docs/examples.md` | 2 | 2 | **no** | - |
| **Total (16 files)** | **412** | **68** | | 296 / 35 |

Outside the tier-1 file set: 5 files, 59 added / 5 removed; code 3 files, 21 / 2 (`raft.rs`: the
`Write::AlterTable` command, the `Catalog::alter_table` impl of the Raft transaction, the state machine arm;
`format.rs`: the Raft log formatting of the command; `toysql.rs`: `Altered table <t>`), docs 2 files, 38 / 3.
Inside the tier-1 file set, beyond the tier-1 diff: `schema.rs` +54 / +28 (a `Display` for `Alteration`, with the
column formatting of the `Table` display factored out into `Column::format`, output unchanged); `plan.rs` +1 and
`session.rs` +2 added lines (the new `Plan` and `StatementResult` variants moved to the end of their enums, for the
client protocol). Tests: none added (Rust has no encoding tests for these types).

## Python

| File | Added | Removed | In tier-1 file set | Tier 1 |
|---|---|---|---|---|
| `toydb/sql/planner/plan.py` | 109 | 3 | yes | 96 / 3 |
| `toydb/sql/engine/local.py` | 103 | 3 | yes | 103 / 3 |
| `toydb/sql/parser/ast.py` | 56 | 0 | yes | 56 / 0 |
| `toydb/sql/planner/planner.py` | 53 | 21 | yes | 53 / 21 |
| `toydb/sql/types/schema.py` | 30 | 23 | yes | 3 / 2 |
| `toydb/sql/parser/parser.py` | 25 | 1 | yes | 25 / 1 |
| `toydb/sql/engine/engine.py` | 22 | 3 | yes | 22 / 3 |
| `toydb/sql/execution/executor.py` | 21 | 1 | yes | 21 / 1 |
| `toydb/sql/execution/session.py` | 18 | 1 | yes | 18 / 1 |
| `toydb/sql/planner/__init__.py` | 11 | 2 | yes | 11 / 2 |
| `toydb/sql/parser/lexer.py` | 5 | 0 | yes | 5 / 0 |
| `toydb/sql/engine/raft.py` | 55 | 4 | **no** | - |
| `toydb/encoding/format.py` | 3 | 0 | **no** | - |
| `toydb/bin/toysql.py` | 2 | 0 | **no** | - |
| `tests/sql/parser/test_parser.py` | 40 | 0 | yes | 40 / 0 |
| `tests/sql/planner/test_planner.py` | 19 | 1 | yes | 19 / 1 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | yes | 1 / 1 |
| **Total (17 files)** | **573** | **64** | | 473 / 39 |

Outside the tier-1 file set: 3 files, 60 added / 4 removed, all application code (`raft.py`: the `Write.AlterTable`
command with its hand-written serde, the three catalog methods of the Raft transaction, the state machine
dispatch; `format.py`: the Raft log formatting; `toysql.py`: `Altered table <t>`). Inside the tier-1 file set,
beyond the tier-1 diff: `plan.py` +13 (`AlterTableAction.__str__`, the SQL display used by the log formatter) and
`schema.py` +27 / +21 (`Column.format` and a module-level `format_ident`, factored out of `Table.__str__`, output
unchanged). The `StatementResult` and `Plan` serdes that tier 2 needs are in the tier-1 diff already. Application
code (`toydb/`): 14 files, 513 / 62 (tier 1: 413 / 37). Tests: unchanged from tier 1 (3 files, 60 / 2).

## Grading (`tiers/t2/grade.py`; sql = the visible + 12 hidden tier-1 scripts, cluster = `hidden_t2/cluster/`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 13/13 | 4/4 | 296/296 (203 golden + 93 unit) |
| Python reference | 13/13 | 4/4 | 326/326 (203 golden + 123 unit: 122 + the tier-1 reference's `test_alter_table`) |
| Rust base (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/4 | 296/296 |
| Python base (`cp -a` of `tiers/t2/python`) | 0/13 | 0/4 | 325/325 |
| Rust tier-1 reference only (tier-1 patch applied to tier 2) | build fails (E0046 in `raft.rs`) | 0/4 | 0/0 |
| Python tier-1 reference only | 13/13 | 0/4 | 320/326 (the 5 existing cluster scripts and the e2e unit test) |

Mutants and how each script fails: `../NOTES_t2.md`.

# alter — reference solution stats (tier 3)

Patches: `t3-rust.patch`, `t3-python.patch`. They were made with `diff -ruN -x target -x __pycache__ -x task <base>
<ref>`, run in `tiers/t3/`; base = `rust` / `python`, ref = `refs/alter/rust` / `refs/alter/python`. Both task
script directories are excluded by `-x task`. Lines are raw diff `+`/`-` lines, comments and blank lines included.
Both patches apply with `patch -p1` inside a copy of the base workspace and reproduce the reference exactly
(verified). "Tier 2" gives the same file's numbers in `t2-*.patch`. "Beyond tier 2" is the diff from the
tier-2-only snapshot (the tier-3 base with the tier-2 patch re-applied, see `../NOTES_t3.md` step 3) to the
reference.

## Rust

| File | Added | Removed | Tier 2 | Beyond tier 2 |
|---|---|---|---|---|
| `src/sql/engine/local.rs` | 160 | 5 | 138 / 5 | 24 / 2 (statistics maintenance) |
| `src/sql/types/schema.rs` | 72 | 22 | 74 / 30 | – (the tier-2 hunk adapted to `write_create_table`) |
| `src/sql/planner/planner.rs` | 46 | 20 | 46 / 20 | – |
| `docs/sql.md` | 36 | 1 | 36 / 1 | – |
| `src/sql/parser/ast.rs` | 35 | 1 | 24 / 1 | 11 / 0 (`Statement::desugar`) |
| `src/sql/parser/parser.rs` | 28 | 1 | 28 / 1 | – |
| `src/sql/parser/digest.rs` | 16 | 2 | **new at tier 3** | 16 / 2 (13 / 2 app, 3 test cases) |
| `src/sql/engine/raft.rs` | 15 | 1 | 15 / 1 | – |
| `src/sql/parser/lexer.rs` | 15 | 0 | 15 / 0 | – |
| `src/sql/json.rs` | 14 | 1 | **new at tier 3** | 14 / 1 (4 app, 10 / 1 test) |
| `src/sql/planner/plan.rs` | 9 | 2 | 9 / 2 | – |
| `src/sql/engine/engine.rs` | 7 | 3 | 7 / 3 | – |
| `src/sql/execution/executor.rs` | 7 | 0 | 7 / 0 | – |
| `src/encoding/format.rs` | 5 | 1 | 5 / 1 | – |
| `README.md` | 2 | 0 | – | 2 / 0 |
| `docs/examples.md` | 2 | 2 | 2 / 2 | – |
| `src/sql/execution/session.rs` | 2 | 0 | 4 / 0 | – (the new result appended after `Export`) |
| `src/bin/toysql.rs` | 1 | 0 | 1 / 0 | – |
| `src/sql/types/mod.rs` | 1 | 1 | 1 / 1 | – |
| **Total (19 files)** | **473** | **63** | 412 / 68 | **67 / 5** in 5 files |

Beyond tier 2: application code 52 / 4 (`local.rs` 24 / 2, `ast.rs` 11, `digest.rs` 13 / 2, `json.rs` 4), tests
13 / 1 (3 digest `test_case`s, a JSON result `test_case` and an `alter_table` plan test), README 2. Unit tests
244 → 249.

## Python

| File | Added | Removed | Tier 2 | Beyond tier 2 |
|---|---|---|---|---|
| `toydb/sql/engine/local.py` | 123 | 3 | 103 / 3 | 20 / 0 (statistics maintenance) |
| `toydb/sql/planner/plan.py` | 109 | 3 | 109 / 3 | – |
| `toydb/sql/parser/ast.py` | 56 | 0 | 56 / 0 | – |
| `toydb/sql/planner/planner.py` | 56 | 21 | 53 / 21 | 3 / 0 (desugar of the ADD default) |
| `toydb/sql/engine/raft.py` | 55 | 4 | 55 / 4 | – (variant 9 instead of 8) |
| `tests/sql/parser/test_parser.py` | 40 | 0 | 40 / 0 | – |
| `toydb/sql/parser/parser.py` | 25 | 1 | 25 / 1 | – |
| `toydb/sql/types/schema.py` | 24 | 16 | 30 / 23 | – (the tier-2 hunk adapted to `Table.format`) |
| `toydb/sql/engine/engine.py` | 22 | 4 | 22 / 3 | – |
| `toydb/sql/execution/executor.py` | 21 | 1 | 21 / 1 | – |
| `tests/sql/planner/test_planner.py` | 19 | 1 | 19 / 1 | – |
| `toydb/sql/execution/session.py` | 18 | 1 | 18 / 1 | – (variant 12 instead of 10) |
| `toydb/sql/execution/digest.py` | 17 | 0 | **new at tier 3** | 17 / 0 |
| `toydb/sql/planner/__init__.py` | 11 | 2 | 11 / 2 | – |
| `tests/sql/execution/test_digest.py` | 6 | 0 | **new at tier 3** | 6 / 0 |
| `toydb/sql/parser/lexer.py` | 5 | 0 | 5 / 0 | – |
| `toydb/sql/execution/json.py` | 4 | 0 | **new at tier 3** | 4 / 0 |
| `README.md` | 3 | 1 | – | 3 / 1 |
| `toydb/encoding/format.py` | 3 | 0 | 3 / 0 | – |
| `tests/sql/execution/test_json.py` | 2 | 0 | **new at tier 3** | 2 / 0 |
| `toydb/bin/toysql.py` | 2 | 0 | 2 / 0 | – |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 1 / 1 | – (75 → 80 instead of 66 → 71) |
| **Total (22 files)** | **622** | **59** | 573 / 64 | **55 / 1** in 7 files |

Beyond tier 2: application code 44 / 0 (`local.py` 20, `digest.py` 17, `json.py` 4, `planner.py` 3), tests 8 (3
digest cases, 1 plan and 1 result JSON case, all sub-tests of existing tests), README 3 / 1. Application code
(`toydb/`) in total: 16 files, 551 / 56.

## Grading (`tiers/t3/grade.py`; tier-1/2 = visible + 12 hidden (sql) + 4 hidden_t2 (cluster))

| | tier-1/2 (17) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|
| Rust reference | 17/17 | 6/6 | 484/484 (235 golden + 249 unit) |
| Python reference | 17/17 | 6/6 | 407/407 (235 golden + 172 unit) |
| Rust base (copy of `tiers/t3/rust`) | – | 0/6 | 479/479 |
| Python base (copy of `tiers/t3/python`) | – | 0/6 | 406/406 |
| Rust tier-2 reference only | build fails (4 × E0004) | 0/6 | 0/0 |
| Python tier-2 reference only | 0/17 (digest panic at every ALTER) | 0/6 | 407/407 |

Mutants and how each script fails: `../NOTES_t3.md`.

# alter — reference solution stats (tier 4)

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/alter/rust` / `refs/alter/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines, comments and blank lines
included; "app"/"test" split Rust lines at the file's `#[cfg(test)] mod` and Python lines by `toydb/` vs `tests/`.
Both patches apply with `patch -p1` inside a copy of the base workspace and reproduce the reference exactly
(verified). The tier-3 patch applied with offsets and fuzz (inspected) except for re-placed hunks (`../NOTES_t4.md`,
step 1; Rust's `Write::AlterTable` was moved by hand from where fuzz put it, in `Read`, to the end of `Write`).
"Tier 3" gives the same file's numbers in `t3-*.patch`; "vs tier-3-only" is the diff from the adapted tier-3 patch
applied to the tier-4 base (the tier-3-only snapshot of step 3) to the reference.

## Rust

| File | Added | Removed | Tier 3 | vs tier-3-only |
|---|---|---|---|---|
| `src/sql/engine/local.rs` | 174 | 5 | 160 / 5 | 20 / 8 (`write_altered_table`: view check + schema write; the `alter_table` change record) |
| `src/sql/types/schema.rs` | 72 | 22 | 72 / 22 | – |
| `src/sql/planner/planner.rs` | 46 | 20 | 46 / 20 | – |
| `src/sql/parser/ast.rs` | 42 | 1 | 35 / 1 | 8 / 1 (`Clone` on `AlterAction`, `collect_expressions`) |
| `docs/sql.md` | 36 | 1 | 36 / 1 | – |
| `src/sql/engine/changes.rs` | 36 | 2 | **new at tier 4** | 36 / 2 (7 / 1 app: `Change::AlterTable`, its row, module doc; 29 / 1 test: a row case, `engine_records_alter_table`) |
| `src/sql/parser/parser.rs` | 28 | 1 | 28 / 1 | – |
| `src/sql/engine/raft.rs` | 18 | 1 | 15 / 1 | – (variant after `DropView`; import re-wrapped) |
| `src/sql/parser/format.rs` | 17 | 2 | **new at tier 4** | 17 / 2 (12 / 2 app; 5 test: 3 statement cases, 1 round trip) |
| `src/sql/parser/digest.rs` | 16 | 2 | 16 / 2 | – |
| `src/sql/parser/lexer.rs` | 15 | 0 | 15 / 0 | – |
| `src/sql/json.rs` | 14 | 1 | 14 / 1 | – |
| `src/sql/execution/lint.rs` | 12 | 0 | **new at tier 4** | 12 / 0 (9 app, 3 test: an `order` case) |
| `src/sql/engine/engine.rs` | 9 | 3 | 7 / 3 | – (import re-wrapped) |
| `src/sql/planner/plan.rs` | 9 | 2 | 9 / 2 | – |
| `src/sql/execution/executor.rs` | 7 | 0 | 7 / 0 | – |
| `src/sql/execution/prepared.rs` | 7 | 1 | **new at tier 4** | 7 / 1 (5 / 1 app: `RecordingCatalog::alter_table`, import; 2 test: a bind case) |
| `src/sql/execution/views.rs` | 6 | 0 | **new at tier 4** | 6 / 0 (test only: ALTER in `table_dependencies`) |
| `src/encoding/format.rs` | 5 | 1 | 5 / 1 | – |
| `src/sql/planner/estimate.rs` | 4 | 1 | **new at tier 4** | 4 / 1 (3 / 1 app, 1 test case) |
| `README.md` | 3 | 1 | 2 / 0 | – (the tier-3 sentence re-wrapped into tier 4's text) |
| `src/sql/execution/session.rs` | 3 | 0 | 2 / 0 | 1 / 0 (`unplanned_keyword`) |
| `docs/examples.md` | 2 | 2 | 2 / 2 | – |
| `src/sql/planner/describe.rs` | 2 | 0 | **new at tier 4** | 2 / 0 (1 app, 1 test statement) |
| `src/bin/toysql.rs` | 1 | 0 | 1 / 0 | – |
| `src/sql/types/mod.rs` | 1 | 1 | 1 / 1 | – |
| **Total (26 files)** | **585** | **70** | 473 / 63 (19 files) | **113 / 15** in 10 files |

Application code (`src/` outside test modules): 22 files, 484 added / 64 removed (tier 3: 420 / 59). Tests: 9 files,
60 / 2 (tier 3: 13 / 1). Docs: 41 / 4 (tier 3: 40 / 3). Beyond tier 3-only: application code 66 / 14, of which the 8
compile-error sites take 39 / 6 (`format.rs` 12 / 2, `lint.rs` 9, `ast.rs` 8 / 1, `prepared.rs` 5 / 1,
`estimate.rs` 3 / 1, `describe.rs` 1, `session.rs` 1) and the two sites nothing flags 27 / 9 (`local.rs` 20 / 8,
`changes.rs` 7 / 1); tests 47 / 1. Unit tests 530 → 543 (5 tier-3, 8 tier-4).

## Python

| File | Added | Removed | Tier 3 | vs tier-3-only |
|---|---|---|---|---|
| `toydb/sql/engine/local.py` | 140 | 3 | 123 / 3 | 31 / 14 (`_write_altered_table`, `_record_altered_table`, `add_column` restructured) |
| `toydb/sql/planner/plan.py` | 109 | 3 | 109 / 3 | – |
| `toydb/sql/parser/ast.py` | 59 | 0 | 56 / 0 | 3 / 0 (`Statement.expressions`) |
| `toydb/sql/planner/planner.py` | 56 | 21 | 56 / 21 | – |
| `toydb/sql/engine/raft.py` | 55 | 4 | 55 / 4 | – (variant 11, `case 10:` explicit) |
| `tests/sql/parser/test_parser.py` | 40 | 0 | 40 / 0 | – |
| `toydb/sql/parser/parser.py` | 25 | 1 | 25 / 1 | – |
| `toydb/sql/types/schema.py` | 24 | 16 | 24 / 16 | – |
| `toydb/sql/engine/engine.py` | 22 | 4 | 22 / 4 | – |
| `tests/sql/engine/test_changes.py` | 22 | 0 | **new at tier 4** | 22 / 0 (`test_alter_table`, op list) |
| `toydb/sql/execution/executor.py` | 21 | 1 | 21 / 1 | – |
| `tests/sql/planner/test_planner.py` | 19 | 1 | 19 / 1 | – |
| `toydb/sql/execution/session.py` | 19 | 1 | 18 / 1 | 1 / 0 (`unplanned_keyword`); serde variant 17 |
| `toydb/sql/execution/digest.py` | 17 | 0 | 17 / 0 | – |
| `toydb/sql/parser/format.py` | 16 | 0 | **new at tier 4** | 16 / 0 (the case, `format_alter_action`) |
| `toydb/sql/planner/__init__.py` | 11 | 2 | 11 / 2 | – |
| `toydb/sql/execution/prepared.py` | 10 | 1 | **new at tier 4** | 10 / 1 (`RecordingCatalog`'s three methods, import) |
| `toydb/sql/planner/describe.py` | 8 | 1 | **new at tier 4** | 8 / 1 |
| `tests/sql/execution/test_digest.py` | 6 | 0 | 6 / 0 | – |
| `tests/sql/parser/test_format.py` | 6 | 0 | **new at tier 4** | 6 / 0 |
| `toydb/sql/parser/lexer.py` | 5 | 0 | 5 / 0 | – |
| `toydb/sql/execution/lint.py` | 5 | 0 | **new at tier 4** | 5 / 0 |
| `tests/sql/execution/test_lint.py` | 4 | 0 | **new at tier 4** | 4 / 0 |
| `tests/sql/execution/test_prepared.py` | 4 | 0 | **new at tier 4** | 4 / 0 |
| `toydb/sql/engine/changes.py` | 4 | 1 | **new at tier 4** | 4 / 1 (`ChangeKind.AlterTable`, its op, module doc) |
| `toydb/sql/execution/json.py` | 4 | 0 | 4 / 0 | – |
| `README.md` | 3 | 1 | 3 / 1 | – (re-wrapped) |
| `toydb/encoding/format.py` | 3 | 0 | 3 / 0 | – |
| `tests/sql/execution/test_views.py` | 3 | 0 | **new at tier 4** | 3 / 0 |
| `tests/sql/execution/test_json.py` | 2 | 0 | 2 / 0 | – |
| `toydb/bin/toysql.py` | 2 | 0 | 2 / 0 | – |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 1 / 1 | – (87 → 92) |
| `tests/sql/planner/test_describe.py` | 1 | 0 | **new at tier 4** | 1 / 0 |
| `tests/sql/planner/test_estimate.py` | 1 | 0 | **new at tier 4** | 1 / 0 |
| `toydb/sql/planner/estimate.py` | 1 | 1 | **new at tier 4** | 1 / 1 |
| **Total (35 files)** | **728** | **63** | 622 / 59 (22 files) | **120 / 18** in 16 files |

Application code (`toydb/`): 22 files, 616 added / 60 removed (tier 3: 551 / 56). Tests: 12 files, 109 / 2 (tier 3:
68 / 2). README 3 / 1. Beyond tier 3-only: application code 79 / 18 (the three sites that the visible/tier-1..3
scripts and the regression suite expose: `ast.py` 3, `prepared.py` 10 / 1, `session.py` 1; the four loud only under
tier-4 statements: `format.py` 16, `describe.py` 8 / 1, `estimate.py` 1 / 1, `lint.py` 5; the two silent ones:
`local.py` 31 / 14, `changes.py` 4 / 1); tests 41 (one new unit test, the rest sub-tests or assertions). Unit tests
271 → 273.

## Grading (`tiers/t4/grade.py`; tier-1 = visible + 12 hidden (sql), hidden_t2 = 4 cluster, hidden_t3 = 5 sql + 1 cluster, hidden_t4 = 6 sql + 1 cluster)

| | tier-1 (13) | hidden_t2 (4) | hidden_t3 (6) | hidden_t4 (7) | regression |
|---|---|---|---|---|---|
| Rust reference | 13/13 | 4/4 | 6/6 | 7/7 | 823/823 (280 golden + 543 unit) |
| Python reference | 13/13 | 4/4 | 6/6 | 7/7 | 553/553 (280 golden + 273 unit) |
| Rust tier-3-only | build fails (8 errors) | | | 0/7 | 0/0 |
| Python tier-3-only | 0/13 (runtime error at every ALTER) | 0/4 | 0/6 | 0/7 | 538/552 (the plan cache's recording catalog) |
| Rust base (copy of `tiers/t4/rust`) | – | – | – | 0/7 | 810/810 |
| Python base (copy of `tiers/t4/python`) | – | – | – | 0/7 | 551/551 |

Mutants, the Python state P-T3G and how each script fails: `../NOTES_t4.md`.

# alter — reference solution stats (tier 5)

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/alter/rust` / `refs/alter/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-4 patch applied with
offsets and fuzz (inspected) except for hunks re-placed by hand (NOTES_t5.md, step 1: the Raft `Write::AlterTable`
moved out of `Read` to index 22, `StatementResult::AlterTable` at 28, the imports, `Column`/`Rename` in the lexer and
no second `To`, `build_column` on tier 5's `build_create_table`, Python serde `case 21:` made explicit, the
`test_parser` port fix for `Column.checks`). The patches reproduce the refs exactly from the base (checked).
"vs tier-4-only" is the diff from the adapted tier-4 patch applied to the tier-5 base.

## Rust (tier 5)

| File | Added | Removed | vs tier-4-only |
|---|---|---|---|
| `README.md` | 3 | 1 | 0 / 0 |
| `docs/examples.md` | 2 | 2 | 0 / 0 |
| `docs/sql.md` | 36 | 1 | 0 / 0 |
| `src/bin/toysql.rs` | 1 | 0 | 0 / 0 |
| `src/encoding/format.rs` | 5 | 1 | 0 / 0 |
| `src/pgwire/connection.rs` | 2 | 0 | +2 / -0 |
| `src/sql/engine/changes.rs` | 36 | 2 | 0 / 0 |
| `src/sql/engine/engine.rs` | 8 | 4 | 0 / 0 |
| `src/sql/engine/local.rs` | 196 | 6 | +58 / -35 |
| `src/sql/engine/raft.rs` | 17 | 2 | 0 / 0 |
| `src/sql/execution/audit.rs` | 2 | 0 | +2 / -0 |
| `src/sql/execution/checks.rs` | 83 | 5 | +83 / -5 |
| `src/sql/execution/executor.rs` | 7 | 0 | 0 / 0 |
| `src/sql/execution/lint.rs` | 18 | 0 | +9 / -3 |
| `src/sql/execution/policies.rs` | 40 | 1 | +40 / -1 |
| `src/sql/execution/prepared.rs` | 8 | 2 | 0 / 0 |
| `src/sql/execution/privileges.rs` | 2 | 0 | +2 / -0 |
| `src/sql/execution/session.rs` | 3 | 0 | 0 / 0 |
| `src/sql/execution/system.rs` | 10 | 4 | +10 / -4 |
| `src/sql/execution/views.rs` | 6 | 0 | 0 / 0 |
| `src/sql/json.rs` | 14 | 1 | 0 / 0 |
| `src/sql/parser/ast.rs` | 45 | 1 | +7 / -4 |
| `src/sql/parser/digest.rs` | 16 | 2 | 0 / 0 |
| `src/sql/parser/format.rs` | 17 | 2 | 0 / 0 |
| `src/sql/parser/lexer.rs` | 17 | 1 | +5 / -1 |
| `src/sql/parser/parser.rs` | 28 | 1 | 0 / 0 |
| `src/sql/planner/describe.rs` | 2 | 0 | 0 / 0 |
| `src/sql/planner/estimate.rs` | 4 | 1 | 0 / 0 |
| `src/sql/planner/plan.rs` | 9 | 2 | 0 / 0 |
| `src/sql/planner/planner.rs` | 54 | 23 | +8 / -5 |
| `src/sql/testscripts/ext5/sys_language` | 6 | 2 | +6 / -2 |
| `src/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 |
| `src/sql/types/mod.rs` | 1 | 1 | 0 / 0 |
| `src/sql/types/schema.rs` | 74 | 22 | +7 / -5 |
| `tests/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 |
| **Total (35 files)** | **774** | **92** | **+241 / -67** |

## Python (tier 5)

| File | Added | Removed | vs tier-4-only |
|---|---|---|---|
| `README.md` | 3 | 1 | 0 / 0 |
| `tests/e2e/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 |
| `tests/pgwire/test_connection.py` | 1 | 0 | +1 / -0 |
| `tests/sql/engine/test_changes.py` | 22 | 0 | 0 / 0 |
| `tests/sql/execution/test_audit.py` | 2 | 0 | +2 / -0 |
| `tests/sql/execution/test_checks.py` | 36 | 0 | +36 / -0 |
| `tests/sql/execution/test_digest.py` | 6 | 0 | 0 / 0 |
| `tests/sql/execution/test_json.py` | 2 | 0 | 0 / 0 |
| `tests/sql/execution/test_lint.py` | 15 | 0 | +11 / -0 |
| `tests/sql/execution/test_policies.py` | 19 | 0 | +19 / -0 |
| `tests/sql/execution/test_prepared.py` | 4 | 0 | 0 / 0 |
| `tests/sql/execution/test_system.py` | 5 | 1 | +5 / -1 |
| `tests/sql/execution/test_views.py` | 3 | 0 | 0 / 0 |
| `tests/sql/parser/test_format.py` | 6 | 0 | 0 / 0 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 |
| `tests/sql/parser/test_parser.py` | 41 | 0 | 0 / 0 |
| `tests/sql/planner/test_describe.py` | 1 | 0 | 0 / 0 |
| `tests/sql/planner/test_estimate.py` | 1 | 0 | 0 / 0 |
| `tests/sql/planner/test_planner.py` | 19 | 1 | 0 / 0 |
| `tests/sql/testscripts/ext5/sys_language` | 6 | 2 | +6 / -2 |
| `tests/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 |
| `toydb/bin/toysql.py` | 2 | 0 | 0 / 0 |
| `toydb/encoding/format.py` | 3 | 0 | 0 / 0 |
| `toydb/pgwire/connection.py` | 2 | 0 | +2 / -0 |
| `toydb/sql/engine/changes.py` | 4 | 1 | 0 / 0 |
| `toydb/sql/engine/engine.py` | 23 | 4 | +6 / -5 |
| `toydb/sql/engine/local.py` | 155 | 3 | +26 / -11 |
| `toydb/sql/engine/raft.py` | 55 | 4 | +4 / -4 |
| `toydb/sql/execution/audit.py` | 2 | 0 | +2 / -0 |
| `toydb/sql/execution/checks.py` | 36 | 1 | +36 / -1 |
| `toydb/sql/execution/digest.py` | 17 | 0 | 0 / 0 |
| `toydb/sql/execution/executor.py` | 21 | 1 | +2 / -2 |
| `toydb/sql/execution/json.py` | 4 | 0 | 0 / 0 |
| `toydb/sql/execution/lint.py` | 7 | 0 | +6 / -4 |
| `toydb/sql/execution/policies.py` | 10 | 1 | +10 / -1 |
| `toydb/sql/execution/prepared.py` | 10 | 1 | +2 / -2 |
| `toydb/sql/execution/privileges.py` | 3 | 0 | +3 / -0 |
| `toydb/sql/execution/session.py` | 19 | 1 | 0 / 0 |
| `toydb/sql/execution/system.py` | 1 | 0 | +1 / -0 |
| `toydb/sql/parser/ast.py` | 59 | 0 | +1 / -1 |
| `toydb/sql/parser/format.py` | 16 | 0 | 0 / 0 |
| `toydb/sql/parser/lexer.py` | 4 | 0 | 0 / 0 |
| `toydb/sql/parser/parser.py` | 25 | 1 | 0 / 0 |
| `toydb/sql/planner/__init__.py` | 11 | 2 | 0 / 0 |
| `toydb/sql/planner/describe.py` | 8 | 1 | 0 / 0 |
| `toydb/sql/planner/estimate.py` | 1 | 1 | 0 / 0 |
| `toydb/sql/planner/plan.py` | 117 | 3 | +14 / -6 |
| `toydb/sql/planner/planner.py` | 71 | 21 | +21 / -6 |
| `toydb/sql/types/schema.py` | 24 | 16 | 0 / 0 |
| **Total (49 files)** | **905** | **70** | **+218 / -48** |

Rust: application code (`src/` outside test modules) 587 added / 81 removed in 28 files (tier 4: 66 / 14 beyond
tier 3); vs tier-4-only **+155 / -62 in 12 files**: the four forced arms (4 lines), `Keyword::ALL` (+4, length) and
`keyword_category` (+4 / -3: S1, S2), and the dependency and constraint rules (M1, C2, P3, C3 and its satellites in
`local.rs`, `checks.rs`, `policies.rs`, `schema.rs`, `planner.rs`, `ast.rs`, `lint.rs`: about 140 lines). Tests
138 / 3 (vs tier-4-only 78 / 1); docs 41 / 4 (unchanged); golden 8 / 4 (the three keyword-pinning ext5 scripts).

Python: application code (`toydb/`) 710 added / 62 removed in 28 files; vs tier-4-only **+136 / -43 in 15 files**
(the same parts; the `add_column` signature change touches `engine.py`, `raft.py`, `executor.py`, `prepared.py`);
tests 184 / 3 (vs tier-4-only 74 / 1); docs 3 / 1; golden 8 / 4.

Only 4 of the 155 Rust tier-5 application lines (2.6%) sit at places the compiler names; the rest is where nothing
points.
