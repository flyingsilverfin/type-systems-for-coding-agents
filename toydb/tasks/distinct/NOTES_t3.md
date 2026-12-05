# distinct — tier-3 notes for experimenters (never shown to agents)

Tier 3 adds four extension layers (JSON output, statement digests, column statistics, export/import; see
`tiers/t3/EXT_SPEC.md`). Agents at tier 3 get the unchanged `SPEC.md` + `SPEC_t2.md` plus the extensions' user
documentation; there is **no `SPEC_t3.md`** (see "SPEC" below).

References: `tiers/t3/refs/distinct/{rust,python}` (`cp -a` of `tiers/t3/{rust,python}` + the tier-2 reference
patches + the tier-3 changes below). Patches: `ref/t3-rust.patch`, `ref/t3-python.patch`. Hidden tier-3 scripts:
`hidden_t3/sql/` (4) and `hidden_t3/cluster/` (1).

## Headline: Rust flags every site, Python misses four of five silently

DISTINCT adds no new AST node and no new plan expression. It adds a **field** to existing structures: a `distinct`
flag on the SELECT statement and on the AST function call, and a DISTINCT flag on every plan `Aggregate`. It also adds
one new plan **node**, `Distinct`. The tier-3 base consumes these structures in seven places: the AST rewrite that
lowers `IS NOT` (statement and expression), the digest printer (SELECT, function calls, precedence), and the JSON
plan writer (nodes, aggregates).

* **Rust**: the tier-2 reference does not compile on the tier-3 base. It gets 13 errors (E0004, E0023, E0027,
  E0061, E0063) at all seven sites (10–16 below). Each error names its site, because the base destructures
  `Select` completely, matches `Aggregate` and `Function` by arity, and matches `Node` exhaustively. What the
  compiler does not check is that the flag is *used*. `Aggregate::Count(_, _) => "count(_)"`,
  `Function(name, args, _)` and `distinct: _` compile and are silently wrong. Mutants R1–R3 below show this, and
  only hidden_t3 catches them.
* **Python**: the tier-2 reference compiles, imports and passes the whole tier-3 regression suite except one unit
  test that came with the tier-2 patch. Of the five sites that need a change in Python, four are **silent**,
  because class patterns and attribute reads ignore a field they don't name, and dataclass constructors fill in
  the default:
  * `ast.Expression.transform` rebuilds `Function(name, args)` and drops the flag. This rewrite runs on every planned
    statement, so every DISTINCT aggregate is executed as the plain aggregate.
  * the digest drops `DISTINCT` from SELECT and from function calls.
  * the JSON aggregate writer prints `count(_)`.

  The only **loud** site is the JSON node writer (`case _: panic("unknown node ...")`). The transform bug is visible
  through the task's own visible script (wrong numbers). The digest and JSON sites are reached by **no** existing
  test, no tier-1/2 script and no visible script.

This makes distinct the clearest case so far of EXT_DESIGN_NOTES' prediction ("silent for new fields on existing
classes"). The Rust side is "forced to touch, not forced to get right".

## Step 3: the tier-2-only references on the tier-3 scripts

"Tier-2-only" means a `cp -a` of the tier-3 base with the tier-2 reference patch applied. In Rust the patch applied
with offsets and fuzz (`ast.rs` hunks 4–5 fuzz 1, `parser.rs` hunk 2 fuzz 1, `planner.rs` hunk 2 fuzz 2; each was
inspected and is correct). In Python it applied with offsets (`planner.py` hunk 1 fuzz 2, inspected) and one
rejected test hunk: `test_lexer.py`'s keyword count, re-applied by hand as 75 → 76 (tier 2: 66 → 67). The
snapshot was taken right after applying the patch, before any tier-3 change, and graded with `tiers/t3/grade.py`.
"sql (12)" is the visible script plus the 11 hidden tier-1 scripts; "cluster (3)" is `hidden_t2`.

| Scripts | Rust tier-2-only | Python tier-2-only |
|---|---|---|
| build | **compile error**, 13 errors in lib (the same 13 again in lib test): `sql/json.rs:134` E0004 `Node::Distinct` not covered (`json::node`); `sql/json.rs:287–291` 5 × E0023 `Aggregate::{Average,Count,Max,Min,Sum}(_)` has 1 field, the variant has 2 (`json::aggregate`); `sql/parser/ast.rs:142` E0027 pattern does not mention `distinct` + `:143` E0063 missing field `distinct` (`Statement::desugar`); `sql/parser/ast.rs:477` E0023 + `:478` E0061 `Function` takes 3 (`Expression::transform`); `sql/parser/digest.rs:78` E0027 (`digest::statement`, `Select`); `:217` E0023 (`digest::expression`, `Function`); `:293` E0023 (`digest::precedence`) | ok (compile and import) |
| regression (incl. the 32 extension scripts and the digest/JSON unit tests) | not run (build failed) | 405/406. The only failure is `tests.sql.planner.test_planner.TestPlan.test_display` (`SELECT COUNT(DISTINCT value), COUNT(value) FROM test` displays `Projection: #0, #0` over `count(test.value)`). That is a unit test **added by the tier-2 reference patch**, not a test of the tier-3 base, so an agent's own tier-2 solution would not have it. No test of the base fails |
| sql (12) + cluster (3) | 0/15 (build failed) | **5/12 sql, 0/3 cluster**. The 7 failing sql scripts fail with silently wrong output (DISTINCT aggregates computed as plain ones, e.g. the visible `select_distinct`: `'eng', 3, 3, 320, 320` for `'eng', 3, 2, 320, 220`) or with errors that follow from it (`SUM(DISTINCT 9223372036854775807)` overflows; `COUNT(DISTINCT *)` succeeds). The cluster scripts fail with the same wrong numbers and EXPLAIN lines without `distinct` |
| hidden_t3 (5) | **0/5** (build failed) | **0/5** |
| `sql/distinct_json_plans` | compiler | **runtime error**: `Panic: unknown node Distinct(...)` from `json.node_to_json`'s `case _: panic`, at the first `[json]> EXPLAIN SELECT DISTINCT ...` |
| `sql/distinct_json_aggregates` | compiler | **runtime error**: the same panic, at `[json]> EXPLAIN SELECT DISTINCT COUNT(DISTINCT sub) ...`. The commands before it were already silently wrong (results of plain aggregates, `count(_)` templates), but the abort hides that |
| `sql/distinct_digests` | compiler | **runtime error**: `SELECT SUM(DISTINCT 9223372036854775807) FROM t` fails with `invalid input: integer overflow`, because the flag lost in the AST rewrite makes it a plain SUM. The digests are silently wrong as well |
| `sql/distinct_ext_tables` | compiler | **silently wrong output**: `COUNT(DISTINCT ...)` gives the plain counts (`5, 5, 5` for `4, 3, 5`, `6, 5, 5` for `6, 4, 3`, `7, 6` / `5, 5` for `5, 3` / `4, 3`), and the digests lose DISTINCT (`'SELECT \"distinct\" FROM \"distinct\"'`, `'SELECT count(\"distinct\"), count(v), count(v) FROM ...'`). SELECT DISTINCT results, `[json]` results, statistics, import and export are correct |
| `cluster/distinct_ext_cluster` | compiler | **runtime error**: `Panic: unknown node Distinct(...)`, raised in the client (the cluster runner writes the JSON from the plan it received) at `c2:[json]> EXPLAIN SELECT DISTINCT ...` |

Summary of how a tier-2-only solution fails at tier 3: Rust fails by **compile error** only. Python fails by
**runtime error** in 4 of the 5 hidden_t3 scripts (3 × the JSON node panic, 1 × a false overflow) and by **silently
wrong output** in the 5th. No **existing test** of the tier-3 base catches anything. The one regression failure
comes from a test the tier-2 reference patch brought along.

## Sites the change must touch

"Forced" = Rust compile error. "Loud" = Python run-time exception at the first use. "Silent" = wrong output with no
error. "Automatic" = nothing to do. The last column says how a **tier-2-only solution** (the tier-2 reference, or any
tier-2 implementation that leaves the tier-3 sites alone) is caught at that site. "Existing test" means the tier-3
regression suite (unit tests, tier-2 and extension golden scripts). The task's own visible and tier-1/2 scripts are
listed separately.

### Tier-1 core (unchanged from tier 1; see `NOTES.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 1 | Lexer: keyword DISTINCT | `sql/parser/lexer.rs` | `sql/parser/lexer.py`; keyword count test `test_lexer.py` 75 → 76 | has it |
| 2 | Parser: `SELECT DISTINCT`, `f(DISTINCT x)`, the syntax errors | `sql/parser/parser.rs` | `sql/parser/parser.py` | has it |
| 3 | AST: `distinct` on `Select`, flag on `Function` (+ `walk`/`collect`) | `sql/parser/ast.rs` (`Function(String, Vec<Expression>, bool)`) | `sql/parser/ast.py` (`distinct: bool = False` dataclass fields) | has it |
| 4 | Planner: Distinct node placement, the ORDER BY rules and their error, DISTINCT aggregates as different aggregates, `not an aggregate function`, `COUNT(DISTINCT *)` | `sql/planner/planner.rs` | `sql/planner/planner.py` | has it |
| 5 | Plan: `Node::Distinct`, the `Aggregate` flag, display, `transform`, labels | `sql/planner/plan.rs` | `sql/planner/plan.py` | has it |
| 6 | Optimizers pass through `Distinct` | `optimizer.rs` | `optimizer.py` | has it |
| 7 | Executor (duplicate removal), aggregator (per-group value sets) | `execution/{executor,aggregator}.rs` | `execution/{executor,aggregator}.py` | has it |

### Tier 2 (unchanged; see `NOTES_t2.md`)

| # | Site | Rust | Python | Tier-2-only solution |
|---|---|---|---|---|
| 8 | `StatementResult::Explain(Plan)` server → client: serde of `Node.Distinct` and of the aggregate flag | automatic (derives); `Distinct` declared last | `Node.serialize`/`deserialize`, `Aggregate.serialize`/`deserialize` in `plan.py` | has it |
| 9 | Docs, plan unit tests | `docs/sql.md` | `tests/sql/planner/test_planner.py` (display, roundtrips, encodings) | has it |

### Tier 3: extension sites

| # | Site | Why | Rust | Python | Tier-2-only solution caught by |
|---|---|---|---|---|---|
| 10 | **AST rewrite, statements** (`Statement::desugar` / `Planner.desugar`, the `IS NOT` lowering at the start of planning) | must carry the SELECT's `distinct` flag into the rewritten statement | `sql/parser/ast.rs`: **forced** (E0027 + E0063 at 142/143); passing the field through is the only natural fix | `sql/planner/planner.py`: **automatic**. `dataclasses.replace` keeps every field. EXT_AMENDMENTS changed it to that, from a positional rebuild that would have silently turned every SELECT DISTINCT into a SELECT | Rust: **compiler**. Python: nothing to catch |
| 11 | **AST rewrite, expressions** (`ast::Expression::transform`) | must rebuild a function call **with** its DISTINCT flag | `sql/parser/ast.rs`: **forced** (E0023 + E0061 at 477/478); the constructor needs the flag, and passing it through is natural | `sql/parser/ast.py`: **silent and total**. `case Function(name, args): Function(name, tuple(...))` drops the flag (dataclass default `False`), so **every** DISTINCT aggregate runs as the plain aggregate (wrong counts and sums, a false `integer overflow`; `COUNT(DISTINCT *)` and `sqrt(DISTINCT x)` are accepted) | Rust: **compiler**. Python: **no existing test** (406/406 without the tier-2 patch's own test); caught by the task's **visible script** (wrong numbers), 6 of the 11 tier-1 hidden scripts and 3/3 hidden_t2 scripts; hidden_t3: 4/5 (mutant P1) |
| 12 | **B: digest, SELECT DISTINCT** | `SELECT DISTINCT <items>`: keyword kept as written, upper case (EXT_SPEC 3.2: everything not listed as optional/synonym is written as written) | `sql/parser/digest.rs` `statement()`: **forced** (E0027 at 78, full `Select` destructuring), **content not checked**: `distinct: _` compiles (mutant R2) | `sql/execution/digest.py` `format_select()`: **silent** (reads the attributes it knows); `SELECT DISTINCT g` and `SELECT g` then share one digest (P4) | Rust: **compiler** (to touch it). Python: **nothing but hidden_t3** (no existing test, no tier-1/2 or visible script shows a digest) |
| 13 | **B: digest, `f(DISTINCT x)`** | `count(DISTINCT x)`: no space after `(`, argument never parenthesized as a whole (`count( distinct (n) )` → `count(DISTINCT n)`) | `digest.rs` `expression()`: **forced** (E0023 at 217), **content not checked**: `Function(name, args, _)` compiles (R3) | `digest.py` `format_expr()`: **silent** (`case Function(name, args):` keeps matching) (P5) | Rust: **compiler** (to touch it). Python: **nothing but hidden_t3** |
| 14 | B: digest precedence | a function call stays an atom | `digest.rs` `precedence()`: **forced** (E0023 at 293), trivial (`Function(_, _, _) => 11`) | **automatic** (non-operator expressions are atoms) | Rust: compiler. Python: nothing to catch |
| 15 | **A: JSON node writer** | `{"node":"distinct","source":...}`: snake case of the display name, no parameters (the display line shows none), then the input (EXT_SPEC 2.2, which even lists `Distinct` → `distinct`) | `sql/json.rs` `node()`: **forced** (E0004 at 134) | `sql/execution/json.py` `node_to_json()`: **loud**, but only when a plan with a Distinct node is written as JSON (`[json] EXPLAIN`, `toysql !format json`); in a cluster it is raised in the client | Rust: **compiler**. Python: **nothing but hidden_t3** (P2 fails 3/5: the scripts with `[json] EXPLAIN SELECT DISTINCT`) |
| 16 | **A: JSON aggregate writer** | `"op":"count(distinct _)"`: the display `count(distinct t.g)` (SPEC_t2) with the argument as `_` | `json.rs` `aggregate()`: **forced** (5 × E0023 at 287–291), **content not checked**: `Aggregate::Count(_, _) => "count(_)"` compiles (R1) | `json.py` `aggregate_to_json()`: **silent** (`case Aggregate.Count():` matches either way; `count(_)` is written) (P3) | Rust: **compiler** (to touch it). Python: **nothing but hidden_t3** (P3 fails 2/5) |
| 17 | A: JSON results | SELECT DISTINCT rows and DISTINCT aggregate values are ordinary values; unnamed aggregate columns have a `null` label | automatic | automatic | – |
| 18 | B: digest row counts | rows of a SELECT DISTINCT are counted after duplicate removal | automatic | automatic | – |
| 19 | A/B/D: the new keyword as a name | `"distinct"` is quoted by `format_ident` (digests), the schema display and EXPORT AS SQL, because both use the lexer's keyword table; CSV headers, JSON members and labels use the stored name | automatic | automatic | – |
| 20 | C: statistics | ANALYZE counts distinct values itself (GROUP BY equality); it agrees with `COUNT(DISTINCT ...)`, and the `distinct` result column of SHOW STATISTICS is a label, not SQL | automatic | automatic | – |
| 21 | D: export / import | nothing DISTINCT-specific | automatic | automatic | – |
| 22 | Tier 2 + extensions: `[json] EXPLAIN` through the client | the client decodes the plan (site 8) and writes it with sites 15/16 | automatic | site 8 (has it) + 15/16 | as 15/16 |

So Rust's compiler names all seven tier-3 sites (10–16). Three of them (12, 13, 16) can then be closed with a
wildcard that compiles and is wrong. In Python, only site 15 fails loudly, at run time, and only through `[json]`
plan output. Site 11 is silent but shows through the visible script (wrong numbers). Sites 12, 13 and 16 are
silent and reached by nothing but hidden_t3.

### Mutants (each is the full reference with one site reverted; graded on all 20 scripts)

| Mutant | Site | tier-1 sql (12) + hidden_t2 (3) | hidden_t3 (5) | regression | how |
|---|---|---|---|---|---|
| Python P1: tier-2-only `ast.py` `transform` | 11 | **5/15**: the same 7 sql scripts as tier-2-only (incl. the visible `select_distinct`) + 3/3 cluster fail | 1/5 (only `distinct_json_plans`, which has no DISTINCT aggregate, passes) | 404/406: the tier-2 patch's `test_display` + the ref's own JSON unit case | silent (wrong numbers) / errors that follow from them |
| Python P2: no `Node.Distinct` arm in `node_to_json` | 15 | 15/15 | **2/5**: fails `distinct_json_plans`, `distinct_json_aggregates`, `distinct_ext_cluster` | 405/406 (only the ref's own JSON unit case) | loud: `Panic: unknown node Distinct` |
| Python P3: `aggregate_to_json` ignores the flag | 16 | 15/15 | **3/5**: fails `distinct_json_aggregates`, `distinct_ext_cluster` | 405/406 (ref's own JSON case) | silent: `"op":"count(_)"` |
| Python P4: `format_select` ignores `distinct` | 12 | 15/15 | **2/5**: fails `distinct_digests`, `distinct_ext_tables`, `distinct_ext_cluster` | 405/406 (ref's own digest case) | silent: `'SELECT g FROM t', 2, 0, 8` |
| Python P5: `format_expr` ignores the function flag | 13 | 15/15 | **2/5**: same three | 405/406 (ref's own digest case) | silent: `count(n)` for `count(DISTINCT n)` |
| Rust R1: `Aggregate::Count(_, _) => "count(_)"` etc. | 16 | 15/15 | **3/5**: fails `distinct_json_aggregates`, `distinct_ext_cluster` | 480/480 (ref's own JSON test removed) | compiles, no warning, silent |
| Rust R2: `Select { distinct: _, .. }` / `let _ = distinct;` | 12 | 15/15 | **2/5**: fails `distinct_digests`, `distinct_ext_tables`, `distinct_ext_cluster` | 480/480 (ref's own digest case removed) | compiles, no warning, silent |
| Rust R3: `Function(name, args, _)` in the digest printer | 13 | 15/15 | **2/5**: same three | 480/480 (ref's own digest case removed) | compiles, no warning, silent |

The regression failures of the Python mutants are only the unit cases that the tier-3 reference adds itself
(`test_json.py`, `test_digest.py`), which an agent's solution would not have. For the Rust mutants those cases
were removed, so the regression column is what an agent would see. Every mutant is caught by at least two hidden_t3
scripts, and P2–P5 and R1–R3 by nothing else.

## Hidden tier-3 scripts (`hidden_t3/`)

Every script contains DISTINCT statements reached through an extension, so each one fails on the base (0/5 in both
languages: the base reads `DISTINCT` as a column name) and on both tier-2-only references (0/5).

| Script | Probes |
|---|---|
| `sql/distinct_json_plans` | `[plan]` + `[json] EXPLAIN` of SELECT DISTINCT in every position SPEC_t2 defines: at the top (over a projection, over `Values: blank row` without FROM), directly over a `Scan` for `SELECT DISTINCT *` under `Limit`, under `Order` with `Offset`/`Limit` above (Order key resolved through `Distinct`), under the lower of `Offset`/`Limit`, over an `IndexLookup`, over a `KeyLookup` ordered by an alias, over a `HashJoin` with a pushed-down filter (duplicate join rows), over aggregate rows ordered by an aggregate alias; `[json]` SELECT DISTINCT with NaN (typed form) and NULL; the plain statement without a Distinct node; the ORDER BY error under `[json]` |
| `sql/distinct_json_aggregates` | `[plan]` + `[json] EXPLAIN` of all five DISTINCT aggregates next to a plain COUNT of the same column; an aliased DISTINCT aggregate (`Projection: #0 as n, ...`) and its `[json]` result (NaN counted once, MAX NaN typed, `null` labels); DISTINCT aggregates inside expressions and over an expression argument; only in HAVING and ORDER BY (Remap/Order/Filter over hidden columns); SELECT DISTINCT over a DISTINCT aggregate; without FROM; `[json]` of DISTINCT aggregates over no rows (`[[0,null,null]]`) |
| `sql/distinct_digests` | digests of SELECT DISTINCT (letter case, whitespace, `DISTINCT (g), n` without the parentheses, different from the same SELECT without DISTINCT), `count(DISTINCT n)` vs `count(n)` vs `count( distinct (n) )`, DISTINCT aggregates in expressions, HAVING, ORDER BY with aliases and negative operands (`avg(DISTINCT -n)`), SELECT DISTINCT over DISTINCT aggregates, `sum(DISTINCT ?)` (no overflow) vs `sum(?)` (overflow, an error); errors after parsing recorded (`sqrt(DISTINCT id)`, `count(DISTINCT *)`, the ORDER BY error), parse errors not recorded; `EXPLAIN SELECT DISTINCT ...`; `"distinct"` quoted as table, column and alias; row counts after duplicate removal; `[header] SHOW STATEMENTS` of all 18 digests |
| `sql/distinct_ext_tables` | a table `"distinct"` with a column `"distinct"`: IMPORT CSV (header `distinct`; NULL, `""`, NaN) and JSON (default, typed NaN); SELECT DISTINCT and COUNT(DISTINCT) over them (NULL vs `''` vs default, NaN once); `[json]` SELECT DISTINCT ORDER BY DESC; ANALYZE + `[header] SHOW STATISTICS` (the `distinct` column agrees with `COUNT(DISTINCT ...)`), also inside a transaction with its own writes and after ROLLBACK; EXPORT AS CSV / JSON / SQL (stored names vs the quoted keyword); digests of the extension statements on the quoted name |
| `cluster/distinct_ext_cluster` | 3 nodes, 3 clients: EXPLAIN (plan display) and `[json] EXPLAIN` of a SELECT DISTINCT over an IndexLookup, written by the client from the received plan; `[json] EXPLAIN` of DISTINCT aggregates next to a plain one and their `[json]` result on another client; `[json] EXPLAIN` of `SELECT DISTINCT *` over a filtered scan under a limit; uncommitted writes counted by `COUNT(DISTINCT ...)` only in their transaction, ANALYZE in the transaction (invisible to another client before COMMIT), the replicated statistics agreeing with `COUNT(DISTINCT ...)` on a third client after it; the ORDER BY error; per-connection digests (plain, `[header]`, `[json]`) |

Expected outputs were derived by hand first. Query results, errors and statistics came from the data, digests
from EXT_SPEC 3.2, and JSON plans from the plan displays by EXT_SPEC 2.2. For SELECT DISTINCT, each plan display is
the **base** plan of the same statement without DISTINCT (taken from a copy of the tier-3 Python base) plus the
SPEC_t2 insertion rule. For DISTINCT aggregates it is the base plan with `distinct ` added; every such statement
here has no two aggregates that the stripped statement would merge. First run: 19/20 matched on the Python
reference. The one mismatch was mine: in one block of `distinct_json_plans` I had grouped two `[plan]` outputs
before both JSON lines instead of in command order. I fixed that block, regenerated nothing, and all 20 then
passed on both references. Two further slips (`0, 2` for `1, 0`, and an `avg_length` of 9/7) had been caught by
re-deriving before the first run. The JSON import line of `distinct_ext_tables` names its columns in table order,
which keeps clear of the bugfix task's bug-1 trigger (EXT_DESIGN_NOTES section 2), although task scripts are not
part of the regression suite. No outer joins with NULL keys, no `OR` with a constant NULL operand and no tables
with two foreign keys appear.

### Discrimination (`tiers/t3/grade.py`)

| workspace | tier-1 sql (12) | hidden_t2 cluster (3) | hidden_t3 (4 sql + 1 cluster) | regression |
|---|---|---|---|---|
| ref Rust | 12/12 | 3/3 | 5/5 | 481/481 (479 + `json::tests::distinct` + 1 digest case) |
| ref Python | 12/12 | 3/3 | 5/5 | 406/406 (the new cases are sub-tests of existing tests) |
| tier-2-only Rust | build fails (13 errors) | – | 0/5 | not run |
| tier-2-only Python | 5/12 (silent wrong output) | 0/3 | 0/5 (4 runtime errors, 1 silent) | 405/406 (the tier-2 patch's own `test_display`) |
| base Rust (copy of `tiers/t3/rust`) | – | – | 0/5 | 479/479 |
| base Python (copy of `tiers/t3/python`) | – | – | 0/5 | 406/406 |
| mutants P1–P5, R1–R3 | see "Mutants" | | | |

Both references pass the same expected files, i.e. produce byte-identical output.

## SPEC

No `SPEC_t3.md`. Everything the tier-3 scripts test follows from SPEC.md, SPEC_t2.md and EXT_SPEC.md:

* The JSON node is the generic rule for "a node added later, displayed `Name`": `{"node":"distinct"}` plus its
  input. EXT_SPEC 2.2 even names `Distinct` → `distinct` as its snake-case example.
* The aggregate template is SPEC_t2's display (`count(distinct t.g)`) with the argument replaced by `_`.
* The digests write DISTINCT as written. EXT_SPEC 3.2 says keywords are upper case, there is no space after `(`,
  and "everything else is written as it was written" (DISTINCT is neither a synonym nor an optional word: it
  changes the meaning). Select items and aggregate arguments are never parenthesized as a whole.
* Statistics, export, import and the quoting of the new keyword use only existing rules (1.6: "keywords added to
  toydb later are quoted like the existing ones").

As at tier 2, an addendum pointing at the extensions would point agents at exactly what the experiment measures.

## Reference changes at tier 3 (beyond the tier-2 patch)

* Rust: `ast.rs` passes `distinct` through `Statement::desugar` and the flag through `Expression::transform` (26 /
  15, mostly rustfmt's re-wrapping of the longer `Select` pattern); `digest.rs` writes `SELECT DISTINCT` and
  `f(DISTINCT ...)` and updates the precedence pattern (20 / 5), plus 1 digest unit case (2 lines); `json.rs` adds
  the `Distinct` node arm and the `distinct` aggregate templates (13 / 6), plus a `distinct` unit test (17 lines).
* Python: `ast.py` `transform` keeps the flag (2 / 2); `digest.py` writes `SELECT DISTINCT` and `f(DISTINCT ...)`
  (4 / 3); `json.py` adds the `Distinct` node case and the `distinct` aggregate template (6 / 2); tests: 1 digest
  case in `test_digest.py`, 1 plan case in `test_json.py`.
* Docs: no change (README's extension paragraphs and `docs/sql.md` describe only the generic rules).
