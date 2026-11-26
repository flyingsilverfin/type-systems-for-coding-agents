"""PostgreSQL types of toydb values, and their text and binary formats.

| toydb data type | PostgreSQL type | OID | size |
|---|---|---|---|
| BOOLEAN | `bool` | 16 | 1 |
| INTEGER | `int8` | 20 | 8 |
| FLOAT | `float8` | 701 | 8 |
| STRING | `text` | 25 | -1 |
| every data type added later, and an unknown type | `text` | 25 | -1 |

A value is sent in its own type's format: BOOLEAN as `t`/`f` (binary: one
byte), INTEGER in decimal (binary: 8 bytes), FLOAT as displayed in query
results except `NaN`, `Infinity`, `-Infinity` (binary: 8 bytes IEEE 754),
STRING as itself (binary: UTF-8), a value of every data type added later as
displayed in query results (binary: the UTF-8 of that text).

Parameter OIDs map to data types: 16 BOOLEAN; 20, 21, 23 INTEGER; 700, 701
FLOAT; 25, 1043 STRING; other OIDs are not supported. Parameter values are
read by their declared OID: `t`, `true`, `f`, `false` in any case; integers
with an optional sign within the range of the type; floats as IMPORT reads
them, or `NaN`, `Infinity`, `-Infinity`, `inf`, `-inf` in any case; text as
itself. Binary parameters have the sizes of their types.
"""

import math
import re
import struct
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from toydb.error import panic
from toydb.pgwire.message import PgError
from toydb.sql.types import DataType, Value
from toydb.sql.types.formats import from_text

_INTEGER = re.compile(r"[+-]?[0-9]+")
"""An integer with an optional sign, ASCII digits only."""


@dataclass(frozen=True)
class PgType:
    """A PostgreSQL type."""

    name: str
    oid: int
    size: int
    """The size in bytes, -1 for a variable size."""


BOOL = PgType("bool", 16, 1)
INT2 = PgType("int2", 21, 2)
INT4 = PgType("int4", 23, 4)
INT8 = PgType("int8", 20, 8)
FLOAT4 = PgType("float4", 700, 4)
FLOAT8 = PgType("float8", 701, 8)
TEXT = PgType("text", 25, -1)
VARCHAR = PgType("varchar", 1043, -1)

TYPES: dict[int, PgType] = {
    pgtype.oid: pgtype for pgtype in (BOOL, INT2, INT4, INT8, FLOAT4, FLOAT8, TEXT, VARCHAR)
}
"""The PostgreSQL types, by OID."""

PARAMETER_TYPES: dict[int, DataType] = {
    BOOL.oid: DataType.Boolean,
    INT2.oid: DataType.Integer,
    INT4.oid: DataType.Integer,
    INT8.oid: DataType.Integer,
    FLOAT4.oid: DataType.Float,
    FLOAT8.oid: DataType.Float,
    TEXT.oid: DataType.String,
    VARCHAR.oid: DataType.String,
}
"""The data types of the parameter OIDs."""

_FLOAT_WORDS: dict[str, float] = {
    "nan": math.nan,
    "infinity": math.inf,
    "-infinity": -math.inf,
    "inf": math.inf,
    "-inf": -math.inf,
}
"""The float words of parameter values, in lower case."""


_SEND_TYPES: dict[str, PgType] = {
    "boolean": BOOL,
    "integer": INT8,
    "float": FLOAT8,
}


def pg_type(datatype: DataType | None) -> PgType:
    """Returns the PostgreSQL type that a data type is sent as, text for an
    unknown type."""
    if datatype is None:
        return TEXT
    return _SEND_TYPES.get(datatype.name.lower(), TEXT)


def encode(value: Value, format: int) -> bytes | None:
    """Encodes a value in the given format, None for NULL."""
    match value:
        case Value.Null():
            return None
        case _ if format == 1:
            return encode_binary(value)
        case _:
            return encode_text(value).encode()


def encode_text(value: Value) -> str:
    """Encodes a value in the text format."""
    if isinstance(value, Value.Boolean):
        return "t" if value.value else "f"
    elif isinstance(value, Value.Integer):
        return str(value.value)
    elif isinstance(value, Value.Float) and math.isnan(value.value):
        return "NaN"
    elif isinstance(value, Value.Float) and math.isinf(value.value):
        return "Infinity" if value.value > 0 else "-Infinity"
    elif isinstance(value, Value.String):
        return value.value
    return str(value)


def _bin_bool(v) -> bytes:
    return bytes([v.value])


def _bin_int(v) -> bytes:
    return struct.pack(">q", v.value)


def _bin_float(v) -> bytes:
    return struct.pack(">d", v.value)


def _bin_str(v) -> bytes:
    return v.value.encode()


def encode_binary(value: Value) -> bytes:
    """Encodes a value in the binary format."""
    enc = _BIN_ENCODERS.get(type(value).__name__.lower())
    if enc is None:
        return encode_text(value).encode()
    return enc(value)


def parameter_type(oid: int) -> DataType:
    """Returns the data type of a parameter OID, or an error if it isn't
    supported."""
    if (datatype := PARAMETER_TYPES.get(oid)) is None:
        raise PgError("0A000", f"unsupported parameter type {oid}")
    return datatype


def decode_parameter(oid: int, format: int, data: bytes | None, index: int) -> Value:
    """Decodes a parameter value of the given OID and format."""
    parameter_type(oid)
    pgtype = TYPES[oid]
    if data is None:
        return Value.Null()
    match format:
        case 0:
            try:
                text = data.decode()
            except UnicodeDecodeError:
                raise invalid_encoding() from None
            return decode_text(pgtype, text)
        case 1:
            return decode_binary(pgtype, data, index)
        case _:
            raise unsupported_format(format)


def _txt_bool(pgtype: PgType, text: str) -> Value | None:
    if text.lower() in ("t", "true"):
        return Value.Boolean(True)
    if text.lower() in ("f", "false"):
        return Value.Boolean(False)
    return None


def _txt_int(pgtype: PgType, text: str) -> Value | None:
    if not _INTEGER.fullmatch(text):
        return None
    integer = int(text)
    bound = 1 << (8 * pgtype.size - 1)
    if not -bound <= integer < bound:
        raise PgError("22003", f'value "{text}" is out of range for type {pgtype.name}')
    return Value.Integer(integer)


def _txt_float(pgtype: PgType, text: str) -> Value | None:
    if (word := _FLOAT_WORDS.get(text.lower())) is not None:
        return Value.Float(word)
    try:
        return from_text(text, DataType.Float)
    except ValueError:
        return None


def _txt_str(pgtype: PgType, text: str) -> Value | None:
    return Value.String(text)


def decode_text(pgtype: PgType, text: str) -> Value:
    """Decodes a value of a parameter type from the text format."""
    ty = PARAMETER_TYPES[pgtype.oid]
    if (dec := _TXT_DECODERS.get(ty.name.lower())) is None:
        panic(f"unexpected parameter datatype {ty}")
    if (value := dec(pgtype, text)) is not None:
        return value
    raise PgError("22P02", f'invalid input syntax for type {pgtype.name}: "{text}"')


def _bin_to_bool(pgtype: PgType, data: bytes, index: int) -> Value:
    if data[0] > 1:
        raise invalid_binary(index)
    return Value.Boolean(data[0] == 1)


def _bin_to_int(pgtype: PgType, data: bytes, index: int) -> Value:
    return Value.Integer(int.from_bytes(data, "big", signed=True))


def _bin_to_float(pgtype: PgType, data: bytes, index: int) -> Value:
    return Value.Float(struct.unpack(">f" if pgtype.size == 4 else ">d", data)[0])


def _bin_to_str(pgtype: PgType, data: bytes, index: int) -> Value:
    try:
        return Value.String(data.decode())
    except UnicodeDecodeError:
        raise invalid_binary(index) from None


def decode_binary(pgtype: PgType, data: bytes, index: int) -> Value:
    """Decodes a value of a parameter type from the binary format."""
    if pgtype.size != -1 and len(data) != pgtype.size:
        raise invalid_binary(index)
    ty = PARAMETER_TYPES[pgtype.oid]
    dec = _BIN_DECODERS.get(ty.name.lower())
    if dec is None:
        panic(f"unexpected parameter datatype {ty}")
    return dec(pgtype, data, index)


def invalid_binary(index: int) -> PgError:
    """Returns the error for invalid binary data of the parameter with the
    given number."""
    return PgError("22P03", f"incorrect binary data format in bind parameter {index}")


def check_format(code: int) -> None:
    """Checks that a format code is 0 (text) or 1 (binary)."""
    if code not in (0, 1):
        raise unsupported_format(code)


def unsupported_format(code: int) -> PgError:
    """Returns the error for an unsupported format code."""
    return PgError("22023", f"unsupported format code: {code}")


def invalid_encoding() -> PgError:
    """Returns the error for text that isn't UTF-8."""
    return PgError("22021", "invalid byte sequence for encoding UTF8")


_BIN_ENCODERS: dict[str, Callable[[Any], bytes]] = {
    "boolean": _bin_bool,
    "integer": _bin_int,
    "float": _bin_float,
    "string": _bin_str,
}

_TXT_DECODERS: dict[str, Callable[[PgType, str], Value | None]] = {
    "boolean": _txt_bool,
    "integer": _txt_int,
    "float": _txt_float,
    "string": _txt_str,
}

_BIN_DECODERS: dict[str, Callable[[PgType, bytes, int], Value]] = {
    "boolean": _bin_to_bool,
    "integer": _bin_to_int,
    "float": _bin_to_float,
    "string": _bin_to_str,
}
