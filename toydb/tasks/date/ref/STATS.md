# date — reference solution stats (tier 1)

Patches: `t1-rust.patch`, `t1-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t1/`; base = `rust` / `python`, ref = `refs/date/rust` / `refs/date/python`; the task script directory is
excluded). Lines are raw diff `+`/`-` lines (comments and blank lines included).

## Rust

| File | Added | Removed |
|---|---|---|
| `src/sql/types/date.rs` (new) | 201 | 0 |
| `src/sql/types/value.rs` | 48 | 6 |
| `src/sql/parser/parser.rs` | 12 | 2 |
| `src/sql/execution/aggregator.rs` | 10 | 1 |
| `src/sql/types/expression.rs` | 6 | 1 |
| `src/sql/parser/ast.rs` | 4 | 0 |
| `src/sql/parser/lexer.rs` | 3 | 0 |
| `src/sql/planner/plan.rs` | 2 | 2 |
| `src/sql/planner/planner.rs` | 1 | 0 |
| `src/sql/types/mod.rs` | 1 | 0 |
| `src/sql/types/schema.rs` | 1 | 1 |
| `src/encoding/keycode.rs` | 1 | 0 |
| **Total (12 files)** | **290** | **13** |

Application code: 11 files, 200 added, 13 removed (`date.rs` up to its test module is 112 lines: calendar
conversion, strict parsing, range-checked day arithmetic). Tests: 90 added. These are the `date.rs` test module
(89 lines, 4 unit tests, among them an exhaustive round trip over the whole date range) and one keycode
encoding case in `keycode.rs`. The base has 80 unit tests and the reference 85.

## Python

| File | Added | Removed |
|---|---|---|
| `toydb/sql/types/value.py` | 100 | 7 |
| `toydb/sql/parser/parser.py` | 12 | 1 |
| `toydb/sql/parser/ast.py` | 10 | 0 |
| `toydb/sql/types/expression.py` | 10 | 2 |
| `toydb/sql/execution/aggregator.py` | 9 | 1 |
| `toydb/sql/planner/plan.py` | 2 | 2 |
| `toydb/sql/planner/planner.py` | 2 | 0 |
| `toydb/sql/parser/lexer.py` | 1 | 0 |
| `toydb/sql/types/schema.py` | 1 | 1 |
| `tests/sql/types/test_value.py` | 2 | 1 |
| `tests/sql/parser/test_lexer.py` | 1 | 1 |
| **Total (11 files)** | **150** | **16** |

Application code only (`toydb/`): 9 files, 147 added, 14 removed (calendar code via `datetime.date` ordinals).
Tests: 2 files, 3 added, 2 removed. These are the two pinned enumerations SPEC.md permits to update: 66 → 67
keywords, and the data type list with the invalid tag 4 → 5.

## Grading (`tiers/t1/grade.py`)

| | visible | hidden | regression |
|---|---|---|---|
| Rust reference | 1/1 | 12/12 | 215/215 |
| Python reference | 1/1 | 12/12 | 247/247 |
| Rust base | 0/1 | 0/12 | 210/210 |
| Python base | 0/1 | 0/12 | 247/247 |

Each reference also passes the other reference's own task scripts (11 Rust scripts, 11 Python scripts).

# Tier 2

Patches: `t2-rust.patch`, `t2-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t2/`; base = `rust` / `python`, ref = `refs/date/rust` / `refs/date/python`; `-x task` excludes both task
script directories, `src/sql/testscripts/task` + `tests/scripts/task` resp. `tests/sql/testscripts/task` +
`tests/e2e/scripts/task`, and nothing else). Lines are raw diff `+`/`-` lines. The tier-1 patches applied without
fuzz (every file they touch is byte-identical in tiers 1 and 2), and their hunks are unchanged in the tier-2
patches. "Tier-1 file set" = the files the tier-1 patch touches.

## Rust

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `src/sql/types/date.rs` (new) | 201 | 0 | yes |
| `src/sql/types/value.rs` | 48 | 6 | yes |
| `src/sql/parser/parser.rs` | 12 | 2 | yes |
| `src/sql/execution/aggregator.rs` | 10 | 1 | yes |
| `src/sql/types/expression.rs` | 6 | 1 | yes |
| `src/sql/parser/ast.rs` | 4 | 0 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | yes |
| `src/sql/planner/plan.rs` | 2 | 2 | yes |
| `src/sql/planner/planner.rs` | 1 | 0 | yes |
| `src/sql/types/mod.rs` | 1 | 0 | yes |
| `src/sql/types/schema.rs` | 1 | 1 | yes |
| `src/encoding/keycode.rs` | 1 | 0 | yes |
| `docs/sql.md` | 26 | 5 | no (docs exist only at tier 2) |
| **Total (13 files)** | **316** | **18** | |

Outside the tier-1 file set: 1 file, 26 added / 5 removed, all documentation (`DATE` in the data type list and the
keyword list, a "Date literals" section, date ordering in the comparison operators, a "Date arithmetic" section,
SUM/AVG not accepting dates). Code: identical to tier 1 (200 / 13 application, 90 test). The derived serde carries
`Value::Date` and `DataType::Date` through every Raft command, Raft response, client response and stored schema.

## Python

| File | Added | Removed | In tier-1 file set |
|---|---|---|---|
| `toydb/sql/types/value.py` | 100 | 7 | yes |
| `toydb/sql/parser/parser.py` | 12 | 1 | yes |
| `toydb/sql/parser/ast.py` | 10 | 0 | yes |
| `toydb/sql/types/expression.py` | 10 | 2 | yes |
| `toydb/sql/execution/aggregator.py` | 9 | 1 | yes |
| `toydb/sql/planner/plan.py` | 2 | 2 | yes |
| `toydb/sql/planner/planner.py` | 2 | 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | yes |
| `toydb/sql/types/schema.py` | 1 | 1 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | yes |
| `tests/sql/types/test_value.py` | 50 | 32 | yes (tier 1 only updated `TestDataType`) |
| `tests/encoding/test_keycode.py` | 1 | 0 | no (exists at tier 1, untouched there) |
| **Total (12 files)** | **199** | **47** | |

Outside the tier-1 file set: 1 file, 1 added / 0 removed (the `value_date` keycode case, mirroring the one the
tier-1 Rust reference added to `keycode.rs`). Beyond the tier-1 diff, `test_value.py` gains 48 / 31 lines: five
dates in the `VALUES`/`FORMATS`/`COMPARISONS` tables (Display, Debug, bincode and keycode hex, ordering and equality
against every value, all produced by the Rust reference with a throw-away integration test that was removed
again), the sort/hash/datatype expectations, and the unknown-variant probe moved from `b"\x05"` (now `Date`) to
`b"\x06"`. Application code (`toydb/`): identical to tier 1 (147 / 14). The hand-written `Value` serde that tier 2
needs is in the tier-1 diff, because tier 1 already stores dates (rows, keys, schemas).

## Grading (`tiers/t2/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | regression |
|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 301/301 (203 golden + 98 unit) |
| Python reference | 13/13 | 3/3 | 325/325 (203 golden + 122 unit) |
| Rust base (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/3 | 296/296 |
| Python base (`cp -a` of `tiers/t2/python`) | 0/13 | 0/3 | 325/325 |
| Tier-1-only references (tier-1 patches applied to tier 2, nothing else), both languages | 13/13 | **3/3** | 301/301, 325/325 |

The Rust reference has 5 unit tests more than the base (the 4 `date.rs` tests and the keycode case).

# Tier 3

Patches: `t3-rust.patch`, `t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t3/`; base = `rust` / `python`, ref = `refs/date/rust` / `refs/date/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-2 patch applied
with offsets (Rust `sql/types/mod.rs` with fuzz 1) except two hunk groups per language, re-applied by hand with the
same content: the lexer keyword lists (`Date` now after the extension keyword `Csv`; Python keyword count 75 → 76)
and the schema display of defaults (the tier-3 base's `Display for Table` / `Table.__str__` delegate to the
`write_create_table` / `format` function shared with EXPORT AS SQL, so `display_sql` went into the closure they
pass, with the doc comment: 3 / 3 instead of 1 / 1). The patches reproduce the refs exactly from the base
(checked). "vs tier-2-only" is the diff from the tier-2 patch applied to the tier-3 base.

## Rust

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `src/sql/types/date.rs` (new) | 201 | 0 | 0 / 0 | yes |
| `src/sql/types/value.rs` | 48 | 6 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 12 | 2 | 0 / 0 | yes |
| `src/sql/execution/aggregator.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 6 | 1 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 4 | 0 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | 0 / 0 (re-applied after `Csv`) | yes |
| `src/sql/types/schema.rs` | 3 | 3 | 0 / 0 (re-applied to the `Display` closure + doc) | yes |
| `src/sql/planner/plan.rs` | 2 | 2 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 1 | 0 | 0 / 0 | yes |
| `src/sql/types/mod.rs` | 1 | 0 | 0 / 0 | yes |
| `src/encoding/keycode.rs` | 1 | 0 | 0 / 0 | yes |
| `docs/sql.md` | 26 | 5 | 0 / 0 | yes |
| `src/sql/execution/import.rs` | 14 | 1 | +14 / -1 (5 / 1 `parse_value` + `json_value` arms, `date` import, doc line; 9 test cases) | no |
| `src/sql/json.rs` | 5 | 2 | +5 / -2 (1 arm, 3 / 2 module doc; 1 test case) | no |
| `src/sql/execution/export.rs` | 4 | 0 | +4 / -0 (2 `sql_literal` arm + comment; 2 test cases) | no |
| `README.md` | 7 | 7 | +7 / -7 (JSON paragraph mentions dates, rewrapped) | no |
| **Total (17 files)** | **348** | **30** | **+30 / -10** | |

Application code (`src/` outside test modules): 14 files, 213 added / 18 removed (tier 2: 200 / 13; 2 / 2 of the
difference are the re-applied `schema.rs` doc comment, 11 / 3 the three extension files). Tests: 5 files, 102
added (tier 2: 90; tier 3 adds 12 test cases in 3 files). Docs: 33 / 12. Outside the tier-2 file set: 4 files, 30 added / 10 removed (11 / 3
application code, 12 tests, 7 / 7 README). All four tier-3 code sites are the four E0004 errors of the tier-2-only
build. Unit tests: 261 (base 244 + 5 tier-1 + 12 tier-3).

## Python

| File | Added | Removed | vs tier-2-only | In tier-2 file set |
|---|---|---|---|---|
| `toydb/sql/types/value.py` | 100 | 7 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 12 | 1 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 10 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 10 | 2 | 0 / 0 | yes |
| `toydb/sql/execution/aggregator.py` | 9 | 1 | 0 / 0 | yes |
| `toydb/sql/types/schema.py` | 3 | 3 | 0 / 0 (re-applied to `__str__` + docstring) | yes |
| `toydb/sql/planner/plan.py` | 2 | 2 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | 0 / 0 (re-applied after `Csv`) | yes |
| `tests/sql/types/test_value.py` | 50 | 32 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (75 → 76) | yes |
| `tests/encoding/test_keycode.py` | 1 | 0 | 0 / 0 | yes |
| `toydb/sql/types/formats.py` | 4 | 1 | +4 / -1 (`from_text` case, import) | no |
| `tests/sql/types/test_formats.py` | 8 | 0 | +8 / -0 | no |
| `tests/sql/execution/test_importer.py` | 4 | 0 | +4 / -0 | no |
| `README.md` | 2 | 1 | +2 / -1 | no |
| **Total (16 files)** | **219** | **51** | **+18 / -2** | |

Application code (`toydb/`): 10 files, 153 added / 17 removed (tier 2: 147 / 14; the 2 / 2 more in the tier-2 file
set are the re-applied `schema.py` docstring). Tests: 5 files, 64 added / 33 removed (tier 2: 52 / 33). Outside the
tier-2 file set: 4 files, 18 added / 2 removed (4 / 1 application code, 12 tests, 2 / 1 README). The one tier-3
code site is `from_text`; the other three Rust sites are covered by the base's generic fallbacks. The new test cases
are sub-tests of existing tests, so the unit test count stays 171.

## Grading (`tiers/t3/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (5 sql + 1 cluster) | regression |
|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 496/496 (235 golden + 261 unit) |
| Python reference | 13/13 | 3/3 | 6/6 | 406/406 (235 golden + 171 unit) |
| Rust tier-2-only | build fails (4 × E0004) | – | 0/6 | not run |
| Python tier-2-only | 13/13 | 3/3 | 0/6 (runtime error: `Panic: unknown datatype DATE` at the first IMPORT) | 406/406 |
| Rust base | – | – | 0/6 | 479/479 |
| Python base | – | – | 0/6 | 406/406 |

# Tier 4

Patches: `t4-rust.patch`, `t4-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t4/`; base = `rust` / `python`, ref = `refs/date/rust` / `refs/date/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The tier-3 patch applied
with offsets (Rust `parser.rs` `parse_datatype` with fuzz 2) except for hunks re-placed by hand with unchanged
content: Rust: the 3 lexer hunks (`Date` between `Csv` and tier 4's `Deallocate`), the `json.rs` module-doc hunk
(re-wrapped by tier 4), the README hunk; Python: the lexer hunk, the keyword count (87 → 88), the README hunk (the
tier-4 READMEs share one extension text, so the date sentence is now the same in both: 4 / 3 each), and the column
type hunk of `parser.py`, which went into tier 4's `parse_datatype` (shared with PREPARE). The patches reproduce
the refs exactly from the base (checked). "vs tier-3-only" is the diff from the adapted tier-3 patch applied to the
tier-4 base.

## Rust

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `src/sql/types/date.rs` (new) | 201 | 0 | 0 / 0 | yes |
| `src/sql/types/value.rs` | 48 | 6 | 0 / 0 | yes |
| `src/sql/parser/parser.rs` | 12 | 2 | 0 / 0 | yes |
| `src/sql/execution/aggregator.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 6 | 1 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 4 | 0 | 0 / 0 | yes |
| `src/sql/parser/lexer.rs` | 3 | 0 | 0 / 0 (re-placed before `Deallocate`) | yes |
| `src/sql/types/schema.rs` | 3 | 3 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 2 | 2 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 1 | 0 | 0 / 0 | yes |
| `src/sql/types/mod.rs` | 1 | 0 | 0 / 0 | yes |
| `src/encoding/keycode.rs` | 1 | 0 | 0 / 0 | yes |
| `src/sql/execution/import.rs` | 14 | 1 | 0 / 0 | yes |
| `src/sql/json.rs` | 5 | 2 | 0 / 0 (doc re-placed) | yes |
| `src/sql/execution/export.rs` | 4 | 0 | 0 / 0 | yes |
| `docs/sql.md` | 26 | 5 | 0 / 0 | yes |
| `README.md` | 4 | 3 | 0 / 0 (re-placed in the merged text) | yes |
| `src/sql/planner/describe.rs` | 37 | 0 | +37 / -0 (1 arm + 24 `date_datatype` with doc and comment; 12 test cases) | no |
| `src/sql/execution/lint.rs` | 7 | 0 | +7 / -0 (1 `literal_datatype` arm; 1 test case) | no |
| `src/sql/parser/format.rs` | 4 | 0 | +4 / -0 (1 `literal` arm + comment; 2 test cases) | no |
| `src/sql/execution/prepared.rs` | 3 | 0 | +3 / -0 (1 `literal` arm; 1 test case) | no |
| **Total (21 files)** | **396** | **26** | **+51 / -0** | |

Application code (`src/` outside test modules): 18 files, 242 added / 18 removed (tier 3: 213 / 18). Tests: 9
files, 124 added (tier 3: 102; tier 4 adds 16 test cases, 22 lines, in 4 files). Docs: 30 / 8 (tier 3: 33 / 12; the
README hunk is shorter in the merged tier-4 text). Outside the tier-3 file set: 4 files, 29 added application lines
and 22 test lines. Three of the four tier-4 files are the sites of the three E0004 errors of the tier-3-only build
(each a one-line arm); `describe.rs`, 25 of the 29 application lines, is the change no error points to. Unit tests:
563 (base 530 + 5 tier-1 + 12 tier-3 + 16 tier-4).

## Python

| File | Added | Removed | vs tier-3-only | In tier-3 file set |
|---|---|---|---|---|
| `toydb/sql/types/value.py` | 100 | 7 | 0 / 0 | yes |
| `toydb/sql/parser/parser.py` | 12 | 1 | 0 / 0 (type hunk re-placed into `parse_datatype`) | yes |
| `toydb/sql/parser/ast.py` | 10 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 10 | 2 | 0 / 0 | yes |
| `toydb/sql/execution/aggregator.py` | 9 | 1 | 0 / 0 | yes |
| `toydb/sql/types/formats.py` | 4 | 1 | 0 / 0 | yes |
| `toydb/sql/types/schema.py` | 3 | 3 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 2 | 2 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 1 | 0 | 0 / 0 (re-placed before `Deallocate`) | yes |
| `tests/sql/types/test_value.py` | 50 | 32 | 0 / 0 | yes |
| `tests/sql/types/test_formats.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_importer.py` | 4 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (87 → 88) | yes |
| `tests/encoding/test_keycode.py` | 1 | 0 | 0 / 0 | yes |
| `README.md` | 4 | 3 | 0 / 0 (re-placed in the merged text) | yes |
| `toydb/sql/planner/describe.py` | 32 | 0 | +32 / -0 (1 case + `date_type`) | no |
| `toydb/sql/parser/format.py` | 2 | 0 | +2 / -0 (`format_literal` case) | no |
| `toydb/sql/execution/prepared.py` | 2 | 0 | +2 / -0 (`literal` case) | no |
| `tests/sql/planner/test_describe.py` | 15 | 0 | +15 / -0 | no |
| `tests/sql/execution/test_lint.py` | 13 | 0 | +13 / -0 | no |
| `tests/sql/execution/test_prepared.py` | 8 | 0 | +8 / -0 | no |
| `tests/sql/parser/test_format.py` | 2 | 0 | +2 / -0 | no |
| **Total (23 files)** | **295** | **53** | **+74 / -0** | |

Application code (`toydb/`): 13 files, 189 added / 17 removed (tier 3: 153 / 17). Tests: 9 files, 102 added / 33
removed (tier 3: 64 / 33). README: 4 / 3 (tier 3: 2 / 1). Outside the tier-3 file set: 7 files, 36 added
application lines and 38 test lines. Lint needs no change in Python (its literal type comes from the planner's
constant, a core site). Unit tests: 272 (base 271 + `test_type_mismatch_dates`; the other new cases are sub-tests).

## Grading (`tiers/t4/grade.py`)

| | tier-1 visible + hidden (sql) | hidden_t2 (cluster) | hidden_t3 (5 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | regression |
|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 7/7 | 843/843 |
| Python reference | 13/13 | 3/3 | 6/6 | 7/7 | 552/552 |
| Rust tier-3-only | build fails (3 × E0004 in `format.rs`, `lint.rs`, `prepared.rs`) | | | 0/7 | – |
| Python tier-3-only | 13/13 | 3/3 | 6/6 | 0/7 (6 runtime error, 1 silently wrong output) | 551/551 |
| Rust base | – | – | – | 0/7 | 810/810 |
| Python base | – | – | – | 0/7 | 551/551 |

# Tier 5

Patches: `t5-rust.patch`, `t5-python.patch` (`diff -ruN -x target -x __pycache__ -x task <base> <ref>`, run in
`tiers/t5/`; base = `rust` / `python`, ref = `refs/date/rust` / `refs/date/python`; `-x task` excludes both task
script directories of each workspace and nothing else). Lines are raw diff `+`/`-` lines. The patches reproduce the
refs exactly from the base (checked: applied with `patch -p1` to fresh copies of the base, `diff -r` against the refs
is empty). The tier-4 patch applied with offsets and fuzz except the hunks re-placed by hand in `NOTES_t5.md`, step 1
(notably the DATE type keyword, which moved into tier 5's `Keyword::datatype()` in both languages); "vs tier-4-only"
is the diff from that adapted tier-4 patch applied to the tier-5 base.

## Rust

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `README.md` | 4 | 3 | 0 / 0 | yes |
| `docs/sql.md` | 26 | 5 | 0 / 0 | yes |
| `src/encoding/keycode.rs` | 1 | 0 | 0 / 0 | yes |
| `src/sql/execution/aggregator.rs` | 10 | 1 | 0 / 0 | yes |
| `src/sql/execution/export.rs` | 4 | 0 | 0 / 0 | yes |
| `src/sql/execution/import.rs` | 14 | 1 | 0 / 0 (doc hunk re-placed) | yes |
| `src/sql/execution/lint.rs` | 7 | 0 | 0 / 0 | yes |
| `src/sql/execution/prepared.rs` | 3 | 0 | 0 / 0 | yes |
| `src/sql/json.rs` | 5 | 2 | 0 / 0 | yes |
| `src/sql/parser/ast.rs` | 4 | 0 | 0 / 0 | yes |
| `src/sql/parser/format.rs` | 4 | 0 | 0 / 0 (test hunk re-placed) | yes |
| `src/sql/parser/lexer.rs` | 6 | 1 | +2 / -1 (`Keyword::ALL`: `Date`, `[Keyword; 106]` → `107`) | yes |
| `src/sql/parser/parser.rs` | 11 | 2 | 0 / 0 (the type arm moved to `lexer.rs`) | yes |
| `src/sql/planner/describe.rs` | 37 | 0 | 0 / 0 | yes |
| `src/sql/planner/plan.rs` | 2 | 2 | 0 / 0 | yes |
| `src/sql/planner/planner.rs` | 1 | 0 | 0 / 0 | yes |
| `src/sql/types/date.rs` | 201 | 0 | 0 / 0 | yes |
| `src/sql/types/expression.rs` | 6 | 1 | 0 / 0 | yes |
| `src/sql/types/mod.rs` | 1 | 0 | 0 / 0 (re-placed) | yes |
| `src/sql/types/schema.rs` | 3 | 3 | 0 / 0 | yes |
| `src/sql/types/value.rs` | 50 | 7 | +2 / -1 (`DataType::ALL`: 4 → 5) | yes |
| `src/pgwire/types.rs` | 6 | 1 | +6 / -1 (`of_datatype`, `encode_text`, `encode_binary`; 3 test lines) | no |
| `src/pgwire/connection.rs` | 4 | 1 | +4 / -1 (`read_field` arm, the `parse_value` import; 2 test cases) | no |
| `src/backup/format.rs` | 15 | 2 | +15 / -2 (`type_tag`, `tag_type`, `write_value`, `read_value`, import: 11; tests 4 / 2) | no |
| `src/sql/execution/system.rs` | 2 | 0 | +2 / -0 (a `keyword_category` case, the `toydb_types` row of `language`) | no |
| `src/sql/testscripts/ext5/sys_language` | 4 | 1 | +4 / -1 | no |
| `src/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (28 files)** | **433** | **35** | **+37 / -9** | |

Application code (`src/` outside test modules): the tier-5 part is 20 added / 4 removed in 5 files (`backup/format.rs`
11, `pgwire/types.rs` 3 / 1, `pgwire/connection.rs` 2 / 1, `lexer.rs` 2 / 1, `value.rs` 2 / 1); 15 of the 20 are the
arms of the seven E0004 errors of the tier-4-only build (with `read_value`'s import), the other 5 (`tag_type` and the
two `ALL` arrays, with the array lengths) are the changes no error points to. Tests: 11 added / 2 removed in tier-5 files (6 new unit tests; the
backup unit test's "unknown type tag" probe 5 → 6 and the `language` test's types are existing expectations that
SPEC_t5.md allows to change). Golden: the 3 existing tier-5 scripts whose pinned keyword/type sets change (6 / 3
lines, byte-identical in both workspaces). Docs: unchanged from tier 4. Unit tests: 874 (835 + 33 tier-1..4 + 6).

## Python

| File | Added | Removed | vs tier-4-only | In tier-4 file set |
|---|---|---|---|---|
| `README.md` | 4 | 3 | 0 / 0 | yes |
| `toydb/sql/execution/aggregator.py` | 9 | 1 | 0 / 0 | yes |
| `toydb/sql/execution/prepared.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/ast.py` | 10 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/format.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/parser/lexer.py` | 3 | 0 | 0 / 0 (the type case is now in `Keyword.datatype()`) | yes |
| `toydb/sql/parser/parser.py` | 10 | 1 | 0 / 0 (import re-placed; type case moved) | yes |
| `toydb/sql/planner/describe.py` | 32 | 0 | 0 / 0 | yes |
| `toydb/sql/planner/plan.py` | 2 | 2 | 0 / 0 | yes |
| `toydb/sql/planner/planner.py` | 2 | 0 | 0 / 0 | yes |
| `toydb/sql/types/expression.py` | 10 | 2 | 0 / 0 | yes |
| `toydb/sql/types/formats.py` | 4 | 1 | 0 / 0 | yes |
| `toydb/sql/types/schema.py` | 3 | 3 | 0 / 0 | yes |
| `toydb/sql/types/value.py` | 100 | 7 | 0 / 0 | yes |
| `toydb/backup/format.py` | 8 | 0 | +8 / -0 (`TYPE_TAGS`, encoder and decoder cases, import) | no |
| `tests/encoding/test_keycode.py` | 1 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_importer.py` | 4 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_lint.py` | 13 | 0 | 0 / 0 | yes |
| `tests/sql/execution/test_prepared.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_format.py` | 2 | 0 | 0 / 0 | yes |
| `tests/sql/parser/test_lexer.py` | 1 | 1 | 0 / 0 (106 → 107) | yes |
| `tests/sql/planner/test_describe.py` | 15 | 0 | 0 / 0 | yes |
| `tests/sql/types/test_formats.py` | 8 | 0 | 0 / 0 | yes |
| `tests/sql/types/test_value.py` | 50 | 32 | 0 / 0 | yes |
| `tests/backup/test_format.py` | 2 | 1 | +2 / -1 | no |
| `tests/pgwire/test_types.py` | 2 | 0 | +2 / -0 | no |
| `tests/pgwire/test_connection.py` | 1 | 0 | +1 / -0 | no |
| `tests/sql/execution/test_system.py` | 1 | 0 | +1 / -0 | no |
| `tests/sql/testscripts/ext5/sys_language` | 4 | 1 | +4 / -1 | no |
| `tests/sql/testscripts/ext5/sys_queries` | 1 | 1 | +1 / -1 | no |
| `tests/e2e/scripts/ext5/sys_cluster` | 1 | 1 | +1 / -1 | no |
| **Total (31 files)** | **315** | **57** | **+20 / -4** | |

Application code (`toydb/`): the tier-5 part is 8 / 0 in `backup/format.py`; pgwire, the keyword list and the type
list need no change (dynamic fallbacks and enum iteration). Tests: 6 / 1 in 4 tier-5 test files (sub-tests; unit
test count 470 = 469 + tier 4's `test_type_mismatch_dates`). Golden: the same 3 scripts (6 / 3).

## Grading (`tiers/t5/grade.py`)

| | tier-1 visible + hidden (13 sql) | hidden_t2 (3 cluster) | hidden_t3 (5 sql + 1 cluster) | hidden_t4 (6 sql + 1 cluster) | hidden_t5 (16 sql + 1 cluster) | regression |
|---|---|---|---|---|---|---|
| Rust reference | 13/13 | 3/3 | 6/6 | 7/7 | 17/17 | 1220/1220 |
| Python reference | 13/13 | 3/3 | 6/6 | 7/7 | 17/17 | 816/816 |
| Rust tier-4-only | build fails (7 × E0004 in `pgwire/types.rs`, `pgwire/connection.rs`, `backup/format.rs`) | | | | 0/17 | – |
| Python tier-4-only | 13/13 | 3/3 | 6/6 | 7/7 | 10/17 (5 runtime error, 2 reader error) | 809/816 (existing unit `test_datatypes`, `test_types`; golden `ext5/sys_language`, `sys_queries`, `sys_cluster` + their 2 aggregate unit tests) |
| Rust tier-4-only + the 7 forced arms (compile fix only) | 13/13 | 3/3 | 6/6 | 7/7 | 11/17 (B3, S1, S4 silent) | 1218/1218 |
| Rust base | – | – | – | – | 0/17 | 1181/1181 |
| Python base | – | – | – | – | 0/17 | 815/815 |
