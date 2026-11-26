"""Result description for `DESCRIBE`: the result columns of a statement, or
the columns of a table or view, with their data types and nullability.

A statement is described from its plan before optimization, so no expression
is evaluated.

* The type of an expression is the data type of the values it returns when
  its evaluation succeeds. It is unknown if that depends on the values of its
  operands, not only on their types, or if the expression can't return a
  non-NULL value. The NULL constant only returns NULL; an operand of unknown
  type may return values of any type.
* An expression is nullable if it can return NULL: a nullable column, a
  column of the inner side of an outer join, the NULL constant, an operator or
  function with a nullable operand (except `IS NULL`), and every aggregate
  function except `count`.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from toydb.error import errinput, panic
from toydb.sql.execution import system
from toydb.sql.planner.plan import Aggregate, Node, Plan, invert_remap
from toydb.sql.planner.planner import Planner
from toydb.sql.types import DataType, Expression, Label, Row, Table, Value
from toydb.sql.types import expression as E

if TYPE_CHECKING:
    from toydb.sql.engine import Catalog

COLUMNS: list[Label] = [Label.Unqualified(name) for name in ("column", "type", "nullable")]
"""The DESCRIBE result columns."""


@dataclass(frozen=True)
class ColumnDescription:
    """A described column: its name, data type and nullability."""

    name: str | None
    """The column name, or None if the column has none."""
    datatype: DataType | None
    """The data type, or None if it is unknown."""
    nullable: bool
    """True if the column can be NULL."""

    def row(self) -> Row:
        """Returns the DESCRIBE result row of the column."""
        return [
            Value.String(self.name) if self.name is not None else Value.Null(),
            Value.String(str(self.datatype)) if self.datatype is not None else Value.Null(),
            Value.Boolean(self.nullable),
        ]


def describe(plan: Plan) -> list[ColumnDescription]:
    """Describes the result columns of a plan: one entry per column of a
    query, none for other statements."""
    if isinstance(plan, Plan.Select):
        root = plan.root
        descriptions: list[ColumnDescription] = []
        for index in range(root.columns()):
            match root.column_label(index):
                case Label.None_():
                    name = None
                case label:
                    name = str(label)
            descriptions.append(ColumnDescription(name, *describe_column(root, index)))
        return descriptions
    elif isinstance(
        plan, (Plan.CreateTable, Plan.DropTable, Plan.Delete, Plan.Insert, Plan.Update)
    ):
        return []
    panic(f"unknown plan {plan!r}")


def describe_table(catalog: "Catalog", name: str) -> list[ColumnDescription]:
    """Describes the columns of a table, view, materialized view or system
    table."""
    if (table := catalog.get_table(name)) is not None:
        return describe_schema(table)
    if (view := catalog.get_view(name)) is not None:
        node = Planner(catalog).build_view(view, None)
        return [
            ColumnDescription(column, *describe_column(node, index))
            for index, column in enumerate(view.columns)
        ]
    if (matview := catalog.get_matview(name)) is not None:
        node = Planner(catalog).build_matview(matview, None)
        return [
            ColumnDescription(column, *describe_column(node, index))
            for index, column in enumerate(matview.columns)
        ]
    if (table := system.schema(name)) is not None:
        return describe_schema(table)
    raise errinput(f"table {name} does not exist")


def describe_schema(table: Table) -> list[ColumnDescription]:
    """Describes the columns of a table schema."""
    return [
        ColumnDescription(column.name, column.datatype, column.nullable)
        for column in table.columns
    ]


def describe_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    """Returns the data type (None if unknown) and the nullability of a
    node's column."""
    describer = _COLUMN_DESCRIBERS.get(type(node).__name__.lower())
    if describer is None:
        return None, True
    return describer(node, index)


def _describe_table_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    column = node.table.columns[index]
    return column.datatype, column.nullable


def _describe_aggregate_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    source, group_by, aggregates = node.source, node.group_by, node.aggregates
    if index < len(group_by):
        expr = group_by[index]
        return expression_type(expr, source), is_nullable(expr, source)
    aggregate = aggregates[index - len(group_by)]
    return aggregate_type(aggregate, source), aggregate_nullable(aggregate)


def _describe_projection_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    expr = node.expressions[index]
    return expression_type(expr, node.source), is_nullable(expr, node.source)


def _describe_remap_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    match invert_remap(node.targets)[index]:
        case None:
            return None, True
        case source_index:
            return describe_column(node.source, source_index)


def _describe_join_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    left, right = node.left, node.right
    if index < left.columns():
        return describe_column(left, index)
    datatype, nullable = describe_column(right, index - left.columns())
    return datatype, nullable or node.outer


def _describe_source_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    return describe_column(node.source, index)


def _describe_matview_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    return describe_column(node.query, index)


def _describe_nothing_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    return None, True


def _describe_values_column(node: Node, index: int) -> tuple[DataType | None, bool]:
    exprs = [row[index] for row in node.rows]
    types = {expression_type(expr, node) for expr in exprs if not is_null(expr)}
    datatype = types.pop() if len(types) == 1 else None
    return datatype, any(is_nullable(expr, node) for expr in exprs)


_COLUMN_DESCRIBERS = {
    # Source nodes use the table's column schema.
    "indexlookup": _describe_table_column,
    "keylookup": _describe_table_column,
    "scan": _describe_table_column,
    "systemtable": _describe_table_column,
    # These nodes compute their columns from the source columns.
    "nodeaggregate": _describe_aggregate_column,
    "projection": _describe_projection_column,
    "remap": _describe_remap_column,
    # Joins dispatch to the appropriate source. The right side of an outer
    # join is NULL for unmatched left rows.
    "hashjoin": _describe_join_column,
    "nestedloopjoin": _describe_join_column,
    # Views and simple nodes pass through the source columns.
    "filter": _describe_source_column,
    "limit": _describe_source_column,
    "offset": _describe_source_column,
    "order": _describe_source_column,
    "view": _describe_source_column,
    "materializedview": _describe_matview_column,
    # Nothing nodes don't retain the types of the replaced nodes.
    "nothing": _describe_nothing_column,
    # A Values column returns the value of one of its rows.
    "values": _describe_values_column,
}


def aggregate_type(aggregate: Aggregate, source: Node) -> DataType | None:
    """Returns the data type of an aggregate function's result, or None if it
    is unknown."""
    if isinstance(aggregate, Aggregate.Count):
        return DataType.Integer
    elif isinstance(aggregate, (Aggregate.Average, Aggregate.Sum)):
        dt = expression_type(aggregate.expression, source)
        return dt if dt in (DataType.Integer, DataType.Float) else None
    elif isinstance(aggregate, (Aggregate.Max, Aggregate.Min)):
        return expression_type(aggregate.expression, source)
    return None


def aggregate_nullable(aggregate: Aggregate) -> bool:
    """Returns true if an aggregate function's result can be NULL."""
    match aggregate:
        case Aggregate.Count():
            return False
        case Aggregate.Average() | Aggregate.Max() | Aggregate.Min() | Aggregate.Sum():
            return True
        case _:
            panic(f"unknown aggregate {aggregate!r}")


def expression_type(expr: Expression, node: Node) -> DataType | None:
    """Returns the data type of an expression, or None if it is unknown."""
    typer = _EXPRESSION_TYPERS.get(type(expr).__name__.lower())
    if typer is None:
        return None
    return typer(expr, node)


def _constant_type(expr: Expression, node: Node) -> DataType | None:
    return expr.value.datatype()


def _column_type(expr: Expression, node: Node) -> DataType | None:
    return describe_column(node, expr.index)[0]


# a >= b and a <= b are planned as a > b OR a = b (resp. <), a != b as
# NOT a = b, and a IS NOT x as NOT a IS x, so these have the type of the
# comparison of a and b, or of a IS x.
def _or_type(expr: Expression, node: Node) -> DataType | None:
    cmp, eq = expr.lhs, expr.rhs
    if (
        isinstance(cmp, (E.GreaterThan, E.LessThan))
        and isinstance(eq, E.Equal)
        and cmp.lhs == eq.lhs
        and cmp.rhs == eq.rhs
    ):
        return comparison_type(cmp.lhs, cmp.rhs, node)
    return logical_type([expr.lhs, expr.rhs], node)


def _not_type(expr: Expression, node: Node) -> DataType | None:
    inner = expr.expr
    if isinstance(inner, E.Equal):
        return comparison_type(inner.lhs, inner.rhs, node)
    if isinstance(inner, E.Is):
        return expression_type(inner, node)
    return logical_type([inner], node)


def _and_type(expr: Expression, node: Node) -> DataType | None:
    return logical_type([expr.lhs, expr.rhs], node)


def _comparison_type(expr: Expression, node: Node) -> DataType | None:
    return comparison_type(expr.lhs, expr.rhs, node)


def _is_type(expr: Expression, node: Node) -> DataType | None:
    value = expr.value
    if isinstance(value, Value.Null):
        return DataType.Boolean
    if isinstance(value, Value.Float) and math.isnan(value.value):
        return DataType.Boolean if may_return(expr.expr, [DataType.Float], node) else None
    panic(f"invalid IS value {value}")  # enforced by parser


def _like_type(expr: Expression, node: Node) -> DataType | None:
    ty = DataType.String
    if may_return(expr.lhs, [ty], node) and may_return(expr.rhs, [ty], node):
        return DataType.Boolean
    return None


def _arithmetic_type(expr: Expression, node: Node) -> DataType | None:
    lhs, rhs = expr.lhs, expr.rhs
    lhs_ty, rhs_ty = expression_type(lhs, node), expression_type(rhs, node)
    if lhs_ty == DataType.Integer and rhs_ty == DataType.Integer:
        return DataType.Integer
    return float_type(lhs, rhs, node)


def _exponentiate_type(expr: Expression, node: Node) -> DataType | None:
    return float_type(expr.lhs, expr.rhs, node)


def _factorial_type(expr: Expression, node: Node) -> DataType | None:
    return DataType.Integer if may_return(expr.expr, [DataType.Integer], node) else None


def _signed_type(expr: Expression, node: Node) -> DataType | None:
    ty = expression_type(expr.expr, node)
    if ty in (DataType.Integer, DataType.Float):
        return ty
    return None


def _square_root_type(expr: Expression, node: Node) -> DataType | None:
    numbers = [DataType.Integer, DataType.Float]
    return DataType.Float if may_return(expr.expr, numbers, node) else None


_EXPRESSION_TYPERS: dict[str, Callable[[Any, Node], DataType | None]] = {
    "constant": _constant_type,
    "column": _column_type,
    # Logical operators.
    "and": _and_type,
    "or": _or_type,
    "not": _not_type,
    # Comparisons.
    "equal": _comparison_type,
    "greaterthan": _comparison_type,
    "lessthan": _comparison_type,
    "is": _is_type,
    "like": _like_type,
    # Mathematical operations.
    "add": _arithmetic_type,
    "divide": _arithmetic_type,
    "multiply": _arithmetic_type,
    "remainder": _arithmetic_type,
    "subtract": _arithmetic_type,
    "exponentiate": _exponentiate_type,
    "factorial": _factorial_type,
    "identity": _signed_type,
    "negate": _signed_type,
    "squareroot": _square_root_type,
}


def logical_type(operands: list[Expression], node: Node) -> DataType | None:
    """Returns the data type of AND, OR or NOT of the given operands."""
    if any(expression_type(expr, node) not in (DataType.Boolean, None) for expr in operands):
        return None
    if all(is_null(expr) for expr in operands):
        return None
    return DataType.Boolean


def comparison_type(lhs: Expression, rhs: Expression, node: Node) -> DataType | None:
    """Returns the data type of a comparison of two operands."""
    if is_null(lhs) or is_null(rhs):
        return None
    match (expression_type(lhs, node), expression_type(rhs, node)):
        case (None, _) | (_, None):
            return DataType.Boolean
        case (lhs_type, rhs_type) if lhs_type == rhs_type:
            return DataType.Boolean
        case (DataType.Integer | DataType.Float, DataType.Integer | DataType.Float):
            return DataType.Boolean
        case _:
            return None


def float_type(lhs: Expression, rhs: Expression, node: Node) -> DataType | None:
    """Returns the data type of arithmetic with a FLOAT operand."""
    numbers = [DataType.Integer, DataType.Float]
    lhs_ty, rhs_ty = expression_type(lhs, node), expression_type(rhs, node)
    if lhs_ty == DataType.Float and may_return(rhs, numbers, node):
        return DataType.Float
    if rhs_ty == DataType.Float and may_return(lhs, numbers, node):
        return DataType.Float
    return None


def may_return(expr: Expression, datatypes: list[DataType], node: Node) -> bool:
    """Returns true if an expression can return a value of one of the given
    data types."""
    ty = expression_type(expr, node)
    if ty is None:
        return not is_null(expr)
    return ty in datatypes


def is_null(expr: Expression) -> bool:
    """Returns true if an expression is the NULL constant."""
    return isinstance(expr, E.Constant) and isinstance(expr.value, Value.Null)


_BINARY_OPERATORS = (
    E.Add,
    E.And,
    E.Divide,
    E.Equal,
    E.Exponentiate,
    E.GreaterThan,
    E.LessThan,
    E.Like,
    E.Multiply,
    E.Or,
    E.Remainder,
    E.Subtract,
)
_UNARY_OPERATORS = (E.Factorial, E.Identity, E.Is, E.Negate, E.Not, E.SquareRoot)


def is_nullable(expr: Expression, node: Node) -> bool:
    """Returns true if an expression can return NULL."""
    if isinstance(expr, E.Constant):
        return isinstance(expr.value, Value.Null)
    elif isinstance(expr, E.Column):
        return describe_column(node, expr.index)[1]
    elif isinstance(expr, E.Is) and isinstance(expr.value, Value.Null):
        return False

    elif isinstance(expr, _BINARY_OPERATORS):
        return is_nullable(expr.lhs, node) or is_nullable(expr.rhs, node)

    elif isinstance(expr, _UNARY_OPERATORS):
        return is_nullable(expr.expr, node)

    return False
