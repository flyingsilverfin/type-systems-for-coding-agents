# release — amendments from reference reconciliation

Made while reconciling the two independent tier-1 reference solutions (`tiers/t1/refs/release/{rust,python}`)
against SPEC.md and the hidden scripts.

## Findings

* Before any change both references passed visible 1/1 and hidden 12/12 with a clean regression suite (Rust
  210/210, Python 247/247 with the pinned AST-dump and expression-encoding expectations that SPEC.md allows to
  update).
* Cross-run of each reference's own task scripts: the 7 Python scripts passed on the Rust reference. The Python
  reference passed 6 of the 7 Rust scripts. It failed one command of `insert_select`, which exposed the ambiguity
  in SPEC change 1.
* A differential probe of about 420 statements over all six items was generated on the Python reference and
  replayed on the Rust reference. It covered NOT LIKE precedence and `NOT` positions, DEFAULT ... NOT LIKE with
  every column constraint, every function type error and Unicode edge cases, folding and plan display, BOOL_*
  error order and placement errors, dedupe of NULL/NaN/±0.0/case and the 9-vs-10 display limit, lookups through
  joins, CREATE TABLE IF NOT EXISTS errors, syntax, read-only and `AS OF` transactions and conflicts, and
  INSERT ... SELECT validation, references, syntax, sessions and read-only transactions. After the fix below its
  output is byte-identical, except for one display difference that comes from the base port, not from the task
  (see "Base port difference").
* Base workspaces: 0/12 hidden and 0/1 visible in both languages. Every hidden script uses its item's new syntax
  or behaviour in a command whose base output differs.

## SPEC changes

1. **INSERT ... SELECT: errors of the SELECT take precedence over the checks of the rows it returns** (new
   sentences after the self-insert example in section 6, with an example).
   * Ambiguity: `INSERT INTO dst SELECT id, name, score, 1 / (id - 2) FROM src` on a 3-column `dst`. The first
     row has 4 values and the second row divides by zero. The Rust reference reported `can't divide by zero`: it
     collects the SELECT's rows completely and only then runs the base `insert` with its per-row count checks.
     The Python reference reported `too many values for table dst`: it fed the SELECT's row iterator straight
     into the base `insert`, which checks each row's count as it pulls the row. The SPEC said both "the SELECT is
     evaluated completely ... and only then are the rows inserted" and "the number of values is checked for each
     returned row, as for VALUES rows", without saying which error wins.
   * Resolution: the SELECT's error. Reasons:
     (a) It is the literal reading of "evaluated completely ... only then are the rows inserted". Handling a row
     like a VALUES row (count check, column mapping, defaults, validation) is part of inserting it.
     (b) It gives one error order for every row check. Datatype, NULL, key and reference errors already come
     after the whole SELECT in both references, because the base validates rows only in `txn.insert`, after all
     source rows are collected. Only the count checks depended on the design.
     (c) It matches "Errors in the SELECT are those of the SELECT on its own". `INSERT ... VALUES` is unchanged,
     because its rows are still evaluated and checked one by one as in the base.
   * Python reference changed to match (`executor.py`: a non-VALUES insert source is materialized before
     `insert()`, mirroring the Rust reference). Rust reference unchanged.

2. **CREATE TABLE IF NOT EXISTS in a read-only transaction** (one sentence added to the "Transactions" bullet of
   section 5).
   * Not an ambiguity strictly speaking. The general rule ("reports exactly the error that the same statement
     without IF NOT EXISTS reports today, except that `table <name> already exists` is replaced by success")
     already decides the case, but a reader can easily miss it. Today `CREATE TABLE t` in `BEGIN READ ONLY`
     reports `table t already exists` for a visible table, because the catalog checks for the table before it
     writes, and `read-only transaction` for a missing one. So IF NOT EXISTS succeeds for a visible table and
     fails with `Error: read-only transaction` for a missing one. Both references already behave this way. An
     implementation that rejected the statement up front in read-only transactions, or that wrote before
     checking, would differ.

No requirement was removed or relaxed; everything in BRIEFS.md is still covered.

## Hidden script changes

* `hidden/insert_select_errors`: new block after the "Errors in the SELECT" block (SPEC change 1). Four
  statements whose SELECT fails in its second row, while the first row would fail with too many values, a column
  and value count mismatch, a NULL name or an existing primary key. All four give `can't divide by zero`. A final
  `SELECT * FROM dst` shows that nothing was inserted. The first two commands fail on the original Python
  reference.
* `hidden/create_if_not_exists_txn`: new final block (SPEC change 2). `BEGIN READ ONLY`, then
  `CREATE TABLE IF NOT EXISTS u` (exists) → ok, `CREATE TABLE u` → `table u already exists`,
  `CREATE TABLE IF NOT EXISTS ro` (missing) → `read-only transaction`, `COMMIT`.

The hidden set stays at 12 scripts. The visible script is unchanged.

## Base port difference (no change; avoid in scripts)

String values are displayed with `str::escape_debug` in Rust and with `toydb.fmt.escape_debug` in Python. With
the workspace's pinned toolchain (Rust 1.96), Rust escapes a grapheme-extending character (a combining mark,
Unicode category Mn/Me and the other Grapheme_Extend characters) only at the start of the string. The Python port
escapes every one, as Rust's `{:?}` does. So `SELECT 'e\u{301}'` (written with a literal combining acute) shows
`'é'` in the Rust base and `'e\u{301}'` in the Python base. This was verified on both unmodified bases with a
one-line script. It predates this task, but `UPPER`/`LOWER` make it easier to reach: `LOWER('İ')` = `'i'` +
U+0307 and `UPPER('ΐ')` = `'Ι'` + U+0308 + U+0301 display differently in the two languages, although both
references compute the same strings (same `LENGTH`). No hidden or visible script displays a string with a
non-initial combining mark. Future scripts must avoid that too, or show only `LENGTH(...)` or comparisons of such
results. NOTES.md lists this under "Base behaviours deliberately avoided".
