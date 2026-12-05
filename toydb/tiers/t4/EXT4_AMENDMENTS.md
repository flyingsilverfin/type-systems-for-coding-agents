# Tier-4 extensions — amendments from reconciliation

Made while reconciling the two independent implementations of each tier-4
extension (`rust/`, `python/`) against `EXT4_SPEC.md` and `ext4_scripts/`, one
extension at a time in build order. EXT4_SPEC.md is the authority: a script
that contradicts it is fixed, an implementation that deviates from it is fixed,
and where the spec is silent or ambiguous it is made explicit (and the decision
pinned in an ext4 script). Each extension has a section below; the per-site
record (the "record which" items of `EXT4_DESIGN_NOTES.md` §4) is one table,
with rows added per extension.

## Per-site record

What the Rust compiler flags, and how Python fails, at each of an extension's
sites when a feature task changes the core types. "Forced" = compile error in
Rust; "loud" = run-time exception at the first use in Python; "silent" = wrong
output without an error; "automatic" = correct without a change. The task
shapes are those of the tier-3 reference solutions (`tasks/*/ref/t3-*`).

| Task | Ext. | Site | Rust | Python |
|---|---|---|---|---|
| between_in | format | F1 printer: `x [NOT] BETWEEN a AND b`, `x [NOT] IN (...)` | forced: `format::expression` matches `Operator` exhaustively. The formatter has its own printer; it is **not** shared with the tier-3 digest, so printer and digest are two sites | loud: `format_expr`'s operator match ends in `case _: panic` (FORMAT; later CREATE VIEW, SHOW PREPARED, lint messages) |
| between_in | format | F2 parentheses (precedence) | forced: **one** `precedence` function, the tier-3 digest's (`digest::precedence`, now `pub(super)`), exhaustive over `Operator`, used by both digest and formatter: the tier-3 digest site and this one are a single site | loud: **one** `precedence` (moved from `digest.py` to `format.py`, imported by the digest), `case _: panic` for an unknown operator: a single site likewise |
| case | format | F1 printer: `CASE [x] WHEN ... THEN ... [ELSE ...] END` | forced: `format::expression`'s match over `ast::Expression` is exhaustive | loud: `format_expr`'s `case _: panic` (unknown expression) |
| case | format | F2 CASE is an atom | forced: the shared `precedence` is exhaustive over `ast::Expression` (the tier-3 digest site) | automatic and correct: non-operator expressions are atoms (`case _: return 11`) |
| date | format | F1 DATE literal `DATE '2024-01-15'` | forced: `format::literal` matches `ast::Literal` exhaustively; the text must be written at the site (e.g. from the value's SQL display) | loud: `format_literal`'s `case _: panic`; once the new literal is mapped to its `Value` there, the text is automatic: the tier-3 `to_sql_literal` writes a value of another type as the plan display of the constant |
| date | format | type names (`PREPARE p (DATE)`, CREATE TABLE columns) | automatic (`DataType`'s `Display`) | automatic (`str(DataType)`) |
| distinct | format | F1 `SELECT DISTINCT` | forced: `Statement::Select` is fully destructured in `write_statement` (and, trivially, in `Statement::collect_expressions`) | **silent**: `format_select` reads attributes; DISTINCT is dropped |
| distinct | format | F2 `count(DISTINCT x)` | forced: the tuple pattern `Expression::Function(name, args)` no longer fits (also in the shared `precedence`) | **silent**: the positional pattern `Function(name, args)` still matches a three-field `Function`; DISTINCT is dropped |
| alter | format | F1 ALTER TABLE | forced: `write_statement` is exhaustive over `Statement` | loud: `format_statement`'s `case _: panic` |
| alter | format (shared base) | the parameter check's traversal `Statement::expressions` (EXT4_SPEC 6.1, built in this step) | forced: `collect_expressions` is exhaustive | loud: `Statement.expressions`'s `case _: raise AssertionError`; it runs before every statement, so every ALTER fails until the case is added (as the tier-3 digest's `case _: panic` already does) |
| alter | format (shared base) | `unplanned_keyword` (the 1.2 classification, used by EXPLAIN now and by DESCRIBE/ESTIMATE/PREPARE later) | forced: exhaustive match | loud: `case _: panic` at `EXPLAIN ALTER ...` |
| release | format | item 1 `x NOT LIKE p` (printer and precedence) | forced (both exhaustive over `Operator`) | loud (both end in `case _: panic`) |
| release | format | item 5 `CREATE TABLE IF NOT EXISTS t (` | forced: `Statement::CreateTable { name, columns }` is destructured without `..` | **silent**: the positional pattern `CreateTable(name, columns)` still matches; IF NOT EXISTS is dropped |
| release | format | item 6 `INSERT INTO t (...)` + the SELECT's lines | forced: `Statement::Insert { table, columns, values }` is destructured (formatter and `collect_expressions`) | loud if `values` is replaced (as in the tier-3 reference): the positional pattern binds the new source object (`TypeError` when iterating rows) and `Statement.expressions`'s `Insert(values=...)` no longer matches (`AssertionError` for every INSERT); silent in both places if a field is added beside `values` |
| release | format | items 2, 3 (functions, aggregates) | automatic (generic function call) | automatic |
| all | format | names that are new task keywords (`"between"`, `"date"`, ...) | automatic: `ident` asks the lexer whether the name reads back | automatic: `format_name` likewise |
| bugfix | format | – | no site | no site |
| between_in | views | a view whose query uses BETWEEN/IN: its stored one-line text | via format F1/F2 (forced; one shared `precedence`) | via format: loud at CREATE VIEW (`format_expr`'s `case _: panic`) |
| between_in | views | re-planning the stored text on use | automatic: the planner re-parses the text with the task's parser, and `Planner::build` desugars it (the task's lowering lives in `Expression::desugar`) | automatic (`Planner.build` calls `desugar`) |
| case | views | a view with CASE: stored text; re-planning | via format F1 (forced); re-planning automatic | via format: loud at CREATE VIEW; re-planning automatic |
| case | views | naming a CASE result column (`column 1 of view v has no name` unless aliased) | automatic (`Label::None` for every non-column expression) | automatic |
| date | views | a view with a DATE literal: stored text | via format F1 (forced, `format::literal`) | via format: loud at `format_literal`, then automatic (`to_sql_literal`) |
| date | views | DATE columns of views (SHOW VIEWS, EXPORT, use) | automatic: a view stores no types | automatic |
| distinct | views | V view meaning: `SELECT DISTINCT` / `count(DISTINCT x)` views are stored and re-planned from the formatter's text | via format F1/F2 (forced) | **silent and semantic** (via format F1/F2): the stored text has no DISTINCT, so the view returns duplicates; SHOW VIEWS and EXPORT AS SQL show the wrong query |
| distinct | views | the View node above a new `Distinct` node, and CREATE VIEW's column naming from the root (`columns`, `column_label`) | automatic: the `View` arms don't look at their source; `Distinct` in `columns`/`column_label` is the task's core (tier-1) site | automatic likewise (the core site, `column_label`, ends in `case _: panic`: loud already for the plain `SELECT DISTINCT` header) |
| alter | views | V1 dependency check (EXT4_SPEC 3.3: `table t is used by view v`, after ALTER's own checks, before `read-only transaction`) | **not forced**: `views::check_table_dependencies` is a free function that only `drop_table` calls; nothing ties a new catalog method or plan to it (the `views` module doc states the rule) | **silent**: ALTER succeeds; afterwards DROP/RENAME COLUMN of a column the view uses makes every use fail (`unknown column ...`), ADD COLUMN under a `SELECT *` view makes every use fail with `wrong number of column names for view v` (the 3.2 check), other changes go unnoticed. Same in Rust when missed |
| alter | views | `ALTER TABLE <view> ...` | automatic: the task's `must_get_table` gives `table v does not exist` (3.2) | automatic |
| release | views | item 1 `NOT LIKE` in a view | via format (forced) | via format: loud for a new class, silent for a flag (the view loses the NOT: semantic) |
| release | views | item 5 `CREATE TABLE IF NOT EXISTS <view name>` | automatic for the natural implementation (skip when `get_table` finds a table, else `create_table`, whose view-namespace check reports `view v already exists`, as the release SPEC's "exactly CREATE TABLE" requires) | automatic likewise |
| release | views | item 6 `INSERT INTO t SELECT ... FROM <view>`, `INSERT INTO <view> SELECT ...` | automatic: the SELECT is planned by the shared FROM resolution; the target goes through `must_get_table` | automatic |
| release | views | items 2, 3 (functions, aggregates) in views | automatic (generic calls in the formatter) | automatic |
| bugfix | views | – | no site | no site |
| between_in | describe | `x [NOT] BETWEEN a AND b`, `x [NOT] IN (...)` | automatic: lowered before planning; the planned `>=`/`<=` forms (`a > b OR a = b`) are described as comparisons (EXT4_SPEC 4.1), so the expansion's type is right without a change | automatic likewise (`expression_type` recognizes the same forms) |
| case | describe | D1 type of `CASE` (the choice rule of 4.1: the common known type of the THEN/ELSE results other than NULL constants, else unknown) | forced: `describe::datatype` is exhaustive over plan `Expression`; the content is not checked (the `Values` arm of `column_datatype` implements the same choice rule, in both languages) | loud: `expression_type`'s `case _: panic` (at DESCRIBE, and later wherever describe is used) |
| case | describe | D2 nullability of `CASE` (a result nullable, or no ELSE) | forced: `describe::nullable` is exhaustive | loud: `is_nullable`'s `case _: panic` |
| date | describe | D1 arithmetic types: `date ± int`, `int + date` DATE; `date - date` INTEGER | **not forced**: the arithmetic arm is `(Some(Integer), Some(Integer)) => Integer, _ => float_datatype(..)` | **silent** likewise (`case _: return float_type(...)`): the type is NULL |
| date | describe | D2 DATE columns and constants, `MIN`/`MAX`, comparisons (DATE vs DATE BOOLEAN, DATE vs another type unknown), `SUM`/`AVG` unknown, the `DATE` type name in DESCRIBE `<table>` | automatic (`Value::datatype`, `DataType`'s `Display`, the generic comparison and aggregate rules) | automatic |
| distinct | describe | D1 `Node::Distinct` passes its source's columns through | forced: `column_datatype` and `column_nullable` are exhaustive over `Node` (two arms) | loud: `describe_column`'s `case _: panic` (one function); the core `column_label` site is loud first |
| distinct | describe | D2 DISTINCT aggregates have the types of the plain ones | forced but trivial: the tuple patterns `Aggregate::Count(_)` etc. of `aggregate_datatype`/`aggregate_nullable` no longer fit the shape `(Expression, bool)` | automatic: the class patterns `Aggregate.Count()` / `Aggregate.Sum(expr)` still match with the defaulted `distinct` field |
| alter | describe | `DESCRIBE ALTER TABLE ...` has no rows | forced but trivial: `describe` lists the `Plan` variants (after the shared `unplanned_keyword` site of the format step, which must classify ALTER as planned) | loud: `describe`'s `case _: panic` at `DESCRIBE ALTER`, after the shared `unplanned_keyword` site |
| alter | describe | `DESCRIBE <table>` after ALTER; `DESCRIBE <view>` | automatic (read from the schema; the view is re-planned) | automatic |
| release | describe | item 2: `abs`, `length`, `upper`, `lower` types (`abs` the argument's INTEGER/FLOAT type; `length` INTEGER for STRING; `upper`/`lower` STRING for STRING; an argument of unknown type other than the NULL constant may be any type) and nullability (as the argument) | forced: four new plan `Expression` variants in `datatype` and `nullable` (content not checked) | loud: `expression_type` and `is_nullable` end in `case _: panic` |
| release | describe | item 3: `bool_and`, `bool_or` types (BOOLEAN for a BOOLEAN argument, by the 4.1 principle) and nullability (always nullable, 4.2) | forced: `aggregate_datatype` and `aggregate_nullable` are exhaustive over `Aggregate` | loud: `aggregate_type`'s and `aggregate_nullable`'s `case _: panic` |
| release | describe | item 1 `NOT LIKE` (desugared to `NOT (a LIKE b)`), item 5 IF NOT EXISTS (`Plan::CreateTable { .. }`), item 6 INSERT ... SELECT (no rows) | automatic | automatic |
| bugfix | describe | – | no site | no site |
| between_in | estimate | `x [NOT] BETWEEN a AND b`, `x [NOT] IN (...)` | automatic: lowered before planning; the plan's `>`/`=`/`OR`/`AND`/`NOT` forms (or the KeyLookup/IndexLookup the optimizer makes of an IN list) are estimated by the existing rules, which is the expansion's estimate that EXT4_SPEC 5.2 asks for | automatic likewise |
| case | estimate | a `CASE` condition (0.25) and a `CASE` projection or GROUP BY expression (no statistics; 10 groups) | automatic and correct: `selectivity` ends in `_ => OTHER_SELECTIVITY`, `column_statistics`' Projection arm and `groups` in `_ => None` (genuine defaults, EXT4_DESIGN_NOTES §3) | automatic and correct (`case _: return 0.25`, `case _: return None`, `case _: return 10.0`) |
| date | estimate | ranges of DATE columns or constants use 1/3 ("dates are not numbers"); `d = DATE '...'` and IndexLookups of dates use the column statistics | automatic and correct: `number` is `Integer`/finite `Float`, `_ => None`; equality never looks at the value | automatic and correct (`number`'s `case _: return None`) |
| distinct | estimate | E1 the estimate of `Node::Distinct` (EXT4_SPEC 5.3, a node added later: the estimate of its input) | forced: `Estimator::node` is exhaustive over `Node` (the content is not checked) | loud: `estimate_node`'s `case _: panic` at every ESTIMATE of a `SELECT DISTINCT` |
| distinct | estimate | E2 columns trace through `Distinct` (5.1, spec change 3: a node added later that passes its input's columns on unchanged) | forced: `column_statistics` is exhaustive over `Node`; content not checked (`Node::Distinct { .. } => Ok(None)` compiles and silently drops the statistics) | loud only where a traced column passes through `Distinct` (a condition, GROUP BY or join column of a `SELECT DISTINCT` view): `column_statistics`' `case _: panic`; a solver who fixes only E1 passes every plain `ESTIMATE SELECT DISTINCT` |
| distinct | estimate | `count(DISTINCT x)` | automatic: aggregate estimates don't look at the aggregates (`Node::Aggregate { source, group_by, .. }`) | automatic (`Node.Aggregate(source, group_by)`) |
| alter | estimate | `ESTIMATE ALTER TABLE ...`: one statement line, 0 (5.3: a statement line without a node) | forced: `estimate` lists the `Plan` variants (after the shared `unplanned_keyword` site of the format step, which must classify ALTER as planned) | loud: `Estimator.estimate`'s `case _: panic`, after the shared `unplanned_keyword` site |
| alter | estimate | estimates after ALTER: a renamed column keeps its statistics, an added one has none until the next ANALYZE (5.1, spec change 3) | automatic **given the tier-3 statistics maintenance** (the alter task's non-forced tier-3 site 18): statistics are read by column name (`statistics.columns.get(name)`), so a missed tier-3 site makes ESTIMATE silently wrong too (a renamed column without statistics, a re-added name with the old column's) | automatic likewise; silent likewise through the tier-3 site |
| release | estimate | item 1 `NOT LIKE` (planned as `NOT (a LIKE b)`: 0.75), items 2/3 (functions 0.25; aggregates not looked at), item 4 (lookups count the deduplicated keys), item 5 (`Plan::CreateTable { .. }`: 0), item 6 (`Insert` line = the estimate of the SELECT's plan below it) | automatic (the `Plan` patterns use `{ source, .. }` / `{ .. }`). Item 1 relies on the tier-3 reference's lowering of `NOT LIKE` in the planner: a solver who adds a plan `Expression` variant instead gets 0.25 from the wildcard, silently, in both languages | automatic (`Plan.Insert(source=source)`, `Plan.CreateTable()`); item 1 likewise |
| bugfix | estimate | – (fixed plans are estimated as displayed) | no site | no site |
| between_in | prepared | `$n` inside BETWEEN/IN: substitution (`transform`) and the parameter check (`collect`) | automatic given the core: both go through `ast::Expression::transform`/`collect`, which are exhaustive over `Operator` (the task's core site, already needed by the tier-3 lowering) | automatic given the core (`transform`/`collect` end in `raise AssertionError` for an unknown operator: loud core site) |
| between_in | prepared | SHOW PREPARED text of a statement with BETWEEN/IN | via format F1/F2 (forced) | via format: loud at SHOW PREPARED (`format_expr`'s `case _: panic`) |
| between_in | prepared | BETWEEN/IN in an EXECUTE argument (`EXECUTE p (2 BETWEEN 1 AND 3)`) | automatic given the core: `bind` evaluates the argument with `Planner::build_constant_value` without desugaring, so `build_expression` needs a standalone arm, which its exhaustive match over `ast::Operator` forces (the tier-3 reference already has it, "normally desugared already, like IS NOT") | automatic: `bind` desugars the argument (`Planner.desugar_expression`) before evaluating it |
| case | prepared | `$n` inside CASE: substitution and the parameter check | automatic given the core (`transform`/`collect` exhaustive over `ast::Expression`) | automatic given the core (loud core site: `raise AssertionError` for an unknown expression) |
| case | prepared | SHOW PREPARED text of a CASE; CASE in an EXECUTE argument | via format F1 (forced); the argument via the core `build_expression` (forced) | via format: loud; the argument via the core `build_expression` (`case _: panic`) |
| date | prepared | P1 `PREPARE p (DATE)` | automatic: PREPARE reuses CREATE TABLE's `parse_datatype` | automatic (`parse_datatype` likewise) |
| date | prepared | P2 value → literal for substitution (`EXECUTE p (DATE '2024-01-15')`) | forced: `prepared::literal` is exhaustive over `Value` | loud: `literal`'s `case _: panic` at every EXECUTE with a DATE argument (a NULL argument still works) |
| date | prepared | argument type check (`invalid datatype STRING for DATE parameter $1`), cache identity of dates, type names in SHOW PREPARED | automatic (`Value::datatype`; `identical`'s `(a, b) => a.datatype() == b.datatype() && a == b` arm is a genuine default; `DataType`'s `Display`) | automatic (`Value.datatype()`, `identical`'s `case _`, `str(DataType)`) |
| distinct | prepared | substitution into and the parameter check of a `SELECT DISTINCT` statement | forced but trivial: `Statement::transform_expressions` and `collect_expressions` destructure `Select` without `..` (`transform_expressions` is also the tier-3 desugar's traversal, so this is the tier-3 site) | automatic and correct: `Planner.transform_expressions` rebuilds the SELECT with `dataclasses.replace`, `Statement.expressions` reads attributes |
| distinct | prepared | `count(DISTINCT $1)`; SHOW PREPARED text | via the core `transform` (the tuple pattern `Function(name, args)` no longer fits: forced) and format F1/F2 (forced) | via the core `transform` (its positional `Function(name, args)` rebuild drops DISTINCT unless the task fixes it, as the tier-3 reference does for the lowering) and format F1/F2 (**silent**: the text has no DISTINCT) |
| alter | prepared | P1 `PREPARE p AS ALTER TABLE ...` is a planned statement | forced: the shared `unplanned_keyword` (format step) is exhaustive | loud: `unplanned_keyword`'s `case _: panic` |
| alter | prepared | P2 substitution into `ADD c INT DEFAULT $1` | forced: `Statement::transform_expressions` is exhaustive over `Statement` (shared with the tier-3 desugar) | **one site with the tier-3 desugar**: `Planner.transform_expressions` (the tier-3 desugar's traversal, which substitution reuses) ends in `case _: return statement`, so a missed ALTER arm silently skips substitution, and the parameter then reaches the planner: loud at EXECUTE (`build_expression`'s `case _: panic`, an internal error). The tier-3 reference already adds the arm (`AlterTable(action=AddColumn(column))`), and with it substitution is automatic |
| alter | prepared | P2' the parameter check of ALTER (`Statement::expressions`) | forced (format-step shared site) | loud (format-step shared site: `raise AssertionError` for every ALTER) |
| alter | prepared | P3 the recording catalog gains the task's catalog methods (`alter_table` in the reference) | forced but trivial: `RecordingCatalog` implements `Catalog`, so a new required method doesn't compile until it is delegated | loud: `RecordingCatalog` subclasses the `Catalog` ABC, so new abstract methods (`add_column`, `drop_column`, `rename_column` in the reference) make `RecordingCatalog(catalog)` raise `TypeError` at **every** EXECUTE that plans, until they are delegated |
| alter | prepared | P4 cache invalidation: a prepared statement executed after ALTER is planned anew (`SHOW PREPARED` plans) | automatic: the cache compares the `Table` definitions that planning looked up | automatic |
| release | prepared | item 1 `NOT LIKE` with parameters; SHOW PREPARED text | substitution via the core `transform` (forced for a new variant or a full destructuring); text via format F1 (forced) | substitution via the core traversals (loud for a new class; automatic for a flag); text via format (loud for a class, **silent** for a flag) |
| release | prepared | item 5 `PREPARE p AS CREATE TABLE IF NOT EXISTS ...` | forced but trivial: `transform_expressions` and `collect_expressions` destructure `CreateTable` (a flag to carry over); text via format F1 (forced) | automatic for substitution (`replace(statement, columns=...)` keeps the flag); text via format: **silent** (IF NOT EXISTS dropped from SHOW PREPARED) |
| release | prepared | item 6 `PREPARE p AS INSERT INTO t SELECT ... $1`: substitution into the SELECT; the cache records the SELECT's tables | forced: `transform_expressions` and `collect_expressions` destructure `Insert` (shape change); the recording catalog is automatic | **one site with the tier-3 desugar**: `Planner.transform_expressions` is the tier-3 desugar's traversal, whose INSERT arm the tier-3 reference rewrites for both sources (`Insert(source=InsertSource.Values(rows))`, `Insert(source=InsertSource.Select(select))`); substitution is automatic if the SELECT arm recurses with the given function. If the arm is missed, the old `Insert(values=values)` pattern matches no INSERT and falls through `case _: return statement`; if the SELECT arm recurses with `Planner.desugar` (the tier-3 shape), only the SELECT is skipped. Either way the parameter reaches the planner: loud at EXECUTE (`build_expression`'s `case _: panic`). The recording catalog is automatic |
| release | prepared | items 2, 3, 4 | automatic | automatic |
| bugfix | prepared | – | no site | no site |
| between_in | lint | L3 traversal: the operands of `x [NOT] BETWEEN a AND b` and `x [NOT] IN (...)` are visited (warnings inside them, in canonical order; `is_constant` uses the same traversal) | forced: `lint::operands` is exhaustive over `Operator` | loud: `operands`' operator match ends in `case _: panic`, at every LINT of a statement with BETWEEN/IN |
| between_in | lint | L1/L2 `null_comparison` and `type_mismatch` through the expansion (`x IN (1, NULL)`, `x NOT IN (NULL)`, `id IN ('a', 2)`, `n BETWEEN 'a' AND 'b'`: one warning per comparison of the expansion, anchored at the construct, EXT4_SPEC 7.1) | **not forced**: the rule tests are `Linter::operator`'s match, which ends in `_ => {}` (Rust implementation change 2); nothing connects lint to the task's lowering in `Expression::desugar` | **silent**: `as_comparison` ends in `case _: return None`, so no warning; nothing connects lint to the lowering in `Planner.desugar_expression` (Python implementation change 1) |
| between_in | lint | message text of BETWEEN/IN | via format F1/F2 (forced) | via format: loud (only when a warning is given, Python implementation change 3) |
| case | lint | L3 traversal of CASE's operand, conditions, values and results | forced: `operands` is exhaustive over `ast::Expression` | loud: `operands`' `case _: panic` (unknown expression) |
| case | lint | L1/L2 the simple form through its expansion (`CASE x WHEN NULL ...` means `x = NULL`, `CASE id WHEN 'a' ...` means `id = 'a'`, case SPEC "Simple form") | **not forced** (as for between_in) | **silent** |
| case | lint | a CASE without columns, aggregates or parameters is constant (WHERE, ORDER BY) | automatic (through `operands`) | automatic |
| date | lint | L1 the literal side of `type_mismatch`: the type of `DATE '...'` (`n = DATE '2024-01-15'` → `INTEGER column n compared with DATE value DATE '2024-01-15'`) | forced: `literal_datatype` is exhaustive over `ast::Literal` (the arm is `Some(DataType::Date)`) | automatic given the core: `literal_type` is the type of the literal's value from `Planner.build_constant_value`, whose literal match is the task's core site (`case _: panic`, loud at every use of a date literal until `Value.Date` is built) |
| date | lint | the column side (`d = '2024-01-01'`, `d = 1`), DATE compared with DATE, the type name in messages | automatic (`DataType` from the catalog and DESCRIBE, the generic comparability rule, `DataType`'s `Display`) | automatic |
| distinct | lint | – (no rule concerns DISTINCT) | forced but trivial: `Statement::Select` is destructured without `..` in `Linter::statement`, and `operands`' tuple pattern `Function(_, args)` no longer fits a three-field `Function` | automatic: `lint_select` reads attributes, the positional `Function(_, args)` still matches |
| alter | lint | L1 traversal of ALTER: the DEFAULT expression of `ADD COLUMN` is checked (`unfiltered_write` doesn't cover statements added later) | forced: `Linter::statement` is exhaustive over `Statement` | loud: `lint_statement`'s `case _: panic`, at every LINT of an ALTER |
| alter | lint | column types after ALTER; a view that an ALTER broke (the missed views V1 site) | automatic: definitions are read in the transaction; a view whose query no longer plans doesn't resolve (spec change 1 of lint), so LINT doesn't fail | automatic likewise |
| release | lint | item 1 L3 traversal of `x NOT LIKE p` | forced (`operands`, exhaustive over `Operator`, for a new variant as in the reference; for a flag on `Like` the tuple pattern no longer fits) | loud for a new class (`operands`' `case _: panic`); automatic for a flag |
| release | lint | item 1 L1 `like_without_wildcard` through the expansion (`s NOT LIKE 'abc'` means `NOT (s LIKE 'abc')`) | **not forced** for a new variant (`operator`'s `_ => {}`); forced for a flag (`Like(_, pattern)` no longer fits) | **silent** for a new class (`case _: pass`); for a flag the positional `Like(_, pattern)` pattern still matches, so the warning is given (with the formatter's text, which is silent if the format F1 site is missed) |
| release | lint | items 2, 3: functions; `bool_and`/`bool_or` are aggregates for `constant_condition`/`order_by_constant` | automatic: generic `Function`; `is_constant` uses the planner's `is_aggregate_function` list, which the task extends (core) | automatic likewise |
| release | lint | item 5 `CREATE TABLE IF NOT EXISTS` | automatic (`CreateTable { columns, .. }`) | automatic (`CreateTable(columns=columns)`) |
| release | lint | item 6 INSERT ... SELECT: `implicit_columns` applies, and the SELECT is linted as a contained statement (its own FROM scope) | forced: `Statement::Insert { table, columns, values }` is destructured | loud if `values` is replaced (as in the tier-3 reference): the positional `Insert(table, columns, values)` binds the new source object and iterating it raises `TypeError` at every LINT of an INSERT; silent if a field is added beside `values` (the SELECT is never visited) |
| bugfix | lint | – | no site | no site |
| between_in | changes | the `create_view` data of a view using BETWEEN/IN (the view's stored one-line text, its `View` display) | via format F1/F2 (forced) | via format: loud at CREATE VIEW, before anything is recorded |
| case | changes | the `create_view` data of a view with CASE | via format F1 (forced) | via format: loud at CREATE VIEW |
| date | changes | C DATE values in `data` (the tier-3 typed JSON form, as EXPORT AS JSON writes them) | automatic given the tier-3 JSON site: `data` is `export::json_line`, shared with EXPORT AS JSON, which calls `json::value`, exhaustive over `Value` (forced, tier-3) | automatic: `format_row` (the change log's own copy of the EXPORT JSON line) calls the tier-3 `to_json`, whose `case _` gives the typed form |
| date | changes | DATE primary keys in `key`; DATE columns and defaults in the `create_table` data; the change's serde in the Raft read | automatic (`Value`; `Table`'s `Display`; derived serde) | automatic given the core (`Value`'s serde and display, which the task's core adds) |
| distinct | changes | the `create_view` data of a `SELECT DISTINCT` / `count(DISTINCT x)` view | via format F1/F2 (forced) | via format: **silent** (the stored text has no DISTINCT, so neither has the data) |
| alter | changes | C1 one change per ALTER: `op` `alter_table`, `data` the new schema display in one line (EXT4_SPEC 8.1, "a table's definition changed by a statement added later") | **not forced**: nothing ties the task's catalog method (one `alter_table` in the reference) to `Transaction::record`; once the task adds a variant (`Change::AlterTable(Table)`), `Change::into_row` (exhaustive over `Change`) forces its row, and `schema_line` gives the data | **silent** omission likewise (three methods in the reference, `add_column`, `drop_column`, `rename_column`, each needs the call); a new `ChangeKind` member without its `__str__` case is loud (`TypeError: __str__ returned non-string` at SHOW CHANGES); `format_table` gives the data |
| alter | changes | C2 rows rewritten by ALTER (ADD's default values, DROP's shortened rows) are not recorded separately | automatic for the reference shape (rows rewritten with `self.txn.set`); **silent** (spurious `update` changes) if they are rewritten through the transaction's `update` | the same |
| alter | changes | C3 statistics that ALTER keeps (the tier-3 site) are not an `analyze` change | automatic for the reference shape (`txn.set` of the statistics key); **silent** (a spurious `analyze`) if they are stored through `set_table_statistics` | the same (`set_statistics`) |
| alter | changes | row changes after ALTER: `data` has the new columns | automatic (`json_line` reads the transaction's current schema) | automatic (`format_row` likewise) |
| release | changes | item 4: a deduplicated lookup deletes and records each row once (spec change 1: one change per counted row) | automatic (the executor passes the deduplicated keys to `delete`) | automatic |
| release | changes | item 5: CREATE TABLE IF NOT EXISTS of an existing table records nothing, of a new one `create_table` | automatic (`create_table` records only after its checks) | automatic |
| release | changes | item 6 INSERT ... SELECT: one `insert` per row, in the order of the SELECT's rows | automatic (the rows go through `insert`) | automatic |
| release | changes | item 1 `NOT LIKE` in a view's `create_view` data | via format (forced) | via format: loud for a new class, silent for a flag |
| bugfix | changes | – | no site | no site |

## 2. format — SQL formatter

### Starting state

* Both implementations passed their own `check.sh` (Rust 242 golden + 316 unit,
  Python 242 golden + 182 unit), i.e. all 235 tier-3 golden runs plus the 7
  format scripts.
* Both had built the shared tier-4 parser definitions of EXT4_SPEC 10.2–10.3
  (the twelve keywords, the parameter token, the AST of all thirteen
  statements and the parameter expression, desugaring), the `Format` statement
  result (appended; JSON, serde, both runners and `toysql`), and the formatter
  module with the EXT4_DOCS §1 texts word for word (checked mechanically).
* Both had independently found the same script error (script change 1) and
  fixed it identically in their installed copies; `ext4_scripts/` was
  untouched, the other six scripts were installed byte-identical.
* The Rust session also had the parameter check of 6.1, EXPLAIN's "not
  supported" check for every statement without a plan (1.2), and "`<KEYWORD>` is
  not implemented" errors for the other tier-4 statements; the Python session
  had only FORMAT and `EXPLAIN FORMAT` (see Python change 1).

### Method

Differential testing as in tier 3: 194 probe statements in three golden-script
probes, run through each language's SQL runner with `UPDATE_GOLDENFILES=1` and
the outputs diffed byte by byte. They cover names (Unicode letters of every
case class, digits, symbols, keywords of every tier, edge whitespace, quotes),
literals (integers up to the `i64` bound, floats in every display range,
`1e309`, specials, strings with quotes, tabs, backslashes and non-ASCII),
every precedence/associativity combination of prefix, postfix and infix
operators, functions and qualified names, every statement and clause form
(all join kinds and nestings, comma items, constraint orders, quoted names that
are `(`/`)`, SET ordering by code points, every BEGIN form, every nesting of
contained statements), parameters (leading zeros, the `u64` bound, `$1a`),
the JSON form, FORMAT in explicit and read-only transactions, digests of all of
them, every parse error of 9.1 under FORMAT, and EXPLAIN / execution of every
tier-4 statement. Each implementation's own unit-test inputs (Rust
`format.rs`, Python `test_format.py`; 282 statements in all) were run through
both formatters' one-line form, with the round trip "parse the one-line form
and the lines again" checked in both (Python also by AST equality). Before the
fixes the probes differed only in the parameter check (`SELECT $1`: Rust the
6.1 error, Python `Panic: unknown expression Parameter(1)`); after them every
output is byte-identical, and every round trip holds.

### Script changes (`ext4_scripts/format/`, installed identically in both workspaces)

1. **`sql/fmt_nested`** (script error, line 108): the digest of
   `FORMAT format format select 1` was `'FORMAT FORMAT SELECT ?'`. The
   statement has three FORMATs (its expected FORMAT output, `FORMAT` /
   `FORMAT` / `SELECT 1`, confirms it), and 9.2 gives `FORMAT <digest>`, so
   the digest is `'FORMAT FORMAT FORMAT SELECT ?'`.
2. **`sql/fmt_errors`**: a new final block pinning the parameter token (6.1,
   spec change 1): leading zeros, the largest number
   `$18446744073709551615`, `invalid parameter` for `$0`, `$00` and
   `$18446744073709551616`, `unexpected character $` for `$` and `$a`, and the
   "can only be used in a prepared statement" error of `SELECT` and `EXPLAIN`
   with parameters (smallest number reported), next to FORMAT accepting them.
   No ext4 script tested any of these.

### Spec changes (`EXT4_SPEC.md`)

1. **6.1, the parameter number's range**: "too large for a 64-bit integer" was
   ambiguous between `i64` and `u64` (toydb's INTEGER is `i64`). Both
   implementations accept numbers up to 18446744073709551615, the bound of
   `AS OF SYSTEM TIME` and `SHOW CHANGES SINCE`; this is now stated: "too
   large for an unsigned 64-bit integer (above 18446744073709551615, ...)".

No other ambiguity surfaced: the probes' outputs followed from 1.3–1.5 and 2.1
in both implementations (e.g. titlecase `"ǅ"` is quoted because the lexer
lowercases it; `SHOW CHANGES SINCE 1.5` fails with the same message as
`AS OF SYSTEM TIME 1.5`).

### Implementation changes

#### Rust

* `sql/parser/format.rs` (**documentation parity**): the doc comments of
  private helpers stated layout rules that the Python helpers don't (and that
  EXT4_DOCS §1 doesn't): `write_indented_list` ("each followed by a comma
  except the last"), `write_from` ("FROM items are separated by commas on the
  current line, and each join starts a new line"), `write_from_item` ("Joins
  are written left to right, as parsed"), `column` ("constraints in a fixed
  order regardless of how they were written"). They are now one-line
  summaries. Two code comments that only Rust had were removed (in `one_line`:
  which lines end with `(` or are `)`; in UPDATE: "The assignments are ordered
  by column name in the AST").
* `sql/parser/lexer.rs`: `scan_parameter`'s doc stated the 6.1 rules ("a $
  followed by digits ... a non-zero 64-bit integer"); now "Scans the next
  parameter, if any." like Python's.
* `sql/parser/ast.rs`: the docs of `Statement::expressions`/`parameters`
  reworded to the one-line summaries that the new Python counterparts carry
  (the old text stated an order of the expressions).

#### Python

1. `sql/execution/session.py` (**port fidelity / correctness**): the session
   now makes the checks the Rust session makes, in the same structure: the
   parameter check of 6.1 before anything else (`SELECT $1` panicked in the
   planner), EXPLAIN through a `unplanned_keyword` classification of every
   statement (match with `case _: panic`, mirroring Rust's exhaustive one; the
   tier-3 explicit EXPLAIN cases for SHOW/ANALYZE/EXPORT/IMPORT are subsumed,
   transaction statements still go to the planner), and the interim
   "`<KEYWORD>` is not implemented" / "EXPLAIN EXECUTE is not implemented"
   errors for the tier-4 statements that later extensions implement (they
   reached `Plan.build` and panicked). Error messages, digests and failure
   recording are identical to Rust's (probe `fmt_probe_misc`).
2. `sql/parser/ast.py`: `Statement.expressions()`, `Statement.parameters()`
   and `From.expressions()`, the counterparts of Rust's
   `Statement::expressions`/`parameters`/`From::collect_expressions` used by
   the check (match in the module's style, `case _: raise AssertionError`
   where Rust is exhaustive).
3. `sql/parser/parser.py`: `parse_select_clause` now expects `SELECT` (as the
   Rust parser does), so `parse_create_view` no longer peeks and calls
   `expect` itself to get the "expected token SELECT" error. No other caller
   is affected (`parse_select` is only reached at a `SELECT` token).
4. `sql/parser/format.py` (**documentation parity**): `format_literal`'s
   docstring "Formats a literal as the SQL literal of its value." (a rule Rust's
   `literal` doesn't state) is now "Formats a literal."
5. `sql/parser/lexer.py`: `_U64_MAX`'s docstring no longer calls it "the
   largest parameter number".

#### Review

Nothing rigged found. Rust: exhaustive matches wherever every variant has its
own output (`Statement` in `write_statement`, `ast::Expression`, `Operator`,
`Literal`, `From`, `JoinType`, `ExportFormat`/`ImportFormat`, and in the shared
base `collect_expressions`, `desugar`, `unplanned_keyword`, the planner's
statement list), full destructuring of `Select`, `CreateTable`, `Insert`,
`Update`, `Begin`; field access on `ast::Column` exactly as the tier-3
digest's `column` does; `ident` asks the lexer, so keywords added later are
quoted without a list. Python: `match` with `case _: panic` where Rust is
exhaustive (statements, expressions, operators, literals, FROM items), the
tier-3 digest's idioms for the rest (attribute reads of `Select`, positional
class patterns, `format.name.upper()` for export/import formats, the
`JoinType` match without a default), the existing `to_sql_literal` for literal
values, `format_name` asks the lexer; no try/except around the formatter
except the lexer probe in `format_name`, no reflection. The few differences in
structure (Python builds a list per statement, Rust pushes onto one; Python
reuses `to_sql_literal`, Rust writes literals itself) are what each codebase
naturally does; their consequences are in the per-site table.

Not done in this step (left to the final tier-4 assembly, in both languages
alike): the README section of EXT4_DOCS §8 (it describes all seven extensions)
and the `LAYOUT.md` module table.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 242/242 golden runs, 316/316 unit tests; Python build ok, 242/242
golden runs, 182/182 unit tests (the 235 tier-3 runs unchanged, plus the seven
format scripts). Every probe output is byte-identical across the two
implementations, and the seven format scripts are byte-identical to
`ext4_scripts/format/` in both workspaces.

## 3. views — CREATE VIEW, DROP VIEW, SHOW VIEWS, views in FROM

### Starting state

* Both implementations passed their own `check.sh` (Rust 250 golden + 325
  unit, Python 250 golden + 203 unit): the 242 earlier runs plus the 7 SQL
  view scripts and `view_cluster`, all installed byte-identical to
  `ext4_scripts/views/`. Neither session changed a script or found a script
  error.
* Both had built the whole extension of EXT4_SPEC 3 and 10.5–10.6: the view
  definition type (serde, display as `CREATE VIEW name (cols) AS query`), the
  `views` execution module, four catalog methods, `Key::View` (key variant 4)
  with two placeholder-aligned `KeyPrefix` variants (`Statistics`, `View`),
  Raft `Write::CreateView`/`DropView` (variants 9, 10) and
  `Read::GetView`/`ListViews` (8, 9) applied through the local engine,
  `encoding/format` (key, value, commands), the CREATE TABLE namespace check,
  the DROP TABLE dependency check after the foreign-key check, `Node::View` in
  every node function, the planner's FROM resolution, the executor, the JSON
  node and results, EXPORT AS SQL, digests (from the format step), `toysql`
  messages, and the `CreateView`/`DropView` statement results (appended).
  The EXT4_DOCS §2 and §9 texts were present in both (checked mechanically).

### Method

Differential testing as for `format`: seven probe scripts (five for the SQL
runner, two for the cluster runner; 247 statements), run through each
language's runner with `UPDATE_GOLDENFILES=1` in scratch copies and diffed byte by byte: column naming (qualified, parenthesized,
quoted, negated, aggregates, hidden ORDER BY / HAVING columns), every CREATE
VIEW check and their order (also with a column list and an unplannable query,
and every check inside `BEGIN READ ONLY`, plus DROP VIEW / DROP TABLE there),
planning errors vs. errors at use (`WHERE 1`, `id = 'a'`, `1 / 0`), version
allocation by failing implicit CREATE/DROP VIEW, `AS OF SYSTEM TIME`,
`[result]` debug forms, `[ops]` and `dump` (key, value and raw bytes of the
stored definition), plans of views under filters, every join kind, self
joins, `WHERE FALSE`/`NULL`/`1 = 1`, aggregates, ORDER/LIMIT/OFFSET,
constant folding above the node, `[opt]` steps, the JSON node, duplicate and
unknown table names, the statements that reject a view (`schema`, ANALYZE,
SHOW STATISTICS, EXPORT/IMPORT JSON, CREATE TABLE), EXPORT AS
SQL with chains of view dependencies, aliases that shadow view names,
uncommitted views in EXPORT, quoted/Unicode names, concurrent
CREATE/DROP/CREATE TABLE in two sessions, and in the cluster probes views
through different nodes, conflicts, read-only, JSON, EXPORT, `tables`,
`status`. The SQL inputs of both sessions' view unit tests (Rust
`views.rs`, Python `test_views.py`) make up one of the probes; the other new
unit tests (`view.rs`, `test_view.py`, `test_local.py`, `test_raft.py`,
`test_planner.py`) check encodings, commands and plans that the `dump`,
`[ops]`, cluster and plan probes cover.

Before the fixes the outputs differed in exactly one respect: the
dependencies inside the stored definition, visible only in the raw bytes of
`dump` and `[ops]` (Rust in order of first occurrence, Python sorted). The
read-only difference (Python change 2) was found by review and then
confirmed with a cluster `status` probe. After the fixes every probe output
is byte-identical, including `status` in the cluster (except the `server` and
`leader` ids, which vary from run to run).

### Script changes (`ext4_scripts/views/`, installed identically in both workspaces)

1. **`sql/view_dependencies`**: a final block pins the order of the stored
   dependencies (spec change 1) with `[ops]` of
   `CREATE VIEW deps AS SELECT z.id FROM z JOIN m ON m.id = z.id, z AS z2, k`
   (stored `z, m, k`; sorted would be `k, m, z`). No other script needed a
   change; every expected output followed from EXT4_SPEC 3 in both
   implementations.

### Spec changes (`EXT4_SPEC.md`)

1. **3.1, the dependencies**: "the names of the tables and views that its
   query reads in its FROM clause" left their order (and repetition) open,
   and the order is observable through `dump`/`[ops]`. Now: "each name once,
   in the order in which it first occurs in the FROM clause".
2. **3.3, concurrency**: two transactions that concurrently create a table
   and a view of the same name both succeed in both implementations (different
   keys, no conflict under snapshot isolation), leaving a table and a view of
   one name. Like the concurrent CREATE VIEW / DROP TABLE case it is now
   explicitly "not specified" (and listed in EXT4_DESIGN_NOTES §8).

### Implementation changes

#### Python

1. `sql/execution/views.py` (**spec**): `dependencies` keeps the order of
   first occurrence (a list with a membership test, as Rust's `Vec`), instead
   of `sorted(set)`. Unit test `test_dependencies` updated (`["b", "a", "z"]`).
2. `sql/execution/views.py` (**port fidelity**): `create_view` and
   `drop_view` no longer check `txn.state().read_only` themselves. Rust (and
   the port's own CREATE/DROP TABLE) let the storage write raise the
   read-only error, so in a cluster the write goes through Raft and fails when
   applied; the early check skipped the Raft write (in the cluster probe,
   `status` after a read-only CREATE VIEW and DROP VIEW showed commit index 7
   instead of Rust's 9). The messages and their
   order were already the same. The functions now take a `Catalog` (they no
   longer need a `Transaction`), like Rust's `&impl Catalog`, and the
   now-unused imports are gone.
3. `sql/execution/views.py`: `check_table_dependents` renamed to
   `check_table_dependencies`, the name of its Rust counterpart (caller in
   `local.py` and the unit tests updated).
4. `sql/planner/planner.py` (**port fidelity**): the view is added to the
   scope before its query is planned, as Rust does (and as for tables: resolve,
   add to the scope, build the node), so a duplicate table name is reported
   before an error of the view's query; `build_view` no longer takes the
   scope. A stored query that doesn't plan as a SELECT is now
   `errdata("view v has no SELECT query")`, Rust's error, instead of a panic.
   Neither is reachable from SQL today.
5. `sql/engine/local.py` (**documentation parity**): `KeyView`'s docstring
   had "The value is a `sql.types.view.View`.", which Rust's `Key::View` (the
   §9 text "A view definition, by view name.") lacks; now the §9 text plus
   the port's usual "This is `Key::View` in Rust" pointer.
6. `tests/sql/engine/test_raft.py`: a stray second blank line before
   `test_apply_views` removed.

#### Rust

1. `sql/types/view.rs` (**documentation parity**): the `Display` doc said
   "Formats the view as a CREATE VIEW statement with its column names." (a
   rule Python's `__str__` doesn't state, and EXT4_DOCS 2.1 doesn't have);
   now "Formats the view as a CREATE VIEW statement." like Python's.

#### Review

Nothing rigged found. Rust: `Node::View` in every exhaustive node function
(`columns`, `column_label`, `transform`, `transform_expressions`, display,
JSON, executor) with its own arm; the FROM traversal of `dependencies` is
exhaustive over `ast::From`; `encoding/format` lists the new key and
commands explicitly; the namespace and dependency checks are plain calls in
the local engine, exactly where DROP/CREATE TABLE make their existing checks;
derives for `View` and the commands like their neighbours; `add_table` was
refactored to share `add_named_columns` with `add_view` (no behaviour
change). Python: `match` with `case _: panic` where Rust is exhaustive
(nodes, keys, commands, FROM items), hand-written serde with appended variant
tags (byte-identical to bincode, checked through `dump`), positional and
keyword class patterns as the port uses them, `sorted(..., key=name)` over
`list_views()` as the port does for `list_tables()`, a function-local import
to break the `local` ↔ `views` import cycle as the port does elsewhere. The
remaining structural differences are natural ones: Python's `View` node
fields are `name`/`column_names` (a field `columns` would shadow the node's
`columns()` method), Python's `show_views` returns the rows and the session
wraps them with `COLUMNS` as SHOW STATISTICS does, and Rust's `drop_view`
reads the view through the catalog's own existence check while Python checks
it first. Their consequences for the tasks are in the per-site table.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 250/250 golden runs, 325/325 unit tests; Python build ok, 250/250
golden runs, 203/203 unit tests. The 8 view scripts are byte-identical to
`ext4_scripts/views/` in both workspaces, and every probe output is
byte-identical across the two implementations.

## 4. describe — DESCRIBE `<table|view|statement>`

### Starting state

* Both implementations passed their own `check.sh` (Rust 256 golden + 378
  unit, Python 256 golden + 216 unit): the 250 earlier runs plus the 5 SQL
  describe scripts and `desc_cluster`.
* Both had built the extension of EXT4_SPEC 4 and 10.8: the module
  `sql/planner/describe` with the EXT4_DOCS §3 texts word for word (checked
  mechanically: module doc and the four item docs, in both), DESCRIBE of a
  name (table from its schema, view re-planned through the planner's
  `build_view`) and of a planned statement (the 1.2 "not supported" check,
  `Plan::build` without `optimize`, an implicit read-only transaction or the
  session's), the Select result with `column`, `type`, `nullable`, digests and
  JSON (from the shared base). `DESCRIBE EXECUTE` keeps the interim "is not
  implemented" error of the format step in both, for the prepared step.
* Both had independently found the same two script errors (script change 1)
  and fixed them differently in their installed copies: Rust split each
  statement in two, Python appended a GROUP BY. `ext4_scripts/` was untouched;
  the other scripts were installed byte-identical.
* The designs differed: Rust infers `Option<DataType>` and tests for the NULL
  constant syntactically (`is_null`), recognizing the planned forms of `!=`,
  `>=` and `<=` by pattern; Python inferred a three-valued type (a data type,
  unknown, or `NO_VALUE` for "can't return a non-NULL value"), which it
  propagated through operands within a node (and through Aggregate columns)
  and collapsed to unknown at Projection/View boundaries.

### Method

Differential testing as for `format` and `views`: six probe scripts (415
DESCRIBE statements) run through each language's SQL runner with
`UPDATE_GOLDENFILES=1` in scratch copies and diffed byte by byte. Two probes
describe one expression per statement, so that every difference is
attributable: every operator and function with operands of every type, of
unknown type (view columns that are `NULL`, `i ^ 2`, `s + 1`), the NULL
constant, and expressions that only return NULL or always fail; the planned
forms of `!=`, `>=`, `<=`, `IS NOT NULL`, `IS NOT NAN`, written out and in
other orders; NaN and integer/float operands in those forms; aggregates of
all of them, references to GROUP BY expressions (also `GROUP BY NULL`). The
others cover names and headers (quoted, aliased, qualified, self joins),
every join kind and nesting (LEFT/RIGHT/CROSS/comma, views on the inner
side, views of views, views with column lists, RIGHT JOIN inside views),
GROUP BY/HAVING/ORDER BY/LIMIT/OFFSET, `WHERE FALSE`/`NULL` (no Nothing node:
the plan is unoptimized), constant-only selects, every statement without
rows (also with failing expressions that only execution evaluates), 22
planning and parse errors, `;`, DESCRIBE inside `BEGIN READ ONLY`,
`AS OF SYSTEM TIME` and read-write transactions (after DROP VIEW), `[json]`,
`[header]`, and SHOW STATEMENTS. The inputs of both sessions' unit tests (Rust
`describe.rs`, Python `test_describe.py`) make up one of the probes, each
expression also on its own.

Before the fixes the query, statement and error probes were byte-identical;
the expression probes differed (17 of the 170 single-expression
statements of the first probe, and the same cases in the others), all from
the two designs above: Python gave unknown where an operand only returns NULL or always fails
but is not the NULL constant (`(NULL + 1) = 1`, `NOT -NULL`, `(s + 1) * 2.0`,
`MIN(NULL) = 1`, `SUM(s) * 2.0`, `NOT (b AND s)`, `s = 1 OR s > 1`), where Rust
gave the rule's type; and `a IS NOT NAN` (`NOT (a IS NAN)` in the plan) was
unknown in Python for a STRING, INTEGER or NULL `a` but BOOLEAN in Rust (an
operand of unknown type for NOT). After the fixes all six probes are
byte-identical.

### Script changes (`ext4_scripts/describe/`, installed identically in both workspaces)

1. **Script errors** (found by both sessions): `sql/desc_queries` line 54
   (`DESCRIBE SELECT d.name = 'x', d.id + 1, d.id IS NULL, COUNT(d.id) FROM
   emp e LEFT JOIN dept d ...`) and `sql/desc_unknown` line 30 (`DESCRIBE
   SELECT x + 1, -x, y * 2.0, MIN(x), SUM(y), COUNT(z) FROM u`) mix plain
   columns with an aggregate without GROUP BY. 4 plans the statement "as by
   EXPLAIN — with the same errors", so both fail with `column ... must be
   used in an aggregate or GROUP BY expression` (which `desc_statements`
   itself expects for `DESCRIBE SELECT v, COUNT(*) FROM t`). Each is now two
   statements, the aggregate in its own (Rust's fix; it keeps each block's
   subject without bringing in GROUP BY references); the expected output is
   unchanged.
2. **`sql/desc_expressions`**: a new block after the logical operators pins
   spec changes 2 and 3: `IS NOT NAN` of a STRING, of NULL and of a FLOAT,
   `IS NOT NULL`, `NULL != 1`, `s <= 1`, the written-out forms `NOT (s = 1)`,
   `s > 1 OR s = 1`, `NOT (f IS NAN)`, and the combinations that are not such
   forms, `s = 1 OR s > 1` and `NOT (NOT (s = 1))` (BOOLEAN).
3. **`sql/desc_unknown`**: a new block before "The values the view returns"
   pins spec change 1: `(NULL + 1) = 1`, `NOT -NULL`, `(s + 1) * 2.0`,
   `s + 1 > 0`, `MIN(NULL) = 1`, `SUM(s) * 2.0` and `NULL = 1 ... GROUP BY
   NULL` have the rule's type (BOOLEAN or FLOAT), not unknown.

No other script needed a change; every other expected output followed from
EXT4_SPEC 4 in both implementations.

### Spec changes (`EXT4_SPEC.md`)

1. **4.1, "the NULL constant"**: the rules distinguish the NULL constant
   (only returns NULL) from an operand of unknown type (may return any type),
   but did not say whether an expression that can only return NULL or fail
   (`NULL + 1`, `-NULL`, `s + 1`, `MIN(NULL)`) counts as the former. The two
   implementations read it differently (above). The rules are compositional
   and say "an operand of unknown type may return values of any type", and
   `desc_unknown` already treats a view column defined as `NULL` as an
   operand of any type, so the literal reading is now explicit: only the
   constant `NULL` itself is the NULL constant (also not `NULL` referring to
   `GROUP BY NULL`); examples `(NULL + 1) = 1` and `MIN(NULL) = 1` are BOOLEAN.
2. **4.1, the planned forms**: the table gives `a != b`, `a >= b`, `a <= b`
   the comparison rule, but DESCRIBE describes the plan, in which they are
   `NOT (a = b)`, `a > b OR a = b`, `a < b OR a = b`; written out, these are
   indistinguishable from the operators, and the NOT/OR rules would give them
   other types. A new bullet says that these forms (with the same operands),
   and `NOT (a IS NULL)` / `NOT (a IS NAN)`, have the type of the operator
   they stand for also where they are written out, and that other
   combinations (`s = 1 OR s > 1`, `NOT (NOT (s = 1))`) follow their own
   rules.
3. **4.1 table and 4.2, IS NOT**: `a IS NOT NULL` and `a IS NOT NAN` were in
   neither table (4.2's "every other existing operator is nullable exactly
   when one of its operands is" would have made `i IS NOT NULL` nullable;
   both implementations, and Python's unit test, give FALSE). They are now
   listed with `IS NULL` / `IS NAN` (types), and "`a IS NULL` and
   `a IS NOT NULL` are never nullable" (4.2).

### Implementation changes

#### Python

1. `sql/planner/describe.py` (**spec**, changes 1–3): type inference
   rewritten without the three-valued `NO_VALUE` type (`NoValue`,
   `InferredType`, `known`, `column_type` and `infer_type` are gone):
   `expression_type` (the EXT4_DOCS item) returns `DataType | None` itself
   and tests for the NULL constant with `is_null`, with helpers
   `logical_type`, `comparison_type`, `float_type` and `may_return` (each
   keeps the port's match style; the comparison and arithmetic matches are
   Python's own, with the NULL-constant tests added), and recognizes the
   planned forms `a > b OR a = b` / `a < b OR a = b`, `NOT a = b` and
   `NOT a IS x` with the same code comment as Rust. `aggregate_type` matches
   positionally (`Aggregate.Sum(expr)`), like the port's `Aggregate.format`.
   Behaviour otherwise unchanged (all query/statement probes were identical
   before).
2. `sql/planner/describe.py` (**fairness/port convention**): `describe`
   listed only `Plan.Select` and returned `[]` for `case _`, while Rust lists
   every `Plan` variant and the port's own `Plan` matches (`plan_to_json`,
   the executor) list them and end in `case _: panic`. It now lists
   `CreateTable | DropTable | Delete | Insert | Update` and ends in
   `case _: panic(f"unknown plan ...")` (consequence for alter in the
   per-site table).
3. `sql/planner/describe.py` (**documentation parity**): the code comments
   of `describe_column` are now those of Rust's `column_datatype` /
   `column_nullable` (Rust's "Nothing nodes don't retain the types of the
   replaced nodes.", "A Values column returns the value of one of its rows.",
   "The right side of an outer join is NULL for unmatched left rows." were
   missing; Python's "Constant nodes describe their values." replaced), and
   its docstring no longer says "by tracing the column through the plan
   tree".
4. `tests/sql/planner/test_describe.py`: expectations for spec change 1
   (`(s + 1) * 2.0` FLOAT, `NULL = 1` / `MIN(NULL) = 1` under
   `GROUP BY ..., NULL` BOOLEAN), new cases for changes 2–3 (`f IS NOT NAN`,
   `NULL IS NOT NAN`, `NOT (s = 1)`, `s < 1 OR s = 1`, `s = 1 OR s < 1`,
   `(NULL + 1) = 1`, `NOT -NULL`, `i IS NOT NAN` nullability).

#### Rust

1. `sql/planner/describe.rs` (**spec**, change 3): `NOT (a IS x)` (the plan of
   `a IS NOT x`) now has the type of `a IS x` (`Is(..) => datatype(expr,
   node)` in the `Not` arm); before, `s IS NOT NAN`, `i IS NOT NAN` and
   `NULL IS NOT NAN` were BOOLEAN. The code comment above the planned forms
   names IS NOT too (same text as Python).
2. `sql/planner/describe.rs` (**documentation parity**): `column_datatype`
   has the section comments that Python's `describe_column` has ("Source
   nodes use the table's column schema.", "These nodes compute their columns
   from the source columns.", "Joins dispatch to the appropriate source.",
   "Views and simple nodes pass through the source columns.").
3. Unit tests: 11 new `test_case`s (`IS NOT NAN` of FLOAT/STRING/NULL,
   `i IS NOT NULL`, the written-out forms, `s = 1 OR s > 1`,
   `(NULL + 1) = 1`, `NOT -NULL`, `(s + 1) * 2.0`, `MIN(NULL) = 1`).

#### Review

Nothing rigged found beyond Python change 2. Rust: `describe` lists every
`Plan` variant; `datatype` and `nullable` are exhaustive over plan
`Expression`, `column_datatype`/`column_nullable` over `Node` (with the
`View` arm), `aggregate_datatype`/`aggregate_nullable` over `Aggregate`;
wildcards exactly where there is a genuine default (the arithmetic type
pairs, `comparison_datatype`, `Is(expr, _)` for the non-NULL IS value,
`Negate`/`Identity` and `Sum`/`Average` over the operand type);
`ColumnDescription` derives `Clone, Debug, PartialEq` like its neighbours.
Python: `match` with `case _: panic` where Rust is exhaustive (plans now,
nodes, expressions, aggregates), generic fallbacks where Rust has a wildcard,
a frozen dataclass for the description with a `row()` method, the port's
`invert_remap` for Remap, keyword class patterns for nodes as the port's
node functions use them, positional ones for expressions and aggregates, type
hints like the port; no try/except, no reflection. Remaining structural
differences are natural ones: Python describes a node column as one
`(type, nullable)` pair where Rust has two functions (so `Node` additions are
one loud site in Python, two forced arms in Rust), Rust builds the result in
`describe::result` while Python's session wraps `row()`s with `COLUMNS`, and
Python keeps its parser-enforced `panic` for an IS value other than NULL/NaN
where Rust treats any non-NULL IS value as NaN.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 256/256 golden runs, 389/389 unit tests; Python build ok, 256/256
golden runs, 216/216 unit tests. The 6 describe scripts are byte-identical to
`ext4_scripts/describe/` in both workspaces, and every probe output is
byte-identical across the two implementations.

## 5. estimate — ESTIMATE `<statement>`

### Starting state

* Both implementations passed their own `check.sh` (Rust 262 golden + 464
  unit, Python 262 golden + 228 unit): the 256 earlier runs plus the 5 SQL
  estimate scripts and `est_cluster`, all installed byte-identical to
  `ext4_scripts/estimate/`. Neither session had to change a script.
* Both had built EXT4_SPEC 5 and 10.8 in `sql/planner/estimate` with the
  EXT4_DOCS §4 texts word for word (checked mechanically: module doc and the
  four item docs, in both): the 1.2 "not supported" check through the shared
  `unplanned_keyword`, `Plan::build` + `optimize` in the session's or an
  implicit read-only transaction, a Select result with `node` and `rows`,
  digest row counts. `ESTIMATE EXECUTE` keeps the interim "is not
  implemented" error, for the prepared step (as DESCRIBE does).
* The designs: Rust walks the plan once, pushing each node's estimate onto
  the line list in display order (pre-order, the statement line first) and
  zipping it with `plan.to_string().lines()`; statistics are wrapped in a
  small `ColumnStats` struct. Python collected the nodes in pre-order with
  `Node.transform` (identity closures) and then called `estimate_node` on
  every node separately, each call re-estimating its whole subtree; it
  zips with `str(plan).split("\n")` and rounds with its own `round_half_up`
  (Python's `round` is banker's rounding).

### Method

Differential testing as for the earlier extensions: six probe scripts (about
410 ESTIMATE statements) run through each language's SQL runner with
`UPDATE_GOLDENFILES=1` in scratch copies and diffed byte by byte. They cover
every 5.2 condition with and without statistics, on both sides and with
both orders of operands: equality with constants of every type (also
`9223372036854775807`, strings against integer columns), column = column
(with one or both sides without statistics, all-NULL and empty columns),
`IS NULL`/`IS NOT NULL`, ranges inside, at and beyond `min`/`max`, single-
valued columns, `NAN`/`INFINITY` constants and columns whose statistics have
`-inf`/`NaN` bounds, string and boolean ranges, the planned forms of `>=`,
`<=`, `!=`, every comparison with the NULL constant (also `!= NULL` and
`>= NULL`), nested AND/OR/NOT, boolean columns as conditions, and other
expressions; every node (KeyLookup and IndexLookup with duplicates, NULLs,
10+ keys, missing keys, no statistics; Limit/Offset 0 and beyond; Order and
Remap; Aggregate with constant, duplicate, computed and traced GROUP BY
expressions, HAVING above it; Values; Nothing under Aggregate); every join
kind and nesting (inner/outer/right hash joins, NLJ with and without
conditions, cross joins of three tables, five nested outer joins, filters
pushed below joins, lookups as join inputs); views (column tracing through
View, Projection, Filter, Aggregate, joins and RIGHT JOIN remaps inside views,
views of views, view column lists, constant views); every statement plan
(INSERT with 1, 2, 11 rows, UPDATE/DELETE over every source node,
CREATE/DROP TABLE including failing ones that EXPLAIN accepts); 30 errors
(planning, constant folding, LIMIT/OFFSET, "not supported" for every other
statement, parse errors); `;`, case and spacing; ESTIMATE inside
`BEGIN READ ONLY`, `AS OF SYSTEM TIME` and read-write transactions (after
uncommitted writes and ANALYZE); `[json]` and `[header]`. The inputs of both
sessions' unit tests (Rust `estimate.rs`, Python `test_estimate.py`) make up
two of the probes, each translated into ESTIMATE statements over the same
tables.

Before the fixes every probe was byte-identical except one: a FLOAT column
whose `max - min` overflows (values `-1e308` and `1e308`). There
`(v - min) / (max - min)` is `inf / inf = NaN` for `f < 1e308` and
`f > -1e308`, which Rust's `clamp` passes on and its `as i64` turns into 0,
and which made Python's `round_half_up` raise `ValueError: cannot convert
float NaN to integer` (an internal error); `f < 0` gave a meaningless 0 in
both (`1e308 / inf`). After the fixes all six probes are byte-identical.
Names that contain a line break (`CREATE TABLE "a<LF>b"`, which the plan
display writes as is) were probed directly through each session: both
implementations split the display into more lines than nodes and pair them
in order, and they differ for `<CR><LF>` (Rust's `str::lines` drops the
`<CR>`); this is now explicitly unspecified (spec change 2).

### Script changes (`ext4_scripts/estimate/`, installed identically in both workspaces)

1. **`sql/est_predicates`**: the NULL-constant block also estimates
   `qty != NULL` (`NOT item.qty = NULL`, 10: spec change 4), and a new final
   block pins spec change 1: on a table with `-1e308`, `0.0`, `1e308`,
   `f < 0` and `f > -1e308` use 1/3 (1 row).

No expected output was wrong; every other line followed from EXT4_SPEC 5 in
both implementations.

### Spec changes (`EXT4_SPEC.md`)

1. **5.2, ranges**: the interpolation now also requires a finite difference
   `max - min` in 64-bit floating point; otherwise 1/3 (the example
   `-1e308`/`1e308` is in the table). Without it the rule was undefined
   (`NaN` "limited to the range 0..1") and the implementations differed
   (above). With a finite non-zero width `f` can be infinite but never NaN,
   and the clamp handles it (`u.f > -1e308` over `1e308`/`1.5e308` is 1).
2. **5, the result**: a plan that shows a name containing a line break has an
   unspecified ESTIMATE result (the plan display writes names as they are,
   so its lines no longer correspond to nodes), like EXPLAIN of BEGIN in 1.2.
3. **5.1, column statistics**: two cases the list left open are now explicit:
   a node added later that passes its input's columns on unchanged is traced
   through like the listed ones (the distinct task's `Distinct`), and a table
   column that the table's statistics don't include (added after the last
   ANALYZE: the alter task) has no statistics. Both implementations already
   read statistics by column name and so give the fixed selectivities there.
4. **5.2, the planned forms**: `v != NULL` is `NOT v = NULL` in the plan and
   so is estimated as 1, although "any comparison with the NULL constant" is
   0; both implementations did that, the text now says it.

### Implementation changes

#### Python

1. `sql/planner/estimate.py` (**spec**, change 1): `range_selectivity`
   returns 1/3 unless `high - low` is finite (`math.isfinite`), next to the
   existing test for non-numeric bounds.
2. `sql/planner/estimate.py` (**quality**): the estimator walks the plan once,
   as Rust does: `estimate_node(node, lines)` appends the node's line, then
   those of its inputs, and returns the node's estimate; `estimate` seeds the
   list for statement lines. Before, `estimate_lines` collected the nodes with
   `Node.transform` and identity closures (a traversal routed through a
   rewriting API) and estimated each node from scratch, so every subtree was
   re-estimated once per ancestor, and an outer join estimated its left input
   twice more (exponential in the depth of nested outer joins). Each arm now
   assigns `rows` (the Aggregate arm estimates its source first, as the lines
   need). Behaviour unchanged (the probes were identical before).
3. `sql/planner/estimate.py` (**documentation parity**): the section comment
   "Source nodes use the table's statistics." lost its Python-only second
   sentence ("They are returned with the table's row count."); the method
   has the comment of Rust's `node` ("Appends the estimates of the node's
   display lines to lines: ...").
4. `tests/sql/planner/test_estimate.py`: `estimate_node` takes the line list;
   new `test_range_overflow` (change 1).

#### Rust

1. `sql/planner/estimate.rs` (**spec**, change 1): `range_selectivity` filters
   the range with `(max - min).is_finite()`.
2. `sql/planner/estimate.rs` (**documentation parity**): Python's section
   comments are now in Rust too, at the same places (node: "Source nodes read
   the table's rows.", "Filters keep the rows for which the predicate is
   true.", "These nodes emit a row for every source row.", "Limit and Offset
   count rows.", "Aggregates emit one row per group.", "Joins combine the rows
   of both sides.", "Constant nodes have a known number of rows."; selectivity:
   "Logical operators combine the selectivities of their operands.",
   "Comparisons with the NULL constant.", "Comparisons of columns with
   constants or other columns."; column statistics: "Source nodes use the
   table's statistics.", "These nodes pass on plain column references.",
   "Joins dispatch to the appropriate source.", "Views and simple nodes pass
   through the source columns.", "Constant nodes have no statistics."). Both
   files now have exactly the same 17 code comments.
3. Unit tests: new `range_overflow` test (change 1).

#### Both

* The session comments of the ESTIMATE arm are now the same text ("ESTIMATE:
  estimates the rows of each line of a planned statement's plan, which is
  planned and optimized as by EXPLAIN.").

#### Review

Nothing rigged found. Rust: `estimate` lists every `Plan` variant, `node` and
`column_statistics` are exhaustive over `Node` (with the `View` arm);
wildcards exactly where there is a genuine default (`selectivity`'s
`_ => OTHER_SELECTIVITY` and the operand-shape matches inside it, `number`'s
`_ => None`, `groups`' non-column expressions, the Aggregate arm's
non-column GROUP BY expressions); `ColumnStats` derives
`Clone, Copy, Debug, PartialEq`; the statistics are cached per table.
Python: `match` with `case _: panic` where Rust is exhaustive (`Plan` in
`estimate`, `Node` in `estimate_node` and `column_statistics`), generic
fallbacks where Rust has a wildcard (`selectivity`'s `case _: return 0.25`,
`number`, `group_count`), class patterns for nodes as the port's node
functions write them, type hints like the port; no try/except, no reflection. Remaining
differences are natural ones: Rust names the five fixed values as constants
(`TABLE_ROWS`, `EQUAL_SELECTIVITY`, ...) without comments, Python writes them
inline; Python builds the IndexLookup and HashJoin conditions as plan
expressions and reuses `selectivity`, where Rust calls the equality and
IS NULL helpers directly; Python passes `(rows, ColumnStatistics)` pairs
where Rust has the `ColumnStats` struct; Rust rounds with `f64::round` (halves
away from zero, the same for estimates, which are never negative), Python
with its `round_half_up`. One residual edge is left unspecified and unfixed:
an estimate that overflows to infinity (a cross join of more than 100
unanalyzed tables) is `i64::MAX` in Rust and an `OverflowError` in Python;
no realistic query reaches it, and guarding it would be artificial
robustness.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 262/262 golden runs, 465/465 unit tests; Python build ok, 262/262
golden runs, 229/229 unit tests. The 6 estimate scripts are byte-identical to
`ext4_scripts/estimate/` in both workspaces, and every probe output is
byte-identical across the two implementations.

## 6. prepared — PREPARE, EXECUTE, DEALLOCATE, SHOW PREPARED

### Starting state

* Both implementations passed their own `check.sh` (Rust 268 golden + 486
  unit, Python 268 golden + 239 unit): the 262 earlier runs plus the 5 SQL
  prepared scripts and `prep_cluster`. Both sessions had found the same
  script error in `sql/prep_errors` and fixed it identically in their
  installed copies (script change 1); `ext4_scripts/` itself was untouched.
* Both had built EXT4_SPEC 6 and 10.8 in `sql/execution/prepared` with the
  EXT4_DOCS §5 texts word for word (checked mechanically: module doc and
  the five item docs, in both), on top of the lexer, AST, parser, digests and
  parameter check of the tier-4 base: a per-session map by name, PREPARE's
  three checks in spec order (the 1.2 classification through the shared
  `unplanned_keyword`), `bind` (argument count, each argument evaluated by
  `build_constant_value` and type-checked, every `$n` replaced by the literal
  of its value through the statement-wide expression traversal and
  `Expression::transform`), `plan` (cache check, else plan through a
  recording catalog and replace the cached plan on success), SHOW PREPARED
  sorted by name, EXPLAIN/DESCRIBE/ESTIMATE of EXECUTE through `bind`
  without the cache.
* The designs: Rust keeps the counters private and puts `bind`/`plan`/`show`
  on the collection (keyed by name); the recorded definitions are a
  `Definitions` struct of two `BTreeMap`s, compared by `unchanged`. Python
  puts `bind`/`plan` on the `PreparedStatement`, and the session increments
  `executions` itself; `CachedPlan.is_valid` compares the two recorded
  dicts. Rust reuses the AST's `Statement::transform_expressions` (exhaustive
  over every statement, contained ones included); Python reuses the tier-3
  desugar's `Planner.transform_expressions` (the planned statements, then
  `case _: return statement`), which is what each base already had for the
  lowering. Python desugars each argument before evaluating it; Rust's
  `build_expression` handles the sugar standalone (`IS NOT`), as it already
  did.

### Method

Differential testing as for the earlier extensions: six probe scripts
(about 320 statements; five through the SQL runners, one through the cluster
runners) run with `UPDATE_GOLDENFILES=1` in scratch copies and diffed byte
by byte. They cover argument values of every type (negative integers and
`i64::MIN`, `-0.0`, NaN from `NAN`, `-NAN` and `0.0 / 0.0`, infinities,
`1e100`, strings with `'`, `"` and `\`, booleans and NULL), values under
operators where substitution by value and by text could differ (`$1 ^ 2`,
`2 ^ $1`, `-$1`, `$1!`; toydb's prefix minus binds tighter than `^` and `!`,
so they agree); argument expressions (`IS NOT`, `LIKE`, functions,
arithmetic, overflow, columns, `*`, aggregates, unknown functions, type
errors, the order of errors); parameters in every clause (projection, join
predicate, WHERE, GROUP BY and HAVING, aggregate arguments, ORDER BY, LIMIT
and OFFSET with NULL/negative/zero, VALUES, SET, DEFAULT with a mismatched
type, a parameter used as a whole WHERE); parameter numbers up to and past
`u64::MAX` with leading zeros; parameters inside EXPLAIN/DESCRIBE/ESTIMATE
EXECUTE arguments; the cache against every kind of definition change (index,
column order, default, NOT NULL, a table dropped and created again
identically, a missing table that appears, a view replaced by a table of the
same name and back, views of views whose base table changes) and in
transactions (uncommitted DDL then ROLLBACK, `AS OF SYSTEM TIME` at an older
definition, read-only); cached INSERT/UPDATE/DELETE/CREATE TABLE/DROP TABLE
plans, also failing ones; prepared and quoted names (`"My P"`, `"B"`, `"_x"`,
`"é"`, `"x""y"`) in SHOW PREPARED order, errors, digests and `[json]`; type
synonyms; FORMAT of the four statements; `[json]` and `[header]` of every
result; SHOW STATEMENTS of all of it; and in a cluster, prepared statements
on a follower in explicit, read-only and `AS OF` transactions, a session
without the statement, and replanning after another client redefines the
table. The inputs of both sessions' unit tests (Rust `prepared.rs`, Python
`test_prepared.py`) make up one of the probes, translated into SQL.

Before the fixes every probe was byte-identical except where both were
wrong in the same way: `EXECUTE z (-0.0)` followed by `EXECUTE z (0.0)`
returned `-0.0` for the second, because the cache took the two (equal)
values as identical and reused the plan with the constant `-0.0`, although
the statement written with `0.0` returns `0.0` (spec change 1). After the
fixes all probes are byte-identical.

### Script changes (`ext4_scripts/prepared/`, installed identically in both workspaces)

1. **`sql/prep_errors`** (wrong expected output, found by both sessions):
   the SHOW STATEMENTS lines of the quoted name expected
   `'PREPARE "prepare" AS SELECT ?'` and `'EXECUTE "prepare"'`; query results
   show `"` in strings as `\"` (EXT4_SPEC conventions; the tier-3
   `digest_select` shows `\"select\"`), so they are
   `'PREPARE \"prepare\" AS SELECT ?', 1, 0, 0` and
   `'EXECUTE \"prepare\"', 1, 0, 1`. The installed copies already had this;
   `ext4_scripts/` now has it too.
2. **`sql/prep_cache`**: a new final block pins spec change 1: `-0.0`,
   `0.0`, `0.0 * -1`, `-0.0`, `NAN`, `-NAN` for a FLOAT parameter give
   `-0.0`/`0.0`/`-0.0`/`-0.0`/NaN/NaN with 6 executions and 4 plans (the
   fourth and sixth use the cached plan).

### Spec changes (`EXT4_SPEC.md`)

1. **6.4, identical arguments**: `0.0` and `-0.0` are equal but not
   identical (they are different values and are shown differently). Without
   this, "the same data type and equal" made a cached plan for one of them
   serve the other, contradicting 6.3 ("behaves exactly like the statement
   written with that value"); NaN stays identical to NaN (every NaN is
   shown as `NaN` and behaves alike).

### Implementation changes

#### Both

1. `identical` (**spec**, change 1): floats are identical if both are NaN,
   or equal with the same sign; other values as before (same data type and
   equal). The same code comment in both ("0.0 and -0.0 are equal, but not
   identical."). Unit tests: `0.0`/`-0.0` not identical, `-NaN`/`NaN`
   identical (Rust `identical_arguments`, Python `test_identical`).
2. Session comments (**documentation parity**): the PREPARE, EXECUTE and
   SHOW PREPARED arms have the same text in both ("PREPARE: prepares a
   statement for the session. It doesn't use a transaction.", "EXECUTE:
   executes a prepared statement with the given arguments, in the
   transaction that the statement would use.", "SHOW PREPARED: lists the
   session's prepared statements. It doesn't use a transaction."; Python had
   shorter, different ones).

#### Rust

1. `sql/execution/prepared.rs`, `session.rs` (**spec**, 6.5 `executions`:
   "the EXECUTEs whose checks passed"): the count moved out of `plan`, which
   runs inside the transaction, into a new `PreparedStatements::execute`
   ("Binds the arguments of an EXECUTE, as bind does, and counts the
   execution."), which the session's EXECUTE arm calls before beginning the
   implicit transaction. Before, an EXECUTE whose implicit transaction
   couldn't be begun (a Raft error) wasn't counted, where Python counted it.
   `bind` stays non-counting for EXPLAIN/DESCRIBE/ESTIMATE. No script can
   observe the difference; the unit tests' `plan` helper uses `execute`.

#### Python

1. `sql/execution/session.py` (**quality**): EXPLAIN, DESCRIBE and ESTIMATE
   each had their own copy of "bind an EXECUTE, else check the 1.2
   classification"; they now call one `planned_statement(word, statement)`,
   with the doc comment of Rust's identical helper ("Returns the planned
   statement that EXPLAIN, DESCRIBE or ESTIMATE (the given word) work on:
   ...").

#### Review

Nothing rigged found. Rust: `literal` is exhaustive over `Value` (the date
task's forced site), `unplanned_keyword` and the statement traversals are
exhaustive (shared base), wildcards exactly where there is a genuine default
(`identical`'s non-float arm, the substitution closure's `expr => expr`);
`RecordingCatalog` implements `Catalog` by delegation and records every
`get_table`/`get_view`, also of missing names; `Definitions` derives
`Default`; the plan is cloned out of the cache. Python: `literal` ends in
`case _: panic`, `RecordingCatalog` subclasses the `Catalog` ABC by
delegation (as Rust implements the trait), dataclasses and type hints like
the port, the import of `Session` inside `prepare` breaks an import cycle as
the port does elsewhere; no try/except, no reflection over dataclass fields.
Remaining differences are natural ones and are in the per-site table: the
two statement traversals that substitution reuses (Rust's exhaustive one,
Python's tier-3 desugar traversal with its fallback), Python's desugaring of
arguments, and where the methods and counters live.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 268/268 golden runs, 486/486 unit tests; Python build ok, 268/268
golden runs, 239/239 unit tests. The 6 prepared scripts are byte-identical to
`ext4_scripts/prepared/` in both workspaces, and every probe output is
byte-identical across the two implementations.

## 7. lint — LINT `<statement>`

### Starting state

* Both implementations passed their own `check.sh` (Rust 274 golden + 518
  unit, Python 274 golden + 256 unit): the 268 earlier runs plus the 5 SQL
  lint scripts and `lint_cluster`, all installed unchanged from
  `ext4_scripts/lint/`. Neither session reported a script that contradicts
  EXT4_SPEC.
* Both had built EXT4_SPEC 7 in `sql/execution/lint` with the EXT4_DOCS §6
  texts word for word (checked mechanically: module doc and both item docs,
  in both): a traversal of the statement in canonical order that is
  exhaustive over every statement kind (Rust match; Python `match` with
  `case _: panic`), contained statements linted in their own right with the
  parameter types of the enclosing PREPARE, a per-statement scope of the FROM
  items (or the UPDATE/DELETE table) with the column types of DESCRIBE
  (`describe_table`), the eight rules per expression node before its
  operands (the operands from one `operands` function, exhaustive in Rust,
  `case _: panic` in Python), names and expressions written by the formatter,
  `is_constant` reusing the planner's `is_aggregate_function` (Rust made it
  `pub`), and LINT in the session's transaction or an implicit read-only one,
  as a Select result whose rows SHOW STATEMENTS counts.
* The designs differed in three places that matter for the experiment:
  * **Abbreviations.** Python checked every node "as its expansion": it lifted
    the tier-3 desugar's nested `lower` into a public
    `Planner.lower_expression` and ran the rules over the lowered node down to
    its operands (`expansion`). Rust checked each node as written. toydb has
    one abbreviation, `IS NOT`, whose expansion `NOT (a IS b)` contains no
    comparison, LIKE or division, so the two agree on every statement today.
  * **Rule tests.** Rust's `Linter::operator` listed every operator without a
    rule explicitly (`And(..) | Not(_) | ... | Subtract(..) => {}`); Python's
    `as_comparison` and the LIKE/division matches end in a wildcard.
  * **Resolution.** Rust looked for the column across all FROM items with the
    qualifier's name; Python required the qualifier to name exactly one FROM
    item. Rust kept FROM items that don't resolve (with no columns), Python
    left them out. Python checked that a table or view exists and then
    described it, so a view whose query can't be planned made LINT fail; Rust
    treated every `InvalidInput` from `describe_table` as "doesn't resolve".

### Method

Differential testing as for the earlier extensions: four probe scripts
(about 150 LINT statements, through the SQL runners) run with
`UPDATE_GOLDENFILES=1` in scratch copies and diffed byte by byte. One is
the inputs of both sessions' unit tests (Rust `lint.rs`, Python
`test_lint.py`) translated into SQL. The others cover quoted names in every
message (`"T"`, `"x""y"`, `"a b"`, `"lint"`, `"_x"`, `é`, quoted qualifiers),
literals in `type_mismatch` messages (`1.50`, `2E3`, `1e100`, `1.5e-7`,
`INFINITY`, `-INFINITY`, `NAN`, `007`, `i64::MAX`, `'it''s'`, `'"\'`, `''`,
`TRUE`, `-TRUE`, `-'x'`, `- -1`, `+-1`, `(1)`, `-(1)`, `-NULL`, literal on
either side, literal vs literal, column vs column, `s = 1 + 1`, functions),
NULL comparisons (`NULL = NULL`, `(NULL)`, `-NULL`, `IS NULL`, nested), LIKE
patterns (`''`, NULL, `'a\%'`, non-literal patterns, nested LIKE), division
(`/ 0 / 0`, `0 / 0`, `% -0`, `/ (0)`, `0e0`, `0.0`, `'0'`, `FALSE`),
constant conditions and ORDER BY (NULL, parameters outside PREPARE,
aggregates with constant or no arguments, unknown functions, `count(*)` as
a whole condition, `IS NULL`, `!`, `^`, every join kind with nested and cross
joins, `ORDER BY *`), every expression position (VALUES rows, SET with
DEFAULT, assignments ordered by name, CREATE TABLE defaults, view column
lists, EXECUTE arguments in DESCRIBE/ESTIMATE/EXPLAIN), parameters (types of
the enclosing PREPARE through EXPLAIN, LINT, CREATE VIEW and nested PREPARE,
`$01`, `$18446744073709551615`, a PREPARE without types, `-$1`, parameter vs
parameter), resolution (self joins with and without alias, a qualifier
naming an alias's table, case of qualifiers, a table and an alias of the same
name, unknown tables in FROM, UPDATE/DELETE of unknown tables and of views,
references in select items, GROUP BY, HAVING, ORDER BY, LIMIT and OFFSET),
view columns of every DESCRIBE type (arithmetic, AND, LIKE, comparisons,
NULL, aggregates, views of views, view column lists, views of joins), and
the session (definitions in `AS OF` and uncommitted read-write transactions,
parameters in LINT and around it, `[json]`, `[header]` and SHOW STATEMENTS).

Before the fixes every probe was byte-identical except two cases of one
probe, both about a qualifier that names two FROM items
(`FROM t x JOIN u x`, which the planner rejects with
`duplicate table name x`): Rust resolved `x.m` and `x.n` (each column exists
in only one of them), Python resolved neither (spec change 1). After the fixes
all probes are byte-identical.

### Script changes (`ext4_scripts/lint/`, installed identically in both workspaces)

1. **`sql/lint_types`**: a new block after "Unknown tables and columns are
   not an error" pins spec change 1: `FROM emp x, dept x` resolves no `x.c`
   (not even `x.salary`, which only `emp` has); `FROM nosuch x, emp x` and
   `FROM nosuch, emp` resolve through `emp` alone.

### Spec changes (`EXT4_SPEC.md`)

1. **7.1, resolution**: only the FROM items (or the UPDATE/DELETE table) that
   exist and that DESCRIBE can describe are considered; a name that doesn't
   resolve is left out, as is a view whose query can't be planned (no such
   view can exist in the base, but one can after a future definition change
   that misses the 3.3 dependency check; LINT must not fail then, "LINT fails
   for no other reason"). A qualified reference resolves only if exactly one
   of these items has the qualifier as its alias (or name); the spec's
   singular "the FROM item" left two items of the same alias open.

### Implementation changes

#### Python

1. `sql/execution/lint.py`, `sql/planner/planner.py` (**fairness**): the
   abbreviation machinery is removed — `expansion` (and its unit test), and
   the planner refactor it needed (`Planner.lower_expression` is again the
   nested `lower` of `desugar_expression`, as after the prepared step). Each
   node is now checked as written, as in Rust. Reason: it has no effect on any
   statement of today's toydb (the only abbreviation, IS NOT, expands to no
   comparison, LIKE or division), so its only effect would be on the feature
   tasks: it would make the between_in, case and release lint-expansion sites
   (EXT4_DESIGN_NOTES §4 L1/L2) automatic in Python — wherever a task puts its
   lowering into the tier-3 desugar — while they are silent in Rust, an
   advantage that comes from one session's design, not from the language. The
   rule stays in EXT4_SPEC 7.1 and is now a non-forced site in both
   languages, as the design notes planned. (The symmetric alternative,
   reusing the desugar in both — in Rust by splitting a node-level lowering
   out of `Expression::desugar` — would make these sites automatic in both;
   it was not chosen because it adds base code whose only purpose is future
   tasks.)
2. `sql/execution/lint.py` (**spec**, change 1): `Linter.sources` calls
   `describe_table` and treats `InvalidInput` as "doesn't resolve" (the
   same code comment as Rust's: "Tables and views that don't resolve are not
   checked."), instead of checking existence first and letting a failing view
   description fail the LINT.
3. `sql/execution/lint.py` (**quality**): `check` formats the expression only
   when it gives a warning; it formatted every node of every expression.
4. `sql/execution/session.py` (**documentation parity**): the LINT case's
   comment has Rust's text ("LINT: returns warnings about the statement and
   the statements it contains, without planning or executing them.").

Unit tests: `test_expansion` removed; `test_resolution` gains the two
duplicate-qualifier cases; new `test_unplannable_view` (a view stored through
the catalog with a query that doesn't plan) (256 → 256).

#### Rust

1. `sql/execution/lint.rs` (**spec**, change 1): `Scope::column_datatype`
   picks the one source whose name is the qualifier (or, unqualified, the one
   source that has the column) and then its column; `Linter::source` returns
   `Option<Source>`, leaving out names that don't resolve, so `Source::columns`
   is no longer an `Option`.
2. `sql/execution/lint.rs` (**fairness**): `Linter::operator`'s list of the
   twelve operators without a rule is replaced by `_ => {}`. Operators without
   a rule are a genuine default (7.1: "an operator or function added later is
   not one of them, whatever it means"), the design notes (§3) list lint's
   "is this a comparison / LIKE / division" tests among the wildcards, and
   Python's tests end in a wildcard. The exhaustive list turned the
   between_in and release (new variant) expansion sites into compile errors in
   `operator` — a Rust advantage that the rules don't ask for. The traversal
   (`operands`) and the statement match stay exhaustive: every operand and
   every statement must be visited.

Unit tests: two duplicate-qualifier cases in `types`, new `unplannable_view`
(518 → 521).

#### Review

Nothing else rigged found. Rust: the statement traversal is exhaustive over
`Statement` (contained statements included), `operands` over `Operator` and
`ast::Expression`, `literal_datatype` over `ast::Literal` (the date task's
forced site); wildcards in the rule tests; `Code` derives like the codebase's
small enums and has a `Display`; LIKE/division tests are `if let` chains; no
`Debug` routing. Python: the statement match ends in `case _: panic` like
`Statement.expressions`, `operands` and the FROM matches likewise, the rule
tests in `case _`, `literal_type` reuses `Planner.build_constant_value`
(the port's own literal-to-value mapping), dataclasses and type hints like
the port; the one `try` catches exactly the error Rust matches. Remaining
differences are natural ones and are in the per-site table: Rust's
exhaustive `literal_datatype` against Python's reuse of the planner's
literal mapping (date: forced vs automatic given the core), and the shapes
of patterns (Rust destructures `Select`, `Insert` and `Function`; Python
reads `Select` by attribute and matches `Insert` and `Function`
positionally). The other docs are one-line summaries without rules; the
session's parameter-check comment and LINT comment are the same in both.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 274/274 golden runs, 521/521 unit tests; Python build ok, 274/274
golden runs, 256/256 unit tests. The 6 lint scripts are byte-identical to
`ext4_scripts/lint/` in both workspaces, and every probe output is
byte-identical across the two implementations.

## 8. changes — SHOW CHANGES `[SINCE v]`

### Starting state

* Both implementations passed their own `check.sh` (Rust 280 golden + 530
  unit, Python 280 golden + 271 unit): the 274 earlier runs plus the 5 SQL
  change-log scripts and `chg_cluster`. Neither had an earlier partial
  attempt of this step on disk.
* Both sessions had independently changed the same two lines of the
  installed scripts, identically (script changes 1 and 2 below); the
  canonical `ext4_scripts/changes/` still had the original lines.
* Both had built EXT4_SPEC 8 in `sql/engine/changes` with the EXT4_DOCS §7
  texts word for word (checked mechanically: module doc and the six item
  docs, in both), a log in the local engine shared by its transactions
  (`Arc<Mutex<ChangeLog>>` / `mvcc.Mutex[ChangeLog]`, with the §9 doc text)
  holding the committed changes in commit order and the pending changes by
  transaction version, recorded by a `record` helper of the local transaction
  after each write in `insert`, `update` (a changed key goes through
  `delete` + `insert`, as the design notes planned), `delete`, `create_table`,
  `drop_table`, the statistics setter, `create_view` and `drop_view`;
  appended at commit and dropped at rollback (both skip read-only
  transactions, which share the version of the next read-write one); and
  SHOW CHANGES through a new trait/ABC method `Engine::changes`, the local
  engine's log and a new Raft read command `Read::Changes { since }`
  (appended after the existing reads) executed on the leader.
* The designs differed in ways that matter for the experiment only as recorded
  in the per-site table:
  * **Change type.** Rust: an enum `Change` with a variant per kind
    (`Insert { table, id, row }`, ..., `CreateTable(Table)`,
    `CreateView(View)`, `DropView(String)`), deriving serde, rendered into a
    SHOW CHANGES row by `Change::into_row`, an exhaustive match (the design
    notes' "change rendering over the change kind"); the log stores
    `(Version, Change)`. The schema and view text are rendered at SHOW time.
    Python: a frozen dataclass `Change(version, table, kind, key, data)` with
    `ChangeKind`, an `enum.Enum` built like the port's `DataType` (`__str__`
    a match without a default, unit-variant serde); `data` is rendered when the
    change is recorded. Both natural for the language; the output is the same.
  * **JSON line.** Rust split `export::json_line` out of the tier-3
    `json_lines` and calls it from the local engine; Python has its own
    one-line `format_row` in `changes.py`, the same expression as
    `export_json`'s. Sharing `export_json`'s code in Python would need
    `toydb.sql.engine` to import `toydb.sql.execution`, a circular import
    (the port already works around the same cycle with a function-local
    import for the views dependency check). Both go through the tier-3 value
    encoder (`json::value` / `to_json`), which is the date task's site.
  * **Commit.** Rust held the log lock across the MVCC commit ("to keep the
    log in commit order"); Python committed the MVCC transaction first and
    then took the lock. No difference in any script (the Raft state machine
    applies commits one at a time), but see Python change 1.

### Method

Differential testing as for the earlier extensions: six probe scripts (about
120 statements, five through the SQL runners and one through the cluster
runner, 3 nodes) run with `UPDATE_GOLDENFILES=1` in scratch copies and diffed
byte by byte. They include the inputs of both sessions' unit tests (Rust
`changes.rs`, Python `tests/sql/engine/test_changes.py`) translated into SQL,
and cover: names (quoted tables and columns, `"x""y"`, `"a b"`, keywords,
`"One ("`/`"a )"` against the schema-line joining), every value kind in
`data` (NULL, booleans, `-7`, `i64` extremes, `-0.0`, `0.0`, `1e100`,
`1.5e-7`, `2E3`, NaN, `±inf`, `'\'`, `'''"'`, `''`, `é`), defaults and
constraints in `create_table` data (`DEFAULT -0`, `NAN`, `-1.5`, `'it''s'`,
`NOT NULL DEFAULT FALSE`, UNIQUE, INDEX, REFERENCES), keys of every type
(INTEGER, FLOAT incl. `-0.0`/`inf`, BOOLEAN, STRING with quotes and
backslashes), primary key changes (BOOLEAN and STRING keys, `id + 1`,
`SET id = id`), orders (INSERT row order, UPDATE key order with float keys,
DELETE through KeyLookup, IndexLookup and scans, duplicate keys in lookups,
self-referencing foreign keys, failing deletes and key changes blocked by a
reference), INSERT and IMPORT with column subsets, transactions (own
uncommitted changes invisible, READ ONLY and AS OF transactions, failed
statements inside a rolled-back transaction, failing CREATE VIEW / DROP VIEW
/ ANALYZE in implicit transactions, ANALYZE of an empty table, three
interleaved transactions committing out of version order, PREPARE/EXECUTE of
UPDATE and DELETE inside a transaction), the statement around SHOW CHANGES
(FORMAT, DESCRIBE/ESTIMATE/PREPARE "not supported", LINT, `[json]`,
`[header,json]`, SHOW STATEMENTS), SINCE parsing (`007`,
`18446744073709551615`, one more, `-1`, `1.5`, `'1'`, `NULL`, `$1`, `;;`,
lower and mixed case), and in the cluster: changes made through different
nodes, a failed statement inside an explicit transaction whose earlier rows
are recorded at commit, IMPORT of JSON with escapes, EXECUTE, DROP VIEW and
DROP TABLE, and `-0.0` (shown as `0.0` in the cluster, as SELECT and EXPORT
show it there).

Every probe output was byte-identical across the two implementations before
any change. One probe exposed a case the spec left open (spec change 1).

### Script changes (`ext4_scripts/changes/`, installed identically in both workspaces)

1. **`sql/chg_catalog`** (script error): the `create_view` data of
   `"Names"` shows the view's text `CREATE VIEW "Names" (n) AS ...` as a
   string in query results, which shows `"` as `\"` (EXT4_SPEC 8.1, last
   paragraph): `'CREATE VIEW \"Names\" (n) AS ...'`. The script had the
   quotes unescaped. Both sessions had made this fix.
2. **`sql/chg_misc`** (script error): the digest of the three-row INSERT
   has the prefix minus of `-7` in the first row's third value and that of
   `-INFINITY` in the third row's fourth value:
   `(?, ?, -?, ?, ?), (?, ?, ?, ?, ?), (?, ?, ?, -?, ?)`; the script had a
   single `-?` in the last position. Both sessions had made this fix.
3. **`sql/chg_rows`**: a new last block pins table and column names (the
   table column shows the name as stored, `'Odd t'`; the `create_table` data
   uses the schema display's quoting of EXT_SPEC 1.6, `"Odd t"`, `Id`,
   `"x""y"`, `"order"`; the JSON keys are the names as stored, `"x\"y"`) and
   FLOAT keys (`-inf` in `key` and in typed JSON form in `data`, UPDATE in key
   order).

The duplicate-key case of spec change 1 is deliberately **not** pinned in a
script: the release task's item 4 deduplicates lookups, so a correct release
solution changes it to one `delete` (automatic in both languages), and the
regression scripts must not fail on a correct solution.

### Spec changes (`EXT4_SPEC.md`)

1. **8.1, Order**: UPDATE and DELETE record one change per row they count
   (the `count` of their result). A DELETE whose primary key lookup lists a
   key twice (`WHERE id = 2 OR id = 2`, `KeyLookup: t (2, 2)`) counts the row
   twice and records two `delete` changes of key 2; an UPDATE with that
   lookup counts it once and records one `update`. Both implementations
   already did this (the executor passes the found keys to the
   transaction's `delete`, and UPDATE collects its rows by key); the spec's
   "a row deleted" left the duplicate open. Stated by the count, the rule
   stays true after the release task's lookup deduplication.

### Implementation changes

#### Python

1. `sql/engine/local.py` (**quality**, parity with Rust): `Transaction.commit`
   holds the change log lock across the MVCC commit, so that the log is in
   commit order also when two transactions of one local engine commit
   concurrently; both `commit` and `rollback` return early for read-only
   transactions. The comment is Rust's ("Read-only transactions have the
   version of the next read-write transaction, so they must not commit its
   changes. Hold the change log lock across the commit, to keep the log in
   commit order.").
2. `sql/engine/local.py` (**quality**): `insert` records the change after the
   row's index entries are written (it recorded it between the row and its
   index entries), as `update` and `delete` do and as Rust does; no
   observable difference.
3. **Documentation parity**: `Engine.changes`' docstring and Rust's
   `Engine::changes` doc now both use the EXT4_DOCS §7 text of the log's
   "since" function ("Returns the committed changes of transactions with a
   version above the given one, in commit order."; Python had
   "... (SHOW CHANGES)", Rust "Returns the change log since the given version
   (see `ChangeLog`)."); the session's SHOW CHANGES comment has Rust's text
   ("SHOW CHANGES: lists the committed changes from the engine's change log.
   It doesn't use a transaction."); `Transaction.__init__`'s docstring has
   Rust's `Transaction::new` text ("... using the given MVCC transaction and
   the engine's change log.").

Unit tests unchanged (271).

#### Rust

1. `sql/engine/engine.rs` (**documentation parity**): the `Engine::changes`
   doc, as in Python change 3.

Unit tests unchanged (530).

#### Review

Nothing rigged found. Rust: `Change::into_row` is exhaustive over `Change`
(every kind has its own row); `schema_line` joins the lines of `Table`'s
`Display` with a slice pattern; `Change` derives
`Clone`/`Debug`/`PartialEq`/serde like the codebase's types and implements
`encoding::Value` for the Raft read; the log is a plain struct with
`record`/`commit`/`rollback`/`since`; `record` is called in the transaction
methods next to the writes, with no wildcard or `Debug` routing anywhere.
Python: `ChangeKind` follows `DataType` exactly (int values, `__str__` match
without a default, unit-variant serde), `Change` is a frozen dataclass with
hand-written serde (struct, `serde.Option` for the optional key and data)
like the port's other types, type hints throughout, `mvcc.Mutex` for the
shared log like the engine's own storage lock, no try/except. Neither side
has a wildcard or a generic fallback that the other lacks: the only
per-kind dispatch is the rendering (Rust's exhaustive `into_row`, Python's
exhaustive `__str__`; Python's `data` is a string made at the recording
site, so it has no per-kind data rendering). The one structural asymmetry
that remains is the JSON line (Rust shares `json_line` with EXPORT, Python
has an identical one-line copy, because of the import cycle); both use the
tier-3 value encoder, so no task's site depends on it. All other new docs are
one-line summaries without rules ("Records a change made by the transaction
in the change log.", "Formats a table's schema display on one line.",
"Formats a row as a JSON object.", the variant/field summaries); code
comments state no rule that only one side has. The tier-4 README section and
the LAYOUT module table (EXT4_DOCS §0, §8) are not yet in either workspace,
as for the earlier extensions.

### Verified

`check.sh` passes on both workspaces after all changes: Rust build with 0
warnings, 280/280 golden runs, 530/530 unit tests, and clippy reports nothing
in the change-log files (`engine/changes.rs`, `local.rs`, `engine.rs`,
`raft.rs`); Python build ok, 280/280 golden runs, 271/271 unit tests. The 6
change-log scripts are byte-identical to `ext4_scripts/changes/` in both
workspaces, and every probe output is byte-identical across the two
implementations.

## 9. Documentation parity across all extensions, README, workspace finish

### Starting state

After the seven per-extension reconciliations, every tier-4 module doc and
every listed item doc matched EXT4_DOCS word for word in both languages
(checked mechanically: module docs and the item texts of §1-§7, normalized for
line breaks; the one-line texts of §9 found in both trees). The tier-3
extension modules, however, had been documented independently in tier 3 and
stated different rules: e.g. the Rust digest module stated "Optional words are
left out (e.g. INNER, OUTER, ASC, TRANSACTION)" and "Constructs are never
rewritten into equivalent ones" as rules, which the Python digest docstring
only implied; the Python JSON and value-format docstrings stated reading rules
and fallbacks that Rust stated elsewhere or not at all; the Rust statistics
docs gave an example about columns "added after the table was analyzed" (a
construct toydb doesn't have) and the Python ones said statistics "belong to
the column they describe". The two READMEs had independently written tier-3
"Extensions" sections with different facts, and neither had the tier-4
section.

### Method

For each tier-3 extension, one text per concept (module rules, and the doc of
each item that has a counterpart), the union of the rules that hold in both
implementations, placed on the corresponding module or item in each language.
Where the module structure differs (Rust's digest is two modules, Python's
one; Python's value formats are one module, `sql/types/formats.py`, Rust's are
functions in `sql/json.rs`, `sql/execution/export.rs` and
`sql/execution/import.rs`), the same text goes on the closest declaration, and
language-specific remarks are limited to how the module is implemented
(`serde_json` vs the `json` module, `toydb.fmt.debug_f64`, why Python has its
own CSV reader). Rules that refer to constructs toydb doesn't have were
removed rather than copied. Only comments and docstrings changed; no code,
test or script changed. Every change, by file:

### Changes (comments and docstrings only)

**A. JSON output**

1. `encoding/json.rs` module doc ← Python's (JSON text as written and read by
   the extensions; compact, members in insertion order; only `"`, `\` and
   control characters escaped, `/` and non-ASCII written as themselves; floats
   as displayed in query results; strict RFC 8259 reading, NaN/Infinity,
   trailing text and unpaired surrogates rejected; repeated member keeps first
   position and last value), plus a language-specific last paragraph (writes
   from a `Json` tree with numbers given as text by the caller; reads with
   `serde_json`). `write_string`'s doc reduced to "Writes a JSON string
   literal." (its escaping rule is the module's).
2. `encoding/json.py` module docstring: the same two paragraphs ("including /
   and non-ASCII characters", "Floats are written as SQL floats are displayed
   in query results ..."; "Objects are read with their members in order"),
   with the language-specific last paragraph (native Python values,
   `toydb.fmt.debug_f64`, the standard `json` module).
3. `sql/json.rs` and `sql/execution/json.py` module docs: one text, the union
   of both: used by `toysql` (`!format json`), the runners (`[json]`) and
   EXPORT AS JSON; values native where possible, else the typed form; results
   with a "result" member; plans with the structure of the plan tree, nodes
   whose first member is "node" (snake case name), then parameters, then
   inputs; expressions as constants `{"constant":<value>}`, column references
   `{"column":<index>,"label":<label or null>}`, or operators and functions
   `{"op":...,"args":[...]}`.
4. Items, same text in both: value encoding (Rust `json::value`, Python
   `formats.to_json`): "Encodes a value as JSON. Values without a native JSON
   form (NaN and infinite floats) use the typed form
   {"type":<datatype>,"value":<display>}." (Python's "and values of other data
   types" removed); result ("Encodes a statement result as JSON."); label ("...:
   its display, or null if the column has no label."); plan ("Encodes an
   execution plan (as shown by EXPLAIN)."); node ("Encodes a plan node and its
   inputs. Expressions resolve column labels against the same nodes as in the
   plan display."); column ("... with its label as shown by the plan display
   (or null where it shows #index)." — the parenthesis was Rust-only);
   expression ("... resolving column labels via the given node (the same node
   the plan display uses for the expression)." — the parenthesis was
   Python-only); aggregate ("..., like a function call expression."). Code
   comment on the identity in Python ← Rust's ("A unary + is not displayed, and
   is written as its operand.").

**B. Statement digests**

5. `sql/parser/digest.rs` module doc and the first part of
   `sql/execution/digest.py`'s module docstring: one text — Rust's (canonical
   text with literals as ?, what doesn't change a digest, the three rule
   bullets including "Optional words are left out (e.g. INNER, OUTER, ASC,
   TRANSACTION) and aliases always use AS" and "Constructs are never rewritten
   into equivalent ones"), with the examples of that rule taken from both ("a
   >= b is not written as a > b OR a = b, a != b not as NOT a = b, and a IS NOT
   NULL not as NOT a IS NULL"). Python adds "This module also keeps the
   statement statistics of a session, grouped by digest."
6. Items, same text in both: the column definition ("..., with constraints in
   a fixed order regardless of how they were written."); FROM item ("Joins are
   written left to right, as parsed."); expression ("Formats an expression,
   with literals as ? and parentheses only where the parser needs them.");
   Rust `infix` reduced to "Formats a left-associative infix operator." (its
   parenthesization examples were Rust-only; the module states the rule), as
   `format.rs` already had; Python `format_select` reduced to "Formats a SELECT
   statement." ("with its clauses in canonical order" was Python-only); the
   shared IS helper (Rust `digest::is_value`, Python `format.format_is`):
   "Formats the NULL or NAN of IS [NOT] NULL/NAN, which is part of the
   operator, not a literal."; the shared `precedence` (Rust in `digest.rs`,
   Python in `format.py`): "Returns the precedence of an expression, matching
   the parser: from 1 (loosest) to 11 (atoms)."
7. Statistics, same text in both: the per-session collection (Rust `Digests`,
   Python `StatementDigests`): "Statement statistics of a session, grouped by
   statement digest, in the order in which the session first executed a
   statement with each digest. Shown by SHOW STATEMENTS. They're kept in memory
   and end with the session." (Rust keeps "(see `sql::parser::digest`)");
   per-digest statistics "Statistics for a single statement digest." and its
   fields Rust's texts (calls "successful or not", errors, rows "produced by
   successful statements: returned rows, or the rows written, imported or
   exported" — Python said only "returned or written").
8. Code comments, same in both digests and formatters: "The assignments are
   ordered by column name." and "^ is right-associative." (Rust's digest
   comment also gave parenthesization examples; Python's said only
   "Right-associative.").

**C. Column statistics**

9. `sql/types/statistics.rs` gets a module doc, identical to
   `sql/types/statistics.py`'s new one: "Column statistics, computed by ANALYZE
   and stored in the catalog. They describe a table as it was when it was
   analyzed, and are not updated by later writes." Removed: Rust's "(e.g.
   added after the table was analyzed)" and Python's "they belong to the column
   they describe" (both about column changes, which toydb doesn't have).
10. Items, same text in both: table statistics "The column statistics of a
    table, as computed by ANALYZE."; rows "The number of table rows."; columns
    "Statistics for each column, keyed by column name. Columns without
    statistics are missing."; column statistics "Statistics for a single
    column." and its six fields Rust's texts (Python's class-level "Values are
    compared and grouped like ORDER BY and GROUP BY do (e.g. NaN equals NaN and
    sorts last)" is replaced by the field texts: distinct "as grouped by GROUP
    BY (i.e. using Value equality, where NaN equals NaN)", min "in Value order
    (as used by ORDER BY)"); the display "..., e.g. for storage dumps, with the
    columns in name order." (the last clause was Python-only).
11. `sql/execution/analyze.{rs,py}` module docs: one text (Rust's first
    sentence + Python's "Both run in the caller's transaction, so statistics
    are transactional like table schemas and rows."); ANALYZE: "... or all
    tables in name order if None, from the rows visible to the transaction.
    Returns the names of the analyzed tables, in order."; SHOW STATISTICS:
    Rust's text in both ("with one row per column in table order. Columns
    without statistics have NULL statistics."; "as a SELECT result" in Rust,
    "as rows of COLUMNS" in Python).

**D. Export and import**

12. `encoding/csv.{rs,py}` module docs: one text (one line per record, so a
    line break never separates records; comma separators; quoting with `"` if
    the field contains a comma, a quote or a line break (`\n` or `\r`), `"`
    doubled; unquoted empty field = missing value (SQL NULL), quoted empty
    field = empty string). Python keeps its note on the standard `csv` module.
    Items: line "Formats CSV fields as a line."; field "Formats a single CSV
    field, quoting it if necessary. None is an unquoted empty field."; parse:
    Rust's text in both (one more field than commas, an empty line is a single
    None field, the quoted/unquoted field rules — Python only listed the error
    cases), ending "Returns None" / "Raises CSVError" "if the line is not valid
    CSV."
13. `sql/execution/export.rs` module doc ← Python's (CSV, JSON (one object per
    row) or SQL (CREATE TABLE and INSERT statements); what the transaction
    sees, in primary key order, columns in table order). Items, same text:
    "The result of an export."; rows "The number of exported table rows.";
    `export` "Exports the given table, or all tables if None (only as SQL).";
    the database export: tables after the tables they reference (other than
    themselves), otherwise by name, a cycle broken by taking the first
    remaining table by name, "The views follow the tables, each after the views
    it depends on, and otherwise by name." (the views sentence is new in both;
    both implementations did this without saying so); CSV and JSON lines (Rust's
    texts); SQL "its CREATE TABLE statement (the schema display, with defaults
    as SQL literals), then an INSERT statement per row. Executing the
    statements re-creates the table."; CSV field (Rust `csv_field`, Python
    `to_csv_field`) "None (an unquoted empty field) for NULL, the string itself
    for strings, otherwise the value as displayed in query results."; SQL
    literal "... SQL text that evaluates to exactly this value."; the smallest
    integer's code comment ← Rust's in both.
14. `sql/types/formats.py`: module docstring loses "Each format is defined in
    terms of the value display (`str(value)`), so that a data type which has no
    special form in a format uses its display." (Python-only); the literal
    fallback comment loses "The plan display shows constants of other data
    types as the SQL text that produces them." (Python-only); `from_text` ←
    Rust's `parse_value` text (as written by EXPORT, never trimmed, and the
    per-type syntax list), ending in "raises ValueError".
15. `sql/execution/import.rs` and `importer.py` module docs: one text
    (Python's — read and checked first, in order, first problem reported, one
    INSERT plan exactly as `INSERT INTO <table> (<columns>) VALUES (<values>)`
    with the CSV header or JSON member names as the column list — with Rust's
    "all rows are completed with the default values of the other columns, so
    the usual INSERT constraints and errors apply"). The row-building code
    comment: "Build the complete rows like INSERT does (with defaults) before
    inserting any of them, and insert them with an INSERT plan." in both. Items,
    same text: import ("... returning the number of inserted rows."), CSV lines
    (Rust's: header, rows, "Unquoted empty fields are NULL."), JSON lines,
    invalid value ("Returns an invalid value error for the given column."); the
    JSON value conversion, in both: "... null is NULL for every type. JSON
    numbers are read from their text: an INTEGER only from an integer without
    fraction or exponent (not 2.0 or 2e0), a FLOAT from any number (infinite
    beyond the float range). Values without a native JSON form, and only they,
    use the typed form {"type":"FLOAT","value":"NaN"}." (the number rules were
    only in Rust code comments, which stay); the typed form: "an object with
    exactly the string members type (the data type) and value (the value
    text)" in both (was Python-only). Rust's member-order code comment now
    points to `encoding::json`, where the rule is stated for both.

**Tier 4**

16. `sql/planner/planner.rs` code comment "(statistics, export, import, and
    those of the tier-4 extensions)" removed, and Python's "Transaction and
    explain statements are handled by Session." aligned with it: both now say
    "Transaction, explain, and the statements that aren't planned are handled
    by Session."
17. The other tier-4 helper docs and code comments were compared side by side;
    they are one-line summaries or state only rules of the module docs (e.g.
    "Views are listed in name order."), so nothing else changed.

### README

Both `README.md` files: the tier-3 "Extensions" section is now one text, the
union of the two tier-3 versions (paths of each extension's modules; the JSON
forms of results, nodes, column references, constants and operators; the
digest example; "In a cluster, the statistics belong to the client
connection."; statistics "under a key of their own, transactionally like any
other write (also through Raft)", dropped with the table; IMPORT "one string
literal per line, exactly like an `INSERT` with the CSV header or the JSON
member names as its column list"; the example session, whose output both
implementations produce; "these statements can't be explained"), followed by
EXT4_DOCS §8 word for word. The layout lists and the runner table gained the
`ext4/` directories; "Running" is one text (single node with `-c`, `toysql`
with `-H`/`-p` and the default `localhost:9601`, what a cluster is; Rust also
`./cluster/run.sh`); two wording differences in the golden script sections
were aligned. The remaining differences are language-specific paths, commands
and implementation notes (module lists, `check.sh` build step, test commands,
script discovery, launchers).

### Workspace finish

`grade.py` (tier 3's, docstring adapted) and `LAYOUT.md` written; stray
`__pycache__/` directories from the reconciliation removed from `python/`.
`check.sh`, the task directories and the Rust `target/` are as in tier 3.

### Verified

`check.sh` passes on both workspaces (Rust 0 warnings, 280/280 golden, 530/530
unit; Python 280/280 golden, 271/271 unit); `grade.py` with an empty scripts
dir reports 810/810 (Rust) and 551/551 (Python); `cp -a` copies elsewhere pass
`check.sh`, and grading them with a passing and a deliberately failing script
of each kind (expected output generated by Python, including the README
example) gives PASS/FAIL as expected in both languages with unchanged
regression totals and restored task directories.
