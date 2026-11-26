"""JSON output: JSON encodings of SQL values, statement results and query
plans, each written as one line of compact JSON (see
`toydb.encoding.json`). Used by the `toysql` client (`!format json`) and the
test runners (`[json]`), and for values by `EXPORT ... AS JSON`.

* Values are written natively where JSON can represent them (NULL, booleans,
  integers, finite floats as displayed in query results, and strings). Other
  values (NaN and infinite floats) use a typed form with the data type and the
  value as displayed: {"type":"FLOAT","value":"NaN"}.

* Statement results are objects with a "result" member naming the kind of
  result, followed by its contents, e.g. {"result":"insert","count":1}.

* Plans have the structure of the plan tree, and contain exactly what the plan
  display shows. Nodes are objects whose first member is "node" (the node name
  in snake case), followed by the node's parameters and then its inputs.
  Expressions are constants {"constant":<value>}, column references
  {"column":<index>,"label":<label or null>} with labels resolved as by the
  plan display, or operators and functions {"op":"_ + _","args":[...]}, where
  "op" is the expression's plan display with each operand replaced by _.
"""

import re
from typing import Any, Callable

from toydb.encoding import json
from toydb.encoding.json import JSON
from toydb.error import panic
from toydb.sql.execution.session import StatementResult
from toydb.sql.planner import Aggregate, Node, Plan
from toydb.sql.planner.plan import invert_remap
from toydb.sql.types import Expression, Label, Value
from toydb.sql.types.expression import ColumnLabels
from toydb.sql.types.formats import to_json


def encode_result(result: StatementResult) -> str:
    """Encodes a statement result as a line of JSON text."""
    return json.encode(result_to_json(result))


def result_to_json(result: StatementResult) -> JSON:
    """Encodes a statement result as JSON."""
    encode = _RESULTS.get(type(result).__name__.lower())
    if encode is None:
        return None
    return encode(result)


def _select_result(result: Any) -> JSON:
    return {
        "result": "select",
        "columns": [label_to_json(column) for column in result.columns],
        "rows": [[to_json(value) for value in row] for row in result.rows],
    }


def label_to_json(label: Label) -> JSON:
    """Encodes a column label: its display, or null if the column has no
    label."""
    match label:
        case Label.None_():
            return None
        case _:
            return str(label)


def plan_to_json(plan: Plan) -> JSON:
    """Encodes an execution plan (as shown by EXPLAIN)."""
    match plan:
        case Plan.Select(root):
            return {"statement": "select", "root": node_to_json(root)}
        case Plan.Insert(table=table, source=source):
            return {"statement": "insert", "table": table.name, "source": node_to_json(source)}
        case Plan.Update(table=table, source=source, expressions=expressions):
            set: list[JSON] = [
                {"column": table.columns[i].name, "expr": expression_to_json(expr, source)}
                for i, expr in expressions
            ]
            return {
                "statement": "update",
                "table": table.name,
                "set": set,
                "source": node_to_json(source),
            }
        case Plan.Delete(table=table, source=source):
            return {"statement": "delete", "table": table, "source": node_to_json(source)}
        case Plan.CreateTable(schema):
            return {"statement": "create_table", "table": schema.name}
        case Plan.DropTable(name=name):
            return {"statement": "drop_table", "table": name}
        case _:
            panic(f"unknown plan {plan!r}")


def node_to_json(node: Node) -> JSON:
    """Encodes a plan node and its inputs. Expressions resolve column labels
    against the same nodes as in the plan display."""
    return _NodeEncoder().encode(node)


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class _NodeEncoder:
    def encode(self, node: Node) -> JSON:
        visit = getattr(self, "_json_" + _snake(type(node).__name__), None)
        if visit is None:
            panic(f"unknown node {node!r}")
        return visit(node)

    def _json_node_aggregate(self, node: Any) -> JSON:
        return {
            "node": "aggregate",
            "group_by": [expression_to_json(expr, node.source) for expr in node.group_by],
            "aggregates": [aggregate_to_json(agg, node.source) for agg in node.aggregates],
            "source": self.encode(node.source),
        }

    def _json_filter(self, node: Any) -> JSON:
        return {
            "node": "filter",
            "predicate": expression_to_json(node.predicate, node.source),
            "source": self.encode(node.source),
        }

    def _json_hash_join(self, node: Any) -> JSON:
        return {
            "node": "hash_join",
            "join": "outer" if node.outer else "inner",
            "left_column": column_to_json(node.left_column, node.left),
            "right_column": column_to_json(node.right_column, node.right),
            "left": self.encode(node.left),
            "right": self.encode(node.right),
        }

    def _json_index_lookup(self, node: Any) -> JSON:
        return {
            "node": "index_lookup",
            "table": node.table.name,
            "alias": node.alias,
            "column": node.table.columns[node.column].name,
            "values": [to_json(value) for value in node.values],
        }

    def _json_key_lookup(self, node: Any) -> JSON:
        return {
            "node": "key_lookup",
            "table": node.table.name,
            "alias": node.alias,
            "keys": [to_json(key) for key in node.keys],
        }

    def _json_limit(self, node: Any) -> JSON:
        return {"node": "limit", "limit": node.limit, "source": self.encode(node.source)}

    def _json_nested_loop_join(self, node: Any) -> JSON:
        predicate = node.predicate
        return {
            "node": "nested_loop_join",
            "join": "outer" if node.outer else "inner",
            "predicate": expression_to_json(predicate, node) if predicate is not None else None,
            "left": self.encode(node.left),
            "right": self.encode(node.right),
        }

    def _json_nothing(self, node: Any) -> JSON:
        return {"node": "nothing"}

    def _json_offset(self, node: Any) -> JSON:
        return {"node": "offset", "offset": node.offset, "source": self.encode(node.source)}

    def _json_order(self, node: Any) -> JSON:
        return {
            "node": "order",
            "key": [
                {"expr": expression_to_json(expr, node.source), "direction": str(direction)}
                for expr, direction in node.key
            ],
            "source": self.encode(node.source),
        }

    def _json_projection(self, node: Any) -> JSON:
        source, aliases = node.source, node.aliases
        projected: list[JSON] = []
        for i, expr in enumerate(node.expressions):
            alias = aliases[i] if i < len(aliases) else Label.None_()
            projected.append(
                {"expr": expression_to_json(expr, source), "alias": label_to_json(alias)}
            )
        return {"node": "projection", "expressions": projected, "source": self.encode(source)}

    def _json_remap(self, node: Any) -> JSON:
        source = node.source
        return {
            "node": "remap",
            "columns": [
                column_to_json(index, source) if index is not None else None
                for index in invert_remap(node.targets)
            ],
            "dropped": [
                column_to_json(index, source)
                for index, target in enumerate(node.targets)
                if target is None
            ],
            "source": self.encode(source),
        }

    def _json_scan(self, node: Any) -> JSON:
        filter = node.filter
        return {
            "node": "scan",
            "table": node.table.name,
            "alias": node.alias,
            "filter": expression_to_json(filter, node) if filter is not None else None,
        }

    def _json_values(self, node: Any) -> JSON:
        return {
            "node": "values",
            "rows": [[expression_to_json(expr, node) for expr in row] for row in node.rows],
        }

    def _json_view(self, node: Any) -> JSON:
        return {
            "node": "view",
            "view": node.name,
            "alias": node.alias,
            "source": self.encode(node.source),
        }

    def _json_system_table(self, node: Any) -> JSON:
        return {"node": "system_table", "table": node.table.name, "alias": node.alias}

    def _json_materialized_view(self, node: Any) -> JSON:
        return {"node": "materialized_view", "view": node.name, "alias": node.alias}


def column_to_json(index: int, node: ColumnLabels) -> JSON:
    """Encodes a reference to a column of the given node, with its label as
    shown by the plan display (or null where it shows #index)."""
    return {"column": index, "label": label_to_json(node.column_label(index))}


def aggregate_to_json(aggregate: Aggregate, node: Node) -> JSON:
    """Encodes an aggregate function call, like a function call expression."""
    name = _AGGREGATE_NAMES.get(type(aggregate), "")
    return {"op": f"{name}(_)", "args": [expression_to_json(aggregate.expr(), node)]}


_AGGREGATE_NAMES: dict[type[Aggregate], str] = {
    Aggregate.Average: "avg",
    Aggregate.Count: "count",
    Aggregate.Max: "max",
    Aggregate.Min: "min",
    Aggregate.Sum: "sum",
}


def expression_to_json(expr: Expression, node: ColumnLabels) -> JSON:
    """Encodes an expression, resolving column labels via the given node (the
    same node the plan display uses for the expression)."""
    encode = _EXPRESSIONS.get(type(expr).__name__.lower())
    if encode is None:
        return None
    return encode(expr, node)


def _op(node: ColumnLabels, template: str, *args: Expression) -> JSON:
    return {"op": template, "args": [expression_to_json(arg, node) for arg in args]}


def _is_op(expr: Any, node: ColumnLabels) -> JSON:
    if isinstance(expr.value, Value.Null):
        return _op(node, "_ IS NULL", expr.expr)
    if isinstance(expr.value, Value.Float):
        return _op(node, "_ IS NAN", expr.expr)
    return None


_ExprEncoder = Callable[[Any, ColumnLabels], JSON]

_EXPRESSIONS: dict[str, _ExprEncoder] = {
    "constant": lambda e, node: {"constant": to_json(e.value)},
    "column": lambda e, node: column_to_json(e.index, node),
    "and": lambda e, node: _op(node, "_ AND _", e.lhs, e.rhs),
    "or": lambda e, node: _op(node, "_ OR _", e.lhs, e.rhs),
    "not": lambda e, node: _op(node, "NOT _", e.expr),
    "equal": lambda e, node: _op(node, "_ = _", e.lhs, e.rhs),
    "greaterthan": lambda e, node: _op(node, "_ > _", e.lhs, e.rhs),
    "lessthan": lambda e, node: _op(node, "_ < _", e.lhs, e.rhs),
    "is": _is_op,
    "add": lambda e, node: _op(node, "_ + _", e.lhs, e.rhs),
    "divide": lambda e, node: _op(node, "_ / _", e.lhs, e.rhs),
    "exponentiate": lambda e, node: _op(node, "_ ^ _", e.lhs, e.rhs),
    "factorial": lambda e, node: _op(node, "_!", e.expr),
    # A unary + is not displayed, and is written as its operand.
    "identity": lambda e, node: expression_to_json(e.expr, node),
    "multiply": lambda e, node: _op(node, "_ * _", e.lhs, e.rhs),
    "negate": lambda e, node: _op(node, "-_", e.expr),
    "remainder": lambda e, node: _op(node, "_ % _", e.lhs, e.rhs),
    "squareroot": lambda e, node: _op(node, "sqrt(_)", e.expr),
    "subtract": lambda e, node: _op(node, "_ - _", e.lhs, e.rhs),
    "like": lambda e, node: _op(node, "_ LIKE _", e.lhs, e.rhs),
}

_RESULTS: dict[str, Callable[[Any], JSON]] = {
    "begin": lambda r: {
        "result": "begin",
        "version": r.state.version,
        "read_only": r.state.read_only,
    },
    "commit": lambda r: {"result": "commit", "version": r.version},
    "rollback": lambda r: {"result": "rollback", "version": r.version},
    "explain": lambda r: {"result": "explain", "plan": plan_to_json(r.plan)},
    "createtable": lambda r: {"result": "create_table", "table": r.name},
    "droptable": lambda r: {"result": "drop_table", "table": r.name, "existed": r.existed},
    "delete": lambda r: {"result": "delete", "count": r.count},
    "insert": lambda r: {"result": "insert", "count": r.count},
    "update": lambda r: {"result": "update", "count": r.count},
    "select": _select_result,
    "analyze": lambda r: {"result": "analyze", "tables": list(r.tables)},
    "export": lambda r: {"result": "export", "format": str(r.format), "lines": list(r.lines)},
    "format": lambda r: {"result": "format", "lines": list(r.lines)},
    "createview": lambda r: {"result": "create_view", "view": r.name},
    "dropview": lambda r: {"result": "drop_view", "view": r.name, "existed": r.existed},
    "prepare": lambda r: {"result": "prepare", "name": r.name},
    "deallocate": lambda r: {"result": "deallocate", "name": r.name},
    "createuser": lambda r: {"result": "create_user", "user": r.name},
    "dropuser": lambda r: {"result": "drop_user", "user": r.name, "existed": r.existed},
    "grant": lambda r: (
        {"result": "grant"} if r.table is None else {"result": "grant", "table": r.table}
    ),
    "revoke": lambda r: (
        {"result": "revoke"} if r.table is None else {"result": "revoke", "table": r.table}
    ),
    "setrole": lambda r: {"result": "set_role", "user": r.user},
    "resetrole": lambda r: {"result": "reset_role", "user": r.user},
    "createpolicy": lambda r: {"result": "create_policy", "table": r.table, "policy": r.name},
    "droppolicy": lambda r: {
        "result": "drop_policy",
        "table": r.table,
        "policy": r.name,
        "existed": r.existed,
    },
    "creatematerializedview": lambda r: {
        "result": "create_materialized_view",
        "view": r.name,
        "count": r.count,
    },
    "refreshmaterializedview": lambda r: {
        "result": "refresh_materialized_view",
        "view": r.name,
        "count": r.count,
    },
    "dropmaterializedview": lambda r: {
        "result": "drop_materialized_view",
        "view": r.name,
        "existed": r.existed,
    },
}
