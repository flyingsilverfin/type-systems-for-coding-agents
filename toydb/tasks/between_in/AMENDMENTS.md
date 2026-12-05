# between_in — amendments from reference reconciliation

Made while reconciling the two independent tier-1 reference solutions
(`tiers/t1/refs/between_in/{rust,python}`) against SPEC.md and the hidden scripts. Before any change both
references already passed visible 1/1 and hidden 12/12 with a clean regression suite; the amendments below come
from running each reference's own task scripts against the other reference (step 2), which exposed two
behaviours the SPEC did not pin down and no hidden script tested.

## SPEC changes

1. **IN list element followed by something other than `,` or `)`** (new row in the "Syntax errors" table).
   * Ambiguity: `SELECT 1 IN (1 2)` gave `expected token ,, found 2` in the Rust reference (list parsed like
     function-call arguments) and `expected token ), found 2` in the Python reference (list parsed like a
     parenthesized expression / VALUES tuple). The SPEC was silent.
   * Resolution: `Error: invalid input: expected token ), found <token>`. Reason: it is what the base parser
     reports for the closest existing constructs, a parenthesized expression (`SELECT (1 2)`) and a non-empty
     value tuple (`INSERT INTO t VALUES (1 2)`), and it is what the straightforward
     "elements while `,`, then expect `)`" loop produces (also the NOTES.md sketch).
   * Rust reference changed to match; Python reference unchanged.

2. **`NOT` after a column DEFAULT expression** (new subsection "NOT after a column DEFAULT expression", and a
   cross-reference in the `NOT` row of the "Syntax errors" table).
   * Problem: in the base, `n INT DEFAULT 1 NOT NULL` is valid (`NOT NULL` is the next column constraint). Once
     `NOT` after an operand starts `NOT BETWEEN` / `NOT IN`, a naive implementation (including the sketch in
     NOTES.md) turns that statement into `unexpected token NULL`, contradicting "purely additive"; no existing
     golden script or unit test contains `DEFAULT <expr> NOT NULL`, so the regression suite does not notice.
     The SPEC's table row "`NOT` directly after an operand ... `1 NOT NULL` → unexpected token NULL" even
     suggested the breakage was intended. Both references independently kept `DEFAULT expr NOT NULL` working,
     but differed on the fringe: for `DEFAULT 1 NOT 2` / `DEFAULT 1 NOT)` the Rust reference reported
     `unexpected token 2` / `unexpected token )` (only `NOT NULL` was left to the constraint parser), the
     Python reference kept the base errors `expected token NULL, found 2` / `found )`.
   * Resolution: directly after a column's default expression, `NOT` belongs to the expression only when the
     next token is `BETWEEN` or `IN`; otherwise the expression ends and the `NOT` is handled as the column
     constraint exactly as today (base behaviour and base error messages preserved). Inside parentheses,
     function arguments or an IN list within the default expression no constraint can follow, so the general
     rule applies (`DEFAULT (1 NOT NULL)` → `unexpected token NULL`). Reason: this is the purely additive
     reading — every CREATE TABLE statement keeps its base result unless it actually uses BETWEEN/IN.
   * Rust reference changed to match; Python reference unchanged.

No requirement was removed or relaxed; everything in BRIEFS.md is still covered.

## Hidden script changes

* `hidden/syntax_errors`: added a block with `SELECT 1 IN (1 2)` and `SELECT 1 NOT IN (1, 2; 3)`
  (→ `expected token ), found 2` / `found ;`), for SPEC change 1. No existing expectation changed.
* `hidden/default_not_null` (new, 19 commands): `DEFAULT expr NOT NULL` still works (with `schema` and an
  insert using the defaults), `NOT BETWEEN` / `NOT IN` inside a DEFAULT followed by `NOT NULL` / `NULL`,
  enforcement of the resulting NOT NULL constraint, the unchanged base errors for `DEFAULT 1 NOT 2`,
  `DEFAULT 1 NOT)`, `DEFAULT 1 NOT NULL NOT NULL`, `DEFAULT 1 NOT IN (2) NOT 3`, and the general rule inside
  parentheses / an IN list. For SPEC change 2.
* No expected output of the 12 original hidden scripts or of the visible script was wrong; none was changed.

Hidden scripts: 12 → 13.

## Reference changes

* Rust (`src/sql/parser/parser.rs`, `parse_range_operator_at`): (1) the IN list is parsed as
  "expression, then more while `,`, then expect `)`" instead of the function-argument loop; (2) in a column
  DEFAULT a `NOT` is taken as an operator only if followed by `BETWEEN`/`IN` (was: unless followed by `NULL`).
  Its own script `between_in_syntax` was regenerated for the four affected error lines.
* Python: none.

## Results after the amendments (`tiers/t1/grade.py`)

| workspace | visible | hidden | regression |
|---|---|---|---|
| reference Rust | 1/1 | 13/13 | 210/210 |
| reference Python | 1/1 | 13/13 | 248/248 (247 + the reference's own `test_peek_second`) |
| base Rust | 0/1 | 0/13 | 210/210 |
| base Python | 0/1 | 0/13 | 247/247 |

Both references pass the same expected files, i.e. produce byte-identical output. Each reference's own task
scripts (Rust 6, Python 7) now also pass on the other reference, and a 183-statement differential probe of
parser/semantics edge cases (precedence chains, postfix interaction, keyword positions, type errors, DEFAULT
forms) gave identical output on both. Every hidden script fails on the base because each contains at least one
statement using `BETWEEN`/`IN`, which the base rejects (or, in `!>` commands, reports with a different message).
