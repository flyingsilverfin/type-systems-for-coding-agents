"""Computes aggregates.

Mirrors `src/sql/execution/aggregator.rs`.
"""

from abc import ABC
from dataclasses import dataclass
from typing import ClassVar

from toydb.error import panic
from toydb.iter import IntoIter, Map
from toydb.sql.planner import Aggregate
from toydb.sql.types import Expression, Row, Rows, Value
from toydb.storage.btree import BTreeMap


@dataclass(frozen=True)
class Bucket:
    """A GROUP BY bucket, i.e. the values of the GROUP BY expressions. Buckets
    are ordered lexicographically by `Value.cmp`, like a Rust `Vec<Value>`."""

    values: tuple[Value, ...]

    def __lt__(self, other: "Bucket") -> bool:
        for a, b in zip(self.values, other.values):
            if (ordering := a.cmp(b)) != 0:
                return ordering < 0
        return len(self.values) < len(other.values)


class Aggregator:
    """Computes bucketed aggregates for input rows. For example, this query
    would compute COUNT and SUM aggregates bucketed by category and brand:

    SELECT COUNT(*), SUM(price) FROM products GROUP BY category, brand
    """

    def __init__(self, group_by: list[Expression], aggregates: list[Aggregate]) -> None:
        """Creates a new aggregator for the given GROUP BY buckets and
        aggregates."""
        self.group_by = group_by
        """GROUP BY expressions."""
        self.aggregates = aggregates
        """Aggregates to compute."""
        self.buckets: BTreeMap[Bucket, list[Accumulator]] = BTreeMap()
        """Accumulators indexed by group_by bucket."""

    def add(self, row: Row) -> None:
        """Adds a row to the aggregator."""
        # Compute the bucket values.
        bucket = Bucket(tuple(expr.evaluate(row) for expr in self.group_by))

        # Look up the bucket accumulators, or create a new bucket.
        accumulators = self.buckets.get(bucket)
        if accumulators is None:
            accumulators = [Accumulator.new(aggregate) for aggregate in self.aggregates]
            self.buckets.insert(bucket, accumulators)

        # Accumulate the evaluated values.
        for i, aggregate in enumerate(self.aggregates):
            accumulators[i] = accumulators[i].add(aggregate.expr().evaluate(row))

    def add_rows(self, rows: Rows) -> None:
        """Adds rows to the aggregator."""
        for row in rows:
            self.add(row)

    def into_rows(self) -> Rows:
        """Returns a row iterator over the aggregate result."""
        # If there were no rows and no group_by expressions, return a row of
        # empty accumulators (e.g. SELECT COUNT(*) FROM t WHERE FALSE).
        if self.buckets.is_empty() and not self.group_by:
            result = [Accumulator.new(aggregate).value() for aggregate in self.aggregates]
            return IntoIter([result])

        # Emit the group_by and aggregate values for each bucket.
        def emit(item: tuple[Bucket, list[Accumulator]]) -> Row:
            bucket, accumulators = item
            return [*bucket.values, *(acc.value() for acc in accumulators)]

        return Map(IntoIter(list(self.buckets)), emit)


class Accumulator(ABC):
    """Accumulates aggregate values. Accumulators are immutable: `add` returns
    the updated accumulator."""

    Average: ClassVar[type["Average"]]
    Count: ClassVar[type["Count"]]
    Max: ClassVar[type["Max"]]
    Min: ClassVar[type["Min"]]
    Sum: ClassVar[type["Sum"]]

    @staticmethod
    def new(aggregate: Aggregate) -> "Accumulator":
        """Creates a new accumulator from an aggregate kind."""
        make = _ACCUMULATOR_FOR.get(type(aggregate))
        return make() if make is not None else None

    def add(self, value: Value) -> "Accumulator":
        """Adds a value to the accumulator."""
        # Aggregates ignore NULL values.
        if value == Value.Null():
            return self
        if isinstance(self, Average):
            return Average(self.count + 1, self.sum.checked_add(value))
        if isinstance(self, Count):
            return Count(self.count + 1)
        if isinstance(self, Max):
            current = self.value_
            if current is None or value > current:
                return Max(value)
            return self
        if isinstance(self, Min):
            current = self.value_
            if current is None or value < current:
                return Min(value)
            return self
        if isinstance(self, Sum):
            if self.value_ is None:
                return Sum(Value.Integer(0).checked_add(value))
            return Sum(self.value_.checked_add(value))
        return self

    def value(self) -> Value:
        """Returns the aggregate value."""
        if isinstance(self, Average):
            if self.count == 0:
                return Value.Null()
            return self.sum.checked_div(Value.Integer(self.count))
        elif isinstance(self, Count):
            return Value.Integer(self.count)
        elif isinstance(self, _MAX_MIN_SUM):
            if self.value_ is None:
                return Value.Null()
            return self.value_
        else:
            panic(f"unknown accumulator {self!r}")


@dataclass(frozen=True)
class Average(Accumulator):
    count: int
    sum: Value


@dataclass(frozen=True)
class Count(Accumulator):
    count: int


@dataclass(frozen=True)
class Max(Accumulator):
    value_: Value | None


@dataclass(frozen=True)
class Min(Accumulator):
    value_: Value | None


@dataclass(frozen=True)
class Sum(Accumulator):
    value_: Value | None


Accumulator.Average = Average
Accumulator.Count = Count
Accumulator.Max = Max
Accumulator.Min = Min
Accumulator.Sum = Sum

_MAX_MIN_SUM = (Max, Min, Sum)

_ACCUMULATOR_FOR = {
    Aggregate.Average: lambda: Average(count=0, sum=Value.Integer(0)),
    Aggregate.Count: lambda: Count(0),
    Aggregate.Max: lambda: Max(None),
    Aggregate.Min: lambda: Min(None),
    Aggregate.Sum: lambda: Sum(None),
}
