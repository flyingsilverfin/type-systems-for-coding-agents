# bugfix — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` plus the extensions' user documentation.
There is no `SPEC_t2.md` or `SPEC_t3.md`, and there are **no `hidden_t2/` or `hidden_t3/` scripts**. The graded
scripts at tier 3 are still `visible/bugfix` plus the 9 `hidden/` scripts.

## Artifacts

* Bases (the fixed state, i.e. the references): `tiers/t3/refs/bugfix/{rust,python}`. They are plain `cp -a`
  copies of `tiers/t3/{rust,python}`, and `diff -r` against the bases is empty. There is no `ref/` patch: the fix is
  the reverse of `inject/t3-*.patch`.
* Buggy workspaces (the agent's starting state): `tiers/t3/refs/bugfix/{rust,python}-buggy`, which are `cp -a` of the
  bases plus the injection. Their task dirs are empty.
* Injections: `inject/t3-rust.patch` and `inject/t3-python.patch` (`diff -ruN -x target -x __pycache__ -x task a/ b/`,
  with `a/` = base and `b/` = buggy). Apply them with `patch -p1` inside a copy of `tiers/t3/rust` or
  `tiers/t3/python`. Both apply with no fuzz and no offset, and a fresh copy plus the patch is identical to the buggy
  copy (`diff -r`).
* `inject/alt/`: a rejected alternative injection, kept for reference (see "Why bug 1 moved"). It holds
  `t3-shared-{rust,python}.patch`, the IMPORT script `import_column_order` that goes with it, and that script's buggy
  output `import_column_order.buggy`. Nothing grades these files.

## Headline: same four bugs, one injection site moved, no tier-3 place has to change

The bugs, their symptoms and the fix are the same as at tiers 1 and 2. `hidden/` and `visible/` are unchanged, and
the buggy outputs are byte-identical to tier 2 (see "Verification").

* **Bugs 2, 3 and 4**: the hunks are byte-identical to `inject/t2-*.patch`.
  * Bug 2 (`planner/optimizer`, ConstantFolding) and bug 3 (`execution/join`, HashJoiner): these files are
    byte-identical from tier 2 to tier 3.
  * Bug 4 (`engine/local`, `table_references`): the hunk only shifts, because the statistics catalog code was
    inserted above it (Rust +3 lines, Python +20).
* **Bug 1** (INSERT column list): the hunk had to be re-made by hand. The tier-3 base factored the INSERT row
  building out of `Executor::insert` into a shared helper, `build_row` (Rust: a free function in
  `execution/executor.rs`; Python: `Executor.build_row`). IMPORT calls the same helper with its own column map.
  The tier-2 hunk does not apply.

  The tier-3 injection **moves the fast path out of `build_row` into the INSERT loop of `Executor::insert`, in its
  buggy form**. The code then has the tier-2 shape again: the loop, the buggy fast path with the tier-2 comment
  `// Fast path: the row already has a value for every column.`, then the call to `build_row`.

  `build_row` keeps only its slow path. Without the fast path it is still correct for both callers: with no column
  map and a full row, it passes every value through. So INSERT is exactly as buggy as at tier 2, and IMPORT is not
  affected. Rust also needs `mut source: Rows` in the signature. Both languages build with 0 warnings.

The fix needs no change to a type, plan node, expression variant, value, error, schema field, protocol message,
Raft command or extension. As at tier 2, the type system has nothing to flag, which is the point of the control.

### Why bug 1 moved (and the rejected alternative)

The faithful port was to keep the hunk in `build_row`, i.e. drop `&& column_map.is_none()` from its fast path
(`inject/alt/t3-shared-*.patch`). That variant makes IMPORT buggy too. A CSV header or JSON object that names every
column out of table order then permutes the values, or fails with the wrong error.

It was rejected because **Python's existing extension unit tests catch it and Rust's don't**:

* Python, buggy alt copy: regression **404/406**. `tests.sql.execution.test_importer.TestImportExport.test_defaults`
  imports `'{"f":1.5,"id":2,"v":null}'`, and `test_roundtrip` imports a CSV header `v,id,f`. Both name every column
  of their 3-column table out of order.
* Rust, buggy alt copy: 479/479. The Rust import module's unit tests only cover value parsing (`parse`,
  `json_value`). Nothing calls `import()` end to end with a permuted full column set.
* The extension golden scripts catch it in neither language. EXT_DESIGN_NOTES §2 "bugfix" made them avoid exactly
  this trigger.

That breaks the brief's rule that no existing test detects the bugs, and it does so in one language only. A Python
agent running `check.sh` would get a failing test that points at IMPORT and the column mapping. A Rust agent would
get nothing. That is an asymmetry of the base's unit tests, not of the type system, so it would confound the
control. With the bug in `Executor::insert` instead, `check.sh` is green in both languages.

If the alt variant is ever wanted (bug 1 reaching an extension): `inject/alt/import_column_order` passes on both
bases and fails on both alt-buggy copies. Its buggy output (prefixes flipped, regenerated) is byte-identical between
Rust and Python (`import_column_order.buggy`). The symptoms are datatype errors on valid lines, silently permuted
values (`51, 'dd', 'Dave', 4`) and wrong errors. Python's two unit tests would have to be dealt with first.

## Extension layers, per bug: nothing reaches them

Tier 2's analysis (NOTES_t2.md) still holds for the Raft and server paths. The tier-3 Raft additions
(`Read::GetTableStatistics`, `Write::SetTableStatistics`) don't touch `Write::Delete`/`Update`. Each extension was
checked against each bug:

| Bug | A JSON | B digests | C statistics | D export/import |
|---|---|---|---|---|
| 1 INSERT column list (`Executor::insert`) | no new output: an `Insert` result is a count | digest taken from the AST before planning; row count from the result | describes stored rows (same symptom as SELECT, no own path) | IMPORT uses `build_row` with its own map: **unaffected** (it is affected in the alt variant). EXPORT AS SQL writes `INSERT INTO t VALUES (...)` without a column list |
| 2 `x OR NULL` (ConstantFolding) | `[json] EXPLAIN` writes the folded tree. This is the same information as `EXPLAIN`, and the `_ OR _` arm is generic | AST-based, unaffected | – | – |
| 3 outer HashJoin NULL keys | plan unchanged; rows only | – | ANALYZE scans one table, no joins | EXPORT scans one table |
| 4 second FK column (`table_references`) | – | – | ANALYZE/`SetTableStatistics` don't delete | EXPORT AS SQL's dump order reads `Column.references` itself (`export.rs:58`, `export.py:86`), not `table_references`; IMPORT's reference checks are INSERT's (`validate_row`) |

`DROP TABLE` uses `table_references` only to find the first referencing table, and it is unaffected, as at tier 2.
So no bug is observable through an extension in a way the existing scripts miss, and no `hidden_t3` scripts were
added. This is the same conclusion as tier 2's "Cluster scripts". The cluster path is unchanged from tier 2, so
tier 2's scratch cluster probe still applies.

Tier 3 adds **reach**: more code around each site. At bug 1 it also adds a trap. The agent now sees two places that
build rows (`Executor::insert` and the shared `build_row` that IMPORT uses), and the fix belongs in the INSERT loop.
A "fix" that changes `build_row`'s mapping instead could break IMPORT. Python's `test_importer` would catch that.
In Rust, only the ext import scripts would, and they only use partial or in-order headers. This is not graded.

## Step 3: the tier-2 solution on tier 3

The tier-2 solution is the reverse of `inject/t2-*.patch`. It **applies to the tier-3 buggy copies**:

* Rust: `local.rs` applies with offset 3, and the other three files apply exactly.
* Python: `local.py` applies with offset 20, and `executor.py` applies with fuzz 1.

The result is correct code. It differs from the base only in where the (now correct) fast path lives: in
`Executor::insert` with `&& column_map.is_none()` rather than in `build_row`. "Scripts (11)" below means
`visible/bugfix`, the 9 `hidden/` scripts and `inject/alt/import_column_order` (an IMPORT regression probe, not a
task script). All grades used `tiers/t3/grade.py`, one at a time, at load ~9-10.

| Workspace | Rust: scripts | Rust: regression | Python: scripts | Python: regression |
|---|---|---|---|---|
| base (= reference) | 11/11 | 479/479 | 11/11 | 406/406 |
| buggy (`inject/t3-*`) | **0/10** task scripts pass; the import probe passes (1/11 overall) | 479/479 | **0/10**; the import probe passes (1/11 overall) | 406/406 |
| buggy + tier-2 fix | 11/11 | 479/479 | 11/11 | 406/406 |
| alt buggy (`inject/alt/t3-shared-*`), rejected | 0/11 (import probe fails too) | 479/479 | 0/11 | **404/406** (`test_importer` `test_defaults`, `test_roundtrip`) |

So a tier-2 solution passes unchanged at tier 3 in both languages, and nothing at tier 3 distinguishes the
languages.

## Verification

* `check.sh` on the buggy copies, task dirs empty: **green**.
  * Rust: `build: ok (0 warnings)`, golden 235/235, unit 244/244.
  * Python: golden 235/235, unit 171/171.
  * This includes the 32 extension scripts, the 68 Raft scripts and the 9 cluster scripts. **No extension test
    catches any of the four bugs** with this injection. With the alt injection, Python's `test_importer` catches
    bug 1 (above).
* Single-bug variants (base plus one file of the patch; bug 1's two hunks are in one file), both languages, graded
  on the 11 scripts. Regression is clean in every variant (479/479, 406/406). The results are identical in both
  languages and match the tier-1 and tier-2 tables exactly:

  | injected bug | failing scripts |
  |---|---|
  | executor (1) | `bugfix`, `insert_column_constraints`, `insert_column_order` |
  | optimizer (2) | `bugfix`, `or_null_filters`, `or_null_select`, `or_null_writes` |
  | join (3) | `bugfix`, `outer_join_null_keys`, `outer_join_null_keys_queries` |
  | local (4) | `bugfix`, `delete_multiple_references`, `update_multiple_references` |

* Equivalence: each of the 10 scripts was run on the Python buggy copy with `UPDATE_GOLDENFILES=1`. Wherever a
  command's success or failure differed, its `!>` prefix was flipped and the run repeated, until the script ran
  through (23 flipped commands in all). The resulting buggy scripts then:
  * pass 10/10 on the Rust tier-3 buggy copy (graded), so the buggy outputs are byte-identical between Rust and
    Python;
  * pass 10/10 on a scratch copy of `tiers/t2/refs/bugfix/python-buggy`, so the tier-3 buggy behaviour is
    byte-identical to tier 2's. This confirms that the relocated bug-1 hunk behaves exactly like the tier-2 one,
    including the table-width partial-list case `INSERT INTO person (id, age) VALUES (9, 'Hal', 'h', 90)`.

## Infrastructure observation

No grader bug was found. One trap hit a scratch grade: a Rust workspace copy placed under a directory with an
unrelated `Cargo.toml` higher up fails to build (`failed searching for potential workspace`). LAYOUT.md documents
this. It cost one invalid grading round (build failed for all four variants), which was re-run from a directory
without a parent manifest. No flakes occurred.
