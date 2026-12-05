# date — amendments from reference reconciliation

Made while reconciling the two independent tier-1 reference solutions (`tiers/t1/refs/date/{rust,python}`)
against SPEC.md and the hidden scripts.

## Findings

* Before any change both references passed visible 1/1 and hidden 12/12 with a clean regression suite (Rust
  215/215 = 130 golden + 85 unit, i.e. the base's 80 plus the reference's own 5; Python 247/247 after the two
  pinned-enumeration unit tests SPEC.md allows to update). Reading both diffs against SPEC.md found no deviation,
  so no reference was changed.
* Cross-run of each reference's own task scripts: the 11 Rust scripts pass on the Python reference and the 11
  Python scripts pass on the Rust reference (byte-identical output).
* A further differential probe of about 75 statements (unusual literal strings, tokens after `DATE`, `DATE` in
  identifier positions, error precedence, logical/LIKE/float/NaN/huge-integer operands, lookups of NULL / OR /
  IS NULL / other types, hash vs nested-loop joins, folding in HAVING/ORDER BY/aggregates/UPDATE, SUM/AVG edge
  cases, key-changing updates, EXPLAIN) gave byte-identical output on both references. No behavioural
  difference was found. It did show two kinds of behaviour that the SPEC was silent or unclear about and no
  hidden script tested. Both are resolved below and promoted into existing hidden scripts.

## SPEC changes

1. **Lookups find values, they don't compare them** (the "One existing behaviour carries over" paragraph in
   "Comparisons" became a list of three cases).
   * Ambiguity: the SPEC said that a mixed-type comparison is an error, that `IS NAN` on a date fails with
     `IS NAN can't be used with DATE`, and (as the one exception) that a key/index lookup with a constant of
     another type finds nothing. Two more cases of the same existing optimizer behaviour reach dates but were not
     mentioned:
     * `d IS NAN` on a DATE primary key or indexed DATE column becomes `KeyLookup: t (NaN)` /
       `IndexLookup: t.d (NaN)` and returns no rows without an error;
     * an equality join of a DATE column with a column of another type (`ON ev.id = hol.d`) becomes a hash join
       and returns no rows, whereas the same mismatch in a nested-loop join condition fails with `can't compare`.

     Both happen in the base with STRING columns (verified on the base: `s IS NAN` on an indexed STRING column
     → `IndexLookup: a.s (NaN)`, no rows; `a.n = b.s` → HashJoin, no rows). A reader of the old text could expect
     an error in both cases.
   * Resolution: the existing behaviour (no rows, no error). This is what both references do. It follows from
     "the optimizer treats dates like the values of any other type; nothing ... is optimized differently". Adding
     a type check to lookups or hash joins would change the existing types too.

2. **Error precedence and the shown string** (new bullet after "Both errors are reported like syntax errors").
   * Ambiguity: NOTES.md listed "the precedence between an invalid literal and a later syntax error" as
     unspecified. "Reported like syntax errors, when the statement is parsed" admits a validation pass after
     parsing, which would report `unexpected end of input` for `SELECT DATE '2024-13-01' +`. It was also not
     said whether `<string>` is escaped (`'it''s'`).
   * Resolution: the literal is checked when the parser reads it, so the first error from the left is reported
     (`SELECT DATE '2024-13-01' +` → `invalid date '2024-13-01'`; `SELECT FROM DATE '2024-13-01'` → the existing
     `expected expression atom, found FROM`), and the string is shown as its raw content (`invalid date 'it's'`).
     This is the natural reading of "like syntax errors" and of "the content of the string literal", and both
     references do it.

No requirement was removed or relaxed. Everything in BRIEFS.md is still covered.

## Hidden script changes

No expected output in the original hidden scripts or the visible script was wrong, and none was changed. Added
commands, for the SPEC changes above:

* `hidden/primary_key` (20 → 22 commands): `WHERE d = 20240115` and `WHERE d IS NAN` on the DATE primary key
  return no rows (next to the existing string-key lookup). SPEC change 1.
* `hidden/index_unique` (18 → 20): `WHERE d = '2024-01-01'` on the indexed column and `WHERE u IS NAN` on the
  unique column return no rows. SPEC change 1.
* `hidden/joins_references` (20 → 21): `ev JOIN hol ON ev.id = hol.d` (INT = DATE, hash join) returns no rows,
  right after the existing nested-loop `can't compare`. SPEC change 1.
* `hidden/literal_syntax` (20 → 24): `DATE 'it''s'` → `invalid date 'it's'`; `SELECT DATE '2024-13-01' +`,
  `SELECT DATE '2024-13-01', DATE 'today'`, `SELECT FROM DATE '2024-13-01'`. SPEC change 2.

Hidden scripts: still 12. NOTES.md was updated to match (command counts, script table, design decisions).

## Reference changes

None. Neither reference deviated from the SPEC.

## Results after the amendments (`tiers/t1/grade.py`)

| workspace | visible | hidden | regression |
|---|---|---|---|
| reference Rust | 1/1 | 12/12 | 215/215 (130 golden + 85 unit) |
| reference Python | 1/1 | 12/12 | 247/247 (130 golden + 117 unit) |
| base Rust | 0/1 | 0/12 | 210/210 |
| base Python | 0/1 | 0/12 | 247/247 |

Both references pass the same expected files, so their output is byte-identical. Every hidden script fails on
both bases, because each one creates a DATE column or uses a `DATE` literal in a command that must succeed; the
base rejects `DATE` as an unknown type or column.
