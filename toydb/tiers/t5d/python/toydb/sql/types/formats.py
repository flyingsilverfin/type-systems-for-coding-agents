"""Value formats used by the SQL extensions: values as JSON, as SQL literals
and as CSV fields, and values read back from text.

These are the shared definitions of the JSON output, statement digest, and
export/import extensions.
"""

import math
import re

from collections.abc import Callable

from toydb.encoding.json import JSON
from toydb.sql.types.expression import Expression
from toydb.sql.types.value import I64_MAX, I64_MIN, DataType, Value

V = Value

_INTEGER = re.compile(r"-?[0-9]+")
"""An optionally negative decimal integer, ASCII digits only."""

_FLOAT = re.compile(r"-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?")
"""An optionally negative decimal number with optional fraction and exponent."""


def to_json(value: Value) -> JSON:
    """Encodes a value as JSON. Values without a native JSON form (NaN and
    infinite floats) use the typed form {"type":<datatype>,"value":<display>}."""
    encode = _JSON_ENCODERS.get(type(value), typed_json)
    return encode(value)


def _float_json(value: Value) -> JSON:
    f = value.try_into_f64()
    return f if math.isfinite(f) else typed_json(value)


_JSON_ENCODERS: dict[type[Value], Callable[[Value], JSON]] = {
    V.Null: lambda value: None,
    V.Boolean: lambda value: value.try_into_bool(),
    V.Integer: lambda value: value.try_into_i64(),
    V.Float: _float_json,
    V.String: lambda value: value.try_into_string(),
}


def typed_json(value: Value) -> dict[str, JSON]:
    """Returns the typed JSON form of a non-NULL value."""
    return {"type": str(value.datatype()), "value": str(value)}


def to_sql_literal(value: Value) -> str:
    """Formats a value as a SQL literal, i.e. SQL text that evaluates to
    exactly this value."""
    if isinstance(value, V.Integer) and value.value == I64_MIN:
        # The smallest integer has no literal, since -9223372036854775808 is
        # parsed as the negation of an out-of-range integer.
        return f"-{I64_MAX} - 1"
    elif isinstance(value, V.Float) and math.isnan(value.value):
        return "NAN"
    elif isinstance(value, V.Float) and math.isinf(value.value):
        return "INFINITY" if value.value > 0 else "-INFINITY"
    elif isinstance(value, V.String):
        return "'{}'".format(value.value.replace("'", "''"))
    else:
        # NULL, booleans, integers and finite floats: their plan display as
        # constants.
        return str(Expression.Constant(value))


def to_csv_field(value: Value) -> str | None:
    """Formats a value as a CSV field: None (an unquoted empty field) for
    NULL, the string itself for strings, otherwise the value as displayed in
    query results."""
    match value:
        case Value.Null():
            return None
        case Value.String(s):
            return s
        case _:
            return str(value)


def from_text(text: str, datatype: DataType) -> Value:
    """Parses a value of the given data type from text, as written by
    EXPORT, or raises ValueError if the text is not a valid value. Text is
    never trimmed.

    * BOOLEAN: true or false in any case.
    * INTEGER: an optional -, then digits.
    * FLOAT: NaN, inf, -inf, or an optional -, digits, an optional fraction,
      and an optional exponent.
    * STRING: any text.
    """
    parse = _TEXT_PARSERS.get(str(datatype))
    value = parse(text) if parse is not None else None
    if value is not None:
        return value
    raise ValueError(f"invalid {datatype} value {text!r}")


def _parse_bool(text: str) -> Value | None:
    match text.lower():
        case "true":
            return V.Boolean(True)
        case "false":
            return V.Boolean(False)
    return None


def _parse_int(text: str) -> Value | None:
    if _INTEGER.fullmatch(text):
        integer = int(text)
        if I64_MIN <= integer <= I64_MAX:
            return V.Integer(integer)
    return None


def _parse_float(text: str) -> Value | None:
    if text in ("NaN", "inf", "-inf") or _FLOAT.fullmatch(text):
        return V.Float(float(text))
    return None


def _parse_str(text: str) -> Value | None:
    return V.String(text)


_TEXT_PARSERS: dict[str, Callable[[str], Value | None]] = {
    "BOOLEAN": _parse_bool,
    "INTEGER": _parse_int,
    "FLOAT": _parse_float,
    "STRING": _parse_str,
}
