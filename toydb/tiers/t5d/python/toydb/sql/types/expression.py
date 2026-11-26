"""SQL expressions, evaluated during query execution.

Mirrors `src/sql/types/expression.rs`.
"""

import math
import re
from abc import ABC
from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, ClassVar, Protocol

from toydb.encoding.serde import Deserializer, Serializer
from toydb.error import errinput, panic
from toydb.fmt import debug, debug_tuple
from toydb.sql.types.value import I64_MIN, Label, Row, Value
from toydb.sql.types.value import Boolean, Float, Integer, Null, String

if TYPE_CHECKING:
    from toydb.sql.planner import Node


def _kind(expr: "Expression") -> str:
    return type(expr).__name__.lower()


class Expression(ABC):
    """An expression, made up of nested operations and values. Values are
    either constants, or numeric column references which are looked up in
    rows. Evaluated to a final value during query execution.

    Expressions are immutable: the `into_*` and `transform` methods return new
    expressions.
    """

    Constant: ClassVar[type["Constant"]]
    Column: ClassVar[type["Column"]]
    And: ClassVar[type["And"]]
    Or: ClassVar[type["Or"]]
    Not: ClassVar[type["Not"]]
    Equal: ClassVar[type["Equal"]]
    GreaterThan: ClassVar[type["GreaterThan"]]
    LessThan: ClassVar[type["LessThan"]]
    Is: ClassVar[type["Is"]]
    Add: ClassVar[type["Add"]]
    Divide: ClassVar[type["Divide"]]
    Exponentiate: ClassVar[type["Exponentiate"]]
    Factorial: ClassVar[type["Factorial"]]
    Identity: ClassVar[type["Identity"]]
    Multiply: ClassVar[type["Multiply"]]
    Negate: ClassVar[type["Negate"]]
    Remainder: ClassVar[type["Remainder"]]
    SquareRoot: ClassVar[type["SquareRoot"]]
    Subtract: ClassVar[type["Subtract"]]
    Like: ClassVar[type["Like"]]

    def __str__(self) -> str:
        """NB: this can't look up column labels, and will print numeric column
        indexes instead. Use Expression.display() instead to print with labels
        resolved from a given plan node."""
        from toydb.sql.planner import Node

        return str(self.display(Node.Nothing(columns_=[])))

    def __repr__(self) -> str:
        return self.fmt_debug()

    def fmt_debug(self, pretty: bool = False) -> str:
        """Formats the expression like the Rust `#[derive(Debug)]`."""
        values = [getattr(self, field.name) for field in fields(self)]  # type: ignore[arg-type]
        return debug_tuple(type(self).__name__, values, pretty)

    def serialize(self, serializer: Serializer) -> None:
        """Serializes the expression, like `#[derive(Serialize)]`."""
        index = _VARIANTS.index(type(self))
        if isinstance(self, Constant):
            serializer.serialize_newtype_variant(index)
            self.value.serialize(serializer)
        elif isinstance(self, Column):
            serializer.serialize_newtype_variant(index)
            serializer.serialize_u64(self.index)
        elif isinstance(self, Is):
            serializer.serialize_tuple_variant(index)
            self.expr.serialize(serializer)
            self.value.serialize(serializer)
        elif isinstance(self, _SER_UNARY):
            serializer.serialize_newtype_variant(index)
            self.expr.serialize(serializer)
        elif isinstance(self, _SER_BINARY):
            serializer.serialize_tuple_variant(index)
            self.lhs.serialize(serializer)
            self.rhs.serialize(serializer)
        else:
            panic(f"unknown expression {self!r}")

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Expression":
        """Deserializes an expression, like `#[derive(Deserialize)]`."""
        index = deserializer.deserialize_enum()
        if index >= len(_VARIANTS):
            raise deserializer.invalid_variant(index, len(_VARIANTS))
        variant = _VARIANTS[index]
        if variant is Constant:
            return Constant(Value.deserialize(deserializer))
        if variant is Column:
            return Column(deserializer.deserialize_u64())
        if variant is Is:
            return Is(Expression.deserialize(deserializer), Value.deserialize(deserializer))
        if variant in (Not, Factorial, Identity, Negate, SquareRoot):
            return variant(Expression.deserialize(deserializer))  # type: ignore[call-arg]
        lhs = Expression.deserialize(deserializer)
        rhs = Expression.deserialize(deserializer)
        return variant(lhs, rhs)  # type: ignore[call-arg]

    def display(self, node: "ColumnLabels") -> "ExpressionDisplay":
        """Displays the expression, using the given plan node to look up
        labels for column references."""
        return ExpressionDisplay(self, node, 0)

    def evaluate(self, row: Row | None) -> Value:
        """Evaluates an expression, returning a constant value. Column
        references are looked up in the given row (or panic if the row is
        None)."""
        evaluator = _EVALUATORS.get(_kind(self))
        if evaluator is None:
            panic(f"unknown expression {self!r}")
        return evaluator(self, row)

    def walk(self, visitor: Callable[["Expression"], bool]) -> bool:
        """Recursively walks the expression tree depth-first, calling the
        given closure until it returns false. Returns true otherwise."""
        if not visitor(self):
            return False
        match self:
            case (
                Add(lhs, rhs)
                | And(lhs, rhs)
                | Divide(lhs, rhs)
                | Equal(lhs, rhs)
                | Exponentiate(lhs, rhs)
                | GreaterThan(lhs, rhs)
                | LessThan(lhs, rhs)
                | Like(lhs, rhs)
                | Multiply(lhs, rhs)
                | Or(lhs, rhs)
                | Remainder(lhs, rhs)
                | Subtract(lhs, rhs)
            ):
                return lhs.walk(visitor) and rhs.walk(visitor)

            case (
                Factorial(expr)
                | Identity(expr)
                | Is(expr, _)
                | Negate(expr)
                | Not(expr)
                | SquareRoot(expr)
            ):
                return expr.walk(visitor)

            case Constant() | Column():
                return True

            case _:
                panic(f"unknown expression {self!r}")

    def contains(self, visitor: Callable[["Expression"], bool]) -> bool:
        """Recursively walks the expression tree depth-first, calling the
        given closure until it returns true. Returns false otherwise. This is
        the inverse of walk()."""
        return not self.walk(lambda e: not visitor(e))

    def transform(
        self,
        before: Callable[["Expression"], "Expression"],
        after: Callable[["Expression"], "Expression"],
    ) -> "Expression":
        """Transforms the expression by recursively applying the given
        closures depth-first to each node before/after descending. The
        closures may raise errors."""

        def xform(expr: Expression) -> Expression:
            return expr.transform(before, after)

        expr = before(self)
        rebuild = _REBUILD.get(_kind(expr))
        if rebuild is None:
            panic(f"unknown expression {expr!r}")
        expr = rebuild(expr, xform)
        return after(expr)

    def into_cnf(self) -> "Expression":
        """Converts the expression into conjunctive normal form, i.e. an AND
        of ORs, useful during plan optimization. This is done by converting to
        negation normal form and then applying De Morgan's distributive law."""

        def xform(expr: Expression) -> Expression:
            match expr:
                # (x AND y) OR z → (x OR z) AND (y OR z)
                case Or(And(l, r), rhs):
                    return And(Or(l, rhs), Or(r, rhs))
                # x OR (y AND z) → (x OR y) AND (x OR z)
                case Or(lhs, And(l, r)):
                    return And(Or(lhs, l), Or(lhs, r))
                # Otherwise, do nothing.
                case _:
                    return expr

        return self.into_nnf().transform(xform, lambda e: e)

    def into_cnf_vec(self) -> list["Expression"]:
        """Converts the expression into conjunctive normal form as a list of
        ANDed expressions (instead of nested ANDs)."""
        cnf: list[Expression] = []
        stack = [self.into_cnf()]
        while stack:
            expr = stack.pop()
            if isinstance(expr, And):
                stack.extend([expr.rhs, expr.lhs])  # push lhs last to pop it first
            else:
                cnf.append(expr)
        return cnf

    def into_nnf(self) -> "Expression":
        """Converts the expression into negation normal form. This pushes NOT
        operators into the tree using De Morgan's laws, such that they're
        always below other logical operators. It is a useful intermediate form
        for applying other logical normalizations."""

        def xform(expr: Expression) -> Expression:
            if isinstance(expr, Not):
                inner = expr.expr
                # NOT (x AND y) → (NOT x) OR (NOT y)
                if isinstance(inner, And):
                    return Or(Not(inner.lhs), Not(inner.rhs))
                # NOT (x OR y) → (NOT x) AND (NOT y)
                if isinstance(inner, Or):
                    return And(Not(inner.lhs), Not(inner.rhs))
                # NOT NOT x → x
                if isinstance(inner, Not):
                    return inner.expr
            # Otherwise, do nothing.
            return expr

        return self.transform(xform, lambda e: e)

    @staticmethod
    def and_vec(exprs: list["Expression"]) -> "Expression | None":
        """Creates an expression by ANDing together a list, or None if empty."""
        if not exprs:
            return None
        expr = exprs[0]
        for rhs in exprs[1:]:
            expr = And(expr, rhs)
        return expr

    def is_column_lookup(self) -> int | None:
        """Checks if an expression is a single column lookup (i.e. a
        disjunction of = or IS NULL/NAN for a single column), returning the
        column index."""
        # Column/constant equality can use index lookups. NULL and NaN are
        # handled in into_column_values().
        if isinstance(self, Equal):
            if isinstance(self.lhs, Column) and isinstance(self.rhs, Constant):
                return self.lhs.index
            if isinstance(self.lhs, Constant) and isinstance(self.rhs, Column):
                return self.rhs.index
        # IS NULL and IS NAN can use index lookups.
        elif isinstance(self, Is) and isinstance(self.expr, Column):
            return self.expr.index
        # All OR branches must be lookups on the same column:
        # id = 1 OR id = 2 OR id = 3.
        elif isinstance(self, Or):
            left, right = self.lhs.is_column_lookup(), self.rhs.is_column_lookup()
            if left is not None and left == right:
                return left
            return None
        return None

    def into_column_values(self, index: int) -> list[Value]:
        """Extracts column lookup values for the given column. Panics if the
        expression isn't a lookup of the given column, i.e. is_column_lookup()
        must return true for the expression."""
        match self:
            case Equal(Column(column), Constant(value)) | Equal(Constant(value), Column(column)):
                assert column == index, "unexpected column"
                # NULL and NAN index lookups are for IS NULL and IS NAN.
                # Equality shouldn't match anything, return empty list.
                return [] if value.is_undefined() else [value]
            # IS NULL and IS NAN can use index lookups.
            case Is(Column(column), value):
                assert column == index, "unexpected column"
                return [value]
            case Or(lhs, rhs):
                values = lhs.into_column_values(index)
                values.extend(rhs.into_column_values(index))
                return values
            case expr:
                panic(f"unexpected expression {debug(expr)}")

    def replace_column(self, from_: int, to: int) -> "Expression":
        """Replaces column references from → to."""

        def xform(expr: Expression) -> Expression:
            if isinstance(expr, Column) and expr.index == from_:
                return Column(to)
            return expr

        return self.transform(xform, lambda e: e)

    def shift_column(self, diff: int) -> "Expression":
        """Shifts column references by the given amount (can be negative)."""

        def xform(expr: Expression) -> Expression:
            if isinstance(expr, Column):
                return Column(expr.index + diff)
            return expr

        return self.transform(xform, lambda e: e)

    @staticmethod
    def from_value(value: Value) -> "Expression":
        """Builds a constant expression. Mirrors the Rust `From<Value> for
        Expression`."""
        return Constant(value)


@dataclass(frozen=True, repr=False)
class Constant(Expression):
    """A constant value."""

    value: Value


@dataclass(frozen=True, repr=False)
class Column(Expression):
    """A column reference. Looks up the value in a row during evaluation."""

    index: int


@dataclass(frozen=True, repr=False)
class And(Expression):
    """a AND b: logical AND of two booleans."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Or(Expression):
    """a OR b: logical OR of two booleans."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Not(Expression):
    """NOT a: logical NOT of a boolean."""

    expr: Expression


@dataclass(frozen=True, repr=False)
class Equal(Expression):
    """a = b: equality comparison of two values."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class GreaterThan(Expression):
    """a > b: greater than comparison of two values."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class LessThan(Expression):
    """a < b: less than comparison of two values."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Is(Expression):
    """a IS NULL or a IS NAN: checks for the given value."""

    expr: Expression
    value: Value


@dataclass(frozen=True, repr=False)
class Add(Expression):
    """a + b: adds two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Divide(Expression):
    """a / b: divides two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Exponentiate(Expression):
    """a ^ b: exponentiates two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Factorial(Expression):
    """a!: takes the factorial of a number (4! = 4*3*2*1)."""

    expr: Expression


@dataclass(frozen=True, repr=False)
class Identity(Expression):
    """+a: the identity function, which simply returns the same number."""

    expr: Expression


@dataclass(frozen=True, repr=False)
class Multiply(Expression):
    """a * b: multiplies two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Negate(Expression):
    """-a: negates the given number."""

    expr: Expression


@dataclass(frozen=True, repr=False)
class Remainder(Expression):
    """a % b: the remainder after dividing two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class SquareRoot(Expression):
    """√a: takes the square root of a number."""

    expr: Expression


@dataclass(frozen=True, repr=False)
class Subtract(Expression):
    """a - b: subtracts two numbers."""

    lhs: Expression
    rhs: Expression


@dataclass(frozen=True, repr=False)
class Like(Expression):
    """a LIKE b: checks if a string matches a pattern."""

    lhs: Expression
    rhs: Expression


# The variants in Rust declaration order, which determines their encoding.
_VARIANTS: tuple[type[Expression], ...] = (
    Constant,
    Column,
    And,
    Or,
    Not,
    Equal,
    GreaterThan,
    LessThan,
    Is,
    Add,
    Divide,
    Exponentiate,
    Factorial,
    Identity,
    Multiply,
    Negate,
    Remainder,
    SquareRoot,
    Subtract,
    Like,
)

for _variant in _VARIANTS:
    setattr(Expression, _variant.__name__, _variant)

_SER_UNARY = (Not, Factorial, Identity, Negate, SquareRoot)
_SER_BINARY = (
    And,
    Or,
    Equal,
    GreaterThan,
    LessThan,
    Add,
    Divide,
    Exponentiate,
    Multiply,
    Remainder,
    Subtract,
    Like,
)


class ColumnLabels(Protocol):
    """Looks up column labels when displaying expressions. Implemented by
    `sql.planner.Node`, which is what the Rust code uses directly."""

    def column_label(self, index: int) -> Label:
        """Returns the label of the column with the given index."""
        ...


class ExpressionDisplay:
    """Helper to display expressions. Groups with () as needed by precedence
    rules, and looks up column labels in the given plan node."""

    def __init__(self, expr: Expression, node: "ColumnLabels | Node", parent_precedence: int) -> None:
        """Creates a new expression display."""
        self.expr = expr
        self.node = node
        self.parent_precedence = parent_precedence

    def __str__(self) -> str:
        # Group the expression if its precedence is lower than the parent.
        precedence = self.precedence(self.expr)

        # Helper to display a grouped expression.
        def group(expr: Expression) -> ExpressionDisplay:
            return ExpressionDisplay(expr, self.node, precedence)

        expr = self.expr
        kind = _kind(expr)
        if kind == "constant":
            output = str(expr.value)
        elif kind == "column":
            label = self.node.column_label(expr.index)
            output = f"#{expr.index}" if isinstance(label, Label.None_) else str(label)

        elif kind in _INFIX_OPS:
            output = f"{group(expr.lhs)} {_INFIX_OPS[kind]} {group(expr.rhs)}"
        elif kind in _UNARY_FORMATS:
            output = _UNARY_FORMATS[kind].format(group(expr.expr))

        elif kind == "is":
            if isinstance(expr.value, Value.Null):
                output = f"{group(expr.expr)} IS NULL"
            elif isinstance(expr.value, Value.Float) and math.isnan(expr.value.value):
                output = f"{group(expr.expr)} IS NAN"
            else:
                panic(f"unexpected IS value {expr.value}")

        else:
            output = repr(expr)

        if precedence < self.parent_precedence:
            return f"({output})"
        return output

    @staticmethod
    def precedence(expr: Expression) -> int:
        """Precedence levels for () grouping. Matches the parser."""
        return _PRECEDENCE.get(_kind(expr), 0)


_INFIX_OPS = {
    "and": "AND",
    "or": "OR",
    "equal": "=",
    "greaterthan": ">",
    "lessthan": "<",
    "add": "+",
    "divide": "/",
    "exponentiate": "^",
    "multiply": "*",
    "remainder": "%",
    "subtract": "-",
    "like": "LIKE",
}

_UNARY_FORMATS = {
    "not": "NOT {}",
    "factorial": "{}!",
    "identity": "{}",
    "negate": "-{}",
    "squareroot": "sqrt({})",
}

_PRECEDENCE: dict[str, int] = {
    "column": 11,
    "constant": 11,
    "squareroot": 11,
    "identity": 10,
    "negate": 10,
    "factorial": 9,
    "exponentiate": 8,
    "multiply": 7,
    "divide": 7,
    "remainder": 7,
    "add": 6,
    "subtract": 6,
    "greaterthan": 5,
    "lessthan": 5,
    "equal": 4,
    "like": 4,
    "is": 4,
    "not": 3,
    "and": 2,
    "or": 1,
}


def _rebuild_binary(expr, xform):
    return type(expr)(xform(expr.lhs), xform(expr.rhs))


def _rebuild_unary(expr, xform):
    return type(expr)(xform(expr.expr))


def _rebuild_is(expr, xform):
    return Is(xform(expr.expr), expr.value)


def _rebuild_leaf(expr, xform):
    return expr


_REBUILD: dict[str, Callable[..., Expression]] = {
    "add": _rebuild_binary,
    "and": _rebuild_binary,
    "divide": _rebuild_binary,
    "equal": _rebuild_binary,
    "exponentiate": _rebuild_binary,
    "greaterthan": _rebuild_binary,
    "lessthan": _rebuild_binary,
    "like": _rebuild_binary,
    "multiply": _rebuild_binary,
    "or": _rebuild_binary,
    "remainder": _rebuild_binary,
    "squareroot": _rebuild_unary,
    "subtract": _rebuild_binary,
    "factorial": _rebuild_unary,
    "identity": _rebuild_unary,
    "is": _rebuild_is,
    "negate": _rebuild_unary,
    "not": _rebuild_unary,
    "constant": _rebuild_leaf,
    "column": _rebuild_leaf,
}


# Constant values return themselves.
def _eval_constant(expr, row: Row | None) -> Value:
    return expr.value


# Column references look up a row value. The planner ensures that
# only constant expressions are evaluated without a row.
def _eval_column(expr, row: Row | None) -> Value:
    if row is None or expr.index >= len(row):
        panic("invalid index")
    return row[expr.index]


# Logical AND. Inputs must be boolean or NULL. NULLs generally
# yield NULL, except the special case NULL AND false == false.
def _eval_and(expr, row: Row | None) -> Value:
    lhs, rhs = expr.lhs.evaluate(row), expr.rhs.evaluate(row)
    if isinstance(lhs, Boolean) and isinstance(rhs, Boolean):
        return Boolean(lhs.value and rhs.value)
    if isinstance(lhs, Boolean) and isinstance(rhs, Null) and not lhs.value:
        return Boolean(False)
    if isinstance(lhs, Null) and isinstance(rhs, Boolean) and not rhs.value:
        return Boolean(False)
    if isinstance(lhs, (Boolean, Null)) and isinstance(rhs, (Boolean, Null)):
        return Null()
    raise errinput(f"can't AND {lhs} and {rhs}")


# Logical OR. Inputs must be boolean or NULL. NULLs generally
# yield NULL, except the special case NULL OR true == true.
def _eval_or(expr, row: Row | None) -> Value:
    lhs, rhs = expr.lhs.evaluate(row), expr.rhs.evaluate(row)
    if isinstance(lhs, Boolean) and isinstance(rhs, Boolean):
        return Boolean(lhs.value or rhs.value)
    if isinstance(lhs, Boolean) and isinstance(rhs, Null) and lhs.value:
        return Boolean(True)
    if isinstance(lhs, Null) and isinstance(rhs, Boolean) and rhs.value:
        return Boolean(True)
    if isinstance(lhs, (Boolean, Null)) and isinstance(rhs, (Boolean, Null)):
        return Null()
    raise errinput(f"can't OR {lhs} and {rhs}")


# Logical NOT. Input must be boolean or NULL.
def _eval_not(expr, row: Row | None) -> Value:
    value = expr.expr.evaluate(row)
    if isinstance(value, Boolean):
        return Boolean(not value.value)
    if isinstance(value, Null):
        return Null()
    raise errinput(f"can't NOT {value}")


# Comparisons. Must be of same type, except floats and integers
# which are interchangeable. NULLs yield NULL, NaNs yield NaN.
#
# Does not dispatch to Value.cmp() because comparison and sorting
# is different for Nulls and NaNs in SQL and code.
def _eval_equal(expr, row: Row | None) -> Value:
    match (expr.lhs.evaluate(row), expr.rhs.evaluate(row)):
        case (Boolean(lhs), Boolean(rhs)):
            return Boolean(lhs == rhs)
        case (Integer(lhs), Integer(rhs)):
            return Boolean(lhs == rhs)
        case (Integer(lhs), Float(rhs)):
            return Boolean(float(lhs) == rhs)
        case (Float(lhs), Integer(rhs)):
            return Boolean(lhs == float(rhs))
        case (Float(lhs), Float(rhs)):
            return Boolean(lhs == rhs)
        case (String(lhs), String(rhs)):
            return Boolean(lhs == rhs)
        case (Null(), _) | (_, Null()):
            return Null()
        case (lhs, rhs):
            raise errinput(f"can't compare {lhs} and {rhs}")


def _eval_greater_than(expr, row: Row | None) -> Value:
    match (expr.lhs.evaluate(row), expr.rhs.evaluate(row)):
        case (Boolean(lhs), Boolean(rhs)):
            return Boolean(lhs > rhs)
        case (Integer(lhs), Integer(rhs)):
            return Boolean(lhs > rhs)
        case (Integer(lhs), Float(rhs)):
            return Boolean(float(lhs) > rhs)
        case (Float(lhs), Integer(rhs)):
            return Boolean(lhs > float(rhs))
        case (Float(lhs), Float(rhs)):
            return Boolean(lhs > rhs)
        case (String(lhs), String(rhs)):
            return Boolean(lhs > rhs)
        case (Null(), _) | (_, Null()):
            return Null()
        case (lhs, rhs):
            raise errinput(f"can't compare {lhs} and {rhs}")


def _eval_less_than(expr, row: Row | None) -> Value:
    match (expr.lhs.evaluate(row), expr.rhs.evaluate(row)):
        case (Boolean(lhs), Boolean(rhs)):
            return Boolean(lhs < rhs)
        case (Integer(lhs), Integer(rhs)):
            return Boolean(lhs < rhs)
        case (Integer(lhs), Float(rhs)):
            return Boolean(float(lhs) < rhs)
        case (Float(lhs), Integer(rhs)):
            return Boolean(lhs < float(rhs))
        case (Float(lhs), Float(rhs)):
            return Boolean(lhs < rhs)
        case (String(lhs), String(rhs)):
            return Boolean(lhs < rhs)
        case (Null(), _) | (_, Null()):
            return Null()
        case (lhs, rhs):
            raise errinput(f"can't compare {lhs} and {rhs}")


def _eval_is(expr, row: Row | None) -> Value:
    if isinstance(expr.value, Null):
        return Boolean(expr.expr.evaluate(row) == Null())
    if isinstance(expr.value, Float) and math.isnan(expr.value.value):
        value = expr.expr.evaluate(row)
        if isinstance(value, Float):
            return Boolean(math.isnan(value.value))
        if isinstance(value, Null):
            return Null()
        raise errinput(f"IS NAN can't be used with {value.datatype()}")
    panic(f"invalid IS value {expr.value}")  # enforced by parser


# Mathematical operations. Inputs must be numbers, but integers and
# floats are interchangeable (float when mixed). NULLs yield NULL.
# Errors on integer overflow, but floats yield infinity or NaN.
def _eval_add(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_add(expr.rhs.evaluate(row))


def _eval_divide(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_div(expr.rhs.evaluate(row))


def _eval_exponentiate(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_pow(expr.rhs.evaluate(row))


def _eval_factorial(expr, row: Row | None) -> Value:
    value = expr.expr.evaluate(row)
    if isinstance(value, Integer) and value.value >= 0:
        product: Value = Integer(1)
        for factor in range(1, value.value + 1):
            product = product.checked_mul(Integer(factor))
        return product
    if isinstance(value, Null):
        return Null()
    raise errinput(f"can't take factorial of {value}")


def _eval_identity(expr, row: Row | None) -> Value:
    value = expr.expr.evaluate(row)
    if isinstance(value, (Integer, Float, Null)):
        return value
    raise errinput(f"can't take the identity of {value}")


def _eval_multiply(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_mul(expr.rhs.evaluate(row))


def _eval_negate(expr, row: Row | None) -> Value:
    value = expr.expr.evaluate(row)
    if isinstance(value, Integer):
        if value.value == I64_MIN:
            panic("attempt to negate with overflow")
        return Integer(-value.value)
    if isinstance(value, Float):
        return Float(-value.value)
    if isinstance(value, Null):
        return Null()
    raise errinput(f"can't negate {value}")


def _eval_remainder(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_rem(expr.rhs.evaluate(row))


def _eval_square_root(expr, row: Row | None) -> Value:
    value = expr.expr.evaluate(row)
    if isinstance(value, Integer) and value.value >= 0:
        return Float(math.sqrt(float(value.value)))
    if isinstance(value, Float):
        f = value.value
        # The square root of a negative number is NaN (but
        # the square root of -0.0 is -0.0).
        return Float(math.sqrt(f) if f >= 0.0 else math.nan)
    if isinstance(value, Null):
        return Null()
    raise errinput(f"can't take square root of {value}")


def _eval_subtract(expr, row: Row | None) -> Value:
    return expr.lhs.evaluate(row).checked_sub(expr.rhs.evaluate(row))


# LIKE pattern matching, using _ and % as single- and
# multi-character wildcards. Inputs must be strings. NULLs yield
# NULL. There's no support for escaping an _ and %.
def _eval_like(expr, row: Row | None) -> Value:
    lhs, rhs = expr.lhs.evaluate(row), expr.rhs.evaluate(row)
    if isinstance(lhs, String) and isinstance(rhs, String):
        # We could precompile the pattern if it's constant,
        # instead of recompiling it for every row, but we keep
        # it simple.
        wildcards = {"%": ".*", "_": "."}
        pattern = "".join(wildcards.get(c) or re.escape(c) for c in rhs.value)
        return Boolean(re.fullmatch(pattern, lhs.value) is not None)
    if isinstance(lhs, (String, Null)) and isinstance(rhs, (String, Null)):
        return Null()
    raise errinput(f"can't LIKE {lhs} and {rhs}")


_EVALUATORS: dict[str, Callable[..., Value]] = {
    "constant": _eval_constant,
    "column": _eval_column,
    "and": _eval_and,
    "or": _eval_or,
    "not": _eval_not,
    "equal": _eval_equal,
    "greaterthan": _eval_greater_than,
    "lessthan": _eval_less_than,
    "is": _eval_is,
    "add": _eval_add,
    "divide": _eval_divide,
    "exponentiate": _eval_exponentiate,
    "factorial": _eval_factorial,
    "identity": _eval_identity,
    "multiply": _eval_multiply,
    "negate": _eval_negate,
    "remainder": _eval_remainder,
    "squareroot": _eval_square_root,
    "subtract": _eval_subtract,
    "like": _eval_like,
}
