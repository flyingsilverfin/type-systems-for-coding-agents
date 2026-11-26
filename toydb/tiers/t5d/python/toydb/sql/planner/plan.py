"""SQL execution plans.

Mirrors `src/sql/planner/plan.rs`.
"""

import enum
from abc import ABC
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, ClassVar

from toydb.encoding import serde
from toydb.encoding.serde import Deserializer, Serializer
from toydb.error import panic
from toydb.sql.parser import ast
from toydb.sql.planner._naming import kind as _kind
from toydb.sql.types import Expression, Label, Table, Value

if TYPE_CHECKING:
    from toydb.sql.engine import Catalog, Transaction
    from toydb.sql.execution import ExecutionResult, Session


class Plan(ABC):
    """A statement execution plan.

    The plan root specifies the action to take (e.g. SELECT, INSERT, UPDATE,
    etc). It has a nested tree of child nodes that stream an process rows.

    Below is an example of an (unoptimized) query plan:

    SELECT title, released, genres.name AS genre
    FROM movies INNER JOIN genres ON movies.genre_id = genres.id
    WHERE released >= 2000
    ORDER BY released

    Select
    └─ Order: movies.released desc
       └─ Projection: movies.title, movies.released, genres.name as genre
          └─ Filter: movies.released >= 2000
             └─ NestedLoopJoin: inner on movies.genre_id = genres.id
                ├─ Scan: movies
                └─ Scan: genres

    Rows flow from the tree leaves to the root:

    1. Scan nodes read rows from movies and genres.
    2. NestedLoopJoin joins the rows from movies and genres.
    3. Filter discards rows with release dates older than 2000.
    4. Projection picks out the requested column values from the rows.
    5. Order sorts the rows by release date.
    6. Select returns the final rows to the client.

    Plans are immutable: `optimize` returns a new plan.
    """

    CreateTable: ClassVar[type["CreateTable"]]
    DropTable: ClassVar[type["DropTable"]]
    Delete: ClassVar[type["Delete"]]
    Insert: ClassVar[type["Insert"]]
    Update: ClassVar[type["Update"]]
    Select: ClassVar[type["Select"]]

    @staticmethod
    def build(statement: ast.Statement, catalog: "Catalog") -> "Plan":
        """Builds a plan from an AST statement."""
        from toydb.sql.planner.planner import Planner

        return Planner(catalog).build(statement)

    def execute(
        self, txn: "Transaction", user: str, session: "Session | None" = None
    ) -> "ExecutionResult":
        """Executes the plan as the given user, for the given session if any."""
        from toydb.sql.execution import Executor

        return Executor(txn, user, session).execute(self)

    def optimize(self) -> "Plan":
        """Optimizes the plan. See OPTIMIZERS for the list of optimizers."""
        from toydb.sql.planner.optimizer import OPTIMIZERS

        def optimize(node: Node) -> Node:
            for opt in OPTIMIZERS:
                node = opt.optimize(node)
            return node

        if isinstance(self, (CreateTable, DropTable)):
            return self
        elif isinstance(self, (Delete, Insert, Update)):
            return replace(self, source=optimize(self.source))
        elif isinstance(self, Select):
            return Select(optimize(self.root))
        panic(f"unknown plan {self!r}")

    def __str__(self) -> str:
        """Formats the plan as an EXPLAIN tree."""
        fmt = _PLAN_FMT.get(_kind(self))
        if fmt is None:
            return repr(self)
        return fmt(self)

    def serialize(self, serializer: Serializer) -> None:
        """Serializes the plan, like `#[derive(Serialize)]`."""
        match self:
            case CreateTable(schema):
                # The CHECK constraints are only used for execution, and are
                # not part of the serialized plan.
                serializer.serialize_struct_variant(0)
                schema.serialize(serializer)
            case DropTable(name, if_exists):
                serializer.serialize_struct_variant(1)
                serializer.serialize_str(name)
                serializer.serialize_bool(if_exists)
            case Delete(table, primary_key, source):
                serializer.serialize_struct_variant(2)
                serializer.serialize_str(table)
                serializer.serialize_u64(primary_key)
                source.serialize(serializer)
            case Insert(table, column_map, source):
                serializer.serialize_struct_variant(3)
                table.serialize(serializer)
                _COLUMN_MAP.serialize(column_map, serializer)
                source.serialize(serializer)
            case Update(table, primary_key, source, expressions):
                serializer.serialize_struct_variant(4)
                table.serialize(serializer)
                serializer.serialize_u64(primary_key)
                source.serialize(serializer)
                _UPDATE_EXPRESSIONS.serialize(expressions, serializer)
            case Select(root):
                serializer.serialize_newtype_variant(5)
                root.serialize(serializer)
            case _:
                panic(f"unknown plan {self!r}")

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Plan":
        """Deserializes a plan, like `#[derive(Deserialize)]`."""
        match deserializer.deserialize_enum():
            case 0:
                return CreateTable(schema=Table.deserialize(deserializer), checks=[])
            case 1:
                return DropTable(
                    name=deserializer.deserialize_str(),
                    if_exists=deserializer.deserialize_bool(),
                )
            case 2:
                return Delete(
                    table=deserializer.deserialize_str(),
                    primary_key=deserializer.deserialize_u64(),
                    source=Node.deserialize(deserializer),
                )
            case 3:
                return Insert(
                    table=Table.deserialize(deserializer),
                    column_map=_COLUMN_MAP.deserialize(deserializer),
                    source=Node.deserialize(deserializer),
                )
            case 4:
                return Update(
                    table=Table.deserialize(deserializer),
                    primary_key=deserializer.deserialize_u64(),
                    source=Node.deserialize(deserializer),
                    expressions=_UPDATE_EXPRESSIONS.deserialize(deserializer),
                )
            case 5:
                return Select(Node.deserialize(deserializer))
            case index:
                raise deserializer.invalid_variant(index, 6)


@dataclass(frozen=True)
class CreateTable(Plan):
    """A CREATE TABLE plan. Creates a new table with the given schema. Errors
    if the table already exists or the schema is invalid."""

    schema: Table
    checks: list[tuple[str | None, str]]
    """The table's CHECK constraints: their names, if given, and their
    conditions as canonical text."""


@dataclass(frozen=True)
class DropTable(Plan):
    """A DROP TABLE plan. Drops the given table. Errors if the table does not
    exist, unless if_exists is true."""

    name: str
    if_exists: bool


@dataclass(frozen=True)
class Delete(Plan):
    """A DELETE plan. Deletes rows in table that match the rows from source.
    primary_key specifies the primary key column index in the source rows."""

    table: str
    primary_key: int
    source: "Node"


@dataclass(frozen=True)
class Insert(Plan):
    """An INSERT plan. Inserts rows from source (typically a Values node) into
    table. If column_map is given, it maps table → source column indexes and
    must have one entry for every column in source. Table columns not
    present in source will get the column's default value if set, or error."""

    table: Table
    column_map: dict[int, int] | None
    source: "Node"


@dataclass(frozen=True)
class Update(Plan):
    """An UPDATE plan. Updates rows in table that match the rows from source,
    where primary_key specifies the primary key column index in the source
    rows. The given column/expression pairs specify the row updates to make,
    evaluated using the existing source row, which must be a complete row
    from the update table."""

    table: Table
    primary_key: int
    source: "Node"
    expressions: list[tuple[int, Expression]]


@dataclass(frozen=True)
class Select(Plan):
    """A SELECT plan. Recursively executes the query plan tree and returns the
    resulting rows."""

    root: "Node"


Plan.CreateTable = CreateTable
Plan.DropTable = DropTable
Plan.Delete = Delete
Plan.Insert = Insert
Plan.Update = Update
Plan.Select = Select


def _fmt_create_table(plan: Plan) -> str:
    return f"CreateTable: {plan.schema.name}"


def _fmt_drop_table(plan: Plan) -> str:
    return f"DropTable: {plan.name}"


def _fmt_delete(plan: Plan) -> str:
    return f"Delete: {plan.table}" + plan.source.format("", False, True)


def _fmt_insert(plan: Plan) -> str:
    return f"Insert: {plan.table.name}" + plan.source.format("", False, True)


def _fmt_update(plan: Plan) -> str:
    table, source = plan.table, plan.source
    formatted = ", ".join(
        f"{table.columns[i].name}={expr.display(source)}" for i, expr in plan.expressions
    )
    return f"Update: {table.name} ({formatted})" + source.format("", False, True)


def _fmt_select(plan: Plan) -> str:
    return plan.root.format("", True, True)


_PLAN_FMT: dict[str, Callable[[Any], str]] = {
    "create_table": _fmt_create_table,
    "drop_table": _fmt_drop_table,
    "delete": _fmt_delete,
    "insert": _fmt_insert,
    "update": _fmt_update,
    "select": _fmt_select,
}


class Node(ABC):
    """A query plan node. Returns a row iterator, and can be nested.

    Nodes are immutable: `transform` and the optimizers return new nodes.
    """

    Aggregate: ClassVar[type["NodeAggregate"]]
    Filter: ClassVar[type["Filter"]]
    HashJoin: ClassVar[type["HashJoin"]]
    IndexLookup: ClassVar[type["IndexLookup"]]
    KeyLookup: ClassVar[type["KeyLookup"]]
    Limit: ClassVar[type["Limit"]]
    NestedLoopJoin: ClassVar[type["NestedLoopJoin"]]
    Nothing: ClassVar[type["Nothing"]]
    Offset: ClassVar[type["Offset"]]
    Order: ClassVar[type["Order"]]
    Projection: ClassVar[type["Projection"]]
    Remap: ClassVar[type["Remap"]]
    Scan: ClassVar[type["Scan"]]
    Values: ClassVar[type["Values"]]
    View: ClassVar[type["View"]]
    SystemTable: ClassVar[type["SystemTable"]]
    MaterializedView: ClassVar[type["MaterializedView"]]

    def columns(self) -> int:
        """Returns the number of columns emitted by the node."""
        count = _NUM_COLUMNS.get(_kind(self))
        return count(self) if count is not None else 0

    def column_label(self, index: int) -> Label:
        """Returns a label for a column, if any, by tracing the column through
        the plan tree. Only used for query result headers and plan display
        purposes, not to look up expression columns (see Scope)."""
        # Source nodes use the table/column name.
        if isinstance(self, (IndexLookup, KeyLookup, Scan, SystemTable)):
            table = self.table
            if index >= len(table.columns):
                panic("index out of bounds")
            name = self.alias if self.alias is not None else table.name
            return Label.Qualified(name, table.columns[index].name)

        # Views use the view/column name.
        elif isinstance(self, (View, MaterializedView)):
            if index >= len(self.column_names):
                panic("index out of bounds")
            name = self.alias if self.alias is not None else self.name
            return Label.Qualified(name, self.column_names[index])

        # These nodes rearrange columns. Route them to the correct upstream
        # column where appropriate.
        elif isinstance(self, NodeAggregate):
            if index < len(self.group_by):
                group = self.group_by[index]
                if isinstance(group, Expression.Column):
                    return self.source.column_label(group.index)
            return Label.None_()
        elif isinstance(self, Projection):
            source, expressions, aliases = self.source, self.expressions, self.aliases
            if index < len(aliases) and not isinstance(aliases[index], Label.None_):
                # Aliased columns use the alias.
                return aliases[index]
            if index < len(expressions):
                # Unaliased column references route to the source.
                if isinstance(expressions[index], Expression.Column):
                    return source.column_label(expressions[index].index)
            # Unaliased expressions don't have a name.
            return Label.None_()
        elif isinstance(self, Remap):
            if index in self.targets:
                return self.source.column_label(self.targets.index(index))
            return Label.None_()

        # Joins dispatch to the appropriate source.
        elif isinstance(self, (HashJoin, NestedLoopJoin)):
            left, right = self.left, self.right
            if index < left.columns():
                return left.column_label(index)
            return right.column_label(index - left.columns())

        # Simple nodes just dispatch to the source.
        elif isinstance(self, (Filter, Limit, Offset, Order)):
            return self.source.column_label(index)

        # Nothing nodes contain the original columns of replaced nodes.
        elif isinstance(self, Nothing):
            columns = self.columns_
            return columns[index] if index < len(columns) else Label.None_()

        # And some don't have any names at all.
        elif isinstance(self, Values):
            return Label.None_()

        return Label.None_()

    def transform(
        self, before: Callable[["Node"], "Node"], after: Callable[["Node"], "Node"]
    ) -> "Node":
        """Recursively transforms query nodes depth-first by applying the given
        closures before and after descending. The closures may raise errors."""

        def xform(node: Node) -> Node:
            return node.transform(before, after)

        node = before(self)
        if isinstance(node, _ONE_SOURCE):
            node = replace(node, source=xform(node.source))
        elif isinstance(node, _TWO_SOURCES):
            node = replace(node, left=xform(node.left), right=xform(node.right))

        elif isinstance(node, _NO_SOURCE):
            pass

        else:
            panic(f"unknown node {node!r}")
        return after(node)

    def transform_expressions(
        self,
        before: Callable[[Expression], Expression],
        after: Callable[[Expression], Expression],
    ) -> "Node":
        """Recursively transforms all node expressions by calling the given
        closures on them before and after descending."""
        xform = _EXPR_XFORMS.get(_kind(self))
        if xform is None:
            panic(f"unknown node {self!r}")
        return xform(self, before, after)

    def __str__(self) -> str:
        return self.format("", True, True)

    def format(self, prefix: str, root: bool, last_child: bool) -> str:
        """Recursively formats the node. Prefix is used for tree branch lines.
        root is true if this is the root (first) node, and last_child is true
        if this is the last child node of the parent."""
        f = ""

        # If this is not the root node, emit a newline after the previous node.
        # This avoids a spurious newline at the end of the plan.
        if not root:
            f += "\n"

        # Prefix the node with a tree branch line. Modify the prefix for any
        # child nodes we'll recurse into.
        if not last_child:
            f += f"{prefix}├─ "
            prefix = f"{prefix}│  "
        elif not root:
            f += f"{prefix}└─ "
            prefix = f"{prefix}   "
        else:
            f += prefix

        # Format the node.
        match self:
            case NodeAggregate(source, group_by, aggregates):
                formatted = ", ".join(
                    [str(expr.display(source)) for expr in group_by]
                    + [agg.format(source) for agg in aggregates]
                )
                f += f"Aggregate: {formatted}"
                f += source.format(prefix, False, True)

            case Filter(source, predicate):
                f += f"Filter: {predicate.display(source)}"
                f += source.format(prefix, False, True)

            case HashJoin(left, left_column, right, right_column, outer):
                kind = "outer" if outer else "inner"
                match left.column_label(left_column):
                    case Label.None_():
                        left_label = f"left #{left_column}"
                    case label:
                        left_label = str(label)
                match right.column_label(right_column):
                    case Label.None_():
                        right_label = f"right #{right_column}"
                    case label:
                        right_label = str(label)
                f += f"HashJoin: {kind} on {left_label} = {right_label}"
                f += left.format(prefix, False, False)
                f += right.format(prefix, False, True)

            case IndexLookup(table, column, values, alias):
                name = table.columns[column].name
                f += f"IndexLookup: {table.name}.{name}"
                if alias is not None:
                    f += f" as {alias}.{name}"
                if values and len(values) < 10:
                    f += " ({})".format(", ".join(str(value) for value in values))
                else:
                    f += f" ({len(values)} values)"

            case KeyLookup(table, keys, alias):
                f += f"KeyLookup: {table.name}"
                if alias is not None:
                    f += f" as {alias}"
                if keys and len(keys) < 10:
                    f += " ({})".format(", ".join(str(key) for key in keys))
                else:
                    f += f" ({len(keys)} keys)"

            case Limit(source, limit):
                f += f"Limit: {limit}"
                f += source.format(prefix, False, True)

            case NestedLoopJoin(left, right, predicate, outer):
                kind = "outer" if outer else "inner"
                f += f"NestedLoopJoin: {kind}"
                if predicate is not None:
                    f += f" on {predicate.display(self)}"
                f += left.format(prefix, False, False)
                f += right.format(prefix, False, True)

            case Nothing():
                f += "Nothing"

            case Offset(source, offset):
                f += f"Offset: {offset}"
                f += source.format(prefix, False, True)

            case Order(source, key):
                orders = ", ".join(f"{expr.display(source)} {dir}" for expr, dir in key)
                f += f"Order: {orders}"
                f += source.format(prefix, False, True)

            case Projection(source, expressions, aliases):
                formatted_exprs: list[str] = []
                for i, expr in enumerate(expressions):
                    if i < len(aliases) and not isinstance(aliases[i], Label.None_):
                        formatted_exprs.append(f"{expr.display(source)} as {aliases[i]}")
                    else:
                        formatted_exprs.append(str(expr.display(source)))
                f += "Projection: {}".format(", ".join(formatted_exprs))
                f += source.format(prefix, False, True)

            case Remap(source, targets):

                def format_label(index: int) -> str:
                    match source.column_label(index):
                        case Label.None_():
                            return f"#{index}"
                        case label:
                            return str(label)

                remap = ", ".join(
                    format_label(from_) if from_ is not None else "Null"
                    for from_ in invert_remap(targets)
                )
                f += f"Remap: {remap}"
                dropped = ", ".join(
                    format_label(i) for i, target in enumerate(targets) if target is None
                )
                if dropped:
                    f += f" (dropped: {dropped})"
                f += source.format(prefix, False, True)

            case Scan(table, filter, alias):
                f += f"Scan: {table.name}"
                if alias is not None:
                    f += f" as {alias}"
                if filter is not None:
                    f += f" ({filter.display(self)})"

            case Values(rows):
                f += "Values: "
                if len(rows) == 1 and not rows[0]:
                    f += "blank row"
                elif len(rows) == 1:
                    f += ", ".join(str(expr.display(self)) for expr in rows[0])
                else:
                    f += f"{len(rows)} rows"

            case View(name, alias, _, source):
                f += f"View: {name}"
                if alias is not None:
                    f += f" as {alias}"
                f += source.format(prefix, False, True)

            case SystemTable(table, alias):
                f += f"SystemTable: {table.name}"
                if alias is not None:
                    f += f" as {alias}"

            case MaterializedView(name, alias):
                f += f"MaterializedView: {name}"
                if alias is not None:
                    f += f" as {alias}"

            case _:
                f += repr(self)
        return f

    def serialize(self, serializer: Serializer) -> None:
        """Serializes the node, like `#[derive(Serialize)]`."""
        match self:
            case NodeAggregate(source, group_by, aggregates):
                serializer.serialize_struct_variant(0)
                source.serialize(serializer)
                serde.Vec(Expression).serialize(group_by, serializer)
                serde.Vec(Aggregate).serialize(aggregates, serializer)
            case Filter(source, predicate):
                serializer.serialize_struct_variant(1)
                source.serialize(serializer)
                predicate.serialize(serializer)
            case HashJoin(left, left_column, right, right_column, outer):
                serializer.serialize_struct_variant(2)
                left.serialize(serializer)
                serializer.serialize_u64(left_column)
                right.serialize(serializer)
                serializer.serialize_u64(right_column)
                serializer.serialize_bool(outer)
            case IndexLookup(table, column, values, alias):
                serializer.serialize_struct_variant(3)
                table.serialize(serializer)
                serializer.serialize_u64(column)
                serde.Vec(Value).serialize(values, serializer)
                serde.Option(serde.String).serialize(alias, serializer)
            case KeyLookup(table, keys, alias):
                serializer.serialize_struct_variant(4)
                table.serialize(serializer)
                serde.Vec(Value).serialize(keys, serializer)
                serde.Option(serde.String).serialize(alias, serializer)
            case Limit(source, limit):
                serializer.serialize_struct_variant(5)
                source.serialize(serializer)
                serializer.serialize_u64(limit)
            case NestedLoopJoin(left, right, predicate, outer):
                serializer.serialize_struct_variant(6)
                left.serialize(serializer)
                right.serialize(serializer)
                serde.Option(Expression).serialize(predicate, serializer)
                serializer.serialize_bool(outer)
            case Nothing(columns):
                serializer.serialize_struct_variant(7)
                serde.Vec(Label).serialize(columns, serializer)
            case Offset(source, offset):
                serializer.serialize_struct_variant(8)
                source.serialize(serializer)
                serializer.serialize_u64(offset)
            case Order(source, key):
                serializer.serialize_struct_variant(9)
                source.serialize(serializer)
                _ORDER_KEY.serialize(key, serializer)
            case Projection(source, expressions, aliases):
                serializer.serialize_struct_variant(10)
                source.serialize(serializer)
                serde.Vec(Expression).serialize(expressions, serializer)
                serde.Vec(Label).serialize(aliases, serializer)
            case Remap(source, targets):
                serializer.serialize_struct_variant(11)
                source.serialize(serializer)
                _REMAP_TARGETS.serialize(targets, serializer)
            case Scan(table, filter, alias):
                serializer.serialize_struct_variant(12)
                table.serialize(serializer)
                serde.Option(Expression).serialize(filter, serializer)
                serde.Option(serde.String).serialize(alias, serializer)
            case Values(rows):
                serializer.serialize_struct_variant(13)
                serde.Vec(serde.Vec(Expression)).serialize(rows, serializer)
            case View(name, alias, column_names, source):
                serializer.serialize_struct_variant(14)
                serializer.serialize_str(name)
                serde.Option(serde.String).serialize(alias, serializer)
                serde.Vec(serde.String).serialize(column_names, serializer)
                source.serialize(serializer)
            case SystemTable(table, alias):
                serializer.serialize_struct_variant(15)
                table.serialize(serializer)
                serde.Option(serde.String).serialize(alias, serializer)
            case MaterializedView(name, alias, column_names, query):
                serializer.serialize_struct_variant(16)
                serializer.serialize_str(name)
                serde.Option(serde.String).serialize(alias, serializer)
                serde.Vec(serde.String).serialize(column_names, serializer)
                query.serialize(serializer)
            case _:
                pass

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Node":
        """Deserializes a node, like `#[derive(Deserialize)]`."""
        match deserializer.deserialize_enum():
            case 0:
                return NodeAggregate(
                    source=Node.deserialize(deserializer),
                    group_by=serde.Vec(Expression).deserialize(deserializer),
                    aggregates=serde.Vec(Aggregate).deserialize(deserializer),
                )
            case 1:
                return Filter(
                    source=Node.deserialize(deserializer),
                    predicate=Expression.deserialize(deserializer),
                )
            case 2:
                return HashJoin(
                    left=Node.deserialize(deserializer),
                    left_column=deserializer.deserialize_u64(),
                    right=Node.deserialize(deserializer),
                    right_column=deserializer.deserialize_u64(),
                    outer=deserializer.deserialize_bool(),
                )
            case 3:
                return IndexLookup(
                    table=Table.deserialize(deserializer),
                    column=deserializer.deserialize_u64(),
                    values=serde.Vec(Value).deserialize(deserializer),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                )
            case 4:
                return KeyLookup(
                    table=Table.deserialize(deserializer),
                    keys=serde.Vec(Value).deserialize(deserializer),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                )
            case 5:
                return Limit(
                    source=Node.deserialize(deserializer),
                    limit=deserializer.deserialize_u64(),
                )
            case 6:
                return NestedLoopJoin(
                    left=Node.deserialize(deserializer),
                    right=Node.deserialize(deserializer),
                    predicate=serde.Option(Expression).deserialize(deserializer),
                    outer=deserializer.deserialize_bool(),
                )
            case 7:
                return Nothing(columns_=serde.Vec(Label).deserialize(deserializer))
            case 8:
                return Offset(
                    source=Node.deserialize(deserializer),
                    offset=deserializer.deserialize_u64(),
                )
            case 9:
                return Order(
                    source=Node.deserialize(deserializer),
                    key=_ORDER_KEY.deserialize(deserializer),
                )
            case 10:
                return Projection(
                    source=Node.deserialize(deserializer),
                    expressions=serde.Vec(Expression).deserialize(deserializer),
                    aliases=serde.Vec(Label).deserialize(deserializer),
                )
            case 11:
                return Remap(
                    source=Node.deserialize(deserializer),
                    targets=_REMAP_TARGETS.deserialize(deserializer),
                )
            case 12:
                return Scan(
                    table=Table.deserialize(deserializer),
                    filter=serde.Option(Expression).deserialize(deserializer),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                )
            case 13:
                return Values(rows=serde.Vec(serde.Vec(Expression)).deserialize(deserializer))
            case 14:
                return View(
                    name=deserializer.deserialize_str(),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                    column_names=serde.Vec(serde.String).deserialize(deserializer),
                    source=Node.deserialize(deserializer),
                )
            case 15:
                return SystemTable(
                    table=Table.deserialize(deserializer),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                )
            case 16:
                return MaterializedView(
                    name=deserializer.deserialize_str(),
                    alias=serde.Option(serde.String).deserialize(deserializer),
                    column_names=serde.Vec(serde.String).deserialize(deserializer),
                    query=Node.deserialize(deserializer),
                )
            case index:
                raise deserializer.invalid_variant(index, 17)


@dataclass(frozen=True)
class NodeAggregate(Node):
    """Aggregates values for the given group_by buckets, across all rows in
    the source node. The group_by columns are emitted first, followed by the
    aggregate columns, in the given order. This is the Rust `Node::Aggregate`,
    available as `Node.Aggregate`."""

    source: Node
    group_by: list[Expression]
    aggregates: list["Aggregate"]


@dataclass(frozen=True)
class Filter(Node):
    """Filters source rows, by discarding rows for which the predicate
    evaluates to false."""

    source: Node
    predicate: Expression


@dataclass(frozen=True)
class HashJoin(Node):
    """Joins the left and right sources on the given columns by building an
    in-memory hashmap of the right source and looking up matches for each
    row in the left source. When outer is true (e.g. LEFT JOIN), a left row
    without a right match is emitted anyway, with NULLs for the right row."""

    left: Node
    left_column: int
    right: Node
    right_column: int
    outer: bool


@dataclass(frozen=True)
class IndexLookup(Node):
    """Looks up the given values in a secondary index and emits matching rows.
    NULL and NaN values are considered equal, to allow IS NULL and IS NAN
    index lookups, as is -0.0 and 0.0."""

    table: Table
    column: int
    values: list[Value]
    alias: str | None


@dataclass(frozen=True)
class KeyLookup(Node):
    """Looks up the given primary keys and emits their rows."""

    table: Table
    keys: list[Value]
    alias: str | None


@dataclass(frozen=True)
class Limit(Node):
    """Only emits the first limit rows from the source, discards the rest."""

    source: Node
    limit: int


@dataclass(frozen=True)
class NestedLoopJoin(Node):
    """Joins the left and right sources on the given predicate by buffering
    the right source and iterating over it for every row in the left source.
    When outer is true (e.g. LEFT JOIN), a left row without a right match is
    emitted anyway, with NULLs for the right row."""

    left: Node
    right: Node
    predicate: Expression | None
    outer: bool


@dataclass(frozen=True)
class Nothing(Node):
    """Nothing does not emit anything, and is used to short-circuit nodes that
    can't emit anything during optimization. It retains the column names of
    any replaced nodes for results headers and plan formatting."""

    columns_: list[Label]
    """The Rust field `columns`, which would shadow `Node.columns()` in Python."""


@dataclass(frozen=True)
class Offset(Node):
    """Discards the first offset rows from source, emits the rest."""

    source: Node
    offset: int


@dataclass(frozen=True)
class Order(Node):
    """Sorts the source rows by the given sort key. Buffers the entire row set
    in memory."""

    source: Node
    key: list[tuple[Expression, "Direction"]]


@dataclass(frozen=True)
class Projection(Node):
    """Projects the input rows by evaluating the given expressions. Aliases
    are only used when displaying the plan."""

    source: Node
    expressions: list[Expression]
    aliases: list[Label]


@dataclass(frozen=True)
class Remap(Node):
    """Remaps source columns to the given target column index, or None to drop
    the column. Unspecified target columns yield Value.Null. The source →
    target mapping ensures a source column can only be mapped to a single
    target column, allowing the value to be moved rather than cloned."""

    source: Node
    targets: list[int | None]


@dataclass(frozen=True)
class Scan(Node):
    """A full table scan, with an optional pushed-down filter. The schema is
    used during plan optimization. The alias is only used for formatting."""

    table: Table
    filter: Expression | None
    alias: str | None


@dataclass(frozen=True)
class Values(Node):
    """A constant set of values."""

    rows: list[list[Expression]]


@dataclass(frozen=True)
class View(Node):
    """A view: emits the rows of the view's query plan, with the view's column
    names. The alias is only used for formatting."""

    name: str
    alias: str | None
    column_names: list[str]
    source: Node


@dataclass(frozen=True)
class SystemTable(Node):
    """A system table: emits the rows of a system table, computed when the
    node is executed. The alias is only used for formatting."""

    table: Table
    alias: str | None


Node.Aggregate = NodeAggregate
Node.Filter = Filter
Node.HashJoin = HashJoin
Node.IndexLookup = IndexLookup
Node.KeyLookup = KeyLookup
Node.Limit = Limit
Node.NestedLoopJoin = NestedLoopJoin
Node.Nothing = Nothing
Node.Offset = Offset
Node.Order = Order
Node.Projection = Projection
Node.Remap = Remap
Node.Scan = Scan
Node.Values = Values
@dataclass(frozen=True)
class MaterializedView(Node):
    """A materialized view: emits its stored rows. The alias is only used for
    formatting."""

    name: str
    alias: str | None
    column_names: list[str]
    query: Node
    """The planned query, which describes the columns."""


Node.View = View
Node.SystemTable = SystemTable
Node.MaterializedView = MaterializedView

_NUM_COLUMNS: dict[str, Callable[[Any], int]] = {
    # Source nodes emit all table columns.
    "index_lookup": lambda n: len(n.table.columns),
    "key_lookup": lambda n: len(n.table.columns),
    "scan": lambda n: len(n.table.columns),
    "system_table": lambda n: len(n.table.columns),
    # These nodes modify the set of columns.
    "node_aggregate": lambda n: len(n.aggregates) + len(n.group_by),
    "projection": lambda n: len(n.expressions),
    "remap": lambda n: max((i + 1 for i in n.targets if i is not None), default=0),
    # Join nodes emit the combined columns.
    "hash_join": lambda n: n.left.columns() + n.right.columns(),
    "nested_loop_join": lambda n: n.left.columns() + n.right.columns(),
    # Constant nodes have a predefined number of columns.
    "nothing": lambda n: len(n.columns_),
    "values": lambda n: len(n.rows[0]) if n.rows else 0,
    # Views emit the view's columns.
    "view": lambda n: len(n.column_names),
    "materialized_view": lambda n: len(n.column_names),
    # Simple nodes just pass through the source columns.
    "filter": lambda n: n.source.columns(),
    "limit": lambda n: n.source.columns(),
    "offset": lambda n: n.source.columns(),
    "order": lambda n: n.source.columns(),
}

_ONE_SOURCE = (NodeAggregate, Filter, Limit, Offset, Order, Projection, Remap, View)
_TWO_SOURCES = (HashJoin, NestedLoopJoin)
_NO_SOURCE = (IndexLookup, KeyLookup, Nothing, Scan, SystemTable, Values, MaterializedView)


def _xf_filter(node: Node, before: Any, after: Any) -> Node:
    return Filter(node.source, node.predicate.transform(before, after))


def _xf_nested_loop_join(node: Node, before: Any, after: Any) -> Node:
    if node.predicate is None:
        return node
    predicate = node.predicate.transform(before, after)
    return NestedLoopJoin(node.left, node.right, predicate, node.outer)


def _xf_order(node: Node, before: Any, after: Any) -> Node:
    return Order(node.source, [(expr.transform(before, after), dir) for expr, dir in node.key])


def _xf_projection(node: Node, before: Any, after: Any) -> Node:
    expressions = [expr.transform(before, after) for expr in node.expressions]
    return Projection(node.source, expressions, node.aliases)


def _xf_scan(node: Node, before: Any, after: Any) -> Node:
    if node.filter is None:
        return node
    return Scan(node.table, node.filter.transform(before, after), node.alias)


def _xf_values(node: Node, before: Any, after: Any) -> Node:
    return Values([[expr.transform(before, after) for expr in row] for row in node.rows])


def _xf_none(node: Node, before: Any, after: Any) -> Node:
    return node


_EXPR_XFORMS: dict[str, Callable[[Any, Any, Any], Node]] = {
    "filter": _xf_filter,
    "nested_loop_join": _xf_nested_loop_join,
    "order": _xf_order,
    "projection": _xf_projection,
    "scan": _xf_scan,
    "values": _xf_values,
    "node_aggregate": _xf_none,
    "hash_join": _xf_none,
    "index_lookup": _xf_none,
    "key_lookup": _xf_none,
    "limit": _xf_none,
    "nothing": _xf_none,
    "offset": _xf_none,
    "remap": _xf_none,
    "system_table": _xf_none,
    "view": _xf_none,
    "materialized_view": _xf_none,
}


class Aggregate(ABC):
    """An aggregate function."""

    Average: ClassVar[type["Average"]]
    Count: ClassVar[type["Count"]]
    Max: ClassVar[type["Max"]]
    Min: ClassVar[type["Min"]]
    Sum: ClassVar[type["Sum"]]

    def format(self, node: Node) -> str:
        fn = _AGGREGATE_FN_NAMES.get(_kind(self))
        if fn is None:
            return repr(self)
        return f"{fn}({self.expression.display(node)})"

    def expr(self) -> Expression:
        """Returns the inner expression."""
        match self:
            case Average(expr) | Count(expr) | Max(expr) | Min(expr) | Sum(expr):
                return expr
            case _:
                panic(f"unknown aggregate {self!r}")

    def serialize(self, serializer: Serializer) -> None:
        """Serializes the aggregate, like `#[derive(Serialize)]`."""
        serializer.serialize_newtype_variant(_AGGREGATES.index(type(self)))
        self.expr().serialize(serializer)

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Aggregate":
        """Deserializes an aggregate, like `#[derive(Deserialize)]`."""
        index = deserializer.deserialize_enum()
        if index >= len(_AGGREGATES):
            raise deserializer.invalid_variant(index, len(_AGGREGATES))
        return _AGGREGATES[index](Expression.deserialize(deserializer))


@dataclass(frozen=True)
class Average(Aggregate):
    expression: Expression


@dataclass(frozen=True)
class Count(Aggregate):
    expression: Expression


@dataclass(frozen=True)
class Max(Aggregate):
    expression: Expression


@dataclass(frozen=True)
class Min(Aggregate):
    expression: Expression


@dataclass(frozen=True)
class Sum(Aggregate):
    expression: Expression


_AGGREGATES: tuple[type[Average | Count | Max | Min | Sum], ...] = (Average, Count, Max, Min, Sum)
"""The aggregate variants, in Rust declaration order (for serialization)."""

Aggregate.Average = Average
Aggregate.Count = Count
Aggregate.Max = Max
Aggregate.Min = Min
Aggregate.Sum = Sum

_AGGREGATE_FN_NAMES = {
    "average": "avg",
    "count": "count",
    "max": "max",
    "min": "min",
    "sum": "sum",
}


class Direction(enum.Enum):
    """A sort order direction."""

    Ascending = 0
    Descending = 1

    def __str__(self) -> str:
        match self:
            case Direction.Ascending:
                return "asc"
            case Direction.Descending:
                return "desc"

    @staticmethod
    def from_ast(dir: ast.Direction) -> "Direction":
        """Converts an AST direction. Mirrors the Rust `From<ast::Direction>
        for Direction`."""
        match dir:
            case ast.Direction.Ascending:
                return Direction.Ascending
            case ast.Direction.Descending:
                return Direction.Descending

    def serialize(self, serializer: Serializer) -> None:
        serializer.serialize_unit_variant(self.value)

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Direction":
        index = deserializer.deserialize_enum()
        if index >= len(cls):
            raise deserializer.invalid_variant(index, len(cls))
        return cls(index)


def invert_remap(targets: list[int | None]) -> list[int | None]:
    """Inverts a Remap targets list to a list of source indexes, with None
    for columns that weren't targeted."""
    size = max((i + 1 for i in targets if i is not None), default=0)
    sources: list[int | None] = [None] * size
    for from_, to in enumerate(targets):
        if to is not None:
            sources[to] = from_
    return sources


# Serialization descriptors for compound plan fields.
_COLUMN_MAP = serde.Option(serde.HashMap(serde.U64, serde.U64))
_UPDATE_EXPRESSIONS: serde.Serde[list[tuple[int, Expression]]] = serde.Vec(
    serde.Tuple(serde.U64, Expression)
)
_ORDER_KEY: serde.Serde[list[tuple[Expression, Direction]]] = serde.Vec(
    serde.Tuple(Expression, Direction)
)
_REMAP_TARGETS = serde.Vec(serde.Option(serde.U64))
