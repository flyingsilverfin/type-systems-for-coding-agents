"""Executes statement plans.

Mirrors `src/sql/execution/executor.rs`.
"""

import re
from abc import ABC
from dataclasses import dataclass
from functools import cmp_to_key
from typing import TYPE_CHECKING, ClassVar

from toydb.error import errinput, panic
from toydb.iter import Empty, FilterMap, IntoIter, Map, Skip, Take
from toydb.sql.engine import Transaction
from toydb.sql.execution.aggregator import Aggregator
from toydb.sql.execution import checks, policies, system
from toydb.sql.execution.checks import create_checks
from toydb.sql.execution.join import HashJoiner, NestedLoopJoiner
from toydb.sql.planner import Direction, Node, Plan
from toydb.sql.types import Expression, Label, Row, Rows, Table, Value
from toydb.storage.btree import BTreeMap

if TYPE_CHECKING:
    from toydb.sql.execution.session import Session


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class Executor:
    """Executes statement plans.

    The plan root specifies the action to take (e.g. SELECT, INSERT, UPDATE,
    etc). It has a nested tree of child nodes that process rows.

    Nodes are executed recursively, and return row iterators. Parent nodes
    recursively pull input rows from their child nodes, process them, and pass
    them on to their parent node.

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
    """

    def __init__(
        self,
        txn: Transaction,
        user: str,
        session: "Session | None" = None,
        profiling: bool = False,
    ) -> None:
        """Creates a new executor, which profiles the nodes it executes if
        profiling."""
        self.txn = txn
        """The transaction used to execute the plan."""
        self.user = user
        """The user executing the plan."""
        self.session = session
        """The session executing the plan, if any. System tables need it."""
        self.planned_policies: dict[str, list[policies.PlannedPolicy] | None] = {}
        """The user's applicable policies, by table, planned once per plan."""
        self.profile: list[int] | None = [] if profiling else None
        """The number of rows of every executed node, in display order, if
        profiling."""

    def execute(self, plan: Plan) -> "ExecutionResult":
        """Executes a plan, returning an execution result."""
        # CREATE TABLE
        if isinstance(plan, Plan.CreateTable):
            schema, checks = plan.schema, plan.checks
            name = schema.name
            if checks:
                # Creates the table along with its constraints.
                create_checks(self.txn, schema, checks)
            else:
                self.txn.create_table(schema)
            return ExecutionResult.CreateTable(name)

        # DROP TABLE
        elif isinstance(plan, Plan.DropTable):
            existed = self.txn.drop_table(plan.name, plan.if_exists)
            return ExecutionResult.DropTable(plan.name, existed)

        # DELETE
        elif isinstance(plan, Plan.Delete):
            source = self.execute_node(plan.source)
            count = self.delete(plan.table, plan.primary_key, source)
            return ExecutionResult.Delete(count)

        # INSERT
        elif isinstance(plan, Plan.Insert):
            source = self.execute_node(plan.source)
            count = self.insert(plan.table, plan.column_map, source)
            return ExecutionResult.Insert(count)

        # SELECT
        elif isinstance(plan, Plan.Select):
            root = plan.root
            columns = [root.column_label(i) for i in range(root.columns())]
            rows = self.execute_node(root)
            return ExecutionResult.Select(columns, rows)

        # UPDATE
        elif isinstance(plan, Plan.Update):
            source = self.execute_node(plan.source)
            count = self.update(plan.table, plan.primary_key, source, plan.expressions)
            return ExecutionResult.Update(count)

    def execute_node(self, node: Node) -> Rows:
        """Executes a query plan node, returning a row iterator. If profiling,
        runs the node to completion and counts its rows."""
        if self.profile is None:
            return self.node_rows(node)
        # Reserve the node's line before its inputs add theirs.
        line = len(self.profile)
        self.profile.append(0)
        rows = list(self.node_rows(node))
        self.profile[line] = len(rows)
        return IntoIter(rows)

    def node_rows(self, node: Node) -> Rows:
        """Recursively executes a query plan node, returning a row iterator."""
        visit = getattr(self, "_visit_" + _snake(type(node).__name__), None)
        if visit is None:
            panic(f"unknown node {node!r}")
        return visit(node)

    # GROUP BY and aggregate functions.
    def _visit_node_aggregate(self, node) -> Rows:
        source = self.execute_node(node.source)
        aggregator = Aggregator(node.group_by, node.aggregates)
        aggregator.add_rows(source)
        return aggregator.into_rows()

    # WHERE and similar filtering.
    def _visit_filter(self, node) -> Rows:
        return self.filter(self.execute_node(node.source), node.predicate)

    # JOIN using a hash join.
    def _visit_hash_join(self, node) -> Rows:
        right_columns = node.right.columns()
        left = self.execute_node(node.left)
        right = self.execute_node(node.right)
        return HashJoiner(
            left, node.left_column, right, node.right_column, right_columns, node.outer
        )

    # Looks up primary keys by secondary index values.
    def _visit_index_lookup(self, node) -> Rows:
        table = node.table
        column_name = table.columns[node.column].name
        ids = list(self.txn.lookup_index(table.name, column_name, node.values))
        return self.read(table, IntoIter(self.txn.get(table.name, ids)))

    # Looks up rows by primary key.
    def _visit_key_lookup(self, node) -> Rows:
        return self.read(node.table, IntoIter(self.txn.get(node.table.name, node.keys)))

    # LIMIT
    def _visit_limit(self, node) -> Rows:
        return Take(self.execute_node(node.source), node.limit)

    # JOIN using a nested loop join.
    def _visit_nested_loop_join(self, node) -> Rows:
        right_columns = node.right.columns()
        left = self.execute_node(node.left)
        right = self.execute_node(node.right)
        return NestedLoopJoiner(left, right, right_columns, node.predicate, node.outer)

    # An empty row iterator.
    def _visit_nothing(self, node) -> Rows:
        return Empty()

    # OFFSET
    def _visit_offset(self, node) -> Rows:
        return Skip(self.execute_node(node.source), node.offset)

    # ORDER BY
    def _visit_order(self, node) -> Rows:
        source = self.execute_node(node.source)
        return self.order(source, node.key)

    # Projects columns from the source, and evaluates expressions.
    def _visit_projection(self, node) -> Rows:
        source = self.execute_node(node.source)
        expressions = node.expressions

        def project(row: Row) -> Row:
            return [expr.evaluate(row) for expr in expressions]

        return Map(source, project)

    # Remaps source column indexes to new target column indexes.
    def _visit_remap(self, node) -> Rows:
        source = self.execute_node(node.source)
        targets = node.targets
        size = max((target + 1 for target in targets if target is not None), default=0)

        def remap(row: Row) -> Row:
            assert len(row) == len(targets), "iterators of different lengths"
            remapped: Row = [Value.Null()] * size
            for target, value in zip(targets, row):
                if target is not None:
                    remapped[target] = value
            return remapped

        return Map(source, remap)

    # Scans a table, optionally filtering rows. The user's policies
    # are applied before the filter.
    def _visit_scan(self, node) -> Rows:
        table, scan_filter = node.table, node.filter
        if self.table_policies(table) is None:
            return self.txn.scan(table.name, scan_filter)
        rows = self.read(table, self.txn.scan(table.name, None))
        return self.filter(rows, scan_filter) if scan_filter is not None else rows

    # Emits constant values.
    def _visit_values(self, node) -> Rows:

        def evaluate(row: list[Expression]) -> Row:
            return [expr.evaluate(None) for expr in row]

        return Map(IntoIter(node.rows), evaluate)

    # Emits the rows of a view's query.
    def _visit_view(self, node) -> Rows:
        return self.execute_node(node.source)

    # Computes the rows of a system table.
    def _visit_system_table(self, node) -> Rows:
        if self.session is None:
            panic("system tables can only be read by a session")
        return IntoIter(system.rows(node.table.name, self.txn, self.session))

    # Emits the stored rows of a materialized view.
    def _visit_materialized_view(self, node) -> Rows:
        return IntoIter(self.txn.get_matview_rows(node.name))

    @staticmethod
    def filter(source: Rows, predicate: Expression) -> Rows:
        """Filters rows by a predicate, keeping the rows for which it is
        TRUE."""

        def keep(row: Row) -> Row | None:
            match predicate.evaluate(row):
                case Value.Boolean(True):
                    return row
                case Value.Boolean(False) | Value.Null():
                    return None
                case value:
                    raise errinput(f"filter returned {value}, expected boolean")

        return FilterMap(source, keep)

    def table_policies(self, table: Table) -> list[policies.PlannedPolicy] | None:
        """Returns the user's applicable policies of a table, or None if the
        user reads every row."""
        if table.name not in self.planned_policies:
            planned = policies.applicable(self.txn, table, self.user)
            self.planned_policies[table.name] = planned
        return self.planned_policies[table.name]

    def read(self, table: Table, rows: Rows) -> Rows:
        """Returns the rows of a table that the user reads."""
        if (applicable := self.table_policies(table)) is None:
            return rows
        return FilterMap(rows, lambda row: row if policies.shows(applicable, row) else None)

    def check_rows(self, table: Table, rows: list[Row]) -> None:
        """Checks rows that the user writes into a table, row by row: against
        the table's CHECK constraints, then the user's policies."""
        constraints = checks.build_checks(self.txn, table)
        applicable = self.table_policies(table)
        for row in rows:
            checks.check_rows(table, constraints, [row])
            if applicable is not None:
                policies.check_rows(table, applicable, [row])

    def delete(self, table: str, primary_key: int, source: Rows) -> int:
        """DELETE: deletes rows, taking primary keys from the source at the
        given primary_key column index. Returns the number of rows deleted."""
        ids = [row[primary_key] for row in source]
        count = len(ids)
        self.txn.delete(table, ids)
        return count

    def insert(self, table: Table, column_map: dict[int, int] | None, source: Rows) -> int:
        """INSERT: inserts rows into a table from the given source.

        If given, column_map contains the mapping of table → source columns
        for all columns in source. Otherwise, every column in source
        corresponds to those in table, but a tail of source columns may be
        missing.
        """
        rows = [self.build_row(table, column_map, values) for values in source]
        count = len(rows)
        self.check_rows(table, rows)
        self.txn.insert(table.name, rows)
        return count

    @staticmethod
    def build_row(table: Table, column_map: dict[int, int] | None, values: Row) -> Row:
        """Builds a complete table row for INSERT from the given source
        values, filling in default values for missing columns. The column_map
        is as for insert()."""
        # Fast path: the row is already complete, with no column mapping.
        if len(values) == len(table.columns) and column_map is None:
            return values
        if len(values) > len(table.columns):
            raise errinput(f"too many values for table {table.name}")
        if column_map is not None and len(column_map) != len(values):
            raise errinput("column and value counts do not match")

        # Map source columns to table columns, and fill in default values.
        row: Row = []
        for i, column in enumerate(table.columns):
            if column_map is None and i < len(values):
                # Pass through the source column to the table column.
                row.append(values[i])
            elif column_map is not None and (vi := column_map.get(i)) is not None:
                # Map the source column to the table column.
                row.append(values[vi])
            elif column.default is not None:
                # Column not given in source, use the default.
                row.append(column.default)
            else:
                raise errinput(f"no value given for column {column.name} with no default")
        return row

    def update(
        self,
        table: Table,
        primary_key: int,
        source: Rows,
        expressions: list[tuple[int, Expression]],
    ) -> int:
        """UPDATE: updates rows passed in from the source. Returns the number
        of rows updated."""
        updates: BTreeMap[Value, Row] = BTreeMap()
        for row in source:
            update = list(row)
            for column, expr in expressions:
                update[column] = expr.evaluate(row)
            id = row[primary_key]
            updates.insert(id, update)
        count = len(updates)
        self.check_rows(table, [row for _, row in updates])
        self.txn.update(table.name, updates)
        return count

    @staticmethod
    def order(source: Rows, order: list[tuple[Expression, Direction]]) -> Rows:
        """Sorts the input rows."""
        # We can't sort with a key function directly, since we may have to
        # vary the sort direction of each expression. Collect the rows and
        # pre-computed sort keys into a list.
        rows: list[tuple[Row, list[Value]]] = [
            (row, [expr.evaluate(row) for expr, _ in order]) for row in source
        ]

        def compare(a: tuple[Row, list[Value]], b: tuple[Row, list[Value]]) -> int:
            for a_key, b_key, (_, dir) in zip(a[1], b[1], order):
                ordering = a_key.cmp(b_key)
                if dir == Direction.Descending:
                    ordering = -ordering
                if ordering != 0:
                    return ordering
            return 0

        rows.sort(key=cmp_to_key(compare))

        return IntoIter([row for row, _ in rows])


class ExecutionResult(ABC):
    """A plan execution result."""

    CreateTable: ClassVar[type["CreateTable"]]
    DropTable: ClassVar[type["DropTable"]]
    Delete: ClassVar[type["Delete"]]
    Insert: ClassVar[type["Insert"]]
    Update: ClassVar[type["Update"]]
    Select: ClassVar[type["Select"]]


@dataclass
class CreateTable(ExecutionResult):
    name: str


@dataclass
class DropTable(ExecutionResult):
    name: str
    existed: bool


@dataclass
class Delete(ExecutionResult):
    count: int


@dataclass
class Insert(ExecutionResult):
    count: int


@dataclass
class Update(ExecutionResult):
    count: int


@dataclass
class Select(ExecutionResult):
    columns: list[Label]
    rows: Rows


ExecutionResult.CreateTable = CreateTable
ExecutionResult.DropTable = DropTable
ExecutionResult.Delete = Delete
ExecutionResult.Insert = Insert
ExecutionResult.Update = Update
ExecutionResult.Select = Select
