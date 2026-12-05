# distinct — notes for experimenters (never shown to agents)

SELECT DISTINCT and DISTINCT aggregates (`COUNT/SUM/AVG/MIN/MAX(DISTINCT x)`). One visible script
(`visible/select_distinct`, 6 commands incl. setup) and 11 hidden scripts (13–20 commands each, setup included).
`distinct_order_names` was added during the reconciliation of the two independent tier-1 references
(`tiers/t1/refs/distinct`); see AMENDMENTS.md.
No `[plan]`, `[opt]`, `[ops]`, `dump` or raw encodings anywhere: SPEC.md leaves the plan display of DISTINCT
unspecified, so agents may implement it as a new plan node, as a flag on an existing node, or otherwise.

## Verification done

* A reference implementation was written for both languages in scratch copies of the tier-1 workspaces (patches
  in the appendix). `tiers/t1/grade.py` results:

  | workspace | hidden | visible | regression |
  |---|---|---|---|
  | base Rust | 0/10 | 0/1 | 210/210 |
  | base Python | 0/10 | 0/1 | 247/247 |
  | reference Rust | 10/10 | 1/1 | 210/210 |
  | reference Python | 10/10 | 1/1 | 247/247 (after updating the keyword-count unit test, see below) |

* Every expected output was first derived by hand from the SPEC and written into the scripts; both references
  then passed all scripts unchanged (no expected output had to be corrected). The SPEC-only examples (the ORDER BY
  table, `COUNT(DISTINCT DISTINCT g)`, `SELECT DISTINCT DISTINCT id`, `ORDER BY count( * )`, precedence of
  `invalid limit` and HAVING errors over the DISTINCT ORDER BY error, ...) were run on both references with
  byte-identical output.
* Reconciliation with the independent references in `tiers/t1/refs/distinct` (AMENDMENTS.md): both pass 11/11
  hidden and 1/1 visible with a clean regression suite; both bases fail 11/11.
* Mutation check: 18 deliberately wrong variants of the Python reference were run against all 11 scripts; each
  is caught. The sets in brackets under "Traps" are the measured sets of failing scripts.

## Design decisions baked into SPEC.md (and why)

* **Duplicates = GROUP BY equality.** NULL = NULL and NaN = NaN for duplicate detection, the rule toydb already
  uses for grouping (and for `Value` equality/hash/order). `0.0` vs `-0.0` from an expression is explicitly left
  unspecified: `Value`'s `Eq`/`Hash` treat them as equal, but its `Ord` (`total_cmp`, used by the GROUP BY
  BTreeMap) does not, so a HashSet- and a BTreeSet-based implementation would differ. Stored floats are normalized
  (no `-0.0`), and no script computes `-0.0`. Likewise only *stored* NaNs are used (all positive after
  normalization); NaNs computed by expressions such as `inf * 0` can be negative and would again split
  HashSet/BTreeSet implementations. Integer/float mixtures cannot occur in one column in tier 1.
* **First-occurrence order.** The brief says "applied before ORDER BY/LIMIT/OFFSET"; the output order without
  ORDER BY has to be pinned for golden scripts. SPEC.md defines it as "the result without DISTINCT, with later
  duplicates removed" (a streaming hash-set filter). This rules out implementing DISTINCT by rewriting it into a
  GROUP BY (sorted output) or by sorting; `select_distinct_rows`, `distinct_joins`, `distinct_group_having` and
  `distinct_order_limit` depend on it.
* **ORDER BY not in the select list → error** (the brief asks for a definition). Message taken verbatim from
  PostgreSQL (`for SELECT DISTINCT, ORDER BY expressions must appear in select list`). The rule is defined
  recursively (identical select expression / result column name / constant / operator or scalar function of
  allowed operands), which is a superset of PostgreSQL (PostgreSQL rejects expressions over aliases, toydb
  already accepts them in ORDER BY). Two parts of the rule are deliberately *not* what the obvious toydb-native
  implementation ("error iff ORDER BY needs a hidden projection column") gives:
  1. `SELECT DISTINCT qty % 2 FROM s ORDER BY qty % 2` is allowed (rule 1) although toydb builds it with a hidden
     `qty` column; likewise `SELECT DISTINCT MAX(pts) - MIN(pts) ... ORDER BY MAX(pts) - MIN(pts)` (toydb's
     hidden-column walk adds hidden `MAX(pts)`/`MIN(pts)` columns for the sub-expressions even though the whole
     expression is found in the projection).
  2. `... GROUP BY cat HAVING COUNT(*) > 1 ORDER BY COUNT(*)` is an error, although HAVING has already added a
     hidden `COUNT(*)` column that ORDER BY could reuse.
  Both are standard SQL behaviour, both are stated with examples in SPEC.md, and both are tested
  (`distinct_order_limit`, `distinct_group_having`, `distinct_order_errors`).
* **Precedence of that error:** "only if the statement has no other error". The tested cases (unknown column,
  unknown table, ungrouped column in ORDER BY) agree with the natural implementations; the untested corner
  `ORDER BY qty LIMIT -1` (reference: `invalid limit -1`) is the one place where a check made while building
  ORDER BY would differ from the SPEC.
* **What an allowed ORDER BY expression means** (added in reconciliation): exactly what it means without
  DISTINCT; only a part that rules 2–4 don't allow stands for the identical select item (rule 1). This matters
  only when an alias shadows a table column used in the same expression (`SELECT DISTINCT -qty AS qty ... ORDER
  BY -qty` sorts by `-(-qty)`, as the base does without DISTINCT). One reference matched rule 1 first and sorted
  by the select item; tested by `distinct_order_names`. In aggregate queries the base already resolves an ORDER BY
  expression identical to a select item to that item first, and both references keep that.
* **Allowed ORDER BY values are functions of the result row.** Hence an implementation that keeps toydb's hidden
  ORDER BY columns, deduplicates on the visible prefix only and keeps the first row's hidden values (what the
  references do) gives correct results for every allowed query.
* **DISTINCT in a non-aggregate function**: `DISTINCT specified, but <name> is not an aggregate function`
  (PostgreSQL wording), for known and unknown functions and any arity, reported where today the unknown-function
  error is reported (planner), so `SELECT foo(DISTINCT 1) FROM nosuch` reports the missing table. An agent that
  raises it in the parser fails that one command (`distinct_syntax`).
* **`COUNT(DISTINCT *)`** → the existing `unsupported use of *` (what toydb says for `SUM(*)`); `COUNT(DISTINCT)`
  → `expected expression atom, found )` (an expression is mandatory after DISTINCT; reusing the argument loop
  unchanged would give `count takes 1 argument`).
* **DISTINCT aggregates where aggregates are not allowed** keep the existing `unknown function count with 1
  arguments`.
* `DISTINCT` becomes a reserved keyword (needed: `SELECT distinct ...` must not parse as a column named
  `distinct`). No `ALL` keyword was added (not in the brief, and it would be a second keyword).

## Language asymmetry to be aware of

* **Python has a unit test that pins the keyword count**: `tests/sql/parser/test_lexer.py::test_keywords` asserts
  `len(Keyword) == 66`; the new keyword makes it `67`. Rust has no such test. A Python agent that doesn't update it
  gets full hidden marks but a regression failure (246/247). SPEC.md explicitly permits updating such a test.
  Score "hidden scripts" and "regression" separately when comparing languages.
* **Rust exhaustiveness helps in some places, not in others.**
  * Adding a field to `ast::Statement::Select` breaks `Planner::build`'s destructuring; adding one to
    `ast::Expression::Function` (tuple variant) breaks all six pattern sites (`walk`, `collect`, parser,
    `build_aggregate_function`, `is_aggregate_function`, `build_expression`). A new `Node` variant forces
    `columns`, `column_label`, `transform`, `transform_expressions`, `format` and `execute_node`; a new
    `Aggregate` variant forces `format`, `expr` and `Accumulator::new`/`add`/`value`.
  * Not forced in Rust: the optimizers (all wildcard arms; nothing needs to change there), and the *semantics*
    of each arm (where the Distinct step goes, what it compares, the ORDER BY rule). An agent that models
    DISTINCT aggregates as a new AST variant instead of a field gets no help for `is_aggregate_function`
    (`if let`), but the visible script catches that immediately.
* **Python**: the AST/plan classes are dataclasses matched with positional class patterns. A new field with a
  default (`distinct: bool = False`) keeps every existing pattern matching (fewer sub-patterns than
  `__match_args__` is legal), so *nothing* forces the agent to visit the planner's `Statement.Select` match or the
  `Function` arms: a forgotten site silently ignores DISTINCT. Plan-node methods end in `case _: panic(...)`, so a
  new node class that is missing from `columns`/`column_label`/`transform`/`transform_expressions`/`format` fails
  only when a query reaches it (`[header]` lines reach `column_label`; every optimized query reaches `transform`).
  * **Equality/hash of the AST**: `Scope.aggregates` is a dict keyed by AST expressions, and the planner
  deduplicates aggregates by AST equality. The DISTINCT flag must take part in `__eq__`/`__hash__` (a dataclass
  field does by default; `field(compare=False)` or keeping the flag outside the node breaks it, trap 8). Rust
  derives `Eq`/`Hash`, so a field is automatically compared.
  * **Immutable accumulators**: Python accumulators are frozen dataclasses whose `add` returns a new
    accumulator; the seen-set has to be carried along (a mutable set inside a frozen dataclass works).
  * **NaN in Python sets**: deduplicating raw Python floats (`float('nan') != float('nan')`) instead of `Value`
    objects keeps every NaN (trap 11). `Value.__eq__`/`__hash__` already handle NaN like Rust.
* **Python-only extra places** that no hidden script reaches: `Node.serialize`/`deserialize` and
  `Aggregate.serialize`/`_AGGREGATES` (Rust derives serde). Plans are not serialized in tier 1; the Python
  reference does not extend them either.

## Where a correct implementation must touch

| # | Place | Rust | Python |
|---|---|---|---|
| 1 | Lexer: `DISTINCT` keyword | `src/sql/parser/lexer.rs` `Keyword`, `TryFrom<&str>`, `Display` | `toydb/sql/parser/lexer.py` `Keyword` (+ `tests/sql/parser/test_lexer.py` count) |
| 2 | AST: DISTINCT flag on SELECT, and on function calls in a way that takes part in AST equality/hash | `src/sql/parser/ast.rs` `Statement::Select`, `Expression::Function`, `walk`, `collect` | `toydb/sql/parser/ast.py` `Select`, `Function` |
| 3 | Parser: `SELECT DISTINCT`; `name(DISTINCT expr, ...)` with a mandatory expression | `src/sql/parser/parser.rs` `parse_select`/`parse_select_clause`, `parse_expression_atom` | `toydb/sql/parser/parser.py` same names |
| 4 | Planner, SELECT: the duplicate-removal step after HAVING and before ORDER BY/OFFSET/LIMIT; comparing only the select-list columns (not the hidden HAVING/ORDER BY columns); also for the trivial `SELECT *` (no projection) | `src/sql/planner/planner.rs` `build_select` | `toydb/sql/planner/planner.py` `build_select` |
| 5 | Planner, ORDER BY rule: the recursive check against the select list and result names, raised only if nothing else fails | `build_select` (+ a helper) | same |
| 6 | Planner, aggregates: `is_aggregate_function`, `build_aggregate_function` (flag, `COUNT(DISTINCT *)` not special-cased), `build_expression` (DISTINCT on a non-aggregate name) | `src/sql/planner/planner.rs` | `toydb/sql/planner/planner.py` |
| 7 | Plan: a representation of the DISTINCT step (`columns`, `column_label` for headers, `transform`, `transform_expressions`, display) and of DISTINCT aggregates (`format`, `expr`) | `src/sql/planner/plan.rs` | `toydb/sql/planner/plan.py` |
| 8 | Executor: streaming first-occurrence filter | `src/sql/execution/executor.rs` `execute_node` | `toydb/sql/execution/executor.py` `execute_node` |
| 9 | Aggregator: a per-bucket set of seen values in front of the inner accumulator | `src/sql/execution/aggregator.rs` `Accumulator` | `toydb/sql/execution/aggregator.py` `Accumulator` |

Things that need **no** change: the optimizers (constant folding does not touch aggregate arguments; filter
pushdown, index lookup, hash join and short-circuit work below the projection; a new node passes through their
wildcard arms), the session, the schema/catalog (keyword quoting in `schema` output is automatic via `is_ident`),
storage, value types.

Places 4, 5 and 9 are where a sweeping "add the flag everywhere" edit is not enough: the step's position and its
comparison width, the ORDER BY rule (in particular rules 1 and 2 and the HAVING case), and per-group sets.

## Hidden scripts → what they probe

| Script | Cmds | Probes | Places |
|---|---|---|---|
| `select_distinct_rows` | 17 | duplicates for every type (case-sensitive strings, NULL, stored NaN, inf), several columns, expressions, keyword case, `DISTINCT (g), n` applies to the row, WHERE before DISTINCT, **first-occurrence order**, `[header]` (also with no rows), `SELECT DISTINCT *`, constants with and without FROM | 3, 4, 7 (`column_label`), 8 |
| `distinct_order_limit` | 16 | ORDER BY selected column / qualified name / alias / expressions over them, **ORDER BY identical select expression (`qty % 2`) and expressions containing it**, constant ORDER BY keeps first-occurrence order, `SELECT DISTINCT *` ordered by any column, **LIMIT/OFFSET after DISTINCT**, with and without ORDER BY, LIMIT 0 | 4, 5, 8 |
| `distinct_order_errors` | 16 | the error for unselected columns, expressions over them, original name of an aliased column, unselected aggregate / GROUP BY expression, **aggregate only in HAVING**, sub-expression of a selected expression; allowed aggregate expression; **precedence** of unknown column / unknown table / ungrouped column | 5 |
| `distinct_group_having` | 16 | DISTINCT over aggregate rows (with and without GROUP BY, empty input), GROUP BY wider than the select list, **HAVING aggregates not selected must not count for duplicates**, **HAVING before DISTINCT** (first duplicate removed by HAVING, later one kept), ORDER BY aggregate expressions of the select list (`MAX(pts) - MIN(pts)`), `[header]` with GROUP BY | 4, 5 |
| `distinct_joins` | 19 | inner (hash) joins, implicit join with WHERE, cross join, three tables, LEFT/RIGHT joins with NULL duplicates, `[header]` with aliases, ORDER BY unqualified name of a qualified select item, error for the other table's column, `SELECT DISTINCT *` over a join, COUNT(DISTINCT) over joins incl. outer-join NULLs | 4, 5, 7, 9 |
| `distinct_where_writes` | 20 | index lookup, IS NULL index lookup, key lookup with OR, pushed-down filters, always-false filter (Nothing node) with `[header]`, results after UPDATE/DELETE, uncommitted writes visible only in their own session, ROLLBACK | 4, 7 (`column_label` through a `Nothing` node), 8, 9 |
| `count_distinct` | 13 | COUNT(DISTINCT) for every type (stored NaN counted once, NULL not counted), **COUNT(x) and COUNT(DISTINCT x) side by side in both orders**, expressions inside and around, constants with and without FROM, empty input, keyword/function-name case, `[header]` | 2 (equality), 3, 6, 9 |
| `distinct_aggregates` | 19 | SUM/AVG/MIN/MAX DISTINCT on integers (integer AVG), floats, strings; plain and DISTINCT of the same argument; expression arguments; **no overflow because duplicates are removed first**; empty / all-NULL / constants; errors identical to the plain aggregates; nested aggregates | 6, 9 |
| `distinct_aggregates_grouped` | 15 | **per-group sets** (values shared between groups), GROUP BY expression, HAVING and ORDER BY with DISTINCT aggregates that are not selected, both forms in SELECT/HAVING/ORDER BY, SELECT DISTINCT over DISTINCT aggregates and the ORDER BY rule for them (`COUNT(item)` ≠ `COUNT(DISTINCT item)`), ungrouped-column error | 2, 5, 6, 9 |
| `distinct_order_names` | 13 | ORDER BY in SELECT DISTINCT: original name of an aliased column (rule 1) vs its other spelling (error), `SELECT DISTINCT *` with a table alias, **an alias that shadows a table column keeps its meaning inside an expression** (`-qty AS qty ... ORDER BY -qty`), the same expression without the alias stands for the select item | 5 |
| `distinct_syntax` | 20 | all parse errors of the SPEC except two, `COUNT(DISTINCT *)`, arity, DISTINCT in scalar/unknown functions (+ precedence against an unknown table), DISTINCT aggregates in WHERE/GROUP BY, reserved word, quoted `"distinct"` incl. `schema` | 1, 3, 6 |

Every hidden script contains a successful statement using DISTINCT (or a statement whose base behaviour differs),
so all fail on the base.

## Traps a careless implementation falls into

Sets in brackets: the scripts that failed for that mutation of the Python reference (measured; `select_distinct`
is the visible script).

1. **Deduplicating the whole projection**, including the hidden columns toydb adds for HAVING and ORDER BY
   [`distinct_group_having`, `distinct_order_limit`].
2. **DISTINCT before HAVING** (e.g. directly on top of the projection, below the HAVING filter)
   [`distinct_group_having`].
3. **DISTINCT after LIMIT/OFFSET** (e.g. as the last node) [`distinct_order_limit`, `select_distinct`].
4. **ORDER BY check = "ORDER BY needed a hidden column"**, computed after HAVING's hidden columns were added
   [`distinct_group_having`, `distinct_order_errors`, `distinct_order_limit`] — wrongly rejects rule-1 cases
   (`qty % 2`, `MAX(pts) - MIN(pts)`) and wrongly accepts `HAVING COUNT(*) ... ORDER BY COUNT(*)`.
5. **No ORDER BY check at all** [`distinct_aggregates_grouped`, `distinct_joins`, `distinct_order_errors`,
   `select_distinct`].
6. **Rule 1 missing** (only names, no identical expressions) [`distinct_group_having`, `distinct_order_errors`,
   `distinct_order_limit`].
7. **Rule 2 missing** (only identical expressions, no alias/qualified names) [`distinct_group_having`,
   `distinct_joins`, `distinct_order_limit`].
8. **DISTINCT flag not part of AST equality/hash**: `COUNT(x)` and `COUNT(DISTINCT x)` collapse into one aggregate
   (the planner dedupes aggregates by AST equality) [`count_distinct`, `distinct_aggregates`,
   `distinct_aggregates_grouped`, `distinct_joins`, `distinct_where_writes`, `select_distinct`].
9. **One seen-set per aggregate instead of per group** [`distinct_aggregates_grouped`, `select_distinct`].
10. **Sorted output** (DISTINCT via GROUP BY rewrite, BTreeSet output, or sort-then-dedupe) instead of first
    occurrence [`distinct_group_having`, `distinct_joins`, `distinct_order_limit`, `select_distinct`,
    `select_distinct_rows`].
11. **NaN not deduplicated** (raw floats instead of values; Python) [`count_distinct`, `select_distinct_rows`].
12. **Distinct step without column labels** (`column_label` not delegated; headers become empty)
    [`distinct_group_having`, `distinct_joins`, `distinct_where_writes`, `select_distinct_rows`].
13. **`COUNT(DISTINCT *)` treated as `COUNT(*)`** [`distinct_syntax`].
14. **DISTINCT silently ignored in scalar functions** [`distinct_syntax`].
15. **Non-aggregate DISTINCT error only after the arity/unknown-function match** (`foo(DISTINCT 1, 2)` → `unknown
    function`) [`distinct_syntax`].
16. **`COUNT(DISTINCT)` accepted by the parser** (→ `count takes 1 argument`) [`distinct_syntax`].
17. **Non-aggregate DISTINCT error raised in the parser** (precedence over `table nosuch does not exist`)
    [`distinct_syntax`].
18. **AVG(DISTINCT) of integers as a float** [`distinct_aggregates`, `distinct_aggregates_grouped`].
19. **Rule 1 before name resolution** (an ORDER BY expression identical to a select item always uses that item,
    even when an alias gives its names another meaning) [`distinct_order_names`; measured on the pre-fix Rust
    reference of `tiers/t1/refs/distinct`, not on a mutation of the Python reference].

Not detectable by any script (by design or by toydb's model):

* Ignoring DISTINCT for the trivial `SELECT DISTINCT * FROM t` (no projection): every toydb table has a primary
  key and join rows are pairs of distinct rows, so `*` never yields duplicates; `select_distinct_rows` and
  `distinct_joins` only check that it parses and returns the rows.
* Plan display of DISTINCT; Python serialization of the new node/aggregate.
* `0.0`/`-0.0` and negative-NaN handling (unspecified, see above).

## Appendix: reference patches (tier 1)

Applied to `tiers/t1/rust` and `tiers/t1/python` (paths relative to `tiers/t1`). The Python patch includes the
keyword-count unit test update.

### Rust

```diff
--- rust/src/sql/execution/aggregator.rs
+++ rust/src/sql/execution/aggregator.rs
@@ -88,6 +88,7 @@
     Max(Option<Value>),
     Min(Option<Value>),
     Sum(Option<Value>),
+    Distinct { seen: std::collections::HashSet<Value>, inner: Box<Accumulator> },
 }
 
 impl Accumulator {
@@ -99,6 +100,9 @@
             Aggregate::Max(_) => Self::Max(None),
             Aggregate::Min(_) => Self::Min(None),
             Aggregate::Sum(_) => Self::Sum(None),
+            Aggregate::Distinct(inner) => {
+                Self::Distinct { seen: Default::default(), inner: Box::new(Self::new(inner)) }
+            }
         }
     }
 
@@ -109,6 +113,11 @@
             return Ok(());
         }
         match self {
+            Self::Distinct { seen, inner } => {
+                if seen.insert(value.clone()) {
+                    inner.add(value)?;
+                }
+            }
             Self::Average { sum, count } => (*sum, *count) = (sum.checked_add(&value)?, *count + 1),
             Self::Count(count) => *count += 1,
             Self::Max(max @ None) => *max = Some(value),
@@ -126,6 +135,7 @@
     /// Returns the aggregate value.
     fn value(self) -> Result<Value> {
         Ok(match self {
+            Self::Distinct { inner, .. } => inner.value()?,
             Self::Average { count: 0, sum: _ } => Value::Null,
             Self::Average { count, sum } => sum.checked_div(&Value::Integer(count))?,
             Self::Count(count) => count.into(),
--- rust/src/sql/execution/executor.rs
+++ rust/src/sql/execution/executor.rs
@@ -111,6 +111,16 @@
                 aggregator.into_rows()
             }
 
+            // SELECT DISTINCT.
+            Node::Distinct { source, width } => {
+                let source = self.execute_node(*source)?;
+                let mut seen = std::collections::HashSet::new();
+                Box::new(source.filter_map(move |result| match result {
+                    Ok(row) => seen.insert(row[..width].to_vec()).then_some(Ok(row)),
+                    Err(err) => Some(Err(err)),
+                }))
+            }
+
             // WHERE and similar filtering.
             Node::Filter { source, predicate } => {
                 let source = self.execute_node(*source)?;
--- rust/src/sql/parser/ast.rs
+++ rust/src/sql/parser/ast.rs
@@ -61,6 +61,8 @@
     },
     /// SELECT: selects rows, possibly from a table.
     Select {
+        /// DISTINCT: if true, remove duplicate result rows.
+        distinct: bool,
         /// Expressions to select, with an optional column alias.
         select: Vec<(Expression, Option<String>)>,
         /// FROM: tables to select from.
@@ -153,8 +155,8 @@
     Column(Option<String>, String),
     /// A literal value.
     Literal(Literal),
-    /// A function call (name and parameters).
-    Function(String, Vec<Expression>),
+    /// A function call (name and parameters), and whether it is DISTINCT.
+    Function(String, Vec<Expression>, bool),
     /// An operator.
     Operator(Operator),
 }
@@ -266,7 +268,7 @@
                 }
             },
 
-            Self::Function(_, exprs) => exprs.iter().any(|expr| expr.walk(visitor)),
+            Self::Function(_, exprs, _) => exprs.iter().any(|expr| expr.walk(visitor)),
 
             Self::All | Self::Column(_, _) | Self::Literal(_) => true,
         }
@@ -313,7 +315,7 @@
                 }
             },
 
-            Self::Function(_, args) => args.iter().for_each(|arg| arg.collect(visitor, exprs)),
+            Self::Function(_, args, _) => args.iter().for_each(|arg| arg.collect(visitor, exprs)),
 
             Self::All | Self::Column(_, _) | Self::Literal(_) => {}
         }
--- rust/src/sql/parser/lexer.rs
+++ rust/src/sql/parser/lexer.rs
@@ -99,6 +99,7 @@
     Default,
     Delete,
     Desc,
+    Distinct,
     Double,
     Drop,
     Exists,
@@ -176,6 +177,7 @@
             "default" => Self::Default,
             "delete" => Self::Delete,
             "desc" => Self::Desc,
+            "distinct" => Self::Distinct,
             "double" => Self::Double,
             "drop" => Self::Drop,
             "exists" => Self::Exists,
@@ -251,6 +253,7 @@
             Self::Default => "DEFAULT",
             Self::Delete => "DELETE",
             Self::Desc => "DESC",
+            Self::Distinct => "DISTINCT",
             Self::Double => "DOUBLE",
             Self::Drop => "DROP",
             Self::Exists => "EXISTS",
--- rust/src/sql/parser/parser.rs
+++ rust/src/sql/parser/parser.rs
@@ -329,7 +329,9 @@
 
     /// Parses a SELECT statement.
     fn parse_select(&mut self) -> Result<ast::Statement> {
+        let distinct = self.next_is(Keyword::Select.into()) && self.next_is(Keyword::Distinct.into());
         Ok(ast::Statement::Select {
+            distinct,
             select: self.parse_select_clause()?,
             from: self.parse_from_clause()?,
             r#where: self.parse_where_clause()?,
@@ -343,9 +345,6 @@
 
     /// Parses a SELECT clause, if present.
     fn parse_select_clause(&mut self) -> Result<Vec<(ast::Expression, Option<String>)>> {
-        if !self.next_is(Keyword::Select.into()) {
-            return Ok(Vec::new());
-        }
         let mut select = Vec::new();
         loop {
             let expr = self.parse_expression()?;
@@ -669,13 +668,17 @@
             // Function call.
             Token::Ident(name) if self.next_is(Token::OpenParen) => {
                 let mut args = Vec::new();
+                let distinct = self.next_is(Keyword::Distinct.into());
+                if distinct {
+                    args.push(self.parse_expression()?);
+                }
                 while !self.next_is(Token::CloseParen) {
                     if !args.is_empty() {
                         self.expect(Token::Comma)?;
                     }
                     args.push(self.parse_expression()?);
                 }
-                ast::Expression::Function(name, args)
+                ast::Expression::Function(name, args, distinct)
             }
 
             // Column name, either qualified as table.column or unqualified.
--- rust/src/sql/planner/plan.rs
+++ rust/src/sql/planner/plan.rs
@@ -111,6 +111,10 @@
     /// aggregate columns, in the given order.
     Aggregate { source: Box<Node>, group_by: Vec<Expression>, aggregates: Vec<Aggregate> },
 
+    /// Removes duplicate rows, comparing the first width columns only. Keeps
+    /// the first row of each set of duplicates, in source order.
+    Distinct { source: Box<Node>, width: usize },
+
     /// Filters source rows, by discarding rows for which the predicate
     /// evaluates to false.
     Filter { source: Box<Node>, predicate: Expression },
@@ -200,7 +204,8 @@
             Self::Values { rows } => rows.first().map(|row| row.len()).unwrap_or(0),
 
             // Simple nodes just pass through the source columns.
-            Self::Filter { source, .. }
+            Self::Distinct { source, .. }
+            | Self::Filter { source, .. }
             | Self::Limit { source, .. }
             | Self::Offset { source, .. }
             | Self::Order { source, .. } => source.columns(),
@@ -253,7 +258,8 @@
             }
 
             // Simple nodes just dispatch to the source.
-            Self::Filter { source, .. }
+            Self::Distinct { source, .. }
+            | Self::Filter { source, .. }
             | Self::Limit { source, .. }
             | Self::Offset { source, .. }
             | Self::Order { source, .. } => source.column_label(index),
@@ -284,6 +290,7 @@
             Self::Aggregate { source, group_by, aggregates } => {
                 Self::Aggregate { source: xform(source)?, group_by, aggregates }
             }
+            Self::Distinct { source, width } => Self::Distinct { source: xform(source)?, width },
             Self::Filter { source, predicate } => {
                 Self::Filter { source: xform(source)?, predicate }
             }
@@ -358,6 +365,7 @@
             }
 
             Self::Aggregate { .. }
+            | Self::Distinct { .. }
             | Self::HashJoin { .. }
             | Self::IndexLookup { .. }
             | Self::KeyLookup { .. }
@@ -379,6 +387,8 @@
     Max(Expression),
     Min(Expression),
     Sum(Expression),
+    /// The inner aggregate over the distinct non-NULL values only.
+    Distinct(Box<Aggregate>),
 }
 
 impl Aggregate {
@@ -389,6 +399,7 @@
             Self::Max(expr) => format!("max({})", expr.display(node)),
             Self::Min(expr) => format!("min({})", expr.display(node)),
             Self::Sum(expr) => format!("sum({})", expr.display(node)),
+            Self::Distinct(inner) => inner.format(node).replacen('(', "(DISTINCT ", 1),
         }
     }
 
@@ -400,6 +411,7 @@
             | Self::Max(expr)
             | Self::Min(expr)
             | Self::Sum(expr) => expr,
+            Self::Distinct(inner) => inner.expr(),
         }
     }
 }
@@ -504,6 +516,11 @@
                 source.format(f, &prefix, false, true)?;
             }
 
+            Self::Distinct { source, .. } => {
+                write!(f, "Distinct")?;
+                source.format(f, &prefix, false, true)?;
+            }
+
             Self::Filter { source, predicate } => {
                 write!(f, "Filter: {}", predicate.display(source))?;
                 source.format(f, &prefix, false, true)?;
--- rust/src/sql/planner/planner.rs
+++ rust/src/sql/planner/planner.rs
@@ -35,9 +35,10 @@
             Delete { table, r#where } => self.build_delete(table, r#where),
             Insert { table, columns, values } => self.build_insert(table, columns, values),
             Update { table, set, r#where } => self.build_update(table, set, r#where),
-            Select { select, from, r#where, group_by, having, order_by, offset, limit } => {
-                self.build_select(select, from, r#where, group_by, having, order_by, offset, limit)
-            }
+            Select { distinct, select, from, r#where, group_by, having, order_by, offset, limit } => self
+                .build_select(
+                    distinct, select, from, r#where, group_by, having, order_by, offset, limit,
+                ),
 
             // Transaction and explain statements are handled by Session.
             Begin { .. } | Commit | Rollback | Explain(_) => {
@@ -158,6 +159,7 @@
     #[allow(clippy::too_many_arguments)]
     fn build_select(
         &self,
+        distinct: bool,
         mut select: Vec<(ast::Expression, Option<String>)>,
         from: Vec<ast::From>,
         r#where: Option<ast::Expression>,
@@ -211,8 +213,22 @@
             node = self.build_aggregate(node, group_by, aggregates, &mut scope)?;
         }
 
+        // For SELECT DISTINCT, ORDER BY may only use the select list. The
+        // check is made at the end, after all other errors.
+        let mut distinct_check = None;
+        let mut width = node.columns();
+
         // Build SELECT clause. We can omit this for a trivial SELECT *.
         if select.as_slice() != [(ast::Expression::All, None)] {
+            if distinct {
+                let result_scope = scope.project(&select);
+                let ok = order_by
+                    .iter()
+                    .all(|(expr, _)| Self::is_distinct_order(expr, &select, &result_scope));
+                distinct_check = Some(ok);
+                width = select.len();
+            }
+
             // Prepare the post-projection scope.
             let mut child_scope = scope.project(&select);
 
@@ -242,6 +258,11 @@
             node = Node::Filter { source: Box::new(node), predicate };
         }
 
+        // Build DISTINCT.
+        if distinct {
+            node = Node::Distinct { source: Box::new(node), width };
+        }
+
         // Build ORDER BY clause.
         if !order_by.is_empty() {
             let key = order_by
@@ -269,6 +290,10 @@
             node = Node::Limit { source: Box::new(node), limit }
         }
 
+        if distinct_check == Some(false) {
+            return errinput!("for SELECT DISTINCT, ORDER BY expressions must appear in select list");
+        }
+
         // Remove any hidden columns before emitting the result.
         if let Some(targets) = scope.remap_hidden() {
             node = Node::Remap { source: Box::new(node), targets }
@@ -277,6 +302,47 @@
         Ok(Plan::Select(node))
     }
 
+    /// Checks whether an ORDER BY expression of a SELECT DISTINCT can be
+    /// computed from the select list alone.
+    fn is_distinct_order(
+        expr: &ast::Expression,
+        select: &[(ast::Expression, Option<String>)],
+        result_scope: &Scope,
+    ) -> bool {
+        use ast::Operator::*;
+        if select.iter().any(|(e, _)| e == expr) {
+            return true;
+        }
+        let ok = |e: &ast::Expression| Self::is_distinct_order(e, select, result_scope);
+        match expr {
+            ast::Expression::Literal(_) => true,
+            ast::Expression::Column(table, column) => {
+                result_scope.lookup_column(table.as_deref(), column).is_ok()
+            }
+            ast::Expression::All => false,
+            ast::Expression::Function(_, _, _) if Self::is_aggregate_function(expr) => false,
+            ast::Expression::Function(_, args, _) => args.iter().all(ok),
+            ast::Expression::Operator(op) => match op {
+                Add(lhs, rhs)
+                | And(lhs, rhs)
+                | Divide(lhs, rhs)
+                | Equal(lhs, rhs)
+                | Exponentiate(lhs, rhs)
+                | GreaterThan(lhs, rhs)
+                | GreaterThanOrEqual(lhs, rhs)
+                | LessThan(lhs, rhs)
+                | LessThanOrEqual(lhs, rhs)
+                | Like(lhs, rhs)
+                | Multiply(lhs, rhs)
+                | NotEqual(lhs, rhs)
+                | Or(lhs, rhs)
+                | Remainder(lhs, rhs)
+                | Subtract(lhs, rhs) => ok(lhs) && ok(rhs),
+                Factorial(e) | Identity(e) | Is(e, _) | Negate(e) | Not(e) => ok(e),
+            },
+        }
+    }
+
     /// Builds a FROM clause consisting of one or more items. Each item is
     /// either a table or a join of two or more tables. All items are implicitly
     /// joined, e.g. "SELECT * FROM a, b" is an implicit full join of a and b.
@@ -389,7 +455,7 @@
 
     /// Builds an aggregate function from an AST expression.
     fn build_aggregate_function(expr: ast::Expression, scope: &Scope) -> Result<Aggregate> {
-        let ast::Expression::Function(name, mut args) = expr else {
+        let ast::Expression::Function(name, mut args, distinct) = expr else {
             panic!("aggregate expression must be function");
         };
         if args.len() != 1 {
@@ -400,27 +466,35 @@
         }
         // Special-case COUNT(*) since expressions don't support tuples.
         let expr = match (name.as_str(), args.remove(0)) {
-            ("count", ast::Expression::All) => Expression::Constant(Value::Boolean(true)),
+            ("count", ast::Expression::All) if !distinct => {
+                Expression::Constant(Value::Boolean(true))
+            }
             (_, arg) => Self::build_expression(arg, scope)?,
         };
-        Ok(match name.as_str() {
+        let aggregate = match name.as_str() {
             "avg" => Aggregate::Average(expr),
             "count" => Aggregate::Count(expr),
             "min" => Aggregate::Min(expr),
             "max" => Aggregate::Max(expr),
             "sum" => Aggregate::Sum(expr),
             name => return errinput!("unknown aggregate function {name}"),
-        })
+        };
+        Ok(if distinct { Aggregate::Distinct(Box::new(aggregate)) } else { aggregate })
     }
 
     /// Checks whether a given AST expression is an aggregate function.
     fn is_aggregate_function(expr: &ast::Expression) -> bool {
-        if let ast::Expression::Function(name, _) = expr {
-            return ["avg", "count", "max", "min", "sum"].contains(&name.as_str());
+        if let ast::Expression::Function(name, _, _) = expr {
+            return Self::is_aggregate_name(name);
         }
         false
     }
 
+    /// Checks whether a function name is the name of an aggregate function.
+    fn is_aggregate_name(name: &str) -> bool {
+        ["avg", "count", "max", "min", "sum"].contains(&name)
+    }
+
     /// Collects aggregate functions from SELECT, HAVING, and ORDER BY clauses.
     fn collect_aggregates(
         select: &[(ast::Expression, Option<String>)],
@@ -521,7 +595,10 @@
             ast::Expression::Column(table, name) => {
                 Column(scope.lookup_column(table.as_deref(), &name)?)
             }
-            ast::Expression::Function(name, mut args) => match (name.as_str(), args.len()) {
+            ast::Expression::Function(name, _, true) if !Self::is_aggregate_name(&name) => {
+                return errinput!("DISTINCT specified, but {name} is not an aggregate function");
+            }
+            ast::Expression::Function(name, mut args, _) => match (name.as_str(), args.len()) {
                 // NB: aggregate functions are processed above.
                 ("sqrt", 1) => SquareRoot(build(Box::new(args.remove(0)))?),
                 (name, n) => return errinput!("unknown function {name} with {n} arguments"),
```

### Python

```diff
--- python/tests/sql/parser/test_lexer.py
+++ python/tests/sql/parser/test_lexer.py
@@ -254,7 +254,7 @@
     def test_keywords(self) -> None:
         """All keywords are lexed case-insensitively, display as uppercase,
         and can't be used as identifiers unless quoted."""
-        self.assertEqual(len(Keyword), 66)
+        self.assertEqual(len(Keyword), 67)
         for keyword in Keyword:
             with self.subTest(keyword=keyword):
                 self.assertEqual(Keyword.try_from(keyword.value), keyword)
--- python/toydb/sql/execution/aggregator.py
+++ python/toydb/sql/execution/aggregator.py
@@ -105,6 +105,8 @@
                 return Min(None)
             case Aggregate.Sum():
                 return Sum(None)
+            case Aggregate.Distinct(inner):
+                return DistinctAcc(set(), Accumulator.new(inner))
             case _:
                 panic(f"unknown aggregate {aggregate!r}")
 
@@ -114,6 +116,11 @@
         if value == Value.Null():
             return self
         match self:
+            case DistinctAcc(seen, inner):
+                if value in seen:
+                    return self
+                seen.add(value)
+                return DistinctAcc(seen, inner.add(value))
             case Average(count, sum):
                 return Average(count + 1, sum.checked_add(value))
             case Count(count):
@@ -140,6 +147,8 @@
     def value(self) -> Value:
         """Returns the aggregate value."""
         match self:
+            case DistinctAcc(_, inner):
+                return inner.value()
             case Average(count=0):
                 return Value.Null()
             case Average(count, sum):
@@ -180,6 +189,12 @@
     value_: Value | None
 
 
+@dataclass(frozen=True)
+class DistinctAcc(Accumulator):
+    seen: set
+    inner: Accumulator
+
+
 Accumulator.Average = Average
 Accumulator.Count = Count
 Accumulator.Max = Max
--- python/toydb/sql/execution/executor.py
+++ python/toydb/sql/execution/executor.py
@@ -110,6 +110,19 @@
                 return aggregator.into_rows()
 
             # WHERE and similar filtering.
+            case Node.Distinct(source_node, width):
+                source = self.execute_node(source_node)
+                seen: set[tuple[Value, ...]] = set()
+
+                def first(row: Row) -> Row | None:
+                    key = tuple(row[:width])
+                    if key in seen:
+                        return None
+                    seen.add(key)
+                    return row
+
+                return FilterMap(source, first)
+
             case Node.Filter(source_node, predicate):
                 source = self.execute_node(source_node)
 
--- python/toydb/sql/parser/ast.py
+++ python/toydb/sql/parser/ast.py
@@ -147,6 +147,8 @@
     """OFFSET: row offset to start from."""
     limit: "Expression | None"
     """LIMIT: maximum number of rows to return."""
+    distinct: bool = False
+    """DISTINCT: if true, remove duplicate result rows."""
 
     def fmt_debug(self, pretty: bool = False) -> str:
         select = [(expr, Raw(debug_option(alias, pretty))) for expr, alias in self.select]
@@ -421,6 +423,7 @@
 
     name: str
     args: tuple[Expression, ...]
+    distinct: bool = False
 
     def fmt_debug(self, pretty: bool = False) -> str:
         return debug_tuple("Function", [self.name, list(self.args)], pretty)
--- python/toydb/sql/parser/lexer.py
+++ python/toydb/sql/parser/lexer.py
@@ -291,6 +291,7 @@
     Default = "default"
     Delete = "delete"
     Desc = "desc"
+    Distinct = "distinct"
     Double = "double"
     Drop = "drop"
     Exists = "exists"
--- python/toydb/sql/parser/parser.py
+++ python/toydb/sql/parser/parser.py
@@ -375,6 +375,8 @@
     def parse_select(self) -> ast.Statement:
         """Parses a SELECT statement."""
         # NB: the clauses are parsed in this order, i.e. LIMIT before OFFSET.
+        self.expect(Keyword.Select)
+        distinct = self.next_is(Keyword.Distinct)
         select = self.parse_select_clause()
         from_ = self.parse_from_clause()
         where = self.parse_where_clause()
@@ -392,12 +394,11 @@
             order_by=order_by,
             offset=offset,
             limit=limit,
+            distinct=distinct,
         )
 
     def parse_select_clause(self) -> list[tuple[ast.Expression, str | None]]:
-        """Parses a SELECT clause, if present."""
-        if not self.next_is(Keyword.Select):
-            return []
+        """Parses a SELECT clause."""
         select: list[tuple[ast.Expression, str | None]] = []
         while True:
             expr = self.parse_expression()
@@ -694,11 +695,14 @@
             # Function call.
             case Token.Ident(name) if self.next_is(Token.OpenParen()):
                 args: list[ast.Expression] = []
+                distinct = self.next_is(Keyword.Distinct)
+                if distinct:
+                    args.append(self.parse_expression())
                 while not self.next_is(Token.CloseParen()):
                     if args:
                         self.expect(Token.Comma())
                     args.append(self.parse_expression())
-                return ast.Expression.Function(name, tuple(args))
+                return ast.Expression.Function(name, tuple(args), distinct)
 
             # Column name, either qualified as table.column or unqualified.
             case Token.Ident(table) if self.next_is(Token.Period()):
--- python/toydb/sql/planner/plan.py
+++ python/toydb/sql/planner/plan.py
@@ -257,6 +257,7 @@
     """
 
     Aggregate: ClassVar[type["NodeAggregate"]]
+    Distinct: ClassVar[type["Distinct"]]
     Filter: ClassVar[type["Filter"]]
     HashJoin: ClassVar[type["HashJoin"]]
     IndexLookup: ClassVar[type["IndexLookup"]]
@@ -297,7 +298,7 @@
                 return len(rows[0]) if rows else 0
 
             # Simple nodes just pass through the source columns.
-            case Filter(source=source) | Limit(source=source) | Offset(source=source) | Order(
+            case Distinct(source=source) | Filter(source=source) | Limit(source=source) | Offset(source=source) | Order(
                 source=source
             ):
                 return source.columns()
@@ -352,7 +353,7 @@
                 return right.column_label(index - left.columns())
 
             # Simple nodes just dispatch to the source.
-            case Filter(source=source) | Limit(source=source) | Offset(source=source) | Order(
+            case Distinct(source=source) | Filter(source=source) | Limit(source=source) | Offset(source=source) | Order(
                 source=source
             ):
                 return source.column_label(index)
@@ -381,6 +382,7 @@
         match node:
             case (
                 NodeAggregate(source=source)
+                | Distinct(source=source)
                 | Filter(source=source)
                 | Limit(source=source)
                 | Offset(source=source)
@@ -423,6 +425,7 @@
 
             case (
                 NodeAggregate()
+                | Distinct()
                 | HashJoin()
                 | IndexLookup()
                 | KeyLookup()
@@ -473,6 +476,10 @@
                 f += f"Aggregate: {formatted}"
                 f += source.format(prefix, False, True)
 
+            case Distinct(source):
+                f += "Distinct"
+                f += source.format(prefix, False, True)
+
             case Filter(source, predicate):
                 f += f"Filter: {predicate.display(source)}"
                 f += source.format(prefix, False, True)
@@ -754,6 +761,15 @@
 
 
 @dataclass(frozen=True)
+class Distinct(Node):
+    """Removes duplicate rows, comparing the first width columns only. Keeps
+    the first row of each set of duplicates, in source order."""
+
+    source: Node
+    width: int
+
+
+@dataclass(frozen=True)
 class Filter(Node):
     """Filters source rows, by discarding rows for which the predicate
     evaluates to false."""
@@ -884,6 +900,7 @@
 
 
 Node.Aggregate = NodeAggregate
+Node.Distinct = Distinct
 Node.Filter = Filter
 Node.HashJoin = HashJoin
 Node.IndexLookup = IndexLookup
@@ -907,6 +924,7 @@
     Max: ClassVar[type["Max"]]
     Min: ClassVar[type["Min"]]
     Sum: ClassVar[type["Sum"]]
+    Distinct: ClassVar[type["DistinctAggregate"]]
 
     def format(self, node: Node) -> str:
         match self:
@@ -920,6 +938,8 @@
                 return f"min({expr.display(node)})"
             case Sum(expr):
                 return f"sum({expr.display(node)})"
+            case DistinctAggregate(inner):
+                return inner.format(node).replace("(", "(DISTINCT ", 1)
             case _:
                 panic(f"unknown aggregate {self!r}")
 
@@ -928,6 +948,8 @@
         match self:
             case Average(expr) | Count(expr) | Max(expr) | Min(expr) | Sum(expr):
                 return expr
+            case DistinctAggregate(inner):
+                return inner.expr()
             case _:
                 panic(f"unknown aggregate {self!r}")
 
@@ -970,6 +992,13 @@
     expression: Expression
 
 
+@dataclass(frozen=True)
+class DistinctAggregate(Aggregate):
+    """The inner aggregate over the distinct non-NULL values only."""
+
+    inner: Aggregate
+
+
 _AGGREGATES: tuple[type[Average | Count | Max | Min | Sum], ...] = (Average, Count, Max, Min, Sum)
 """The aggregate variants, in Rust declaration order (for serialization)."""
 
@@ -978,6 +1007,7 @@
 Aggregate.Max = Max
 Aggregate.Min = Min
 Aggregate.Sum = Sum
+Aggregate.Distinct = DistinctAggregate
 
 
 class Direction(enum.Enum):
--- python/toydb/sql/planner/planner.py
+++ python/toydb/sql/planner/planner.py
@@ -3,6 +3,7 @@
 Mirrors `src/sql/planner/planner.rs`.
 """
 
+import dataclasses
 import math
 from dataclasses import dataclass, field
 from typing import TYPE_CHECKING
@@ -45,10 +46,10 @@
             case ast.Statement.Update(table, set, where):
                 return self.build_update(table, set, where)
             case ast.Statement.Select(
-                select, from_, where, group_by, having, order_by, offset, limit
+                select, from_, where, group_by, having, order_by, offset, limit, distinct
             ):
                 return self.build_select(
-                    select, from_, where, group_by, having, order_by, offset, limit
+                    select, from_, where, group_by, having, order_by, offset, limit, distinct
                 )
 
             # Transaction and explain statements are handled by Session.
@@ -162,6 +163,7 @@
         order_by: list[tuple[ast.Expression, ast.Direction]],
         offset: ast.Expression | None,
         limit: ast.Expression | None,
+        distinct: bool = False,
     ) -> Plan:
         """Builds a SELECT plan."""
         scope = Scope()
@@ -205,8 +207,20 @@
         if group_by or aggregates:
             node, scope = self.build_aggregate(node, group_by, aggregates, scope)
 
+        # For SELECT DISTINCT, ORDER BY may only use the select list. The
+        # check is made at the end, after all other errors.
+        distinct_ok = True
+        width = node.columns()
+
         # Build SELECT clause. We can omit this for a trivial SELECT *.
         if select != [(ast.Expression.All(), None)]:
+            if distinct:
+                result_scope = scope.project(select)
+                distinct_ok = all(
+                    self.is_distinct_order(expr, select, result_scope) for expr, _ in order_by
+                )
+                width = len(select)
+
             # Prepare the post-projection scope.
             child_scope = scope.project(select)
 
@@ -232,6 +246,10 @@
             predicate = self.build_expression(having, scope)
             node = Node.Filter(source=node, predicate=predicate)
 
+        # Build DISTINCT.
+        if distinct:
+            node = Node.Distinct(source=node, width=width)
+
         # Build ORDER BY clause.
         if order_by:
             key = [
@@ -256,12 +274,49 @@
                 case value:
                     raise errinput(f"invalid limit {value}")
 
+        if not distinct_ok:
+            raise errinput("for SELECT DISTINCT, ORDER BY expressions must appear in select list")
+
         # Remove any hidden columns before emitting the result.
         if (targets := scope.remap_hidden()) is not None:
             node = Node.Remap(source=node, targets=targets)
 
         return Plan.Select(node)
 
+    @staticmethod
+    def is_distinct_order(
+        expr: ast.Expression,
+        select: list[tuple[ast.Expression, str | None]],
+        result_scope: "Scope",
+    ) -> bool:
+        """Checks whether an ORDER BY expression of a SELECT DISTINCT can be
+        computed from the select list alone."""
+        if any(e == expr for e, _ in select):
+            return True
+
+        def ok(e: ast.Expression) -> bool:
+            return Planner.is_distinct_order(e, select, result_scope)
+
+        match expr:
+            case ast.Expression.Literal():
+                return True
+            case ast.Expression.Column(table, column):
+                try:
+                    result_scope.lookup_column(table, column)
+                    return True
+                except Error:
+                    return False
+            case ast.Expression.All():
+                return False
+            case ast.Expression.Function(_, args):
+                if Planner.is_aggregate_function(expr):
+                    return False
+                return all(ok(a) for a in args)
+            case ast.Expression.Operator(op):
+                return all(ok(getattr(op, f.name)) for f in dataclasses.fields(op)
+                           if isinstance(getattr(op, f.name), ast.Expression))
+        panic(f"unexpected expression {expr!r}")
+
     def build_from_clause(self, from_: list[ast.From], scope: "Scope") -> Node:
         """Builds a FROM clause consisting of one or more items. Each item is
         either a table or a join of two or more tables. All items are
@@ -373,30 +428,32 @@
         """Builds an aggregate function from an AST expression."""
         if not isinstance(expr, ast.Expression.Function):
             panic("aggregate expression must be function")
-        name, args = expr.name, expr.args
+        name, args, distinct = expr.name, expr.args, expr.distinct
         if len(args) != 1:
             raise errinput(f"{name} takes 1 argument")
         if args[0].contains(Planner.is_aggregate_function):
             raise errinput("aggregate functions can't be nested")
         # Special-case COUNT(*) since expressions don't support tuples.
         match (name, args[0]):
-            case ("count", ast.Expression.All()):
+            case ("count", ast.Expression.All()) if not distinct:
                 argument = Expression.Constant(Value.Boolean(True))
             case (_, arg):
                 argument = Planner.build_expression(arg, scope)
+        aggregate: Aggregate
         match name:
             case "avg":
-                return Aggregate.Average(argument)
+                aggregate = Aggregate.Average(argument)
             case "count":
-                return Aggregate.Count(argument)
+                aggregate = Aggregate.Count(argument)
             case "min":
-                return Aggregate.Min(argument)
+                aggregate = Aggregate.Min(argument)
             case "max":
-                return Aggregate.Max(argument)
+                aggregate = Aggregate.Max(argument)
             case "sum":
-                return Aggregate.Sum(argument)
+                aggregate = Aggregate.Sum(argument)
             case _:
                 raise errinput(f"unknown aggregate function {name}")
+        return Aggregate.Distinct(aggregate) if distinct else aggregate
 
     @staticmethod
     def is_aggregate_function(expr: ast.Expression) -> bool:
@@ -514,6 +571,10 @@
                         panic(f"unknown literal {literal!r}")
             case ast.Expression.Column(table, name):
                 return Expression.Column(scope.lookup_column(table, name))
+            case ast.Expression.Function(name, _, True) if name not in (
+                "avg", "count", "max", "min", "sum"
+            ):
+                raise errinput(f"DISTINCT specified, but {name} is not an aggregate function")
             case ast.Expression.Function(name, args):
                 match (name, len(args)):
                     # NB: aggregate functions are processed above.
```
