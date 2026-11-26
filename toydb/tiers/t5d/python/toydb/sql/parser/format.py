"""Canonical SQL text of statements and expressions, written from the AST. It
is the output of `FORMAT`, the text that views store for their query, the
statement text of `SHOW PREPARED`, and the text of expressions in lint
messages and of views in the change log.

* Keywords are upper case. Names are written so that they read back as the
  same name: unquoted only if they are a lower-case identifier that isn't a
  keyword, otherwise between double quotes with `"` doubled. (Statement
  digests and the schema display quote names differently.)
* Literals are written as SQL text that reads back as the same literal:
  floats as displayed in query results, `NAN` and `INFINITY`, strings between
  single quotes with `'` doubled, literals of other kinds as the SQL text of
  their value. A minus sign is an operator, not part of a literal. Parameters
  are written `$n`.
* Synonyms are written in one form, optional words are left out, aliases use
  `AS`, and operands are parenthesized exactly where the parser needs it, as
  in statement digests. Every construct is written as it was written.
* A statement is a list of lines: each clause on a line of its own (`FROM`,
  `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, `OFFSET`, `SET`), joins
  on lines indented by two spaces, the rows of `VALUES` and the columns of
  `CREATE TABLE` one per indented line, and a statement contained in another
  one on the following lines. The one-line form joins the lines with single
  spaces.
"""

import functools
import re
from collections.abc import Callable

from toydb.error import Error, panic
from toydb.sql.parser import ast
from toydb.sql.parser.lexer import Lexer, Token
from toydb.sql.types.formats import to_sql_literal
from toydb.sql.types.value import Value

Expr = ast.Expression
Op = ast.Operator

INDENT = "  "
"""The indentation of indented lines."""


def format_statement(statement: ast.Statement) -> list[str]:
    """Returns the canonical text of a statement, as lines."""
    return _StatementWriter().visit(statement)


def format_one_line(statement: ast.Statement) -> str:
    """Returns the canonical text of a statement on one line: its lines
    without indentation, joined by single spaces (without spaces inside the
    parentheses of a column list)."""
    output = ""
    for line in format_statement(statement):
        line = line.lstrip(" ")
        if output and not output.endswith("(") and line != ")":
            output += " "
        output += line
    return output


def format_list(items: list[str]) -> list[str]:
    """Formats the items of a list on indented lines."""
    return [f"{INDENT}{item}{',' if i < len(items) - 1 else ''}" for i, item in enumerate(items)]


def format_column(column: ast.Column) -> str:
    """Formats a CREATE TABLE column definition."""
    output = f"{format_name(column.name)} {column.datatype}"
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
        output += f" REFERENCES {format_name(column.references)}"
    for check in column.checks:
        output += f" CHECK ({format_expr(check)})"
    return output


def format_table_item(item: ast.Column | ast.Check) -> str:
    """Formats a CREATE TABLE column definition or table constraint."""
    match item:
        case ast.Column():
            return format_column(item)
        case ast.Check(name, condition):
            constraint = f"CONSTRAINT {format_name(name)} " if name is not None else ""
            return f"{constraint}CHECK ({format_expr(condition)})"


def format_grant_target(target: ast.Privileges | str) -> str:
    """Formats what a GRANT or REVOKE grants: privileges on a table or view, or
    a user."""
    match target:
        case ast.Privileges(privileges, table):
            return f"{', '.join(map(str, privileges))} ON {format_name(table)}"
        case str() as user:
            return format_name(user)


def format_select(select: ast.Select) -> list[str]:
    """Formats a SELECT statement, as lines."""
    items = ", ".join(
        format_expr(expr) + (f" AS {format_name(alias)}" if alias is not None else "")
        for expr, alias in select.select
    )
    lines = [f"SELECT {items}"]
    if select.from_:
        lines += format_from_clause(select.from_)
    lines += format_where(select.where)
    if select.group_by:
        lines.append(f"GROUP BY {format_exprs(select.group_by)}")
    if select.having is not None:
        lines.append(f"HAVING {format_expr(select.having)}")
    if select.order_by:
        order = ", ".join(
            format_expr(expr) + (" DESC" if direction == ast.Direction.Descending else "")
            for expr, direction in select.order_by
        )
        lines.append(f"ORDER BY {order}")
    if select.limit is not None:
        lines.append(f"LIMIT {format_expr(select.limit)}")
    if select.offset is not None:
        lines.append(f"OFFSET {format_expr(select.offset)}")
    return lines


def format_from_clause(items: list[ast.From]) -> list[str]:
    """Formats a FROM clause, as lines."""
    lines = ["FROM"]
    for i, item in enumerate(items):
        first, *rest = format_from(item)
        lines[-1] += (", " if i > 0 else " ") + first
        lines += rest
    return lines


def format_from(item: ast.From) -> list[str]:
    """Formats a FROM item, as lines."""
    if isinstance(item, ast.From.Table):
        alias = f" AS {format_name(item.alias)}" if item.alias is not None else ""
        return [format_name(item.name) + alias]
    elif isinstance(item, ast.From.Join):
        join = _JOIN_KEYWORDS[item.type]
        first, *rest = format_from(item.right)
        lines = [*format_from(item.left), f"{INDENT}{join} {first}", *rest]
        if item.predicate is not None:
            lines[-1] += f" ON {format_expr(item.predicate)}"
        return lines
    else:
        panic(f"unknown from item {item!r}")


def format_where(where: ast.Expression | None) -> list[str]:
    """Formats an optional WHERE clause, as lines."""
    return [f"WHERE {format_expr(where)}"] if where is not None else []


def format_exprs(exprs: list[ast.Expression]) -> str:
    """Formats a comma-separated list of expressions."""
    return ", ".join(map(format_expr, exprs))


def format_expr(expr: ast.Expression) -> str:
    """Returns the canonical text of an expression."""
    level = precedence(expr)

    def left(operand: ast.Expression) -> str:
        """The left operand of a left-associative binary operator."""
        return group(operand, precedence(operand) < level)

    def right(operand: ast.Expression) -> str:
        """The right operand of a left-associative binary operator."""
        return group(operand, precedence(operand) <= level)

    if isinstance(expr, Expr.Operator):
        return _OperatorWriter(level, left, right).visit(expr.operator)
    elif isinstance(expr, Expr.All):
        return "*"
    elif isinstance(expr, Expr.Column):
        if expr.table is not None:
            return f"{format_name(expr.table)}.{format_name(expr.column)}"
        return format_name(expr.column)
    elif isinstance(expr, Expr.Literal):
        return format_literal(expr.literal)
    elif isinstance(expr, Expr.Parameter):
        return f"${expr.number}"
    elif isinstance(expr, Expr.Function):
        return f"{format_name(expr.name)}({format_exprs(list(expr.args))})"
    panic(f"unknown expression {expr!r}")


def group(expr: ast.Expression, parenthesize: bool) -> str:
    """Formats an expression, in parentheses if requested."""
    formatted = format_expr(expr)
    return f"({formatted})" if parenthesize else formatted


def format_literal(literal: ast.Literal) -> str:
    """Formats a literal."""
    to_value = _LITERAL_VALUES.get(_snake(type(literal).__name__))
    if to_value is None:
        return str(literal)
    return to_sql_literal(to_value(literal))


def format_name(name: str) -> str:
    """Writes a name so that the lexer reads it back as the same name, quoting
    it if necessary."""
    try:
        unquoted = list(Lexer(name)) == [Token.Ident(name)]
    except Error:
        unquoted = False
    if unquoted:
        return name
    return '"{}"'.format(name.replace('"', '""'))


def format_is(literal: ast.Literal) -> str:
    """Formats the NULL or NAN of IS [NOT] NULL/NAN, which is part of the
    operator, not a literal."""
    match literal:
        case ast.Literal.Null():
            return "NULL"
        case ast.Literal.Float():
            return "NAN"
        case _:
            panic(f"invalid IS value {literal!r}")  # enforced by parser


def precedence(expr: ast.Expression) -> int:
    """Returns the precedence of an expression, matching the parser: from 1
    (loosest) to 11 (atoms)."""
    if not isinstance(expr, Expr.Operator):
        return 11
    op = expr.operator
    if isinstance(op, Op.Or):
        return 1
    elif isinstance(op, Op.And):
        return 2
    elif isinstance(op, Op.Not):
        return 3
    elif isinstance(op, _EQUALITY_OPS):
        return 4
    elif isinstance(op, _ORDERING_OPS):
        return 5
    elif isinstance(op, _ADDITIVE_OPS):
        return 6
    elif isinstance(op, _MULTIPLICATIVE_OPS):
        return 7
    elif isinstance(op, Op.Exponentiate):
        return 8
    elif isinstance(op, Op.Factorial):
        return 9
    elif isinstance(op, _SIGN_OPS):
        return 10
    return 11


_EQUALITY_OPS = (Op.Equal, Op.NotEqual, Op.Like, Op.Is, Op.IsNot)
_ORDERING_OPS = (Op.GreaterThan, Op.GreaterThanOrEqual, Op.LessThan, Op.LessThanOrEqual)
_ADDITIVE_OPS = (Op.Add, Op.Subtract)
_MULTIPLICATIVE_OPS = (Op.Multiply, Op.Divide, Op.Remainder)
_SIGN_OPS = (Op.Identity, Op.Negate)

_JOIN_KEYWORDS = {
    ast.JoinType.Cross: "CROSS JOIN",
    ast.JoinType.Inner: "JOIN",
    ast.JoinType.Left: "LEFT JOIN",
    ast.JoinType.Right: "RIGHT JOIN",
}

_LITERAL_VALUES = {
    "null": lambda literal: Value.Null(),
    "boolean": lambda literal: Value.Boolean(literal.value),
    "integer": lambda literal: Value.Integer(literal.value),
    "float": lambda literal: Value.Float(literal.value),
    "string": lambda literal: Value.String(literal.value),
}


@functools.cache
def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class _StatementWriter:
    def visit(self, statement: ast.Statement) -> list[str]:
        visit = getattr(self, "visit_" + _snake(type(statement).__name__), None)
        if visit is None:
            return []
        return visit(statement)

    def visit_begin(self, stmt) -> list[str]:
        line = "BEGIN"
        if stmt.read_only:
            line += " READ ONLY"
        if stmt.as_of is not None:
            line += f" AS OF SYSTEM TIME {stmt.as_of}"
        return [line]

    def visit_commit(self, stmt) -> list[str]:
        return ["COMMIT"]

    def visit_rollback(self, stmt) -> list[str]:
        return ["ROLLBACK"]

    def visit_explain(self, stmt) -> list[str]:
        return ["EXPLAIN (ANALYZE)" if stmt.analyze else "EXPLAIN", *self.visit(stmt.statement)]

    def visit_create_table(self, stmt) -> list[str]:
        lines = [f"CREATE TABLE {format_name(stmt.name)} ("]
        lines += format_list([format_table_item(item) for item in stmt.items()])
        return [*lines, ")"]

    def visit_drop_table(self, stmt) -> list[str]:
        return [f"DROP TABLE {'IF EXISTS ' if stmt.if_exists else ''}{format_name(stmt.name)}"]

    def visit_delete(self, stmt) -> list[str]:
        return [f"DELETE FROM {format_name(stmt.table)}", *format_where(stmt.where)]

    def visit_insert(self, stmt) -> list[str]:
        line = f"INSERT INTO {format_name(stmt.table)}"
        if stmt.columns is not None:
            line += f" ({', '.join(map(format_name, stmt.columns))})"
        rows = [f"({format_exprs(row)})" for row in stmt.values]
        return [f"{line} VALUES", *format_list(rows)]

    def visit_update(self, stmt) -> list[str]:
        assignments = ", ".join(
            f"{format_name(column)} = {format_expr(expr) if expr is not None else 'DEFAULT'}"
            for column, expr in stmt.set.items()
        )
        return [f"UPDATE {format_name(stmt.table)}", f"SET {assignments}", *format_where(stmt.where)]

    def visit_select(self, stmt) -> list[str]:
        return format_select(stmt)

    def visit_show_statements(self, stmt) -> list[str]:
        return ["SHOW STATEMENTS"]

    def visit_analyze(self, stmt) -> list[str]:
        return ["ANALYZE" if stmt.table is None else f"ANALYZE {format_name(stmt.table)}"]

    def visit_show_statistics(self, stmt) -> list[str]:
        return [f"SHOW STATISTICS {format_name(stmt.table)}"]

    def visit_export(self, stmt) -> list[str]:
        target = f" {format_name(stmt.table)}" if stmt.table is not None else ""
        return [f"EXPORT{target} AS {stmt.format.name.upper()}"]

    def visit_import(self, stmt) -> list[str]:
        literals = ", ".join(format_literal(ast.Literal.String(line)) for line in stmt.lines)
        return [f"IMPORT INTO {format_name(stmt.table)} FROM {stmt.format.name.upper()} {literals}"]

    def visit_format(self, stmt) -> list[str]:
        return ["FORMAT", *self.visit(stmt.statement)]

    def visit_create_view(self, stmt) -> list[str]:
        line = f"CREATE VIEW {format_name(stmt.name)}"
        if stmt.columns is not None:
            line += f" ({', '.join(map(format_name, stmt.columns))})"
        return [f"{line} AS", *format_select(stmt.query)]

    def visit_drop_view(self, stmt) -> list[str]:
        return [f"DROP VIEW {'IF EXISTS ' if stmt.if_exists else ''}{format_name(stmt.name)}"]

    def visit_show_views(self, stmt) -> list[str]:
        return ["SHOW VIEWS"]

    def visit_describe(self, stmt) -> list[str]:
        if isinstance(stmt.target, str):
            return [f"DESCRIBE {format_name(stmt.target)}"]
        return ["DESCRIBE", *self.visit(stmt.target)]

    def visit_estimate(self, stmt) -> list[str]:
        return ["ESTIMATE", *self.visit(stmt.statement)]

    def visit_prepare(self, stmt) -> list[str]:
        line = f"PREPARE {format_name(stmt.name)}"
        if stmt.types:
            line += f" ({', '.join(map(str, stmt.types))})"
        return [f"{line} AS", *self.visit(stmt.statement)]

    def visit_execute(self, stmt) -> list[str]:
        line = f"EXECUTE {format_name(stmt.name)}"
        if stmt.args:
            line += f" ({format_exprs(stmt.args)})"
        return [line]

    def visit_deallocate(self, stmt) -> list[str]:
        return [f"DEALLOCATE {format_name(stmt.name)}"]

    def visit_show_prepared(self, stmt) -> list[str]:
        return ["SHOW PREPARED"]

    def visit_lint(self, stmt) -> list[str]:
        return ["LINT", *self.visit(stmt.statement)]

    def visit_show_changes(self, stmt) -> list[str]:
        return ["SHOW CHANGES" if stmt.since is None else f"SHOW CHANGES SINCE {stmt.since}"]

    def visit_create_user(self, stmt) -> list[str]:
        line = f"CREATE USER {format_name(stmt.name)}"
        if stmt.password is not None:
            line += f" PASSWORD {format_literal(ast.Literal.String(stmt.password))}"
        if stmt.superuser:
            line += " SUPERUSER"
        return [line]

    def visit_drop_user(self, stmt) -> list[str]:
        return [f"DROP USER {'IF EXISTS ' if stmt.if_exists else ''}{format_name(stmt.name)}"]

    def visit_grant(self, stmt) -> list[str]:
        return [f"GRANT {format_grant_target(stmt.target)} TO {format_name(stmt.user)}"]

    def visit_revoke(self, stmt) -> list[str]:
        return [f"REVOKE {format_grant_target(stmt.target)} FROM {format_name(stmt.user)}"]

    def visit_set_role(self, stmt) -> list[str]:
        return [f"SET ROLE {format_name(stmt.user)}"]

    def visit_reset_role(self, stmt) -> list[str]:
        return ["RESET ROLE"]

    def visit_show_users(self, stmt) -> list[str]:
        return ["SHOW USERS"]

    def visit_show_grants(self, stmt) -> list[str]:
        return ["SHOW GRANTS"]

    def visit_show_audit(self, stmt) -> list[str]:
        return ["SHOW AUDIT" if stmt.since is None else f"SHOW AUDIT SINCE {stmt.since}"]

    def visit_show_sessions(self, stmt) -> list[str]:
        return ["SHOW SESSIONS"]

    def visit_create_policy(self, stmt) -> list[str]:
        line = f"CREATE POLICY {format_name(stmt.name)} ON {format_name(stmt.table)}"
        if stmt.user is not None:
            line += f" TO {format_name(stmt.user)}"
        line += f" USING ({format_expr(stmt.using)})"
        if stmt.check is not None:
            line += f" WITH CHECK ({format_expr(stmt.check)})"
        return [line]

    def visit_drop_policy(self, stmt) -> list[str]:
        if_exists_ = "IF EXISTS " if stmt.if_exists else ""
        return [f"DROP POLICY {if_exists_}{format_name(stmt.name)} ON {format_name(stmt.table)}"]

    def visit_create_materialized_view(self, stmt) -> list[str]:
        line = f"CREATE MATERIALIZED VIEW {format_name(stmt.name)}"
        if stmt.columns is not None:
            line += f" ({', '.join(map(format_name, stmt.columns))})"
        return [f"{line} AS", *format_select(stmt.query)]

    def visit_refresh_materialized_view(self, stmt) -> list[str]:
        return [f"REFRESH MATERIALIZED VIEW {format_name(stmt.name)}"]

    def visit_drop_materialized_view(self, stmt) -> list[str]:
        if_exists_ = "IF EXISTS " if stmt.if_exists else ""
        return [f"DROP MATERIALIZED VIEW {if_exists_}{format_name(stmt.name)}"]


class _OperatorWriter:
    def __init__(
        self,
        level: int,
        left: Callable[[ast.Expression], str],
        right: Callable[[ast.Expression], str],
    ) -> None:
        self.level = level
        self.left = left
        self.right = right

    def visit(self, op: ast.Operator) -> str:
        visit = getattr(self, "visit_" + _snake(type(op).__name__), None)
        if visit is None:
            return str(op)
        return visit(op)

    def operand(self, expr: ast.Expression) -> str:
        return group(expr, precedence(expr) < self.level)

    def visit_and(self, op: Op) -> str:
        return f"{self.left(op.lhs)} AND {self.right(op.rhs)}"

    def visit_or(self, op: Op) -> str:
        return f"{self.left(op.lhs)} OR {self.right(op.rhs)}"

    def visit_not(self, op: Op) -> str:
        return f"NOT {self.operand(op.expr)}"

    def visit_equal(self, op: Op) -> str:
        return f"{self.left(op.lhs)} = {self.right(op.rhs)}"

    def visit_not_equal(self, op: Op) -> str:
        return f"{self.left(op.lhs)} != {self.right(op.rhs)}"

    def visit_greater_than(self, op: Op) -> str:
        return f"{self.left(op.lhs)} > {self.right(op.rhs)}"

    def visit_greater_than_or_equal(self, op: Op) -> str:
        return f"{self.left(op.lhs)} >= {self.right(op.rhs)}"

    def visit_less_than(self, op: Op) -> str:
        return f"{self.left(op.lhs)} < {self.right(op.rhs)}"

    def visit_less_than_or_equal(self, op: Op) -> str:
        return f"{self.left(op.lhs)} <= {self.right(op.rhs)}"

    def visit_like(self, op: Op) -> str:
        return f"{self.left(op.lhs)} LIKE {self.right(op.rhs)}"

    def visit_is(self, op: Op) -> str:
        return f"{self.operand(op.expr)} IS {format_is(op.literal)}"

    def visit_is_not(self, op: Op) -> str:
        return f"{self.operand(op.expr)} IS NOT {format_is(op.literal)}"

    def visit_add(self, op: Op) -> str:
        return f"{self.left(op.lhs)} + {self.right(op.rhs)}"

    def visit_subtract(self, op: Op) -> str:
        return f"{self.left(op.lhs)} - {self.right(op.rhs)}"

    def visit_multiply(self, op: Op) -> str:
        return f"{self.left(op.lhs)} * {self.right(op.rhs)}"

    def visit_divide(self, op: Op) -> str:
        return f"{self.left(op.lhs)} / {self.right(op.rhs)}"

    def visit_remainder(self, op: Op) -> str:
        return f"{self.left(op.lhs)} % {self.right(op.rhs)}"

    def visit_exponentiate(self, op: Op) -> str:
        # ^ is right-associative.
        lhs_group = group(op.lhs, precedence(op.lhs) <= self.level)
        rhs_group = group(op.rhs, precedence(op.rhs) < self.level)
        return f"{lhs_group} ^ {rhs_group}"

    def visit_factorial(self, op: Op) -> str:
        return f"{self.operand(op.expr)}!"

    def visit_identity(self, op: Op) -> str:
        return f"+{self.operand(op.expr)}"

    def visit_negate(self, op: Op) -> str:
        return f"-{self.operand(op.expr)}"
