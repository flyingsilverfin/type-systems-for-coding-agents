"""Statement digests: the canonical SQL text of a parsed statement, with every
literal replaced by ?. Statements that only differ in literal values, letter
case, whitespace, redundant parentheses, optional words, or synonymous
spellings (e.g. <> and !=, INT and INTEGER) have the same digest. They are
used to group statement statistics (see `SHOW STATEMENTS`).

The canonical text is written from the AST:

* Keywords are upper case, names are written as parsed (quoted where
  necessary), and tokens are separated by single spaces, except around
  parentheses, commas, periods, function calls, and prefix/postfix
  arithmetic operators.

* Optional words are left out (e.g. INNER, OUTER, ASC, TRANSACTION) and
  aliases always use AS.

* Operands are parenthesized exactly when the parser needs it, according to
  operator precedence and associativity. Constructs are never rewritten
  into equivalent ones: a >= b is not written as a > b OR a = b, a != b not
  as NOT a = b, and a IS NOT NULL not as NOT a IS NULL.

This module also keeps the statement statistics of a session, grouped by
digest.
"""

import re
from dataclasses import dataclass
from typing import Any, Callable

from toydb.error import panic
from toydb.sql.execution._digest_ops import INFIX, PREFIX
from toydb.sql.parser import ast
from toydb.sql.parser.format import format_is, precedence
from toydb.sql.parser.lexer import format_ident
from toydb.sql.types import Label, Row, Value


def _words(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()


def digest(statement: ast.Statement) -> str:
    """Returns the digest of a statement."""
    stmt_digest = _STATEMENTS.get(_words(type(statement).__name__))
    return stmt_digest(statement) if stmt_digest is not None else ""


def _stmt_begin(stmt) -> str:
    output = "BEGIN"
    if stmt.read_only:
        output += " READ ONLY"
    if stmt.as_of is not None:
        output += " AS OF SYSTEM TIME ?"
    return output


def _stmt_explain(stmt) -> str:
    return f"EXPLAIN {'(ANALYZE) ' if stmt.analyze else ''}{digest(stmt.statement)}"


def _stmt_create_table(stmt) -> str:
    items = ", ".join(map(format_table_item, stmt.items()))
    return f"CREATE TABLE {format_ident(stmt.name)} ({items})"


def _stmt_drop_table(stmt) -> str:
    return f"DROP TABLE {'IF EXISTS ' if stmt.if_exists else ''}{format_ident(stmt.name)}"


def _stmt_insert(stmt) -> str:
    output = f"INSERT INTO {format_ident(stmt.table)}"
    if stmt.columns is not None:
        output += f" ({', '.join(map(format_ident, stmt.columns))})"
    rows = ", ".join(f"({format_exprs(row)})" for row in stmt.values)
    return f"{output} VALUES {rows}"


def _stmt_update(stmt) -> str:
    # The assignments are ordered by column name.
    assignments = ", ".join(
        f"{format_ident(column)} = {format_expr(expr) if expr is not None else 'DEFAULT'}"
        for column, expr in stmt.set.items()
    )
    return f"UPDATE {format_ident(stmt.table)} SET {assignments}{format_where(stmt.where)}"


def _stmt_export(stmt) -> str:
    target = f" {format_ident(stmt.table)}" if stmt.table is not None else ""
    return f"EXPORT{target} AS {stmt.format.name.upper()}"


def _stmt_import(stmt) -> str:
    literals = ", ".join("?" for _ in stmt.lines)
    return f"IMPORT INTO {format_ident(stmt.table)} FROM {stmt.format.name.upper()} {literals}"


def _stmt_create_view(stmt) -> str:
    output = f"CREATE VIEW {format_ident(stmt.name)}"
    if stmt.columns is not None:
        output += f" ({', '.join(map(format_ident, stmt.columns))})"
    return f"{output} AS {format_select(stmt.query)}"


def _stmt_describe(stmt) -> str:
    if isinstance(stmt.target, str):
        return f"DESCRIBE {format_ident(stmt.target)}"
    return f"DESCRIBE {digest(stmt.target)}"


def _stmt_prepare(stmt) -> str:
    output = f"PREPARE {format_ident(stmt.name)}"
    if stmt.types:
        output += f" ({', '.join(map(str, stmt.types))})"
    return f"{output} AS {digest(stmt.statement)}"


def _stmt_execute(stmt) -> str:
    output = f"EXECUTE {format_ident(stmt.name)}"
    if stmt.args:
        output += f" ({format_exprs(stmt.args)})"
    return output


def _stmt_create_user(stmt) -> str:
    output = f"CREATE USER {format_ident(stmt.name)}"
    if stmt.password is not None:
        output += " PASSWORD ?"
    if stmt.superuser:
        output += " SUPERUSER"
    return output


def _stmt_create_policy(stmt) -> str:
    output = f"CREATE POLICY {format_ident(stmt.name)} ON {format_ident(stmt.table)}"
    if stmt.user is not None:
        output += f" TO {format_ident(stmt.user)}"
    output += f" USING ({format_expr(stmt.using)})"
    if stmt.check is not None:
        output += f" WITH CHECK ({format_expr(stmt.check)})"
    return output


def _stmt_drop_policy(stmt) -> str:
    if_exists_ = "IF EXISTS " if stmt.if_exists else ""
    return f"DROP POLICY {if_exists_}{format_ident(stmt.name)} ON {format_ident(stmt.table)}"


def _stmt_create_matview(stmt) -> str:
    output = f"CREATE MATERIALIZED VIEW {format_ident(stmt.name)}"
    if stmt.columns is not None:
        output += f" ({', '.join(map(format_ident, stmt.columns))})"
    return f"{output} AS {format_select(stmt.query)}"


def _stmt_drop_matview(stmt) -> str:
    if_exists_ = "IF EXISTS " if stmt.if_exists else ""
    return f"DROP MATERIALIZED VIEW {if_exists_}{format_ident(stmt.name)}"


def format_column(column: ast.Column) -> str:
    """Formats a CREATE TABLE column definition, with constraints in a fixed
    order regardless of how they were written."""
    output = f"{format_ident(column.name)} {column.datatype}"
    if column.primary_key:
        output += " PRIMARY KEY"
    match column.nullable:
        case True:
            output += " NULL"
        case False:
            output += " NOT NULL"
        case None:
            pass
    if column.default is not None:
        output += f" DEFAULT {format_expr(column.default)}"
    if column.unique:
        output += " UNIQUE"
    if column.index:
        output += " INDEX"
    if column.references is not None:
        output += f" REFERENCES {format_ident(column.references)}"
    for check in column.checks:
        output += f" CHECK ({format_expr(check)})"
    return output


def format_table_item(item: ast.Column | ast.Check) -> str:
    """Formats a CREATE TABLE column definition or table constraint."""
    if isinstance(item, ast.Column):
        return format_column(item)
    elif isinstance(item, ast.Check):
        name = item.name
        constraint = f"CONSTRAINT {format_ident(name)} " if name is not None else ""
        return f"{constraint}CHECK ({format_expr(item.condition)})"


def format_grant_target(target: ast.Privileges | str) -> str:
    """Formats what a GRANT or REVOKE grants: privileges on a table or view, or
    a user."""
    match target:
        case ast.Privileges(privileges, table):
            return f"{', '.join(map(str, privileges))} ON {format_ident(table)}"
        case str() as user:
            return format_ident(user)


def format_select(select: ast.Select) -> str:
    """Formats a SELECT statement."""
    items = ", ".join(
        format_expr(expr) + (f" AS {format_ident(alias)}" if alias is not None else "")
        for expr, alias in select.select
    )
    output = f"SELECT {items}"
    if select.from_:
        output += f" FROM {', '.join(map(format_from, select.from_))}"
    output += format_where(select.where)
    if select.group_by:
        output += f" GROUP BY {format_exprs(select.group_by)}"
    if select.having is not None:
        output += f" HAVING {format_expr(select.having)}"
    if select.order_by:
        order = ", ".join(
            format_expr(expr) + (" DESC" if direction == ast.Direction.Descending else "")
            for expr, direction in select.order_by
        )
        output += f" ORDER BY {order}"
    if select.limit is not None:
        output += f" LIMIT {format_expr(select.limit)}"
    if select.offset is not None:
        output += f" OFFSET {format_expr(select.offset)}"
    return output


def format_from(item: ast.From) -> str:
    """Formats a FROM item. Joins are written left to right, as parsed."""
    if isinstance(item, ast.From.Table):
        alias = item.alias
        return format_ident(item.name) + (f" AS {format_ident(alias)}" if alias is not None else "")
    if not isinstance(item, ast.From.Join):
        return repr(item)
    match item.type:
        case ast.JoinType.Cross:
            join = "CROSS JOIN"
        case ast.JoinType.Inner:
            join = "JOIN"
        case ast.JoinType.Left:
            join = "LEFT JOIN"
        case ast.JoinType.Right:
            join = "RIGHT JOIN"
    output = f"{format_from(item.left)} {join} {format_from(item.right)}"
    if item.predicate is not None:
        output += f" ON {format_expr(item.predicate)}"
    return output


def format_where(where: ast.Expression | None) -> str:
    """Formats an optional WHERE clause, with a leading space."""
    return f" WHERE {format_expr(where)}" if where is not None else ""


def format_exprs(exprs: list[ast.Expression]) -> str:
    """Formats a comma-separated list of expressions."""
    return ", ".join(map(format_expr, exprs))


def format_expr(expr: ast.Expression) -> str:
    """Formats an expression, with literals as ? and parentheses only where
    the parser needs them."""
    level = precedence(expr)

    def left(operand: ast.Expression) -> str:
        """The left operand of a left-associative binary operator."""
        return group(operand, precedence(operand) < level)

    def right(operand: ast.Expression) -> str:
        """The right operand of a left-associative binary operator."""
        return group(operand, precedence(operand) <= level)

    if isinstance(expr, ast.Expression.All):
        return "*"
    elif isinstance(expr, ast.Expression.Column):
        if expr.table is not None:
            return f"{format_ident(expr.table)}.{format_ident(expr.column)}"
        return format_ident(expr.column)
    elif isinstance(expr, ast.Expression.Literal):
        return "?"
    elif isinstance(expr, ast.Expression.Parameter):
        return f"${expr.number}"
    elif isinstance(expr, ast.Expression.Function):
        return f"{format_ident(expr.name)}({format_exprs(list(expr.args))})"
    elif not isinstance(expr, ast.Expression.Operator):
        panic(f"unknown expression {expr!r}")

    op = expr.operator
    if (symbol := INFIX.get(_words(type(op).__name__))) is not None:
        return f"{left(op.lhs)} {symbol} {right(op.rhs)}"
    if (prefix := PREFIX.get(_words(type(op).__name__))) is not None:
        return f"{prefix}{group(op.expr, precedence(op.expr) < level)}"
    if isinstance(op, ast.Operator.Is):
        return f"{group(op.expr, precedence(op.expr) < level)} IS {format_is(op.literal)}"
    if isinstance(op, ast.Operator.IsNot):
        return f"{group(op.expr, precedence(op.expr) < level)} IS NOT {format_is(op.literal)}"
    if isinstance(op, ast.Operator.Exponentiate):
        # ^ is right-associative.
        lhs_group = group(op.lhs, precedence(op.lhs) <= level)
        rhs_group = group(op.rhs, precedence(op.rhs) < level)
        return f"{lhs_group} ^ {rhs_group}"
    if isinstance(op, ast.Operator.Factorial):
        return f"{group(op.expr, precedence(op.expr) < level)}!"
    return repr(op)


def group(expr: ast.Expression, parenthesize: bool) -> str:
    """Formats an expression, in parentheses if requested."""
    formatted = format_expr(expr)
    return f"({formatted})" if parenthesize else formatted


@dataclass
class StatementStatistics:
    """Statistics for a single statement digest."""

    calls: int = 0
    """The number of executed statements, successful or not."""
    errors: int = 0
    """The number of failed statements."""
    rows: int = 0
    """The number of rows produced by successful statements: returned rows,
    or the rows written, imported or exported."""


class StatementDigests:
    """Statement statistics of a session, grouped by statement digest, in the
    order in which the session first executed a statement with each digest.
    Shown by SHOW STATEMENTS. They're kept in memory and end with the
    session."""

    COLUMNS: list[Label] = [
        Label.Unqualified("digest"),
        Label.Unqualified("calls"),
        Label.Unqualified("errors"),
        Label.Unqualified("rows"),
    ]
    """The SHOW STATEMENTS result columns."""

    def __init__(self) -> None:
        self.statements: dict[str, StatementStatistics] = {}
        """Statement statistics by digest, in insertion order."""

    def record(self, digest: str, rows: int) -> None:
        """Records a successful statement, which produced the given number of
        rows."""
        statistics = self.statements.setdefault(digest, StatementStatistics())
        statistics.calls += 1
        statistics.rows += rows

    def record_error(self, digest: str) -> None:
        """Records a failed statement."""
        statistics = self.statements.setdefault(digest, StatementStatistics())
        statistics.calls += 1
        statistics.errors += 1

    def rows(self) -> list[Row]:
        """Returns the SHOW STATEMENTS result rows."""
        return [
            [
                Value.String(digest),
                Value.Integer(statistics.calls),
                Value.Integer(statistics.errors),
                Value.Integer(statistics.rows),
            ]
            for digest, statistics in self.statements.items()
        ]


_STATEMENTS: dict[str, Callable[[Any], str]] = {
    "begin": _stmt_begin,
    "commit": lambda stmt: "COMMIT",
    "rollback": lambda stmt: "ROLLBACK",
    "explain": _stmt_explain,
    "create table": _stmt_create_table,
    "drop table": _stmt_drop_table,
    "delete": lambda stmt: (
        f"DELETE FROM {format_ident(stmt.table)}{format_where(stmt.where)}"
    ),
    "insert": _stmt_insert,
    "update": _stmt_update,
    "select": format_select,
    "show statements": lambda stmt: "SHOW STATEMENTS",
    "analyze": lambda stmt: (
        "ANALYZE" if stmt.table is None else f"ANALYZE {format_ident(stmt.table)}"
    ),
    "show statistics": lambda stmt: f"SHOW STATISTICS {format_ident(stmt.table)}",
    "export": _stmt_export,
    "import": _stmt_import,
    "format": lambda stmt: f"FORMAT {digest(stmt.statement)}",
    "create view": _stmt_create_view,
    "drop view": lambda stmt: (
        f"DROP VIEW {'IF EXISTS ' if stmt.if_exists else ''}{format_ident(stmt.name)}"
    ),
    "show views": lambda stmt: "SHOW VIEWS",
    "describe": _stmt_describe,
    "estimate": lambda stmt: f"ESTIMATE {digest(stmt.statement)}",
    "prepare": _stmt_prepare,
    "execute": _stmt_execute,
    "deallocate": lambda stmt: f"DEALLOCATE {format_ident(stmt.name)}",
    "show prepared": lambda stmt: "SHOW PREPARED",
    "lint": lambda stmt: f"LINT {digest(stmt.statement)}",
    "show changes": lambda stmt: (
        "SHOW CHANGES" if stmt.since is None else "SHOW CHANGES SINCE ?"
    ),
    "create user": _stmt_create_user,
    "drop user": lambda stmt: (
        f"DROP USER {'IF EXISTS ' if stmt.if_exists else ''}{format_ident(stmt.name)}"
    ),
    "grant": lambda stmt: (
        f"GRANT {format_grant_target(stmt.target)} TO {format_ident(stmt.user)}"
    ),
    "revoke": lambda stmt: (
        f"REVOKE {format_grant_target(stmt.target)} FROM {format_ident(stmt.user)}"
    ),
    "set role": lambda stmt: f"SET ROLE {format_ident(stmt.user)}",
    "reset role": lambda stmt: "RESET ROLE",
    "show users": lambda stmt: "SHOW USERS",
    "show grants": lambda stmt: "SHOW GRANTS",
    "show audit": lambda stmt: (
        "SHOW AUDIT" if stmt.since is None else "SHOW AUDIT SINCE ?"
    ),
    "show sessions": lambda stmt: "SHOW SESSIONS",
    "create policy": _stmt_create_policy,
    "drop policy": _stmt_drop_policy,
    "create materialized view": _stmt_create_matview,
    "refresh materialized view": lambda stmt: (
        f"REFRESH MATERIALIZED VIEW {format_ident(stmt.name)}"
    ),
    "drop materialized view": _stmt_drop_matview,
}
