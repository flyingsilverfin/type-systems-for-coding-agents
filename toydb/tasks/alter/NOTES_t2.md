# alter — tier-2 notes for experimenters (never shown to agents)

Tier 2 adds Raft, the Raft SQL engine (`sql/engine/raft.rs` / `.py`), the server, the client, the binaries and
the cluster tests. Agents at tier 2 get the unchanged `SPEC.md`; there is **no `SPEC_t2.md`** (see "SPEC" below).

References: `tiers/t2/refs/alter/{rust,python}` (`cp -a` of `tiers/t2/{rust,python}`, plus the tier-1 reference
patches, which applied without fuzz; only `session.rs`/`session.py` differ from tier 1, by the Raft `status()`
method, which shifted the hunks by 7 / 11 lines; plus the tier-2 changes below). Patches: `ref/t2-rust.patch`,
`ref/t2-python.patch`; numbers in `ref/STATS.md`. Hidden cluster scripts: `hidden_t2/cluster/` (4 scripts).

## Headline: ALTER needs a new Raft write command, in both languages

ALTER TABLE is a new catalog operation, and catalog operations are Raft **write commands** at tier 2. The executor
only sees the engine's `Transaction` (which is a `Catalog`), so an ALTER implementation has to extend that
interface, and the Raft engine's transaction (the one every cluster session uses) must implement the extension.
No existing write command can do it: `CreateTable` fails on an existing table, `DropTable` refuses a referenced
table and drops the rows, and `Insert`/`Update` validate rows against the *current* schema. So the Raft engine needs
a new `Write` variant that carries the alteration to every node, where the state machine applies it to the local
engine (which does the row/index rewrite and all the checks, deterministically, on each node). Errors from those
checks are `InvalidInput`/`ReadOnly`/`Serialization`, which are deterministic, so they are returned to the client
like any other apply error (an `InvalidData` would panic the node).

The two languages differ in how much of this is enforced:

* **Rust** — the compiler finds every place. Adding `alter_table` to the `Catalog` trait (the tier-1 reference's
  design) gives `E0046 not all trait items implemented, missing: alter_table` at `src/sql/engine/raft.rs`.
  Adding the `Write::AlterTable` variant then breaks the exhaustive matches in `State::write` (raft.rs) and in
  `format::SQLCommand::value` (`encoding/format.rs`, two matches); adding a `StatementResult` variant breaks
  `toysql`'s `execute_sql` match. Serialization of the new `Write`, `Alteration`, `StatementResult` and `Plan`
  variants is derived. The minimal compile fix (`todo!()` in raft.rs) is the only way to skip the tier-2 work,
  and every cluster script catches it.
* **Python** — nothing is enforced statically, and what fails depends on how the agent extended `Catalog`:
  * declared with `@abstractmethod` (the tier-1 reference's choice, mirroring the trait): the Raft `Transaction`
    can no longer be instantiated, **every** statement on a cluster fails (`TypeError` in the server, seen by the
    client as `invalid data: Io { ... UnexpectedEof ... }`), including the 5 existing cluster scripts and the
    `tests.e2e.test_tests` unit test. Very visible, a regression, not just a task failure.
  * declared as ordinary methods with a docstring body: the Raft transaction inherits the empty base method and
    **every ALTER silently succeeds and does nothing** on a cluster (the regression suite stays green). This is the
    nastiest outcome; mutant M1 below.
  * not declared on `Catalog` at all: `AttributeError` on the Raft transaction, i.e. every ALTER fails on a
    cluster.
  * After that, three hand-written serdes that tier 1 never exercises: `Write` in `raft.py` (new), and
    `StatementResult` (session.py) and `Plan` + `AlterTableAction` (plan.py), both in tier-1 files, reached only
    by the server→client protocol. The tier-1 Python reference already wrote the latter two (careful author);
    the tier-2 Python code diff adds the Raft command, the formatter and `toysql`.

## Tier-2 places, per language

| Place | What crosses it / why it changes | Rust | Python |
|---|---|---|---|
| `Catalog` impl of the Raft transaction (`sql/engine/raft.rs` / `raft.py`) | every ALTER executed by a cluster session | **must change**; forced (E0046) if the trait is extended | **must change**; forced only at run time, and only with `@abstractmethod` (see above) |
| Raft write command `Write::AlterTable { txn, table, alteration }` (`raft.rs` / `raft.py`) | the alteration (`Alteration`/`AlterTableAction`, incl. a full `Column` with its default `Value` for ADD), replicated to and applied on every node | **must change**; serde derived | **must change**: `Write.serialize`/`deserialize` by hand. Traps: the `index > 7` guard, and `deserialize` ends in a `case _:` that decodes **DropTable**, so a new arm must go before it |
| State machine `State::write` (`raft.rs` / `raft.py`) | applies the command with the local engine's ALTER on each node; deterministic errors (`InvalidInput`, `ReadOnly`, `Serialization`) are returned to the client | **must change**; forced by the exhaustive match once the variant exists | **must change**; an unknown write hits `case _: panic(...)` |
| Catalog reads over Raft (`Read::GetTable`, `ListTables`) | the planner's `must_get_table`, `table`/`tables`, and every later statement, see the altered schema (stored by the local engine) | nothing new | nothing new |
| Data reads/writes over Raft (`Get`, `LookupIndex`, `Scan`, `Insert`, `Update`, `Delete`) | rows of the new width, index lookups under new/renamed column names, pushed-down filters with the new column positions | nothing new | nothing new |
| Server → client `StatementResult` (`server.rs` `Response::Execute` / `server.py`) | the result of every ALTER | automatic (derived); the ref moves the new variant **last** | `StatementResult.serialize`/`deserialize` in `session.py` (tier-1 file, reached only here); in the tier-1 ref already |
| Server → client `Explain(Plan)` | `EXPLAIN ALTER TABLE ...`: the whole `Plan::AlterTable`, with the column definition and its default value | automatic; the ref moves the new variant **last** | `Plan.serialize`/`deserialize` + `AlterTableAction` serde in `plan.py` (tier-1 file, reached only here); in the tier-1 ref already |
| Raft log formatter `format::SQLCommand` (`encoding/format.rs` / `format.py`), used by `toydump --raft` | formats every logged write command | **must change**; forced (two exhaustive matches) | must change: both matches end in `case _: raise Panic(...)`, so `toydump --raft` crashes at the first ALTER entry. Not reachable from the cluster scripts |
| `toysql` statement display (`bin/toysql.rs` / `toysql.py`) | prints the ALTER result | **must change**; forced (exhaustive match) | should change: the `match` has no default, so it silently prints nothing. Not testable (SPEC: the statement result is not tested) |
| Client library (`client.rs` / `client.py`) | matches only `Begin`/`Commit`/`Rollback` (wildcard) | nothing | nothing |
| Cluster test runner (`tests/tests.rs` / `test_tests.py`) | prints `Select` rows and `Explain` plans; other results only with `[result]` (Debug) | nothing | nothing |
| `bin/workload` | its SQL uses none of `ADD`, `ALTER`, `COLUMN`, `RENAME`, `TO` | unaffected | unaffected |
| Debug formatting of the new types (Raft debug logs, `[result]`) | | derived | generic dataclass debug; differs from Rust in field names (`new_name` vs `to`, `AddColumn { column: .. }` vs `AddColumn(..)`); not visible to any script |
| `docs/sql.md`, `docs/examples.md` (Rust workspace only) | keyword list, an `ALTER TABLE` section, "ALTER TABLE is not supported" sentence | **changed in the ref** | n/a (no docs) |
| `docs/architecture/*.md` (Rust workspace only) | upstream walkthrough pinned to upstream commits ("there are no schema changes") | left unchanged, as in the earlier tasks | n/a |

What changes **automatically in one language but not the other**: the serialization of every new variant
(`Write::AlterTable`, `Alteration` with its `Column`, `StatementResult::AlterTable`, `Plan::AlterTable`) is derived
in Rust and hand-written in Python (3 serde pairs, 2 of them in tier-1 files that only tier 2 reaches). The
reverse is the exhaustiveness checking: Rust forces the Raft `Catalog` impl, the state machine arm, the log
formatter and `toysql`; in Python each of these fails only at run time (or silently: M1, `toysql`).

### Reference design choices at tier 2

* **Rust** `Write::AlterTable { txn, table, alteration: Alteration }` — one command for the one trait method.
  **Python** `Write.AlterTable(txn, table, alteration: AlterTableAction)` — also one command, with the three
  Python catalog methods (`add_column`/`drop_column`/`rename_column`) of the Raft transaction wrapping their action
  into it, and the state machine dispatching back to the local engine's three methods. The Python encoding of the
  command (variant 8, then the action as Rust's `Alteration`: 0 = `AddColumn(Column)`, 1 = `DropColumn(String)`,
  2 = `RenameColumn { column, to }`) is byte-identical to Rust's derived one; verified with `toydump` below.
* **Variant order**: every new variant is declared **last** (`Write`, and in Rust also `StatementResult` and `Plan`,
  where the tier-1 Rust reference had put them after `DropTable`). At tier 2 these enums are wire and disk
  formats: `Write` is persisted in the Raft log (a middle insertion makes existing logs decode as different
  commands, e.g. an old `DropTable` entry as an `AlterTable`), and `StatementResult`/`Plan` are the client protocol
  (an older `toysql` would decode `Delete`/`Insert`/`Update`/`Select` results as the wrong variants). This also
  makes the Rust and Python encodings of all four identical (the tier-1 Python reference already appended). No
  script can observe the order (a cluster runs one binary), so this is a quality point, not a tested one.
* **Display for the alteration**: `toydump --raft` prints `t5 ALTER TABLE emp ADD COLUMN "Score" FLOAT NOT NULL
  DEFAULT 2.5 UNIQUE INDEX`, `... RENAME COLUMN dept_id TO "column"`, `... DROP COLUMN note`. The column formatting
  of the `CREATE TABLE` display was factored out (`Column::format` / `Column.format`) and reused, so the schema
  display is unchanged (all existing golden scripts byte-identical).
* `toysql` prints `Altered table emp`.

### Checks beyond the golden scripts

* **Binaries**, both languages, on a single-node server (a throw-away script, not kept): `toysql` with CREATE/INSERT, ADD with a reference default, a failing UNIQUE ADD, RENAME to a keyword,
  DROP, a failing NOT NULL ADD, `EXPLAIN ALTER`, a SELECT through the renamed index, `!table`; then `toydump` of
  the SQL store and `toydump --raft` (plain and `--raw`) of the Raft log. The `toysql` output and all three dumps are
  byte-identical in the two languages (`Altered table emp`, `AlterTable: emp`, the two check errors, the Raft log
  lines shown above, including the failed UNIQUE ADD, which is logged and applied as a deterministic error).
* **Cross-language encoding**: the Rust and the Python `toydump --raw` of the SQL store and of the Raft log written
  by the **Rust** server are byte-identical, and so are the two languages' dumps of the **Python** server's files;
  the Raft log files of the two servers are even byte-identical themselves. So the hand-written Python
  `Write.AlterTable` / `AlterTableAction` / `Column` encoding equals Rust's derived bincode. The cluster scripts
  can't show this (Python clusters only talk to Python).

## Hidden cluster scripts (`hidden_t2/cluster/`)

All use the upstream `tests/scripts` format and pass byte-identically on both references. Every expected result was
derived by hand before the first run; the plan lines of `alter_cluster_explain` were then cross-checked against an
equivalent **created** table on the unmodified base (cluster runner, `UPDATE_GOLDENFILES=1`), as the SPEC requires
("the plans ... are those for the equivalent created table"). That check corrected one line of mine before the
first run (`HashJoin: inner on t.r = ref.id`, not `HashJoin: t.r = ref.id`); it also showed the one intended
difference from the base, `"column"` quoted in `table` output because `COLUMN` is reserved now. The script names
are prefixed `alter_cluster_`, because tier 1 already has a `hidden/alter_transactions` and `grade.py` requires
unique names across `sql/` and `cluster/`.

| Script | Nodes / clients | Probes |
|---|---|---|
| `alter_cluster_columns` | 5 / 3 | ADD with a reference default, NOT NULL default + INDEX, UNIQUE; ADD to a table that another table references (rules out drop-and-recreate designs); `tables`/`table` on other clients (catalog over Raft); backfilled rows; index lookups on the new columns, FK and UNIQUE enforcement from other clients (`row referenced by emp.id=10`, `reference 4 not in table dept`, `value 'E' already in unique column code`), INSERT without column list filling the trailing default; RENAME of both primary keys, an indexed column and a reference column by different clients; `[header]` with the new names, old name unknown, errors naming the renamed columns (`row referenced by emp.emp_no=10`, `table dept is referenced from emp.dept`); UPDATE through renamed columns and join on renamed keys; DROP of the reference column (referenced row can then be deleted), a UNIQUE column and a plain column; re-ADD under the old names gives new, empty indexes (`dept = 1` finds nothing, `code = 'E'` can be reused) |
| `alter_cluster_transactions` | 5 / 4 | ADD/RENAME/DROP + INSERT in one transaction, invisible to another client (rows, index lookup by the old name, `table`); a transaction begun before the commit keeps the old definition and rows and gets `serialization failure` for its own ALTER; ALTERs of a table with an uncommitted ALTER by another client conflict (ADD and RENAME), ALTERs of another table don't and commit; ROLLBACK undoes rename, drop and re-add including index entries (index lookups by the restored names); a failing UNIQUE ADD inside a transaction leaves rows, schema and index untouched (no stale index entries: `q = 1` finds nothing) and the transaction continues to a successful ADD; read-only transactions: passing checks give `read-only transaction`, failing checks their own error |
| `alter_cluster_explain` | 3 / 2 | EXPLAIN through the client of ADD (with a string default + INDEX + REFERENCES, a folded float default, a quoted boolean column on a quoted table), DROP (unquoted upper-case table name), RENAME (incl. a primary key renamed to the quoted keyword `"column"`): `AlterTable: <t>` as stored, and the tables unchanged afterwards; then the same alterations executed, and EXPLAIN on another client of `KeyLookup`, `IndexLookup` on an added column with its backfilled value and with NULL, a scan filter on a renamed column, a HashJoin over a renamed reference column with an index lookup pushed into one side, a `KeyLookup` on a renamed primary key; the results of the same queries; after renaming indexed columns again (one to a quoted mixed-case name), `IndexLookup`, `Delete`, `Update`, `Insert` plans with the new names |
| `alter_cluster_errors` | 3 / 2 | syntax errors and reserved words returned by the server's parser; every ADD, DROP and RENAME check in SPEC order, from both clients (planner-side `table missing does not exist`, `can't add primary key ...`, `expression must be constant ...`; apply-side duplicate/unknown column, default type, reference type, NOT NULL on non-empty, reference default, UNIQUE default, primary key drop, empty name); afterwards schema, rows and indexes unchanged (a later UNIQUE ADD with the failed default value accepts it once); the empty-table exceptions (NOT NULL without default, a missing reference default) checked by later inserts; quoted keywords as column names through ADD and RENAME, shown quoted by `table` |

Rows without ORDER BY come from single-table scans or key/index lookups, in primary-key order, as in the tier-1
scripts. Clients connect to a random node (`TestCluster::connect`, not changeable from a script), so "several
clients on different nodes" holds with high probability but is not guaranteed; no output depends on the node.

Deliberately not used: `[result]` (the statement result of ALTER is unspecified), `table ... raw=true` and `status`
(representation-dependent), `EXPLAIN` of an ALTER that would fail when executed (whether EXPLAIN runs the checks is
not specified), DROP TABLE or row writes concurrent with an uncommitted ALTER (unspecified), and AS OF SYSTEM TIME
(version numbers).

### Discrimination (all graded with `tiers/t2/grade.py`; sql = the 12 hidden + 1 visible tier-1 scripts)

| workspace | tier-1 sql | hidden_t2 cluster | regression |
|---|---|---|---|
| ref Rust | 13/13 | 4/4 | 296/296 |
| ref Python | 13/13 | 4/4 | 326/326 (incl. the tier-1 ref's own `test_alter_table`) |
| base Rust (`cp -a` of `tiers/t2/rust`) | 0/13 | 0/4 | 296/296 |
| base Python (`cp -a` of `tiers/t2/python`) | 0/13 | 0/4 | 325/325 |
| Rust tier-1 only (tier-1 patch applied to tier 2) | `build: FAILED` (E0046, `alter_table` missing in `raft.rs`) | 0/4 | 0/0 |
| Rust M1: ref with the Raft `alter_table` body replaced by `todo!()` (the minimal compile fix) | 13/13 | **0/4** | 296/296 |
| Python tier-1 only (= M0) | 13/13 | **0/4** | 320/326: the 5 existing cluster scripts and `tests.e2e.test_tests` fail (abstract methods, see above) |
| Python M1: tier-1 only, without `@abstractmethod` on the three `Catalog` methods | 13/13 | **0/4** | 326/326 |
| Python M2: ref without the `StatementResult.AlterTable` serde arms | 13/13 | **0/4** | 326/326 |
| Python M3: ref without the `Plan.AlterTable` serialize arm | 13/13 | **1 fails** (`alter_cluster_explain`; the other 3 pass) | 324/326 (only the tier-1 ref's own plan-encoding unit test, which an agent would not have) |
| Python M4: ref without the `Write.AlterTable` serialize arm | 13/13 | **0/4** | 326/326 |

How they fail: every script fails on both bases at its first ALTER (`unexpected token alter`; in
`alter_cluster_errors` already at `CREATE TABLE rename`, which the base accepts). Rust M1 and Python M0, M2 and M4
fail at the first ALTER (or, M0, at the first statement) with `invalid data: Io { ... UnexpectedEof ... }` on the
client (the server's session thread dies). **Python M1 is the silent one**: every ALTER "succeeds" and changes
nothing, so the scripts fail at the first query that uses the new definition (`unknown column level`, `unknown
column n`, ...) or at the first ALTER that should have failed a check in the engine (`expected command 'ALTER
TABLE emp ADD COLUMN NAME STRING' to fail`). Python M3 fails at the first `EXPLAIN ALTER TABLE`, which only
`alter_cluster_explain` contains; the `Plan` serde is reached by nothing else, so that is by design.

**Report, as required:** every hidden_t2 script fails on both unmodified bases, and every one fails an
implementation that changes only tier-1 code, in both languages (Rust: it does not compile; Python: tier-1-only
designs fail either everything on a cluster, M0, or every ALTER, M1). The scripts are therefore weaker as a
*Rust* discriminator than the numbers suggest: once a Rust implementation compiles at tier 2, the compiler has
already walked the agent to every tier-2 place, and only a deliberate stub (M1) or a semantic error in the new
Raft command fails the scripts. In Python, every tier-2 place is a silent or run-time failure the agent has to
find, and the scripts catch each mutant of them that I built (M3 only through EXPLAIN). Not catchable by any
cluster script, in either language: the variant order of `Write`/`StatementResult`/`Plan` (one binary per
cluster), the Raft log formatter (`toydump` only; Python would crash there) and the `toysql` message (Python
would print nothing).

## SPEC

No `SPEC_t2.md`. Every behaviour the cluster scripts test is a SQL behaviour defined by `SPEC.md` (syntax and
reserved words, the checks and their messages in order, the effects of ADD/DROP/RENAME on rows, indexes,
constraints and messages, "behaves like a created table" for queries and plans, `AlterTable: <t>` in plans and
EXPLAIN not altering, the transaction rules incl. serialization failures and read-only transactions) printed by
existing, unchanged client/runner formatting: `table` prints the `schema` display, `tables` the names, EXPLAIN the
plan display, `[header]` the result labels. The one new thing a client shows, the statement result of ALTER (and
so `toysql`'s message), is explicitly unspecified by the SPEC and is not tested, so no addendum is needed; and a
"must also work over Raft" hint would point tier-2 agents at the code paths the experiment wants them to find.
