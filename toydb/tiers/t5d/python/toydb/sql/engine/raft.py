"""A Raft-based SQL engine.

Mirrors `src/sql/engine/raft.rs`.
"""

import queue
import re
from abc import ABC
from dataclasses import dataclass
from typing import Any, Callable, ClassVar, Generic, Protocol, TypeVar

from toydb import encoding, raft, storage
from toydb.encoding import bincode, serde
from toydb.encoding.serde import Deserializer, Serializer
from toydb.error import Error, assert_eq, errdata, panic
from toydb.fmt import debug
from toydb.iter import IntoIter
from toydb.sql.engine import engine as sql_engine
from toydb.sql.engine.changes import Change
from toydb.sql.engine.local import Local
from toydb.sql.types import Expression, Row, Rows, Table, Value
from toydb.sql.types.check import CHECKS, Check
from toydb.sql.types.matview import MaterializedView
from toydb.sql.types.policy import POLICIES, Policy
from toydb.sql.types.statistics import TableStatistics
from toydb.sql.types.user import MEMBERSHIP, PRIVILEGES, Grant, Membership, Privilege, User
from toydb.sql.types.view import View
from toydb.storage import mvcc
from toydb.storage.btree import BTreeMap, BTreeSet

E = TypeVar("E", bound=storage.Engine)
V = TypeVar("V")

type ResponseSender = queue.Queue[raft.Response | Error]
"""Sends a Raft response or error back to the requester (a
`Sender<Result<raft::Response>>` in Rust)."""


class RequestSender(Protocol):
    """Sends requests to the local Raft node, along with a response channel (a
    `Sender<(raft::Request, Sender<Result<raft::Response>>)>` in Rust). This is
    typically a `queue.Queue`, possibly shared with other message types."""

    def put(self, item: tuple[raft.Request, ResponseSender], /) -> None:
        """Sends a request and its response channel."""
        ...


class _Rows:
    """The encoding of updated rows, a `BTreeMap<Value, Row>`."""

    def serialize(self, value: BTreeMap[Value, Row], serializer: Serializer, /) -> None:
        serializer.serialize_map(len(value))
        for id, row in value:
            id.serialize(serializer)
            ROWS.inner.serialize(row, serializer)

    def deserialize(self, deserializer: Deserializer, /) -> BTreeMap[Value, Row]:
        # Key the decoded map by position: `Value` hashing and equality differ
        # from its ordering, which is what the BTreeMap uses.
        ids: list[Value] = []

        def key() -> int:
            ids.append(Value.deserialize(deserializer))
            return len(ids) - 1

        rows: BTreeMap[Value, Row] = BTreeMap()
        decoded = deserializer.deserialize_map(key, lambda: ROWS.inner.deserialize(deserializer))
        for index, row in decoded.items():
            rows.insert(ids[index], row)
        return rows


VALUES: serde.Serde[list[Value]] = serde.Vec(Value)
"""The encoding of a `Vec<Value>` or `[Value]`, e.g. primary keys. This is
also the encoding of a `BTreeSet<Value>`, in sorted order."""

ROWS: serde.Vec[Row] = serde.Vec(serde.Vec(Value))
"""The encoding of a `Vec<Row>`."""

UPDATES: serde.Serde[BTreeMap[Value, Row]] = _Rows()
"""The encoding of a `BTreeMap<Value, Row>`."""

TABLES: serde.Serde[list[Table]] = serde.Vec(Table)
"""The encoding of a `Vec<Table>`."""

VIEWS: serde.Serde[list[View]] = serde.Vec(View)
"""The encoding of a `Vec<View>`."""

CHANGES: serde.Serde[list[Change]] = serde.Vec(Change)
"""The encoding of a `Vec<Change>`."""

USERS: serde.Serde[list[User]] = serde.Vec(User)
"""The encoding of a `Vec<User>`."""

MEMBERSHIPS: serde.Serde[list[Membership]] = serde.Vec(MEMBERSHIP)
"""The encoding of a `Vec<(String, String)>` of memberships."""

GRANTS: serde.Serde[list[Grant]] = serde.Vec(Grant)
"""The encoding of a `Vec<Grant>`."""

MATVIEWS: serde.Serde[list[MaterializedView]] = serde.Vec(MaterializedView)
"""The encoding of a `Vec<MaterializedView>`."""


class Read(encoding.Value, ABC):
    """A read command, submitted via Raft and executed on the leader. Each
    command corresponds to a SQL engine method and parameters."""

    BeginReadOnly: ClassVar[type["BeginReadOnly"]]
    Status: ClassVar[type["ReadStatus"]]
    Get: ClassVar[type["Get"]]
    LookupIndex: ClassVar[type["LookupIndex"]]
    Scan: ClassVar[type["Scan"]]
    GetTable: ClassVar[type["GetTable"]]
    ListTables: ClassVar[type["ListTables"]]
    GetStatistics: ClassVar[type["GetStatistics"]]
    GetView: ClassVar[type["GetView"]]
    ListViews: ClassVar[type["ListViews"]]
    Changes: ClassVar[type["Changes"]]
    GetUser: ClassVar[type["GetUser"]]
    ListUsers: ClassVar[type["ListUsers"]]
    ListMemberships: ClassVar[type["ListMemberships"]]
    ListGrants: ClassVar[type["ListGrants"]]
    GetOwner: ClassVar[type["GetOwner"]]
    GetChecks: ClassVar[type["GetChecks"]]
    ListPolicies: ClassVar[type["ListPolicies"]]
    GetMatView: ClassVar[type["GetMatView"]]
    GetMatViewRows: ClassVar[type["GetMatViewRows"]]
    ListMatViews: ClassVar[type["ListMatViews"]]

    def serialize(self, serializer: Serializer) -> None:
        put = _READ_PUT.get(type(self).__name__.lower())
        if put is None:
            panic(f"unknown read {self!r}")
        put(self, serializer)

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Read":
        index = deserializer.deserialize_enum()
        if index > 20:
            raise deserializer.invalid_variant(index, 21)
        if index == 1:
            return ReadStatus()
        deserializer.deserialize_struct_variant()
        if index == 0:
            return BeginReadOnly(as_of=serde.Option(serde.U64).deserialize(deserializer))
        if index == 10:
            return Changes(since=deserializer.deserialize_u64())
        txn = mvcc.TransactionState.deserialize(deserializer)
        match index:
            case 2:
                return Get(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    ids=VALUES.deserialize(deserializer),
                )
            case 3:
                return LookupIndex(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    column=deserializer.deserialize_str(),
                    values=VALUES.deserialize(deserializer),
                )
            case 4:
                return Scan(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    filter=serde.Option(Expression).deserialize(deserializer),
                )
            case 5:
                return GetTable(txn=txn, table=deserializer.deserialize_str())
            case 6:
                return ListTables(txn=txn)
            case 7:
                return GetStatistics(txn=txn, table=deserializer.deserialize_str())
            case 8:
                return GetView(txn=txn, view=deserializer.deserialize_str())
            case 9:
                return ListViews(txn=txn)
            case 11:
                return GetUser(txn=txn, user=deserializer.deserialize_str())
            case 12:
                return ListUsers(txn=txn)
            case 13:
                return ListMemberships(txn=txn)
            case 14:
                return ListGrants(txn=txn)
            case 15:
                return GetOwner(txn=txn, object=deserializer.deserialize_str())
            case 16:
                return GetChecks(txn=txn, table=deserializer.deserialize_str())
            case 17:
                return ListPolicies(txn=txn, table=deserializer.deserialize_str())
            case 18:
                return GetMatView(txn=txn, name=deserializer.deserialize_str())
            case 19:
                return GetMatViewRows(txn=txn, name=deserializer.deserialize_str())
            case _:
                return ListMatViews(txn=txn)


@dataclass(frozen=True)
class BeginReadOnly(Read):
    as_of: mvcc.Version | None


@dataclass(frozen=True)
class ReadStatus(Read):
    """This is `Read::Status` in Rust: use it as `Read.Status`, since the bare
    name clashes with the `Status` struct."""

    def fmt_debug(self, pretty: bool = False) -> str:
        return "Status"


@dataclass(frozen=True)
class Get(Read):
    txn: mvcc.TransactionState
    table: str
    ids: list[Value]


@dataclass(frozen=True)
class LookupIndex(Read):
    txn: mvcc.TransactionState
    table: str
    column: str
    values: list[Value]


@dataclass(frozen=True)
class Scan(Read):
    txn: mvcc.TransactionState
    table: str
    filter: Expression | None


@dataclass(frozen=True)
class GetTable(Read):
    txn: mvcc.TransactionState
    table: str


@dataclass(frozen=True)
class ListTables(Read):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class GetStatistics(Read):
    txn: mvcc.TransactionState
    table: str


@dataclass(frozen=True)
class GetView(Read):
    txn: mvcc.TransactionState
    view: str


@dataclass(frozen=True)
class ListViews(Read):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class Changes(Read):
    since: mvcc.Version


@dataclass(frozen=True)
class GetUser(Read):
    txn: mvcc.TransactionState
    user: str


@dataclass(frozen=True)
class ListUsers(Read):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class ListMemberships(Read):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class ListGrants(Read):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class GetOwner(Read):
    txn: mvcc.TransactionState
    object: str


@dataclass(frozen=True)
class GetChecks(Read):
    txn: mvcc.TransactionState
    table: str


@dataclass(frozen=True)
class ListPolicies(Read):
    txn: mvcc.TransactionState
    table: str


@dataclass(frozen=True)
class GetMatView(Read):
    txn: mvcc.TransactionState
    name: str


@dataclass(frozen=True)
class GetMatViewRows(Read):
    txn: mvcc.TransactionState
    name: str


@dataclass(frozen=True)
class ListMatViews(Read):
    txn: mvcc.TransactionState


Read.BeginReadOnly = BeginReadOnly
Read.Status = ReadStatus
Read.Get = Get
Read.LookupIndex = LookupIndex
Read.Scan = Scan
Read.GetTable = GetTable
Read.ListTables = ListTables
Read.GetStatistics = GetStatistics
Read.GetView = GetView
Read.ListViews = ListViews
Read.Changes = Changes
Read.GetUser = GetUser
Read.ListUsers = ListUsers
Read.ListMemberships = ListMemberships
Read.ListGrants = ListGrants
Read.GetOwner = GetOwner
Read.GetChecks = GetChecks
Read.ListPolicies = ListPolicies
Read.GetMatView = GetMatView
Read.GetMatViewRows = GetMatViewRows
Read.ListMatViews = ListMatViews


class Write(encoding.Value, ABC):
    """A write command, submitted via Raft and executed on all nodes. Each
    command corresponds to a SQL engine method and parameters."""

    Begin: ClassVar[type["Begin"]]
    Commit: ClassVar[type["Commit"]]
    Rollback: ClassVar[type["Rollback"]]
    Delete: ClassVar[type["Delete"]]
    Insert: ClassVar[type["Insert"]]
    Update: ClassVar[type["Update"]]
    CreateTable: ClassVar[type["CreateTable"]]
    DropTable: ClassVar[type["DropTable"]]
    SetStatistics: ClassVar[type["SetStatistics"]]
    CreateView: ClassVar[type["CreateView"]]
    DropView: ClassVar[type["DropView"]]
    CreateUser: ClassVar[type["CreateUser"]]
    DropUser: ClassVar[type["DropUser"]]
    SetMembership: ClassVar[type["SetMembership"]]
    SetGrant: ClassVar[type["SetGrant"]]
    SetOwner: ClassVar[type["SetOwner"]]
    SetChecks: ClassVar[type["SetChecks"]]
    CreatePolicy: ClassVar[type["CreatePolicy"]]
    DropPolicy: ClassVar[type["DropPolicy"]]
    CreateMatView: ClassVar[type["CreateMatView"]]
    RefreshMatView: ClassVar[type["RefreshMatView"]]
    DropMatView: ClassVar[type["DropMatView"]]

    def serialize(self, serializer: Serializer) -> None:
        put = _WRITE_PUT.get(type(self).__name__.lower())
        if put is None:
            panic(f"unknown write {self!r}")
        put(self, serializer)

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Write":
        index = deserializer.deserialize_enum()
        if index > 21:
            raise deserializer.invalid_variant(index, 22)
        if index == 0:
            return Begin()
        if index > 2:
            deserializer.deserialize_struct_variant()
        txn = mvcc.TransactionState.deserialize(deserializer)
        match index:
            case 1:
                return Commit(txn)
            case 2:
                return Rollback(txn)
            case 3:
                return Delete(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    ids=VALUES.deserialize(deserializer),
                )
            case 4:
                return Insert(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    rows=ROWS.deserialize(deserializer),
                )
            case 5:
                return Update(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    rows=UPDATES.deserialize(deserializer),
                )
            case 6:
                return CreateTable(txn=txn, schema=Table.deserialize(deserializer))
            case 7:
                return DropTable(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    if_exists=deserializer.deserialize_bool(),
                )
            case 8:
                return SetStatistics(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    statistics=TableStatistics.deserialize(deserializer),
                )
            case 9:
                return CreateView(txn=txn, view=View.deserialize(deserializer))
            case 10:
                return DropView(
                    txn=txn,
                    view=deserializer.deserialize_str(),
                    if_exists=deserializer.deserialize_bool(),
                )
            case 11:
                return CreateUser(txn=txn, user=User.deserialize(deserializer))
            case 12:
                return DropUser(txn=txn, user=deserializer.deserialize_str())
            case 13:
                return SetMembership(
                    txn=txn,
                    member=deserializer.deserialize_str(),
                    user=deserializer.deserialize_str(),
                    is_member=deserializer.deserialize_bool(),
                )
            case 14:
                return SetGrant(
                    txn=txn,
                    object=deserializer.deserialize_str(),
                    grantee=deserializer.deserialize_str(),
                    privileges=PRIVILEGES.deserialize(deserializer),
                )
            case 15:
                return SetOwner(
                    txn=txn,
                    object=deserializer.deserialize_str(),
                    owner=deserializer.deserialize_str(),
                )
            case 16:
                return SetChecks(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    checks=CHECKS.deserialize(deserializer),
                )
            case 17:
                return CreatePolicy(txn=txn, policy=Policy.deserialize(deserializer))
            case 18:
                return DropPolicy(
                    txn=txn,
                    table=deserializer.deserialize_str(),
                    name=deserializer.deserialize_str(),
                )
            case 19:
                return CreateMatView(
                    txn=txn,
                    matview=MaterializedView.deserialize(deserializer),
                    rows=ROWS.deserialize(deserializer),
                )
            case 20:
                return RefreshMatView(
                    txn=txn,
                    name=deserializer.deserialize_str(),
                    rows=ROWS.deserialize(deserializer),
                )
            case _:
                return DropMatView(txn=txn, name=deserializer.deserialize_str())


@dataclass(frozen=True)
class Begin(Write):
    pass


@dataclass(frozen=True)
class Commit(Write):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class Rollback(Write):
    txn: mvcc.TransactionState


@dataclass(frozen=True)
class Delete(Write):
    txn: mvcc.TransactionState
    table: str
    ids: list[Value]


@dataclass(frozen=True)
class Insert(Write):
    txn: mvcc.TransactionState
    table: str
    rows: list[Row]


@dataclass(frozen=True)
class Update(Write):
    txn: mvcc.TransactionState
    table: str
    rows: BTreeMap[Value, Row]


@dataclass(frozen=True)
class CreateTable(Write):
    txn: mvcc.TransactionState
    schema: Table


@dataclass(frozen=True)
class DropTable(Write):
    txn: mvcc.TransactionState
    table: str
    if_exists: bool


@dataclass(frozen=True)
class SetStatistics(Write):
    txn: mvcc.TransactionState
    table: str
    statistics: TableStatistics


@dataclass(frozen=True)
class CreateView(Write):
    txn: mvcc.TransactionState
    view: View


@dataclass(frozen=True)
class DropView(Write):
    txn: mvcc.TransactionState
    view: str
    if_exists: bool


@dataclass(frozen=True)
class CreateUser(Write):
    txn: mvcc.TransactionState
    user: User


@dataclass(frozen=True)
class DropUser(Write):
    txn: mvcc.TransactionState
    user: str


@dataclass(frozen=True)
class SetMembership(Write):
    txn: mvcc.TransactionState
    member: str
    user: str
    is_member: bool


@dataclass(frozen=True)
class SetGrant(Write):
    txn: mvcc.TransactionState
    object: str
    grantee: str
    privileges: list[Privilege]


@dataclass(frozen=True)
class SetOwner(Write):
    txn: mvcc.TransactionState
    object: str
    owner: str


@dataclass(frozen=True)
class SetChecks(Write):
    txn: mvcc.TransactionState
    table: str
    checks: list[Check]


@dataclass(frozen=True)
class CreatePolicy(Write):
    txn: mvcc.TransactionState
    policy: Policy


@dataclass(frozen=True)
class DropPolicy(Write):
    txn: mvcc.TransactionState
    table: str
    name: str


@dataclass(frozen=True)
class CreateMatView(Write):
    txn: mvcc.TransactionState
    matview: MaterializedView
    rows: list[Row]


@dataclass(frozen=True)
class RefreshMatView(Write):
    txn: mvcc.TransactionState
    name: str
    rows: list[Row]


@dataclass(frozen=True)
class DropMatView(Write):
    txn: mvcc.TransactionState
    name: str


Write.Begin = Begin
Write.Commit = Commit
Write.Rollback = Rollback
Write.Delete = Delete
Write.Insert = Insert
Write.Update = Update
Write.CreateTable = CreateTable
Write.DropTable = DropTable
Write.SetStatistics = SetStatistics
Write.CreateView = CreateView
Write.DropView = DropView
Write.CreateUser = CreateUser
Write.DropUser = DropUser
Write.SetMembership = SetMembership
Write.SetGrant = SetGrant
Write.SetOwner = SetOwner
Write.SetChecks = SetChecks
Write.CreatePolicy = CreatePolicy
Write.DropPolicy = DropPolicy
Write.CreateMatView = CreateMatView
Write.RefreshMatView = RefreshMatView
Write.DropMatView = DropMatView


@dataclass
class Status:
    """Raft SQL engine status."""

    raft: raft.Status
    mvcc: mvcc.Status

    def serialize(self, serializer: Serializer) -> None:
        serializer.serialize_struct()
        self.raft.serialize(serializer)
        self.mvcc.serialize(serializer)

    @classmethod
    def deserialize(cls, deserializer: Deserializer) -> "Status":
        deserializer.deserialize_struct()
        return cls(
            raft=raft.Status.deserialize(deserializer),
            mvcc=mvcc.Status.deserialize(deserializer),
        )


class Raft(sql_engine.Engine["Transaction"]):
    """A Raft-based SQL engine. This dispatches to the `Local` engine for local
    storage and processing on each node, but sends read and write commands
    through Raft for distributed consensus.

    The `Raft` engine itself is simply a Raft client which sends `raft.Request`
    to the local Raft node for processing. These requests are applied to the
    Raft SQL engine's `State` state machine running below Raft on each node,
    which executes the commands on a `Local` SQL engine using a
    `storage.Engine` for local storage.

    For more details on how SQL statements flow through the engine, see the
    `sql` module documentation.
    """

    APPLIED_INDEX_KEY: ClassVar[bytes] = b"applied_index"
    """The unversioned key used to store the applied index. Just uses a string
    for simplicity."""

    def __init__(self, tx: RequestSender) -> None:
        """Creates a new Raft-based SQL engine, with a channel to send requests
        to the local Raft node."""
        super().__init__()
        self.tx = tx
        """Sends requests to the local Raft node, along with a response channel."""

    @staticmethod
    def new_state(engine: E) -> "State[E]":
        """Creates the Raft-managed state machine for the Raft engine. Receives
        commands from the Raft engine and executes them on a `Local` engine."""
        return State(engine)

    def request(self, request: raft.Request) -> raft.Response:
        """Executes a request against the Raft cluster, waiting for the response."""
        response_tx: ResponseSender = queue.Queue(1)
        self.tx.put((request, response_tx))
        response = response_tx.get()
        if isinstance(response, Error):
            raise response
        return response

    def write(self, write: Write, serde: serde.Serde[V]) -> V:
        """Writes through Raft, deserializing the response into the return type."""
        match self.request(raft.Request.Write(write.encode())):
            case raft.Response.Write(response):
                return bincode.deserialize(serde, response)
            case response:
                raise errdata(f"unexpected Raft write response {debug(response)}")

    def read(self, read: Read, serde: serde.Serde[V]) -> V:
        """Reads from Raft, deserializing the response into the return type."""
        match self.request(raft.Request.Read(read.encode())):
            case raft.Response.Read(response):
                return bincode.deserialize(serde, response)
            case response:
                raise errdata(f"unexpected Raft read response {debug(response)}")

    def status(self) -> Status:
        """Raft SQL engine status."""
        response = self.request(raft.Request.Status())
        if not isinstance(response, raft.Response.Status):
            raise errdata(f"unexpected Raft status response {debug(response)}")
        return Status(raft=response.status, mvcc=self.read(Read.Status(), mvcc.Status))

    def begin(self) -> "Transaction":
        return Transaction.begin(self, False, None)

    def begin_read_only(self) -> "Transaction":
        return Transaction.begin(self, True, None)

    def begin_as_of(self, version: mvcc.Version) -> "Transaction":
        return Transaction.begin(self, True, version)

    def changes(self, since: mvcc.Version) -> list[Change]:
        return self.read(Read.Changes(since), CHANGES)


class Transaction(sql_engine.Transaction):
    """A Raft SQL engine transaction.

    This keeps track of the transaction state in memory. An `mvcc.Transaction`
    normally manages this, but since `mvcc.Transaction` runs below Raft, it
    can't maintain this state between individual requests (which could execute
    on different leaders). Instead, it uses `mvcc.Transaction.resume` to
    resume the transaction from the provided transaction state for each request.
    """

    def __init__(self, raft: Raft, state: mvcc.TransactionState) -> None:
        self.raft = raft
        """The Raft SQL engine client, used to communicate with Raft."""
        self._state = state
        """The MVCC transaction state."""

    @classmethod
    def begin(cls, raft: Raft, read_only: bool, as_of: mvcc.Version | None) -> "Transaction":
        """Starts a transaction in the given mode."""
        assert as_of is None or read_only, "can't use as_of without read_only"
        # Read-only transactions don't allocate a new MVCC version, so they
        # don't write anything -- they just grab the current transaction state.
        # Submit them as reads to avoid a replication roundtrip.
        if read_only or as_of is not None:
            state = raft.read(Read.BeginReadOnly(as_of), mvcc.TransactionState)
        else:
            state = raft.write(Write.Begin(), mvcc.TransactionState)
        return cls(raft, state)

    def state(self) -> mvcc.TransactionState:
        return self._state

    def commit(self) -> None:
        if self._state.read_only:
            return  # noop
        self.raft.write(Write.Commit(self._state), serde.Unit)

    def rollback(self) -> None:
        if self._state.read_only:
            return  # noop
        self.raft.write(Write.Rollback(self._state), serde.Unit)

    def delete(self, table: str, ids: list[Value]) -> None:
        self.raft.write(Write.Delete(txn=self._state, table=table, ids=ids), serde.Unit)

    def get(self, table: str, ids: list[Value]) -> list[Row]:
        return self.raft.read(Read.Get(txn=self._state, table=table, ids=ids), ROWS)

    def insert(self, table: str, rows: list[Row]) -> None:
        self.raft.write(Write.Insert(txn=self._state, table=table, rows=rows), serde.Unit)

    def lookup_index(self, table: str, column: str, values: list[Value]) -> BTreeSet[Value]:
        read = Read.LookupIndex(txn=self._state, table=table, column=column, values=values)
        return BTreeSet(self.raft.read(read, VALUES))

    def scan(self, table: str, filter: Expression | None) -> Rows:
        scan = self.raft.read(Read.Scan(txn=self._state, table=table, filter=filter), ROWS)
        return IntoIter(scan)

    def update(self, table: str, rows: BTreeMap[Value, Row]) -> None:
        self.raft.write(Write.Update(txn=self._state, table=table, rows=rows), serde.Unit)

    def create_table(self, table: Table) -> None:
        self.raft.write(Write.CreateTable(txn=self._state, schema=table), serde.Unit)

    def drop_table(self, table: str, if_exists: bool) -> bool:
        write = Write.DropTable(txn=self._state, table=table, if_exists=if_exists)
        return self.raft.write(write, serde.Bool)

    def get_table(self, table: str) -> Table | None:
        return self.raft.read(Read.GetTable(txn=self._state, table=table), serde.Option(Table))

    def list_tables(self) -> list[Table]:
        return self.raft.read(Read.ListTables(txn=self._state), TABLES)

    def get_statistics(self, table: str) -> TableStatistics | None:
        read = Read.GetStatistics(txn=self._state, table=table)
        return self.raft.read(read, serde.Option(TableStatistics))

    def set_statistics(self, table: str, statistics: TableStatistics) -> None:
        write = Write.SetStatistics(txn=self._state, table=table, statistics=statistics)
        self.raft.write(write, serde.Unit)

    def create_view(self, view: View) -> None:
        self.raft.write(Write.CreateView(txn=self._state, view=view), serde.Unit)

    def drop_view(self, view: str, if_exists: bool) -> bool:
        write = Write.DropView(txn=self._state, view=view, if_exists=if_exists)
        return self.raft.write(write, serde.Bool)

    def get_view(self, view: str) -> View | None:
        return self.raft.read(Read.GetView(txn=self._state, view=view), serde.Option(View))

    def list_views(self) -> list[View]:
        return self.raft.read(Read.ListViews(txn=self._state), VIEWS)

    def create_user(self, user: User) -> None:
        self.raft.write(Write.CreateUser(txn=self._state, user=user), serde.Unit)

    def drop_user(self, user: str) -> None:
        self.raft.write(Write.DropUser(txn=self._state, user=user), serde.Unit)

    def get_user(self, user: str) -> User | None:
        return self.raft.read(Read.GetUser(txn=self._state, user=user), serde.Option(User))

    def list_users(self) -> list[User]:
        return self.raft.read(Read.ListUsers(txn=self._state), USERS)

    def set_membership(self, member: str, user: str, is_member: bool) -> None:
        write = Write.SetMembership(txn=self._state, member=member, user=user, is_member=is_member)
        self.raft.write(write, serde.Unit)

    def list_memberships(self) -> list[Membership]:
        return self.raft.read(Read.ListMemberships(txn=self._state), MEMBERSHIPS)

    def set_grant(self, object: str, grantee: str, privileges: list[Privilege]) -> None:
        write = Write.SetGrant(
            txn=self._state, object=object, grantee=grantee, privileges=privileges
        )
        self.raft.write(write, serde.Unit)

    def list_grants(self) -> list[Grant]:
        return self.raft.read(Read.ListGrants(txn=self._state), GRANTS)

    def set_owner(self, object: str, owner: str) -> None:
        write = Write.SetOwner(txn=self._state, object=object, owner=owner)
        self.raft.write(write, serde.Unit)

    def get_owner(self, object: str) -> str:
        return self.raft.read(Read.GetOwner(txn=self._state, object=object), serde.String)

    def set_checks(self, table: str, checks: list[Check]) -> None:
        write = Write.SetChecks(txn=self._state, table=table, checks=checks)
        self.raft.write(write, serde.Unit)

    def get_checks(self, table: str) -> list[Check]:
        return self.raft.read(Read.GetChecks(txn=self._state, table=table), CHECKS)

    def create_policy(self, policy: Policy) -> None:
        self.raft.write(Write.CreatePolicy(txn=self._state, policy=policy), serde.Unit)

    def drop_policy(self, table: str, name: str) -> bool:
        write = Write.DropPolicy(txn=self._state, table=table, name=name)
        return self.raft.write(write, serde.Bool)

    def list_policies(self, table: str) -> list[Policy]:
        read = Read.ListPolicies(txn=self._state, table=table)
        return self.raft.read(read, POLICIES)

    def create_matview(self, matview: MaterializedView, rows: list[Row]) -> None:
        write = Write.CreateMatView(txn=self._state, matview=matview, rows=rows)
        self.raft.write(write, serde.Unit)

    def refresh_matview(self, name: str, rows: list[Row]) -> None:
        write = Write.RefreshMatView(txn=self._state, name=name, rows=rows)
        self.raft.write(write, serde.Unit)

    def drop_matview(self, name: str) -> bool:
        return self.raft.write(Write.DropMatView(txn=self._state, name=name), serde.Bool)

    def get_matview(self, name: str) -> MaterializedView | None:
        read = Read.GetMatView(txn=self._state, name=name)
        return self.raft.read(read, serde.Option(MaterializedView))

    def get_matview_rows(self, name: str) -> list[Row]:
        return self.raft.read(Read.GetMatViewRows(txn=self._state, name=name), ROWS)

    def list_matviews(self) -> list[MaterializedView]:
        return self.raft.read(Read.ListMatViews(txn=self._state), MATVIEWS)


class State(raft.State, Generic[E]):
    """The state machine for the Raft SQL engine. Receives commands via Raft and
    dispatches to a `Local` SQL engine which does the actual work, using a
    `storage.Engine` for storage.

    For simplicity, we don't attempt to stream large requests or responses,
    instead just delivering them as one large chunk. This means that e.g. a full
    table scan will pull the entire table into memory, serialize it, and send it
    across the network as one message, but that's fine for toyDB.
    """

    def __init__(self, engine: E) -> None:
        """Creates a new Raft state maching using the given storage engine for
        local storage."""
        self.local: Local[E] = Local(engine)
        """The local SQL engine, used for actual storage."""
        applied_index = self.local.get_unversioned(Raft.APPLIED_INDEX_KEY)
        self.applied_index: raft.Index = (
            bincode.deserialize(serde.U64, applied_index) if applied_index is not None else 0
        )
        """The last applied index. This tells Raft which command to apply next."""

    def write(self, command: Write) -> bytes:
        """Executes a write command. This is executed on all nodes, but the
        response is returned from the Raft leader.

        The response is encoded using Bincode. The caller will know what
        response type to expect for each command and deserialize into it.
        """
        apply = getattr(self, "_apply_" + _snake(type(command).__name__), None)
        if apply is None:
            panic(f"unknown write {command!r}")
        return apply(command)

    def _apply_begin(self, cmd) -> bytes:
        return self.local.begin().state().encode()

    def _apply_commit(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).commit(), serde.Unit)

    def _apply_rollback(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).rollback(), serde.Unit)

    def _apply_delete(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).delete(cmd.table, cmd.ids), serde.Unit)

    def _apply_insert(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).insert(cmd.table, cmd.rows), serde.Unit)

    def _apply_update(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).update(cmd.table, cmd.rows), serde.Unit)

    def _apply_create_table(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).create_table(cmd.schema), serde.Unit)

    def _apply_drop_table(self, cmd) -> bytes:
        existed = self.local.resume(cmd.txn).drop_table(cmd.table, cmd.if_exists)
        return bincode.serialize(existed, serde.Bool)

    def _apply_set_statistics(self, cmd) -> bytes:
        self.local.resume(cmd.txn).set_statistics(cmd.table, cmd.statistics)
        return bincode.serialize(None, serde.Unit)

    def _apply_create_view(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).create_view(cmd.view), serde.Unit)

    def _apply_drop_view(self, cmd) -> bytes:
        existed = self.local.resume(cmd.txn).drop_view(cmd.view, cmd.if_exists)
        return bincode.serialize(existed, serde.Bool)

    def _apply_create_user(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).create_user(cmd.user), serde.Unit)

    def _apply_drop_user(self, cmd) -> bytes:
        return bincode.serialize(self.local.resume(cmd.txn).drop_user(cmd.user), serde.Unit)

    def _apply_set_membership(self, cmd) -> bytes:
        self.local.resume(cmd.txn).set_membership(cmd.member, cmd.user, cmd.is_member)
        return bincode.serialize(None, serde.Unit)

    def _apply_set_grant(self, cmd) -> bytes:
        self.local.resume(cmd.txn).set_grant(cmd.object, cmd.grantee, cmd.privileges)
        return bincode.serialize(None, serde.Unit)

    def _apply_set_owner(self, cmd) -> bytes:
        self.local.resume(cmd.txn).set_owner(cmd.object, cmd.owner)
        return bincode.serialize(None, serde.Unit)

    def _apply_set_checks(self, cmd) -> bytes:
        self.local.resume(cmd.txn).set_checks(cmd.table, cmd.checks)
        return bincode.serialize(None, serde.Unit)

    def _apply_create_policy(self, cmd) -> bytes:
        self.local.resume(cmd.txn).create_policy(cmd.policy)
        return bincode.serialize(None, serde.Unit)

    def _apply_drop_policy(self, cmd) -> bytes:
        existed = self.local.resume(cmd.txn).drop_policy(cmd.table, cmd.name)
        return bincode.serialize(existed, serde.Bool)

    def _apply_create_mat_view(self, cmd) -> bytes:
        self.local.resume(cmd.txn).create_matview(cmd.matview, cmd.rows)
        return bincode.serialize(None, serde.Unit)

    def _apply_refresh_mat_view(self, cmd) -> bytes:
        self.local.resume(cmd.txn).refresh_matview(cmd.name, cmd.rows)
        return bincode.serialize(None, serde.Unit)

    def _apply_drop_mat_view(self, cmd) -> bytes:
        existed = self.local.resume(cmd.txn).drop_matview(cmd.name)
        return bincode.serialize(existed, serde.Bool)

    def get_applied_index(self) -> raft.Index:
        return self.applied_index

    def apply(self, entry: raft.Entry) -> bytes:
        assert_eq(entry.index, self.applied_index + 1, "entry index not after applied index")

        result: bytes | Error
        if entry.command is not None:
            command = Write.decode(entry.command)
            try:
                result = self.write(command)
            except Error as error:
                # Panic on non-deterministic apply failures, to prevent node
                # state divergence. See `raft.State` docs for details.
                if not error.is_deterministic():
                    panic(f"non-deterministic apply failure: {error}")
                result = error
        else:
            # Raft submits noop commands on leader changes. Ignore them, but
            # record the applied index below.
            result = b""

        # Persist the applied index. We don't have to flush, because it's ok to
        # lose a tail of the state machine writes (e.g. if the machine
        # crashes). Raft will replay the log from the last known applied index.
        self.applied_index = entry.index
        self.local.set_unversioned(
            Raft.APPLIED_INDEX_KEY, bincode.serialize(entry.index, serde.U64)
        )
        if isinstance(result, Error):
            raise result
        return result

    def read(self, command: bytes) -> bytes:
        cmd = Read.decode(command)
        if isinstance(cmd, BeginReadOnly):
            if cmd.as_of is not None:
                txn = self.local.begin_as_of(cmd.as_of)
            else:
                txn = self.local.begin_read_only()
            return txn.state().encode()
        elif isinstance(cmd, ReadStatus):
            return self.local.mvcc.status().encode()

        elif isinstance(cmd, Get):
            return bincode.serialize(self.local.resume(cmd.txn).get(cmd.table, cmd.ids), ROWS)
        elif isinstance(cmd, LookupIndex):
            ids = self.local.resume(cmd.txn).lookup_index(cmd.table, cmd.column, cmd.values)
            return bincode.serialize(list(ids), VALUES)
        elif isinstance(cmd, Scan):
            # For simplicity, buffer the entire scan. See `State` comment.
            rows = list(self.local.resume(cmd.txn).scan(cmd.table, cmd.filter))
            return bincode.serialize(rows, ROWS)

        elif isinstance(cmd, GetTable):
            schema = self.local.resume(cmd.txn).get_table(cmd.table)
            return bincode.serialize(schema, serde.Option(Table))
        elif isinstance(cmd, ListTables):
            return bincode.serialize(self.local.resume(cmd.txn).list_tables(), TABLES)
        elif isinstance(cmd, GetStatistics):
            statistics = self.local.resume(cmd.txn).get_statistics(cmd.table)
            return bincode.serialize(statistics, serde.Option(TableStatistics))
        elif isinstance(cmd, GetView):
            definition = self.local.resume(cmd.txn).get_view(cmd.view)
            return bincode.serialize(definition, serde.Option(View))
        elif isinstance(cmd, ListViews):
            return bincode.serialize(self.local.resume(cmd.txn).list_views(), VIEWS)
        elif isinstance(cmd, Changes):
            return bincode.serialize(self.local.changes(cmd.since), CHANGES)

        elif isinstance(cmd, GetUser):
            found = self.local.resume(cmd.txn).get_user(cmd.user)
            return bincode.serialize(found, serde.Option(User))
        elif isinstance(cmd, ListUsers):
            return bincode.serialize(self.local.resume(cmd.txn).list_users(), USERS)
        elif isinstance(cmd, ListMemberships):
            memberships = self.local.resume(cmd.txn).list_memberships()
            return bincode.serialize(memberships, MEMBERSHIPS)
        elif isinstance(cmd, ListGrants):
            return bincode.serialize(self.local.resume(cmd.txn).list_grants(), GRANTS)
        elif isinstance(cmd, GetOwner):
            owner = self.local.resume(cmd.txn).get_owner(cmd.object)
            return bincode.serialize(owner, serde.String)
        elif isinstance(cmd, GetChecks):
            checks = self.local.resume(cmd.txn).get_checks(cmd.table)
            return bincode.serialize(checks, CHECKS)
        elif isinstance(cmd, ListPolicies):
            policies = self.local.resume(cmd.txn).list_policies(cmd.table)
            return bincode.serialize(policies, POLICIES)

        elif isinstance(cmd, GetMatView):
            matview = self.local.resume(cmd.txn).get_matview(cmd.name)
            return bincode.serialize(matview, serde.Option(MaterializedView))
        elif isinstance(cmd, GetMatViewRows):
            rows = self.local.resume(cmd.txn).get_matview_rows(cmd.name)
            return bincode.serialize(rows, ROWS)
        elif isinstance(cmd, ListMatViews):
            return bincode.serialize(self.local.resume(cmd.txn).list_matviews(), MATVIEWS)
        panic(f"unknown read {cmd!r}")


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _put_begin_read_only(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(0)
    serde.Option(serde.U64).serialize(cmd.as_of, serializer)


def _put_status(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_unit_variant(1)


def _put_get(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(2)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    VALUES.serialize(cmd.ids, serializer)


def _put_lookup_index(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(3)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    serializer.serialize_str(cmd.column)
    VALUES.serialize(cmd.values, serializer)


def _put_scan(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(4)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    serde.Option(Expression).serialize(cmd.filter, serializer)


def _put_get_table(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(5)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)


def _put_list_tables(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(6)
    cmd.txn.serialize(serializer)


def _put_get_statistics(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(7)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)


def _put_get_view(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(8)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.view)


def _put_list_views(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(9)
    cmd.txn.serialize(serializer)


def _put_changes(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(10)
    serializer.serialize_u64(cmd.since)


def _put_get_user(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(11)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.user)


def _put_list_users(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(12)
    cmd.txn.serialize(serializer)


def _put_list_memberships(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(13)
    cmd.txn.serialize(serializer)


def _put_list_grants(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(14)
    cmd.txn.serialize(serializer)


def _put_get_owner(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(15)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.object)


def _put_get_checks(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(16)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)


def _put_list_policies(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(17)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)


def _put_get_matview(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(18)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.name)


def _put_get_matview_rows(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(19)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.name)


def _put_list_matviews(cmd: Read, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(20)
    cmd.txn.serialize(serializer)


_READ_PUT: dict[str, Callable[[Any, Serializer], None]] = {
    "beginreadonly": _put_begin_read_only,
    "readstatus": _put_status,
    "get": _put_get,
    "lookupindex": _put_lookup_index,
    "scan": _put_scan,
    "gettable": _put_get_table,
    "listtables": _put_list_tables,
    "getstatistics": _put_get_statistics,
    "getview": _put_get_view,
    "listviews": _put_list_views,
    "changes": _put_changes,
    "getuser": _put_get_user,
    "listusers": _put_list_users,
    "listmemberships": _put_list_memberships,
    "listgrants": _put_list_grants,
    "getowner": _put_get_owner,
    "getchecks": _put_get_checks,
    "listpolicies": _put_list_policies,
    "getmatview": _put_get_matview,
    "getmatviewrows": _put_get_matview_rows,
    "listmatviews": _put_list_matviews,
}


def _put_begin(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_unit_variant(0)


def _put_commit(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_newtype_variant(1)
    cmd.txn.serialize(serializer)


def _put_rollback(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_newtype_variant(2)
    cmd.txn.serialize(serializer)


def _put_delete(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(3)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    VALUES.serialize(cmd.ids, serializer)


def _put_insert(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(4)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    ROWS.serialize(cmd.rows, serializer)


def _put_update(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(5)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    UPDATES.serialize(cmd.rows, serializer)


def _put_create_table(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(6)
    cmd.txn.serialize(serializer)
    cmd.schema.serialize(serializer)


def _put_drop_table(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(7)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    serializer.serialize_bool(cmd.if_exists)


def _put_set_statistics(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(8)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    cmd.statistics.serialize(serializer)


def _put_create_view(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(9)
    cmd.txn.serialize(serializer)
    cmd.view.serialize(serializer)


def _put_drop_view(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(10)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.view)
    serializer.serialize_bool(cmd.if_exists)


def _put_create_user(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(11)
    cmd.txn.serialize(serializer)
    cmd.user.serialize(serializer)


def _put_drop_user(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(12)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.user)


def _put_set_membership(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(13)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.member)
    serializer.serialize_str(cmd.user)
    serializer.serialize_bool(cmd.is_member)


def _put_set_grant(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(14)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.object)
    serializer.serialize_str(cmd.grantee)
    PRIVILEGES.serialize(cmd.privileges, serializer)


def _put_set_owner(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(15)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.object)
    serializer.serialize_str(cmd.owner)


def _put_set_checks(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(16)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    CHECKS.serialize(cmd.checks, serializer)


def _put_create_policy(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(17)
    cmd.txn.serialize(serializer)
    cmd.policy.serialize(serializer)


def _put_drop_policy(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(18)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.table)
    serializer.serialize_str(cmd.name)


def _put_create_matview(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(19)
    cmd.txn.serialize(serializer)
    cmd.matview.serialize(serializer)
    ROWS.serialize(cmd.rows, serializer)


def _put_refresh_matview(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(20)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.name)
    ROWS.serialize(cmd.rows, serializer)


def _put_drop_matview(cmd: Write, serializer: Serializer) -> None:
    serializer.serialize_struct_variant(21)
    cmd.txn.serialize(serializer)
    serializer.serialize_str(cmd.name)


_WRITE_PUT: dict[str, Callable[[Any, Serializer], None]] = {
    "begin": _put_begin,
    "commit": _put_commit,
    "rollback": _put_rollback,
    "delete": _put_delete,
    "insert": _put_insert,
    "update": _put_update,
    "createtable": _put_create_table,
    "droptable": _put_drop_table,
    "setstatistics": _put_set_statistics,
    "createview": _put_create_view,
    "dropview": _put_drop_view,
    "createuser": _put_create_user,
    "dropuser": _put_drop_user,
    "setmembership": _put_set_membership,
    "setgrant": _put_set_grant,
    "setowner": _put_set_owner,
    "setchecks": _put_set_checks,
    "createpolicy": _put_create_policy,
    "droppolicy": _put_drop_policy,
    "creatematview": _put_create_matview,
    "refreshmatview": _put_refresh_matview,
    "dropmatview": _put_drop_matview,
}
