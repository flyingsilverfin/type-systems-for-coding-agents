"""The SQL planner.

Mirrors `src/sql/planner/planner.rs`.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from toydb.error import Error, errdata, errinput, panic
from toydb.sql.execution import system
from toydb.sql.parser import Parser, ast
from toydb.sql.parser.format import format_expr
from toydb.sql.planner._naming import kind as _kind
from toydb.sql.planner.plan import Aggregate, Direction, Node, Plan, invert_remap
from toydb.sql.types import Column, Expression, Label, Table, Value
from toydb.sql.types.matview import MaterializedView
from toydb.sql.types.view import View

if TYPE_CHECKING:
    from toydb.sql.engine import Catalog


class Planner:
    """The planner builds an execution plan from a parsed Abstract Syntax Tree,
    using the catalog for schema information.

    To build the plan, it recursively traverses the AST and transforms AST
    nodes into plan nodes. The planner also resolves column names to column
    indexes, using a Scope to track currently visible columns and tables at
    each node.
    """

    def __init__(self, catalog: "Catalog") -> None:
        """Creates a new planner."""
        self.catalog = catalog

    def build(self, statement: ast.Statement) -> Plan:
        """Builds a plan for an AST statement."""
        stmt = self.desugar(statement)
        if isinstance(stmt, ast.Statement.CreateTable):
            # The CHECK constraints are stored as written, so they are
            # taken from the statement before desugaring.
            assert isinstance(statement, ast.Statement.CreateTable)
            return self.build_create_table(stmt.name, stmt.columns, statement.constraints())
        elif isinstance(stmt, ast.Statement.DropTable):
            return self.build_drop_table(stmt.name, stmt.if_exists)

        elif isinstance(stmt, ast.Statement.Delete):
            return self.build_delete(stmt.table, stmt.where)
        elif isinstance(stmt, ast.Statement.Insert):
            return self.build_insert(stmt.table, stmt.columns, stmt.values)
        elif isinstance(stmt, ast.Statement.Update):
            return self.build_update(stmt.table, stmt.set, stmt.where)
        elif isinstance(stmt, ast.Statement.Select):
            return self.build_select(
                stmt.select,
                stmt.from_,
                stmt.where,
                stmt.group_by,
                stmt.having,
                stmt.order_by,
                stmt.offset,
                stmt.limit,
            )

        # Transaction, explain, and the statements that aren't planned
        # are handled by Session.
        panic(f"unexpected statement {statement!r}")

    @staticmethod
    def desugar(statement: ast.Statement) -> ast.Statement:
        """Lowers syntactic sugar in a statement before it is planned: a IS
        NOT NULL/NAN becomes NOT (a IS NULL/NAN). The parser keeps IS NOT so
        that statements can be written back as they were (e.g. for statement
        digests), but everything that compares AST expressions (e.g. GROUP BY
        and aggregate lookups) must see a single form."""
        return Planner.transform_expressions(statement, Planner.desugar_expression)

    @staticmethod
    def desugar_expression(expr: ast.Expression) -> ast.Expression:
        """Lowers syntactic sugar in an expression, as desugar() does."""

        def lower(expr: ast.Expression) -> ast.Expression:
            if isinstance(expr, ast.Expression.Operator) and _kind(expr.operator) == "is_not":
                op = expr.operator
                is_ = ast.Expression.from_operator(ast.Operator.Is(op.expr, op.literal))
                return ast.Expression.from_operator(ast.Operator.Not(is_))
            return expr

        return expr.transform(lower)

    @staticmethod
    def transform_expressions(
        statement: ast.Statement, f: Callable[[ast.Expression], ast.Expression]
    ) -> ast.Statement:
        """Applies a function to every top-level expression of a statement
        that the planner builds."""

        def xform(expr: ast.Expression | None) -> ast.Expression | None:
            return f(expr) if expr is not None else None

        def xform_from(item: ast.From) -> ast.From:
            if not isinstance(item, ast.From.Join):
                return item
            left, right = xform_from(item.left), xform_from(item.right)
            return replace(item, left=left, right=right, predicate=xform(item.predicate))

        match statement:
            case ast.Statement.CreateTable(columns=columns, checks=checks):
                columns = [
                    replace(
                        column,
                        default=xform(column.default),
                        checks=[f(check) for check in column.checks],
                    )
                    for column in columns
                ]
                checks = [replace(check, condition=f(check.condition)) for check in checks]
                return replace(statement, columns=columns, checks=checks)
            case ast.Statement.Delete(where=where):
                return replace(statement, where=xform(where))
            case ast.Statement.Insert(values=values):
                rows = [[f(expr) for expr in row] for row in values]
                return replace(statement, values=rows)
            case ast.Statement.Update(set=set, where=where):
                set = {column: xform(expr) for column, expr in set.items()}
                return replace(statement, set=set, where=xform(where))
            case ast.Statement.Select():
                return replace(
                    statement,
                    select=[(f(expr), alias) for expr, alias in statement.select],
                    from_=[xform_from(item) for item in statement.from_],
                    where=xform(statement.where),
                    group_by=[f(expr) for expr in statement.group_by],
                    having=xform(statement.having),
                    order_by=[(f(expr), dir) for expr, dir in statement.order_by],
                    offset=xform(statement.offset),
                    limit=xform(statement.limit),
                )
            case _:
                return statement

    def build_create_table(
        self,
        name: str,
        columns: list[ast.Column],
        checks: list[tuple[str | None, ast.Expression]],
    ) -> Plan:
        """Builds a CREATE TABLE plan."""
        # Most schema validation happens during execution via Table.validate().
        primary_key = next((i for i, c in enumerate(columns) if c.primary_key), None)
        if primary_key is None:
            raise errinput(f"no primary key for table {name}")
        if sum(1 for c in columns if c.primary_key) > 1:
            raise errinput(f"multiple primary keys for table {name}")

        def build_column(c: ast.Column) -> Column:
            nullable = c.nullable if c.nullable is not None else not c.primary_key
            default: Value | None
            if c.default is not None:
                default = self.build_constant_value(c.default)
            elif nullable:
                default = Value.Null()
            else:
                default = None
            return Column(
                name=c.name,
                datatype=c.datatype,
                nullable=nullable,
                default=default,
                unique=c.unique or c.primary_key,
                index=(c.index or c.unique or c.references is not None) and not c.primary_key,
                references=c.references,
            )

        schema = Table(
            name=name, primary_key=primary_key, columns=[build_column(c) for c in columns]
        )
        return Plan.CreateTable(
            schema=schema,
            checks=[(check_name, format_expr(condition)) for check_name, condition in checks],
        )

    def build_drop_table(self, name: str, if_exists: bool) -> Plan:
        """Builds a DROP TABLE plan."""
        return Plan.DropTable(name=name, if_exists=if_exists)

    def build_delete(self, table_name: str, where: ast.Expression | None) -> Plan:
        """Builds a DELETE plan."""
        table = self.catalog.must_get_table(table_name)
        scope = Scope.from_table(table)
        filter = self.build_expression(where, scope) if where is not None else None
        return Plan.Delete(
            table=table.name,
            primary_key=table.primary_key,
            source=Node.Scan(table=table, filter=filter, alias=None),
        )

    def build_insert(
        self,
        table_name: str,
        columns: list[str] | None,
        values: list[list[ast.Expression]],
    ) -> Plan:
        """Builds an INSERT plan."""
        table = self.catalog.must_get_table(table_name)
        column_map: dict[int, int] | None = None
        if columns is not None:
            column_map = {}
            for vindex, name in enumerate(columns):
                cindex = next((i for i, c in enumerate(table.columns) if c.name == name), None)
                if cindex is None:
                    raise errinput(f"unknown column {name} in table {table.name}")
                if cindex in column_map:
                    raise errinput(f"column {name} given multiple times")
                column_map[cindex] = vindex
        scope = Scope()
        rows = [[self.build_expression(expr, scope) for expr in exprs] for exprs in values]
        return Plan.Insert(table=table, column_map=column_map, source=Node.Values(rows=rows))

    def build_update(
        self,
        table_name: str,
        set: dict[str, ast.Expression | None],
        where: ast.Expression | None,
    ) -> Plan:
        """Builds an UPDATE plan."""
        table = self.catalog.must_get_table(table_name)
        scope = Scope.from_table(table)
        filter = self.build_expression(where, scope) if where is not None else None
        expressions: list[tuple[int, Expression]] = []
        for column, ast_expr in sorted(set.items()):  # ordered by column, like a BTreeMap
            index = scope.lookup_column(None, column)
            if ast_expr is not None:
                expr = self.build_expression(ast_expr, scope)
            elif (default := table.columns[index].default) is not None:
                expr = Expression.Constant(default)
            else:
                raise errinput(f"column {column} has no default value")
            expressions.append((index, expr))
        return Plan.Update(
            table=table,
            primary_key=table.primary_key,
            source=Node.Scan(table=table, filter=filter, alias=None),
            expressions=expressions,
        )

    def build_select(
        self,
        select: list[tuple[ast.Expression, str | None]],
        from_: list[ast.From],
        where: ast.Expression | None,
        group_by: list[ast.Expression],
        having: ast.Expression | None,
        order_by: list[tuple[ast.Expression, ast.Direction]],
        offset: ast.Expression | None,
        limit: ast.Expression | None,
    ) -> Plan:
        """Builds a SELECT plan."""
        scope = Scope()

        # Build FROM clause.
        node: Node
        if from_:
            node = self.build_from_clause(from_, scope)
        else:
            # For a constant SELECT, emit a single empty row to project with.
            # This allows using aggregate functions and WHERE as normal.
            node = Node.Values(rows=[[]])

        # Expand out SELECT * to all FROM columns if there are multiple SELECT
        # expressions or a GROUP BY clause (to ensure all columns are in GROUP
        # BY). For simplicity, expressions only supports scalar values, so we
        # special-case the * tuple here.
        if (ast.Expression.All(), None) in select:
            if node.columns() == 0:
                raise errinput("SELECT * requires a FROM clause")
            if len(select) > 1 or group_by:
                expanded: list[tuple[ast.Expression, str | None]] = []
                for expr, alias in select:
                    if isinstance(expr, ast.Expression.All):
                        expanded.extend(
                            (node.column_label(i).into_ast_expression(), None)
                            for i in range(node.columns())
                        )
                    else:
                        expanded.append((expr, alias))
                select = expanded

        # Build WHERE clause.
        if where is not None:
            predicate = self.build_expression(where, scope)
            node = Node.Filter(source=node, predicate=predicate)

        # Build aggregate functions and GROUP BY clause.
        aggregates = self.collect_aggregates(select, having, order_by)
        if group_by or aggregates:
            node, scope = self.build_aggregate(node, group_by, aggregates, scope)

        # Build SELECT clause. We can omit this for a trivial SELECT *.
        if select != [(ast.Expression.All(), None)]:
            # Prepare the post-projection scope.
            child_scope = scope.project(select)

            # Build the SELECT column expressions and aliases.
            expressions: list[Expression] = []
            aliases: list[Label] = []
            for expr, alias in select:
                expressions.append(self.build_expression(expr, scope))
                aliases.append(Label.from_name(alias))

            # Add hidden columns for HAVING and ORDER BY columns not in SELECT.
            hidden = self.build_select_hidden(having, order_by, scope, child_scope)
            aliases.extend(Label.None_() for _ in hidden)
            expressions.extend(hidden)

            scope = child_scope
            node = Node.Projection(source=node, expressions=expressions, aliases=aliases)

        # Build HAVING clause.
        if having is not None:
            if not scope.aggregates:
                raise errinput("HAVING requires GROUP BY or aggregate function")
            predicate = self.build_expression(having, scope)
            node = Node.Filter(source=node, predicate=predicate)

        # Build ORDER BY clause.
        if order_by:
            key = [
                (self.build_expression(expr, scope), Direction.from_ast(dir))
                for expr, dir in order_by
            ]
            node = Node.Order(source=node, key=key)

        # Build OFFSET clause.
        if offset is not None:
            value = self.build_constant_value(offset)
            if not isinstance(value, Value.Integer) or value.value < 0:
                raise errinput(f"invalid offset {value}")
            node = Node.Offset(source=node, offset=value.value)

        # Build LIMIT clause.
        if limit is not None:
            match self.build_constant_value(limit):
                case Value.Integer(value) if value >= 0:
                    node = Node.Limit(source=node, limit=value)
                case value:
                    raise errinput(f"invalid limit {value}")

        # Remove any hidden columns before emitting the result.
        if (targets := scope.remap_hidden()) is not None:
            node = Node.Remap(source=node, targets=targets)

        return Plan.Select(node)

    def build_from_clause(self, from_: list[ast.From], scope: "Scope") -> Node:
        """Builds a FROM clause consisting of one or more items. Each item is
        either a table or a join of two or more tables. All items are
        implicitly joined, e.g. "SELECT * FROM a, b" is an implicit full join
        of a and b."""
        # Build the first FROM item. A FROM clause must have at least one.
        if not from_:
            raise errinput("no from items given")
        node = self.build_from(from_[0], scope)

        # Build and implicitly join additional items.
        for item in from_[1:]:
            right = self.build_from(item, scope)
            node = Node.NestedLoopJoin(left=node, right=right, predicate=None, outer=False)
        return node

    def build_from(self, from_: ast.From, parent_scope: "Scope") -> Node:
        """Builds FROM items, which can either be a single table or a chained
        join of multiple tables, e.g. "SELECT * FROM a LEFT JOIN b ON b.a_id =
        a.id"."""
        # Each from item is built in its own scope, such that a join node only
        # sees the columns of its children. It's then merged into the parent.
        scope = Scope()

        node: Node
        # A full table scan, a view, a materialized view, or a system
        # table.
        if isinstance(from_, ast.From.Table):
            name, alias = from_.name, from_.alias
            if (table := self.catalog.get_table(name)) is not None:
                scope.add_table(table, alias)
                node = Node.Scan(table=table, filter=None, alias=alias)
            elif (view := self.catalog.get_view(name)) is not None:
                scope.add_view(view, alias)
                node = self.build_view(view, alias)
            elif (matview := self.catalog.get_matview(name)) is not None:
                scope.add_view(matview, alias)
                node = self.build_matview(matview, alias)
            elif (table := system.schema(name)) is not None:
                scope.add_table(table, alias)
                node = Node.SystemTable(table=table, alias=alias)
            else:
                raise errinput(f"table {name} does not exist")

        # A two-way join. The left or right nodes may be chained joins.
        elif isinstance(from_, ast.From.Join):
            left_from, right_from, type = from_.left, from_.right, from_.type
            ast_predicate = from_.predicate
            # Right joins are built as a left join then column swap.
            if type == ast.JoinType.Right:
                left_from, right_from = right_from, left_from

            # Build the left and right nodes.
            left = self.build_from(left_from, scope)
            right = self.build_from(right_from, scope)
            left_size, right_size = left.columns(), right.columns()

            # Build the join node.
            predicate = (
                self.build_expression(ast_predicate, scope)
                if ast_predicate is not None
                else None
            )
            outer = type.is_outer()
            node = Node.NestedLoopJoin(
                left=left, right=right, predicate=predicate, outer=outer
            )

            # For right joins, swap the columns.
            if type == ast.JoinType.Right:
                size = left_size + right_size
                targets: list[int | None] = [(i + right_size) % size for i in range(size)]
                scope = scope.remap(targets)
                node = Node.Remap(source=node, targets=targets)

        else:
            panic(f"unknown from item {from_!r}")

        parent_scope.merge(scope)
        return node

    def build_view(self, view: View, alias: str | None) -> Node:
        """Builds a view's query from its stored text, as a View node."""
        plan = self.build(Parser.parse(view.query))
        if not isinstance(plan, Plan.Select):
            raise errdata(f"view {view.name} has no SELECT query")
        root = plan.root
        if root.columns() != len(view.columns):
            raise errinput(
                f"wrong number of column names for view {view.name}: "
                f"expected {root.columns()}, found {len(view.columns)}"
            )
        return Node.View(name=view.name, alias=alias, column_names=view.columns, source=root)

    def build_matview(self, matview: MaterializedView, alias: str | None) -> Node:
        """Builds a materialized view as a MaterializedView node, with its
        query planned from its stored text."""
        match self.build(Parser.parse(matview.query)):
            case Plan.Select(root):
                pass
            case _:
                raise errdata(f"materialized view {matview.name} has no SELECT query")
        if root.columns() != len(matview.columns):
            raise errinput(
                f"wrong number of column names for view {matview.name}: "
                f"expected {root.columns()}, found {len(matview.columns)}"
            )
        return Node.MaterializedView(
            name=matview.name, alias=alias, column_names=matview.columns, query=root
        )

    def build_aggregate(
        self,
        source: Node,
        group_by: list[ast.Expression],
        aggregates: list[ast.Expression],
        scope: "Scope",
    ) -> tuple[Node, "Scope"]:
        """Builds an aggregate node, which computes aggregates for a set of
        GROUP BY buckets. The aggregate functions have been collected from the
        SELECT, HAVING, and ORDER BY clauses.

        The ast.Expression for each aggregate function and GROUP BY expression
        is tracked in the Scope and mapped to the column index. Later nodes
        (i.e. SELECT, HAVING, and ORDER BY) can look up the column index of
        aggregate expressions while building expressions. Consider e.g.:

        SELECT SUM(a) / COUNT(*) FROM t GROUP BY b % 10 HAVING b % 10 >= 5 ORDER BY MAX(c)

        This will build an Aggregate node for SUM(a), COUNT(*), MAX(c) bucketed
        by b % 10. The SELECT can look up up SUM(a) and COUNT(*) to compute the
        division, and HAVING can look up b % 10 to compute the predicate.

        Returns the node and its scope, which replaces the given scope (Rust
        assigns it through the `&mut Scope`).
        """
        # Construct a child scope with the group_by and aggregate AST
        # expressions, for lookups. Discard duplicate expressions.
        child_scope = scope.spawn()
        group_by = [e for e in group_by if child_scope.add_aggregate(e, scope) is not None]
        aggregates = [e for e in aggregates if child_scope.add_aggregate(e, scope) is not None]

        # Build the node from the remaining unique expressions.
        node = Node.Aggregate(
            source=source,
            group_by=[self.build_expression(expr, scope) for expr in group_by],
            aggregates=[self.build_aggregate_function(expr, scope) for expr in aggregates],
        )
        return node, child_scope

    @staticmethod
    def build_aggregate_function(expr: ast.Expression, scope: "Scope") -> Aggregate:
        """Builds an aggregate function from an AST expression."""
        if not isinstance(expr, ast.Expression.Function):
            panic("aggregate expression must be function")
        name, args = expr.name, expr.args
        if len(args) != 1:
            raise errinput(f"{name} takes 1 argument")
        if args[0].contains(Planner.is_aggregate_function):
            raise errinput("aggregate functions can't be nested")
        # Special-case COUNT(*) since expressions don't support tuples.
        if name == "count" and isinstance(args[0], ast.Expression.All):
            argument = Expression.Constant(Value.Boolean(True))
        else:
            argument = Planner.build_expression(args[0], scope)
        match name:
            case "avg":
                return Aggregate.Average(argument)
            case "count":
                return Aggregate.Count(argument)
            case "min":
                return Aggregate.Min(argument)
            case "max":
                return Aggregate.Max(argument)
            case "sum":
                return Aggregate.Sum(argument)
            case _:
                raise errinput(f"unknown aggregate function {name}")

    @staticmethod
    def is_aggregate_function(expr: ast.Expression) -> bool:
        """Checks whether a given AST expression is an aggregate function."""
        if isinstance(expr, ast.Expression.Function):
            return expr.name in ("avg", "count", "max", "min", "sum")
        return False

    @staticmethod
    def collect_aggregates(
        select: list[tuple[ast.Expression, str | None]],
        having: ast.Expression | None,
        order_by: list[tuple[ast.Expression, ast.Direction]],
    ) -> list[ast.Expression]:
        """Collects aggregate functions from SELECT, HAVING, and ORDER BY
        clauses."""
        exprs = [expr for expr, _ in select]
        if having is not None:
            exprs.append(having)
        exprs.extend(expr for expr, _ in order_by)
        aggregates: list[ast.Expression] = []
        for expr in exprs:
            expr.collect(Planner.is_aggregate_function, aggregates)
        return aggregates

    def build_select_hidden(
        self,
        having: ast.Expression | None,
        order_by: list[tuple[ast.Expression, ast.Direction]],
        scope: "Scope",
        child_scope: "Scope",
    ) -> list[Expression]:
        """Builds hidden columns for a projection to pass through columns that
        are used by downstream nodes. Consider e.g.:

        SELECT id FROM table ORDER BY value

        The ORDER BY node is evaluated after the SELECT projection (it may need
        to order on projected columns), but "value" isn't projected and thus
        isn't available to the ORDER BY node. We add a hidden "value" column to
        the projection to satisfy the ORDER BY.

        Hidden columns are tracked in the scope and stripped before the result
        is returned to the client.
        """
        hidden: list[Expression] = []

        def visit(expr: ast.Expression) -> bool:
            # If this is an aggregate or GROUP BY expression that isn't
            # already available in the child scope, add a hidden column.
            index = scope.lookup_aggregate(expr)
            if index is not None and child_scope.lookup_aggregate(expr) is None:
                child_scope.add_passthrough(scope, index, True)
                hidden.append(Expression.Column(index))
                return True

            # Look for column references that don't exist post-projection,
            # but that do exist in the parent, and add hidden columns.
            if not isinstance(expr, ast.Expression.Column):
                return True
            try:
                child_scope.lookup_column(expr.table, expr.column)
                return True
            except Error:
                pass
            try:
                index = scope.lookup_column(expr.table, expr.column)
            except Error:
                # If the parent lookup fails too (i.e. unknown column),
                # ignore the error. It will be surfaced during building.
                return True
            child_scope.add_passthrough(scope, index, True)
            hidden.append(Expression.Column(index))
            return True

        exprs = [having] if having is not None else []
        exprs.extend(expr for expr, _ in order_by)
        for expr in exprs:
            expr.walk(visit)
        return hidden

    @staticmethod
    def build_expression(expr: ast.Expression, scope: "Scope") -> Expression:
        """Builds an expression from an AST expression, looking up columns and
        aggregate expressions in the scope."""
        # Look up aggregate functions or GROUP BY expressions. These were added
        # to the scope when building the Aggregate node, if any.
        if (index := scope.lookup_aggregate(expr)) is not None:
            return Expression.Column(index)

        # Helper for building a child expression.
        def build(expr: ast.Expression) -> Expression:
            return Planner.build_expression(expr, scope)

        # For simplicity, expression evaluation only supports scalar
        # values, not compound types like tuples. Support for * is
        # therefore special-cased in SELECT and COUNT(*).
        if isinstance(expr, ast.Expression.All):
            raise errinput("unsupported use of *")
        elif isinstance(expr, ast.Expression.Literal):
            to_value = _LITERAL_VALUES.get(type(expr.literal), _null_value)
            return Expression.Constant(to_value(expr.literal))
        elif isinstance(expr, ast.Expression.Column):
            return Expression.Column(scope.lookup_column(expr.table, expr.column))
        elif isinstance(expr, ast.Expression.Function):
            match (expr.name, len(expr.args)):
                # NB: aggregate functions are processed above.
                case ("sqrt", 1):
                    return Expression.SquareRoot(build(expr.args[0]))
                case (name, n):
                    raise errinput(f"unknown function {name} with {n} arguments")
        elif isinstance(expr, ast.Expression.Operator):
            op = expr.operator
            builder = _OPERATOR_BUILDERS.get(_kind(op))
            if builder is None:
                panic(f"unknown operator {op!r}")
            return builder(op, build)
        panic(f"unknown expression {expr!r}")

    @staticmethod
    def build_constant_value(expr: ast.Expression) -> Value:
        """Builds a constant value from an AST expression by evaluating it.
        The expression can't contain column references or aggregate
        functions."""
        return Planner.build_expression(expr, Scope()).evaluate(None)


def _null_value(literal: ast.Literal) -> Value:
    return Value.Null()


_LITERAL_VALUES: dict[type, Callable[[Any], Value]] = {
    ast.Literal.Null: _null_value,
    ast.Literal.Boolean: lambda literal: Value.Boolean(literal.value),
    ast.Literal.Integer: lambda literal: Value.Integer(literal.value),
    ast.Literal.Float: lambda literal: Value.Float(literal.value),
    ast.Literal.String: lambda literal: Value.String(literal.value),
}

_Build = Callable[[ast.Expression], Expression]


def _op_and(op: Any, build: _Build) -> Expression:
    return Expression.And(build(op.lhs), build(op.rhs))


def _op_not(op: Any, build: _Build) -> Expression:
    return Expression.Not(build(op.expr))


def _op_or(op: Any, build: _Build) -> Expression:
    return Expression.Or(build(op.lhs), build(op.rhs))


def _op_equal(op: Any, build: _Build) -> Expression:
    return Expression.Equal(build(op.lhs), build(op.rhs))


def _op_greater_than(op: Any, build: _Build) -> Expression:
    return Expression.GreaterThan(build(op.lhs), build(op.rhs))


def _op_greater_than_or_equal(op: Any, build: _Build) -> Expression:
    lhs, rhs = op.lhs, op.rhs
    return Expression.Or(
        Expression.GreaterThan(build(lhs), build(rhs)),
        Expression.Equal(build(lhs), build(rhs)),
    )


def _op_is(op: Any, build: _Build) -> Expression:
    built = build(op.expr)
    literal = op.literal
    if isinstance(literal, ast.Literal.Null):
        return Expression.Is(built, Value.Null())
    elif isinstance(literal, ast.Literal.Float) and math.isnan(literal.value):
        return Expression.Is(built, Value.Float(literal.value))
    panic(f"invalid IS value {literal!r}")  # enforced by parser


def _op_is_not(op: Any, build: _Build) -> Expression:
    # Normally lowered by desugar(), but expressions may
    # also be built directly.
    is_ = ast.Expression.from_operator(ast.Operator.Is(op.expr, op.literal))
    return Expression.Not(build(is_))


def _op_less_than(op: Any, build: _Build) -> Expression:
    return Expression.LessThan(build(op.lhs), build(op.rhs))


def _op_less_than_or_equal(op: Any, build: _Build) -> Expression:
    lhs, rhs = op.lhs, op.rhs
    return Expression.Or(
        Expression.LessThan(build(lhs), build(rhs)),
        Expression.Equal(build(lhs), build(rhs)),
    )


def _op_like(op: Any, build: _Build) -> Expression:
    return Expression.Like(build(op.lhs), build(op.rhs))


def _op_not_equal(op: Any, build: _Build) -> Expression:
    return Expression.Not(Expression.Equal(build(op.lhs), build(op.rhs)))


def _op_add(op: Any, build: _Build) -> Expression:
    return Expression.Add(build(op.lhs), build(op.rhs))


def _op_divide(op: Any, build: _Build) -> Expression:
    return Expression.Divide(build(op.lhs), build(op.rhs))


def _op_exponentiate(op: Any, build: _Build) -> Expression:
    return Expression.Exponentiate(build(op.lhs), build(op.rhs))


def _op_factorial(op: Any, build: _Build) -> Expression:
    return Expression.Factorial(build(op.expr))


def _op_identity(op: Any, build: _Build) -> Expression:
    return Expression.Identity(build(op.expr))


def _op_remainder(op: Any, build: _Build) -> Expression:
    return Expression.Remainder(build(op.lhs), build(op.rhs))


def _op_multiply(op: Any, build: _Build) -> Expression:
    return Expression.Multiply(build(op.lhs), build(op.rhs))


def _op_negate(op: Any, build: _Build) -> Expression:
    return Expression.Negate(build(op.expr))


def _op_subtract(op: Any, build: _Build) -> Expression:
    return Expression.Subtract(build(op.lhs), build(op.rhs))


_OPERATOR_BUILDERS: dict[str, Callable[[Any, _Build], Expression]] = {
    "and": _op_and,
    "not": _op_not,
    "or": _op_or,
    "equal": _op_equal,
    "greater_than": _op_greater_than,
    "greater_than_or_equal": _op_greater_than_or_equal,
    "is": _op_is,
    "is_not": _op_is_not,
    "less_than": _op_less_than,
    "less_than_or_equal": _op_less_than_or_equal,
    "like": _op_like,
    "not_equal": _op_not_equal,
    "add": _op_add,
    "divide": _op_divide,
    "exponentiate": _op_exponentiate,
    "factorial": _op_factorial,
    "identity": _op_identity,
    "remainder": _op_remainder,
    "multiply": _op_multiply,
    "negate": _op_negate,
    "subtract": _op_subtract,
}


@dataclass
class Scope:
    """A scope maps column/table names to input column indexes, for lookups
    during expression construction. It also tracks aggregate and GROUP BY
    expressions, as well as hidden columns (e.g. ORDER BY columns that aren't
    projected in the SELECT clause).

    When building expressions, the scope is used to resolve column names to
    column indexes, which are placed in the plan and used during execution.
    Expression evaluation generally happens in the context of an input row.
    This row may come directly from a single table, or it may be the result of
    a long chain of joins and projections. The scope keeps track of which
    columns are currently visible and what names they have.

    `Scope()` creates a new, empty scope.
    """

    columns: list[Label] = field(default_factory=list)
    """The currently visible columns. If empty, only constant expressions can
    be used (no column references)."""
    tables: set[str] = field(default_factory=set)
    """Index of currently visible tables, by query name (e.g. may be aliased)."""
    qualified: dict[tuple[str, str], int] = field(default_factory=dict)
    """Index of fully qualified table.column names to column indexes. Qualified
    names are always unique within a scope."""
    unqualified: dict[str, list[int]] = field(default_factory=dict)
    """Index of unqualified column names to column indexes. If a name points
    to multiple columns, lookups will fail with an ambiguous name error."""
    aggregates: dict[ast.Expression, int] = field(default_factory=dict)
    """Index of aggregate and GROUP BY expressions to column indexes. This is
    used to track output columns of Aggregate nodes and look them up from
    expressions in downstream SELECT, HAVING, and ORDER BY clauses. If the
    node contains an (inner) Aggregate node, this is never empty."""
    hidden: set[int] = field(default_factory=set)
    """Hidden columns. These are used to pass e.g. ORDER BY and HAVING
    expressions through SELECT projection nodes if the expressions aren't
    already projected. They should be removed before emitting results."""

    @classmethod
    def from_table(cls, table: Table) -> "Scope":
        """Creates a scope from a table, using the table's original name."""
        scope = cls()
        scope.add_table(table, None)
        return scope

    def spawn(self) -> "Scope":
        """Creates a new child scope that inherits from the parent scope."""
        child = Scope()
        child.tables = set(self.tables)  # retain table names
        return child

    def add_table(self, table: Table, alias: str | None) -> None:
        """Adds a table to the scope. The label is either the table's original
        name or an alias, and must be unique. All table columns are added, in
        order."""
        name = alias if alias is not None else table.name
        if name in self.tables:
            raise errinput(f"duplicate table name {name}")
        for column in table.columns:
            self.add_column(Label.Qualified(name, column.name))
        self.tables.add(name)

    def add_view(self, view: View | MaterializedView, alias: str | None) -> None:
        """Adds a view to the scope, like a table with the view's columns."""
        name = alias if alias is not None else view.name
        if name in self.tables:
            raise errinput(f"duplicate table name {name}")
        for column in view.columns:
            self.add_column(Label.Qualified(name, column))
        self.tables.add(name)

    def add_column(self, label: Label) -> int:
        """Appends a column with the given label to the scope. Returns the
        column index."""
        index = len(self.columns)
        match label:
            case Label.Qualified(table, column):
                self.qualified[(table, column)] = index
        match label:
            case Label.Qualified(_, name) | Label.Unqualified(name):
                self.unqualified.setdefault(name, []).append(index)
        self.columns.append(label)
        return index

    def lookup_column(self, table: str | None, name: str) -> int:
        """Looks up a column index by name, if possible."""
        fmtname = f"{table}.{name}" if table is not None else name
        if not self.columns:
            raise errinput(f"expression must be constant, found column {fmtname}")
        if table is not None:
            if table not in self.tables:
                raise errinput(f"unknown table {table}")
            if (index := self.qualified.get((table, name))) is not None:
                return index
        elif (indexes := self.unqualified.get(name)) is not None:
            if len(indexes) > 1:
                raise errinput(f"ambiguous column {name}")
            return indexes[0]
        if self.aggregates:
            raise errinput(
                f"column {fmtname} must be used in an aggregate or GROUP BY expression"
            )
        raise errinput(f"unknown column {fmtname}")

    def add_aggregate(self, expr: ast.Expression, parent: "Scope") -> int | None:
        """Adds an aggregate expression to the scope, returning the new column
        index or None if the expression already exists. This is either an
        aggregate function or a GROUP BY expression, used to look up the
        aggregate output column from e.g. SELECT, HAVING, and ORDER BY."""
        if expr in self.aggregates:
            return None
        # If this is a simple column reference (i.e. GROUP BY foo), pass
        # through the column label from the parent scope for lookups.
        label: Label = Label.None_()
        if isinstance(expr, ast.Expression.Column):
            # Ignore errors, they will be emitted when building the expression.
            try:
                label = parent.columns[parent.lookup_column(expr.table, expr.column)]
            except Error:
                pass
        index = self.add_column(label)
        self.aggregates[expr] = index
        return index

    def lookup_aggregate(self, expr: ast.Expression) -> int | None:
        """Looks up an aggregate column index by aggregate function or GROUP
        BY expression."""
        return self.aggregates.get(expr)

    def add_passthrough(self, parent: "Scope", parent_index: int, hide: bool) -> int:
        """Adds a column that passes through a column from the parent scope,
        retaining its properties. If hide is true, the column is hidden."""
        index = self.add_column(parent.columns[parent_index])
        for expr, i in parent.aggregates.items():
            if i == parent_index:
                self.aggregates.setdefault(expr, index)
        if hide or parent_index in parent.hidden:
            self.hidden.add(index)
        return index

    def merge(self, scope: "Scope") -> None:
        """Merges two scopes, by appending the given scope to self."""
        for table in scope.tables:
            if table in self.tables:
                raise errinput(f"duplicate table name {table}")
            self.tables.add(table)
        offset = len(self.columns)
        for label in scope.columns:
            self.add_column(label)
        for expr, index in scope.aggregates.items():
            self.aggregates.setdefault(expr, index + offset)
        self.hidden.update(index + offset for index in scope.hidden)

    def project(self, expressions: list[tuple[ast.Expression, str | None]]) -> "Scope":
        """Projects the scope via the given expressions and aliases, creating
        a new child scope with one column per expression. These may be a
        simple column reference (e.g. "SELECT a, b FROM table"), which passes
        through the corresponding column from the original scope and retains
        its qualified and unqualified names. Otherwise, for non-trivial column
        references, a new column is created for the expression. Explicit
        aliases may be given."""
        child = self.spawn()
        for expr, alias in expressions:
            # Use the alias if given, or look up any column references.
            label: Label = Label.None_()
            if alias is not None:
                label = Label.Unqualified(alias)
            else:
                match expr:
                    case ast.Expression.Column(table, column):
                        # Ignore errors, they will be surfaced in build_expression().
                        try:
                            label = self.columns[self.lookup_column(table, column)]
                        except Error:
                            pass
            index = child.add_column(label)
            # If this is an aggregate query, then all projected expressions
            # must also be aggregates by definition (an aggregate node can only
            # emit aggregate functions or GROUP BY expressions).
            if self.aggregates:
                child.aggregates.setdefault(expr, index)
        return child

    def remap(self, targets: list[int | None]) -> "Scope":
        """Remaps the scope using the given targets."""
        child = self.spawn()
        for index in invert_remap(targets):
            if index is not None:
                child.add_passthrough(self, index, False)
        return child

    def remove_hidden(self) -> set[int] | None:
        """Removes hidden columns from the scope, returning their indexes or
        None if no columns are hidden."""
        if not self.hidden:
            return None
        hidden, self.hidden = self.hidden, set()
        self.columns = [label for i, label in enumerate(self.columns) if i not in hidden]
        self.qualified = {k: i for k, i in self.qualified.items() if i not in hidden}
        self.unqualified = {
            name: retained
            for name, indexes in self.unqualified.items()
            if (retained := [i for i in indexes if i not in hidden])
        }
        self.aggregates = {e: i for e, i in self.aggregates.items() if i not in hidden}
        return hidden

    def remap_hidden(self) -> list[int | None] | None:
        """Removes hidden columns from the scope and returns the remaining
        column indexes as a Remap targets list, or None if no columns are
        hidden. A Remap targets list maps parent column indexes to child
        column indexes, or None if a column should be dropped."""
        size = len(self.columns)
        hidden = self.remove_hidden()
        if hidden is None:
            return None
        targets: list[int | None] = [None] * size
        index = 0
        for old_index in range(size):
            if old_index not in hidden:
                targets[old_index] = index
                index += 1
        return targets
