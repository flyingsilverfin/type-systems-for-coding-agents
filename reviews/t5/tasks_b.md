# Tier-5 post-run review: between_in, case, alter (reviewer: tasks_b)

Scope: `tasks/{between_in,case,alter}`. All hidden scripts that `bench/grade_toydb.py` combines at tier 5
(tier-1 `hidden/` + `visible/` + `hidden_t2..t5/{sql,cluster}`): between_in 32 sql + 6 cluster, case 32 + 6,
alter 45 + 7. Every `hidden_t5` script (8+1, 9+1, 21+1) was read line by line and each expected line re-derived from
what the agents saw (TASK.md = SPEC.md + "How to work", the tier-2 README, the tier-5 base code and its docs, the
visible script). The tier-2..4 scripts were checked for tier-5 interactions only (they were audited at tier 4).

**Verdict: no A, no B in these three tasks.** I agree with PRERUN_AUDIT.md for them (its one B is in `distinct`).
Both references pass every script with a green regression, byte-identically. The findings below are low-severity
notes about TASK.md wording and sites_t5.json. None needs a regrade.

## Findings

| id | class | sev | tasks / langs | affects agents-saw? | summary |
|---|---|---|---|---|---|
| F1 | E (instructions) | low | all three, both | yes (TASK.md) | "How to work" says "Do not modify ... the existing golden scripts", but at tier 5 the keyword-pinning tests that SPEC.md lets agents update are golden scripts (`ext5/sys_language`, `sys_queries`, `sys_cluster`). In practice it did not matter: 53/54 runs updated them. |
| F2 | D (spec text) | low | alter, both | yes | SPEC.md says five new keywords including `TO`. `TO` has been a keyword since tier 5 (GRANT ... TO), so the task adds four. Adding a second `To` fails at once (compile or import). No script depends on it. |
| F3 | D (spec text) | low | alter, both | yes | SPEC.md: "The statement result of ALTER TABLE ... is not tested and may be anything reasonable." That has been untrue since tier 3 (JSON `alter_table`). At tier 5 the pg tag `ALTER TABLE` and the audit name `alter_table` are tested too. Both follow from the module docs ("as its statement's name"), so this is not B, but the sentence misleads. |
| F4 | info | low | between_in, Rust | no | sites_t5.json "lowering to the tier-1 expansion (desugar)" has `rust_compiler_flags: true`. `desugar` has a catch-all; the compiler flags `planner.rs` `build_expression`, which has a site entry of its own. The entry's note says "forced indirectly", so this is accurate but double-counts one E0004. |
| F5 | info | low | all three | no | sites_t5.json starts at tier 3 and lists no tier-1/2 core sites. The ref patches also touch, e.g., for alter: `engine/{engine,raft}.rs`, `execution/executor.rs`, `planner/plan.rs`, `types/{mod,schema}.rs`, `encoding/format.rs`, `bin/toysql.rs`, docs and tests. This is consistent across the tasks and NOTES_t5 summarizes them as sites 1-35. Only a scope note for anyone counting sites from the JSON. |

## Details

### F1: "do not modify existing golden scripts" against the keyword-pinning allowance

TASK.md (all runs), "How to work": "Do not modify `check.sh` or the existing golden scripts." SPEC.md (Reserved
words): "If the code base has a test that pins the exact number or set of reserved keywords, update it ...; that is
the only existing test expectation that may change." At tiers 1-4 that test was a unit test. At tier 5 it is three
golden scripts, plus for alter the unit test's first keyword (`system::tests::keywords` / `test_system.test_keywords`).
`grade.py` runs the regression suite from the workspace's own copies, so a solution that adds the keyword rows
correctly but obeys the general rule fails the regression.

Evidence that it did not bite: every between_in, case and alter run except one changed `ext5/sys_language`. Every
one updated the count in `sys_queries` and `sys_cluster` (108/111/110), except `t5r_between_in_py_smc`. That run is
incomplete: it changed only `lexer.py`, `parser.py` and `test_lexer.py` (`git status`), and its only `check.sh` ended
with rc=1. Its failure does not come from this wording. (Command: loop over `runs/t5r_{between_in,case,alter}_*`
comparing `ext5/sys_language` with the base and grepping `sys_queries`/`sys_cluster` for the new count.)

Suggestion for later tiers: add "(golden scripts included)" to the SPEC sentence.

### F2 / F3: alter SPEC.md wording at tier 5

`grep -n '\bTo\b' tiers/t5/rust/src/sql/parser/lexer.rs` shows `To` in the base (tier-5 GRANT ... TO). The notes
(NOTES_t5 step 1) record this; nothing tests `to` as a name. F3: `alter_pg_tag`/`alter_pg_cluster` (`CommandComplete
ALTER TABLE`) and `alter_audit_names` (`'alter_table'`) are fixed by the `pgwire/connection` doc ("every other result,
also one added later, as its statement's name in upper case with spaces") and the `audit` doc ("its leading keywords
in lower case joined by `_` ... as in JSON results"). Both derive the name from the statement, not from the shape of
its result, so the lines are determined.

### F4: compile-flag check

The check:
* Take a copy of the base (`exp_bi`, built with the warm target of a ref copy) and add only the four `ast::Operator`
  variants: `cargo build --lib` gives exactly 8 E0004. They are at `ast.rs` walk/collect/transform (740, 788, 828),
  `lint.rs:487`, `digest.rs:359` (printer), `digest.rs:428` (precedence), `format.rs:76` and `planner.rs:653`. These
  are exactly the between_in entries with `rust_compiler_flags: true`, except that `desugar` (F4) is flagged only
  through `planner.rs`.
* Base + ref case `ast.rs` and `types/expression.rs`: 9 E0004, at `pgwire/connection.rs:830` (W7), `lint.rs:486`,
  `json.rs:320`, `digest.rs:344` and `:422`, `format.rs:61`, `describe.rs:127` and `:179`, and `planner.rs:631`. The
  ast transform is exhaustive over `Expression` (read). All of these match the flagged entries.
* Every entry flagged false compiles without its change:
  * between_in/case/alter S1: `Keyword::ALL` is a fixed-length array.
  * S2: `keyword_category` ends in `_ => "reserved"`.
  * alter C3b/C3c: `..column` struct update; removing the `checks:` line of `transform_expressions` or
    `exprs.extend(&column.checks)` still compiles.
  * M1/C2/P3: plain calls.
* The four alter E0004 sites (`privileges.rs` ×2, `audit.rs`, `connection.rs` `command_tag`) have no wildcard arm
  (read). This agrees with NOTES_t5's tier-4-only build.

## Checked and OK

**Reference grades** (`tiers/t5/grade.py`, scratch copies, Rust with the base's warm target, scripts dir = all tiers
as combined by grade_toydb.py):

| ref | scripts | regression |
|---|---|---|
| between_in Rust | 38/38 | 1206/1206 |
| between_in Python | 38/38 | 818/818 |
| case Rust | 38/38 | 1202/1202 |
| case Python | 38/38 | 817/817 |
| alter Rust | 52/52 | 1202/1202 |
| alter Python | 52/52 | 819/819 |

Both languages pass the same expected files, which the golden runner compares exactly, so their outputs are
byte-identical.

**between_in hidden_t5, every line re-derived:**
* `sys_keywords`: rows and order come from the base's sorted scan. 108 = 5 literal + 7 operator + 61 reserved + 26
  statement + 9 type.
* `sys_categories`: `operator` is fixed by the `system` doc (an "operator ... added later at one of those levels"),
  SPEC.md (level of `=`) and the precedence doc (levels 1-11).
* `pg_columns`: names come from the connection doc. The Describe of `id IN ($1, $2)` is bool under the expansion:
  `logical_datatype` over two comparisons with NULL that are not themselves NULL constants.
* `checks`: names, NULL-satisfies, row order, evaluation errors without short-circuiting, and planning errors at
  CREATE.
* `policies`: name order, NULL hiding rows, WITH CHECK violations, and the failing-comparison error at the first row.
* `matviews`: DESCRIBE goes through the planned expansion. Stale rows until REFRESH; the no-name error; the execution
  error at CREATE.
* `backup`: record order and content are base format. The DEFAULT is evaluated.
* `lint_conditions`: the base lints CHECK and CREATE POLICY conditions with an empty scope, so there is no
  `type_mismatch`. Warnings follow canonical-text order. The message shows the construct, which is the tier-4
  convention already in `hidden_t4/between_in_lint`.
* `t5_cluster`: all lines re-derived.

**case hidden_t5, every line re-derived:**
* `pg_names`: `case` for an atom beginning with the keyword CASE. Parentheses are invisible because neither AST keeps
  them. As an operand the column is `?column?`. EXECUTE names come from the prepared select list, which the base
  already does.
* `pg_values`: own-type text and binary formats; first-non-NULL column type.
* `pg_describe`: the tier-4 choice rule; NULL for a statement's parameters, bound values for a portal.
* `checks` / `policies`: lazy evaluation per row; the "returned X, expected boolean" messages are base messages.
  `odd` gives the same error whether or not policy evaluation short-circuits.
* `matviews`, `backup`, `lint_conditions`, `sys_keywords` (category `reserved`: CASE is an atom, level 11, and no
  statement begins with any of the five), `pg_cluster`: all lines re-derived.

**alter hidden_t5, all 22 re-derived. The order questions:**
* Privileges come before ALTER's own checks: `session.rs` runs `check.run(txn)` before `Plan::build`, so no
  implementation can do otherwise.
* A missing table is not checked: precedents in `ext5/audit_classes` (`nosuch (drop)`).
* The views → matviews → CHECK → policy order is stated by the matviews and policies docs. No failing ALTER in these
  scripts fails an own check on a table that a view or matview depends on, so the tier-4 B (own checks against the
  views check) stays untested.
* The own checks come before C2/P3 ("after all of its own checks"), before the planning of the added column's CHECK
  conditions and before the row checks (one sentence of the checks doc).
* `first_dependent` is direct-only, which `m3 < mu` tests.
* "first such constraint" follows constraint order; "first policy" follows name order. `t.a` is a reference; `'f'` is
  not.
* Names `<t>_check<i>` count position among all constraints, and the duplicate-name message is the base's.
* Stored CHECK text after EXECUTE is the bound statement's canonical text (prepared doc: "runs the statement with
  every parameter replaced").
* `executions` is counted in `bind`, before planning, so it does not depend on the design.
* Profile `'AlterTable: t', 0, 0`: from the profile doc.
* pg: NoData; a completed portal re-sends the tag (base). Audit seq and counts were recounted.

**Other checks:**
* Agent-visible material: TASK.md is the same in all 9 runs per task and language, and differs between languages only
  in the task-dir paths. Each run's README is the tier-2 README (`cmp`). The visible scripts are unchanged.
* The module docs the tests depend on (system, checks, matviews, policies, privileges, audit, profile,
  pgwire/connection, lint, describe) are identical between Rust and Python after whitespace normalization.
* hidden_t5 scripts are unchanged since the prerun audit; its backup holds only `distinct`.
* Graded agent results: none for these three tasks existed in `results/` while I worked (only `t5r_date_*`), so no
  failing run could be tied to a hidden line. Given the above, I expect failures to reflect real misses (e.g. the
  between_in runs whose `sys_language` lacks the `operator` rows: `py_hlb`, `py_sma`, `py_smb`, `rs_hlc`, `rs_smb`;
  and the `ALTER` category in `alter_rs_hla`).
