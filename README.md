# Type Systems for Coding Agents

This repository was built to test whether type systems remain fundamentally useful in the age of agentic
programming. 

Type systems do two jobs for human developers.

1. **Guardrails.** They catch entire classes of bugs before execution, co-locate interface documentation
   with the code, and offload cognitive overhead from human working memory. Rather than mentally tracing every
   downstream consequence of a change, a developer modifies a type and delegates the search to an external
   verifier: the compiler.
2. **Units of abstraction.** Developers also use types (structs, enums, classes, traits) because they are
   close to how we think about a problem. We use types to model the problem, not just to guard the code, and a
   well-chosen type makes the software easier to reason about before anything is checked.

**This project tests the first job.** It measures correctness and maintainability: agents change an existing
codebase, and we count the mistakes the type system catches, or fails to catch. We don't yet know how to test the
second job, whether thinking in types makes an agent better at *writing* the code in the first place. That
question is open to discussion and research (see
[What this does not test](#what-this-does-not-test-types-as-a-way-to-think)).

## Two Competing Hypotheses

AI coding agents alter the guardrail trade-off, and it is not obvious which way the balance tips. Both
hypotheses below are about types as guardrails.

**Agents might need types more than humans.** An agent has no persistent memory of a codebase. Every
session starts cold—like a new contributor on day one—and the agent only knows the files it chooses to
open. Downstream code that consumes a change but was never opened is effectively invisible. Because agents
retry cheaply, a strict external verifier that pinpoints exact errors should directly amplify their
ability to self-correct.

**Agents might need types less than humans.** A context window holds far more code at once than human
working memory, and an agent can read, grep, and re-read a repository tirelessly. Much of what a compiler
error flags, an agent can simply search for.

Which effect dominates is an empirical question—and the answer likely depends on both agent capability and
codebase scale. We built this benchmark to vary both.

## Prior Evidence: The Query Generation Benchmark

The motivation for this experiment came from TypeDB's
[*Benchmarking LLM Query Generation Across SQL, Cypher, and TypeQL*](https://typedb.com/blog/benchmarking-llm-query-generation-across-sql-cypher-and-typeql).

With in-context resources and an iterative retry loop, Claude Sonnet 5 reached 92% accuracy on TypeQL,
compared to 83% on SQL and 82% on Cypher. Retries benefited TypeQL the most because TypeDB's schema acts
as a semantic verifier: it turns logical mistakes into explicit type-check errors the model can consume
and fix, whereas a flawed SQL query silently returns wrong rows.

That result raised a broader question: does a stricter external verifier yield the same gains in
general-purpose application code, where the verifier is a compiler?

## The Experiment: Rust vs. Python

To test this, we compared Rust (strong static types) against Python (dynamic types) on the same codebase:
[toydb](https://github.com/erikgrinaker/toydb), a distributed SQL database in Rust, paired with a
structurally parallel Python port that passes the same golden tests byte for byte. Both codebases are
split into five tiers of increasing complexity:

| Tier | What it adds | Size (approx. LOC, excl. comments/blanks/tests) |
|---|---|---|
| 1 | SQL core, in-process | Rust 6k · Python 7.6k |
| 2 | Full database: Raft, server, client, cluster tests | Rust 8.5k · Python 11.3k |
| 3 | Four extension layers: JSON output, statement digests, column statistics, export/import | Rust 10.1k · Python 12.7k |
| 4 | Seven more layers: views, FORMAT, DESCRIBE, ESTIMATE, prepared statements, LINT, change log | Rust 12.5k · Python 14.9k |
| 5 | Nine more layers: users and privileges, audit log, CHECK constraints, row-level security, PostgreSQL wire protocol, backups, system tables, materialized views, query profiles | Rust 19.2k · Python 20.7k |

Agents of varying strength (Claude Haiku, Sonnet, and Opus) were given identical feature and bugfix tasks.
Their only feedback was a standard developer loop: compiler errors (in Rust), one visible test, and a local
`./check.sh` script. Held-back tests determined final correctness.

The same tasks (BETWEEN/IN, CASE, DATE, DISTINCT, ALTER, release, plus a bugfix at Tiers 1–2) run at every tier,
but they are not the same work at each tier. Every tier adds layers that a change to a core type must reach, and
the hidden tests grow to cover them. At Tier 5, a task touches far more code than the task of the same name at
Tier 3. **Compare models and languages within one tier.** Across tiers, only the trends compare: Haiku passing
10/18 in Rust at Tier 3 doesn't mean it beat Sonnet's 4/18 at Tier 5.

## Key Findings

**Types tell you *where* a change must go, not *what* it must do.**

Passes at a glance, out of 18 runs per cell (Rust · Python). Read each column on its own, since tasks grow with
the tier:

| Model | Tier 3 | Tier 4 | Tier 5 | Tier 5d (degraded Python) |
|---|---|---|---|---|
| Haiku · low | 10 · 5 | 2 · 1 | 1 · 0 | 0 |
| Sonnet · medium | 11 · 12 | 3 · 2 | 4 · 3 | 1 |
| Opus · high | 18 · 13 | 8 · 4 | 10 · 4 | 6 |

Within every tier, Opus passes the most, and Haiku never passes more than Sonnet in the same language. Tiers 1–2
ran Haiku and Opus once per task, and nearly everything passed (27/28 and 28/28).

### 1. Small codebases show no difference (Tiers 1–2)

At Tiers 1 and 2, agents in both languages pass almost every task (27/28 and 28/28). Python's lack of static
types carries no penalty in success rate, and Rust costs little extra: about 12% more output tokens for Haiku
at Tier 1, and slightly fewer than Python at Tier 2.

### 2. Types reach code the agent never saw (Transplant Tests)

In a transplant test, we applied each agent's finished solution unchanged to the next tier up—introducing
downstream code that depended on the change but was absent from the agent's workspace.

In Python, solutions frequently passed every local check and then failed silently at unseen sites
(hand-written serialization at Tier 2; JSON writers and import parsing at Tier 3). In Rust, non-exhaustive
match arms and derived traits either handled those sites automatically or flagged them immediately:

- **Tier 1 → 2:** Python suffered 2/5 silent failures; Rust had 0/10.
- **Tier 2 → 3:** Rust's compiler flagged 10/12 solutions; Python's own checks caught only 6/12.

### 3. The compiler rescues weak models (Tier 3)

At Tier 3, we stripped the extension-layer descriptions from the README so affected code had to be
discovered from the codebase itself (6 tasks × 3 repeats × 3 models × 2 languages = 108 runs):

| Model | Rust pass | Python pass | Python missed a site the Rust compiler flags |
|---|---|---|---|
| Haiku · low effort | 10/18 | 5/18 | 6/18 (Rust 0/18, p ≈ 0.02) |
| Sonnet · medium effort | 11/18 | 12/18 | 0/18 |
| Opus · high effort | 18/18 | 13/18 | 0/18 |

The Rust compiler actively rescued Haiku, pointing it to sites it missed in Python. Sonnet and Opus located
those sites on their own in both languages; their remaining failures were semantic details no type system
checks (digest formatting, parser expansions, statistics upkeep).

Two nuances stood out:

- **Documentation confound:** Part of Opus's 18 vs. 13 gap stemmed from a doc discrepancy—the Rust digest
  module explicitly stated a rule ("optional words are left out") that the Python docstring only implied.
- **The cost of exhaustive matching:** Forced match arms cut both ways. Weaker Rust agents occasionally
  filled a compiler-mandated arm with wrong logic in places where Python's generic fallback was
  automatically correct.

### 4. At scale, the bottleneck shifts to semantics (Tier 4)

Tier 4 adds seven more extension layers and enforces identical doc comments across both languages (108
runs, graded after a post-run audit of the hidden tests):

| Model | Rust pass | Python pass | Python crashed at an unhandled variant |
|---|---|---|---|
| Haiku · low effort | 2/18 | 1/18 | 0/18 |
| Sonnet · medium effort | 3/18 | 2/18 | 1/18 |
| Opus · high effort | 8/18 | 4/18 (p ≈ 0.29) | 0/18 |

Even at ~15k lines, Python agents of every strength reached the sites the Rust compiler named simply by
grepping for sibling variants. While Rust led for every model, none of the gaps were statistically
significant. Failures in both languages converged on semantic rules outside the type system's reach:

- LINT rules that must propagate through BETWEEN/IN and CASE expansions (0/36 runs got this right);
- DESCRIBE typing for date arithmetic;
- ALTER checks for views depending on a table;
- constructs rewritten directly in the parser.

### 5. At about 20k lines, the same split (Tier 5)

Tier 5 adds nine more layers, about 19k lines of Rust in all. They were designed so that once an agent finds a
site, what has to go there follows mechanically from the module's documentation. That isolates the question of
whether *finding* the sites gets hard again at this size. As before, 108 runs were graded, and a post-run review
found no test faults:

| Model | Rust pass | Python pass | Missed a site the Rust compiler flags (Rust · Python) |
|---|---|---|---|
| Haiku · low effort | 1/18 | 0/18 | 0/15 · 6/15 (p ≈ 0.02) |
| Sonnet · medium effort | 4/18 | 3/18 | 0/15 · 2/15 |
| Opus · high effort | 10/18 | 4/18 (p ≈ 0.09) | 0/15 · 0/15 |

The site counts come from a per-site analysis of every run's diff. They exclude BETWEEN/IN: there, 15 of 18 runs
rewrote the construct in the parser, so no new type existed for the compiler to check.

For Sonnet and Opus, finding the sites did not get hard again. No Opus run in either language missed a site the
compiler names. For Haiku it looks like Tier 3: the compiler took every Rust Haiku run to every flagged site, while
Python Haiku missed them in 6 of 15 runs. Being taken there didn't make Haiku pass, though: it filled those sites
with wrong content.

Opus's Rust lead is the largest so far, so we traced every cell where the two languages differ to the sites that
decided it. The compiler's net effect on passes is about zero. It rescued one Haiku run: its Python counterpart
failed only on two sites the compiler flags. It cost two Sonnet runs, whose forced JSON arms got wrong content where
Python's generic fallback was automatically right. The rest of Rust's 8-run lead (15/54 vs 7/54):

- **A test-suite asymmetry (+3).** Python's base has a unit test pinning the list of change-log kinds, and Rust has
  none, since a Rust test can't enumerate enum variants. Python agents cite that test as their reason not to record
  ALTER in the change log: 0/9 Python runs did, against 4/9 Rust.
- **Possibly types as notation (+2).** All three Rust Opus runs typed date arithmetic with an unknown operand
  correctly, writing patterns like `Some(Integer) | None`. All three Python Opus runs matched only concrete types
  and failed on that one rule. No compiler check is involved, and n = 3.
- **Silent semantic sites and content (+4)**, which looks like chance at three repeats.

Sites nothing flags were missed in both languages, Rust 41 times and Python 62. They include the lint rules through
simple-CASE expansions (missed by all 18 runs) and BETWEEN/IN and NOT LIKE rewritten in the parser.

### 6. Rust carries no fixed token tax

Across Tiers 1–4, Rust and Python total token use differs by −7% to +8%. At Tier 5 it runs the other way: Python
used 25% more (622M vs 499M tokens), because Haiku and Sonnet took more turns in Python (90 vs 71 and 53 vs 43 per
run). The largest Rust premium was Haiku at Tier 4 (+37%). Compile time is small throughout. At Tier 1, for
example, Rust builds took 59–62 s across seven tasks, out of about 2,000 s of wall time.

A separate replication by Kimi K3.1 Pro, on small SQL engines it wrote itself, found Rust used 28.6% more tokens.
But its Rust code was 1.8× the size of its Python, so code size may explain that gap rather than the types. Here
the Rust codebase is the smaller one.

### 7. Degraded Python code quality didn't hurt strong agents, but did hurt the weak one (Tier 5d)

To test whether consistent code is what lets strong agents manage without types, we degraded the Tier 5 Python base
the way real legacy code degrades. Most `match` statements became dispatch tables keyed by local string spellings
(`"notlike"`, `"create_table"`), `getattr` visitors or `isinstance` chains, styles and names drift from module to
module, and about half the defaults that raised for an unknown case now quietly return something.

Behaviour, the work each task needs, every docstring and comment, and the file layout were all held fixed. Six
reference solutions, ported to the new base, pass every hidden test. A reviewer rated 36 of the 40 changed files
plausible legacy code and none obfuscation. Measured on the code:

- a grep for a sibling's class name finds 34 of the 63 sites the Rust compiler flags (clean: 63 of 63);
- 25 of those sites fail silently when missed, where the clean base crashes.

All three models ran the same 6 tasks, 3 repeats each, with the same prompt and hidden tests:

| Model | Degraded Python pass | Clean Python pass | Rust pass | Runs that missed a compiler-flagged site (degraded · clean · Rust) |
|---|---|---|---|---|
| Haiku · low | 0/18 | 0/18 | 1/18 | 10/15 · 6/15 · 0/15 |
| Sonnet · medium | 1/18 | 3/18 | 4/18 | 3/15 · 2/15 · 0/15 |
| Opus · high | 6/18 | 4/18 | 10/18 | 1/15 · 0/15 · 0/15 |

For Sonnet and Opus, passes didn't change (7/36 on both bases), and neither did tokens or turns. The degradation
produced a handful of extra misses, all in the CASE task, mostly at sites that became both ungreppable and silent.
Everywhere else, every site that grep could no longer find was reached anyway, by every run it applied to. The
agents opened the dispatching module and followed its local conventions.

Haiku is different. Its passes can't drop below zero, but it missed nearly twice as many compiler-flagged sites (24
against 13), and the new misses are the sites the degradation made ungreppable or silent. The transcripts show the
mechanism:

- Haiku found sites by following crashes (a traceback, then `grep "unknown expression"`). That reaches every
  handler that still raises, and none that now quietly return `None`.
- Its case-sensitive sibling greps skipped the lowercase string keys.

Sonnet and Opus reached those same sites in every run. The per-run difference for Haiku is not significant
(p ≈ 0.27), but it points the same way as every tier: Rust 0/15, clean Python 6/15, degraded Python 10/15.

## Specific Outcomes, For and Against

Pass rates compress a lot. The outcomes below are individual cases, each chosen because it shows one mechanism
clearly.

### For: the compiler finds what the agent doesn't see, or doesn't look for

- **A green solution that broke the cluster (Tier 1 → 2).** Haiku's Python solutions for CASE and DATE passed
  every Tier 1 test. Applied unchanged to the full database, they also passed the entire Tier 2 suite, then crashed
  on the first cluster request carrying the new expression or value (`UnexpectedEof`). The Python port serializes
  values and plans by hand, and at Tier 1 nothing called that code, so it looked dead. Rust derives serialization
  with serde: none of the 10 transplanted Rust solutions failed this way.
- **An import path nothing tested (Tier 2 → 3).** Tier 2 DATE and release solutions, carried to Tier 3, passed the
  agent's visible script and every existing test in Python. Then they failed all six extension scripts: importing
  a date crashed, and nothing but IMPORT reaches that code. In Rust the same solutions did not compile. For DATE,
  the four errors named the JSON value form, the SQL literal and the CSV and JSON import parsers. That was exactly
  the list of remaining work.
- **Haiku's missing JSON writer (Tier 3).** With the extension docs removed from the README, Haiku in Python
  missed a compiler-flagged site in 6 of 18 runs:
  - CASE and BOOL_AND were never added to the JSON expression writer. It crashes, but only under `[json]` output,
    which the agent never tried.
  - DISTINCT was silently dropped by the JSON aggregate writer and by the hand-written Raft serialization.

  Rust Haiku missed none of 18, because each of those sites is a non-exhaustive match, a missing struct field or
  derived serde.
- **Haiku's only Tier 5 pass.** One of 36 Haiku runs passed at Tier 5: a Rust DISTINCT run. A Python Haiku run on
  the same task failed only on the two sites the compiler names there: the statement-digest printer for
  `SELECT DISTINCT` and for `f(DISTINCT x)`. It is the cleanest case of the compiler deciding a run.

### Against: capable agents find the sites anyway, and types don't check meaning

- **Opus never needed the compiler to find a site.** Across Tiers 3, 4 and 5, no Python Opus run (0 of 51) left a
  compiler-flagged site unhandled. Opus found every JSON writer, digest printer and formatter by searching for an
  existing sibling of the new variant and visiting each hit. In a consistent codebase, that search returns the
  same list as the compiler.
- **Forced arms, wrong content (Tiers 3–5).** Exhaustive matching makes the agent write an arm, not the right arm.
  When adding DATE, Rust agents were forced to add a JSON arm, and often wrote the date as a plain string instead
  of the typed `{"type":"DATE",…}` form. At Tier 4 Rust got this right in 3 of 9 runs and Python in 9 of 9,
  because Python's generic fallback already handled every typed value. At Tier 5 the same pattern cost Rust two
  Sonnet DISTINCT runs (aggregate-name casing, an extra JSON field), which Python's fallback got right.
- **Rules nobody followed (Tiers 3–5).** LINT rules must also apply to the expressions a simple CASE or BETWEEN/IN
  expands into. No run did this: 0 of 36 at Tier 4, and 0 of 18 for CASE at Tier 5, across every model and both
  languages. Most runs at every tier also implemented BETWEEN/IN by rewriting it in the parser into `>= … AND <=`,
  against the digest documentation's "constructs are never rewritten" (15 of 18 at Tiers 4 and 5). No new type
  exists then, so there is nothing for a compiler to check.

### Looked like types, but wasn't

- **The change log (Tiers 4–5).** At Tier 4, 8 of 9 Rust ALTER runs recorded the change in the change log,
  against 0 of 9 Python runs. It looked as if Rust's data-carrying `enum Change` made the new variant natural. The
  transcripts point elsewhere: Python's base has a unit test that pins the exact list of change kinds, and Python
  agents read it as a prohibition. One Sonnet run wrote "`test_kind` pins the list of change kinds, so I did not
  add one". Rust has no such test, since a Rust test can't enumerate an enum's variants. That one test accounts
  for 3 of Rust's 8 extra passes at Tier 5.
- **The DESCRIBE rule (Tier 5, unresolved).** Date arithmetic with an operand of unknown type must be typed DATE.
  All three Rust Opus runs got this right, writing patterns like `(true, Some(Date), Some(Integer) | None)`. All
  three Python Opus runs matched only concrete types and failed on that one rule. The compiler did not force it,
  since both languages used a catch-all. But Rust's `Option` puts "unknown" in front of the agent as a value to
  match. With three runs each (p ≈ 0.1), and Rust Haiku and Sonnet wrong in 6 of 6, it is a hint, not a result. On the
  degraded Tier 5d base, one Python Opus run got the rule fully right, which weakens it further: Python 1 of 6 vs
  Rust 3 of 3.
- **A documentation difference (Tier 3).** Part of Opus's 18 vs. 13 at Tier 3 came from the ALTER digest. The Rust
  module doc stated "optional words are left out" as a rule, and the Python docstring only implied it. Opus got it
  right in Rust 3/3 and in Python 0/3. From Tier 4 on, the docs are identical in both languages.

## What This Means So Far

Both hypotheses hold—just at different boundaries.

For a weak model, or for downstream code an agent has no reason to open, the compiler acts as a
deterministic search heuristic that does what the agent cannot. For a strong model equipped with grep
operating in a searchable codebase, the compiler rarely finds a site the agent wouldn't have found itself.
In neither case did static types solve the underlying business logic.

This ties directly back to the TypeDB query benchmark: a verifier only helps as far as what it checks.
TypeDB's schema checks what a query means, catching semantic errors at check time. Rust's type system here
checks which cases exist, not what each case must do—it catches a forgotten enum variant, not a lint rule
that silently skips a CASE expansion.

Tier 5 bears this out at 19k lines of Rust: grepping did not lose its edge for strong models.

### Are types more critical for agents than for humans?

There was no human arm, so this is inference. The evidence does not support the strong form of the claim. The
agents types helped were the weak one, and agents whose downstream code was out of view. Those are the same
conditions under which types help a human newcomer. Strong agents behaved like a diligent engineer with good
search tools: they found every site the compiler would have named.

The instinct that agents need types less because they hold more in working memory is half right. Opus did not
hold 20k lines in context; it searched systematically, and Haiku didn't. What separates the two is how thoroughly
they search, not how much they remember. And what both lacked at the larger tiers was the semantic rules, which
these types don't encode.

Two things do tilt the balance toward agents. Their retries are cheap: a compile error costs an agent a few
seconds and no fatigue, and Rust carried no consistent token premium. And every session starts cold, so
"downstream code I have never seen" is an agent's normal state rather than a newcomer's first week. The
defensible claim is narrower: types help an agent in proportion to how weak its search is, and how much of the
code that depends on a change it never looks at.

### Architecture, naming and predictable semantics

Without a type checker, an agent navigates by search. That suggests good architecture, consistent naming and
predictable semantics may matter as much as types: they are what make search return the right list. The results
partly support this.

**For:**

- **Consistency did the compiler's job for strong agents.** toydb is well structured, and the Python port mirrors
  it module for module. Python Sonnet and Opus found the sites by searching for an existing sibling of the new
  variant, and the hits were the same list the compiler gives. No Python Opus run at Tiers 3–5 missed one.
- **Architecture beat types where they disagreed.** Python's JSON code routes every typed value through one generic
  fallback, and Rust's makes each type a match arm. Where the two differed, the single generic path was right
  automatically, while the forced Rust arms were often filled wrongly (DATE as JSON: Rust 3 of 9 right at Tier 4,
  Python 9 of 9).
- **Derived tables beat hand-written ones in either language.** At Tier 5, Rust's backup layer has a hand-written
  reverse lookup table, so a missed entry is silent. Python derives it from the forward table, so it can't be
  missed.
- **Agents treat the codebase's conventions as rules.** Python's `case _: panic` convention made most missed
  variants loud at run time. Because of one Python-only test that pins the list of change kinds, no Python agent added
  an ALTER kind, and seven said the test was why. One sentence in a module doc ("optional words are left out") moved Opus from 0/3 to 3/3 at
  Tier 3. These cues steered agents as strongly as compiler errors did, in both directions.

**Against, or at least not shown:**

- **Consistency doesn't help an agent that doesn't search.** The same consistent Python codebase didn't save Haiku,
  which missed compiler-flagged sites in 6 of 18 runs at Tier 3 and 6 of 15 at Tier 5. The serialization Haiku
  skipped at Tier 1 sat right next to the types it changed. The compiler helps whether or not the agent looks;
  naming helps only an agent that greps.
- **Documented, predictable rules were still missed.** The digest documentation says "constructs are never
  rewritten", and 15 of 18 runs at Tiers 4 and 5 rewrote BETWEEN/IN in the parser anyway. The lint-through-expansion
  rule was missed by every run. Predictable semantics only help if the agent applies them, and most of the
  late-tier failures were exactly this.
- **Degrading naming and predictability barely mattered for strong agents, and mattered for the weak one (Tier 5d).** We reran the Tier 5 Python
  arm on a degraded copy of the base, described in finding 7 above. A grep for a sibling's class name then found
  only 34 of the 63 sites the compiler flags, and 25 sites that used to crash when missed failed silently instead.
  Passes didn't move. Strong agents didn't navigate by one grep: they opened the dispatching module, saw the table or
  visitor, and added the new entry next to its siblings. What held them up was structure, not naming, and structure
  was kept fixed. Haiku, which finds sites by following crashes and by one literal grep, missed nearly twice as many
  flagged sites. So conventions help a weak agent search, but they help it less than a compiler, which took Haiku to
  every flagged site in Rust.
- **Types may be what keeps a codebase consistent.** Every run made one change to a pristine codebase. In Rust, the
  compiler enforces that every match covers every variant, while in Python that consistency holds only by
  discipline. Over many agent edits, the parser rewrites and one-off special cases seen here could pile up and
  erode the conventions that make search work. Testing that needs a long-running, multi-change experiment.

**Assessment.** The claim holds for capable agents, with a narrower subject than it first suggests. What let strong
agents find what the compiler would have named was the code's *structure*: one dispatcher per concern, in the
module you'd expect, with its siblings in view. When naming and defaults were degraded realistically, as in Tier
5d, they still found nearly everything. Haiku did depend on naming and loud failures, and lost ground when they
went. Module structure and file layout were held fixed, so whether those can be degraded without hurting agents is
still open.

Either way, it is a precondition for search, not a replacement for a verifier. It does nothing for an agent that
doesn't search or for code it never opens, and documented semantics were missed as often as anything else. The two
are complementary: good architecture makes the compiler's list short and searchable, and the compiler keeps that
architecture from drifting.

### What this does not test: types as a way to think

Everything above treats the type system as a verifier. In that role, the results fit a simple summary: **types
didn't make the agents better at writing the code; they caught the agents' mistakes more often and made them fix
them.** A compiler-flagged site a weak agent would have missed became a compile error it had to clear. The content
it then wrote was no better than in Python, and sometimes worse, where a forced arm replaced a correct generic
fallback.

That framing almost assumes that the model gains nothing from types as abstractions, and the experiment's design
leans the same way. Every task changes an existing codebase whose types a human-led port already fixed. No agent
designed a data model, chose between an enum and a set of flags, or decided where a new concept should live. So
the second job of a type system, as a way to model the problem, barely comes up.

There is one hint that it might matter. At Tier 5, Rust Opus wrote the "operand of unknown type" case as
`Some(Integer) | None`, a value of the type it was matching, and got the rule right 3 times out of 3. Python Opus,
whose code was annotated `DataType | None` but matched only concrete types, missed it 3 times out of 3. The compiler
enforced nothing there; if anything helped, it was the notation. Three runs a side can't settle it, and on the
degraded Tier 5d base one Python Opus run did get it right.

Testing types as abstractions would need a different experiment, for example:

- greenfield tasks, where the agent designs its own types and data model, judged on correctness and on how well
  later changes go;
- the same codebase written with rich domain types and with loose primitive types (strings, dicts, tuples), in
  one language, so that the compiler is held constant and only the modelling changes;
- measuring whether agents that state a type-level design first write fewer semantic bugs.

We'd welcome ideas on how to do this well.

Open questions:

1. **Does documentation close the semantic gap?** The Tier 3 repeat runs, Tier 4 and Tier 5 all hid the extension docs from the README.
   A run with them restored would show whether the silent semantic misses are a documentation problem.
2. **Can encoding more invariants into types bridge the gap?** If a codebase pushes more of its semantic
   rules into the type system, can the compiler start helping with the *what* as well as the *where*?
3. **How much of Python's result depends on toydb being well built?** Tier 5d degraded naming, dispatch style and
   defaults: strong agents barely noticed, and Haiku missed more sites. Degrading module structure and layout, and a long run of many agent
   changes (does consistency erode without types?), are still untested.
4. **Do agents think better in types?** This is the abstraction role of types, which this project does not
   test (see above).

## Method in Brief

- **Isolation:** Every run receives a fresh workspace and may read only that directory. Hidden tests,
  reference solutions, and other runs are locked (`chmod 000`) during execution, and transcripts are
  audited for out-of-workspace reads.
- **Oracle:** For each task, an author writes the spec and hidden tests. Independent Rust and Python
  reference implementations must agree byte for byte, with a reconciler resolving any divergence against
  the spec.
- **Fairness:** Both codebases are written idiomatically—exhaustive matching where a careful Rust engineer
  would use it, and standard conventions for the Python port. Nothing is engineered artificially to induce
  passes or failures.
- **Metrics:** Hidden-test correctness, escapes (runs where the agent's final `./check.sh` was green but
  grading failed), input/output tokens, turns, and wall time split across compile, test, and agent time.

The full report—including per-run tables—is generated by `analysis/render.py` into `artifact/index.html`.
Open that file in a browser to explore the data.

## Repository Layout

| Path | Description |
|---|---|
| `toydb/rust`, `toydb/python` | Upstream [toydb](https://github.com/erikgrinaker/toydb) (commit 2d7cd32) and its structurally parallel Python port (`toydb/PORTING.md`) |
| `toydb/tiers/t1..t5/{rust,python}` | The five benchmark tiers. Specs live in `toydb/tiers/t3/EXT_SPEC.md`, `toydb/tiers/t4/EXT4_SPEC.md` and `toydb/tiers/t5/EXT5_SPEC.md` (module docs in `EXT4_DOCS.md`, `EXT5_DOCS.md`). Each tier contains `check.sh`, `grade.py`, and `LAYOUT.md` |
| `toydb/tiers/t5d/python` | Tier 5d: the Tier 5 Python base with degraded code quality (`DEGRADE_SPEC.md`, `BUILD_REPORT.md`) |
| `toydb/tasks/<task>/` | The 7 tasks (between_in, case, date, distinct, alter, release, bugfix): `SPEC.md` (+ tier addenda) and the visible golden script |
| `bench/` | Evaluation harness: workspace builders (`make_run*.py`), graders, run lists, transplant scripts, usage guard, and `bench/workflows/` |
| `analysis/` | `transcripts.py` (tokens, turns, timings, and isolation audit), `render.py` (HTML report generator), and `notes.json` |
| `results/`, `meta/`, `logs/` | Per-run JSON grades and grading logs (`results/<run>.log`: full diffs of every failing script), workspace metadata, and per-`check.sh` timing logs |
| `toydb/tasks/<task>/hidden*/`, `ref/`, `inject/` | The answers: hidden test scripts, reference solutions and the bugfix task's bug injections (see [Hidden tests and reference solutions](#hidden-tests-and-reference-solutions)) |
| `toydb/tasks/<task>/NOTES*.md`, `sites_t5.json` | Experimenter notes per task and tier: where each change must go, which sites the compiler flags, which fail loudly or silently in Python |
| `toydb/grade_task.py` | Grades one workspace on one task, as the benchmark did |
| `run_diffs/<run>.patch` | Every agent's change, as a diff against its starting workspace (478 runs) |
| `reviews/t5/`, `reviews/t5d/` | Tier 5 and 5d post-run reviews: per-site reach analysis, attribution of the Rust lead, isolation audit |
| `build_t5d/` | Tier 5d build records: the degradation as patches (`degrade_pass1.patch`, `degrade_pass2.patch`) and the findability and realism audits |

## Reproducing

The harness was executed via Claude Code workflows (`bench/workflows/`) with paths under
`/home/user/agentbench`. To grade a workspace directly:

```bash
python3 toydb/tiers/<tier>/grade.py <lang> <ws> <scripts-dir>
```

To grade a workspace on one task the way the benchmark did (visible and hidden scripts plus the tier's regression
suite), use `toydb/grade_task.py`, described below.

## Hidden Tests and Reference Solutions

Everything that reveals a correct answer was held back until after the talk and was published on 2026-12-05. That
includes the hidden tests, the reference solutions, the experimenter notes and every agent's diff. **If you evaluate
a model trained on data from after that date, it may have seen the answers.** For a clean rerun, write new hidden
scripts. The `NOTES*.md` files list every site a task must reach, so they are a good starting point.

### What is where

Per task, under `toydb/tasks/<task>/` (between_in, case, date, distinct, alter, release, bugfix):

| Path | What it holds |
|---|---|
| `SPEC.md`, `SPEC_t<n>.md` | The task as the agent saw it, plus an addendum where a tier changes it |
| `visible/` | The one golden script the agent could see |
| `hidden/` | Tier 1 hidden scripts (SQL) |
| `hidden_t<n>/sql/`, `hidden_t<n>/cluster/` | Hidden scripts added at tier n. A tier-n run is graded on `hidden/` plus `hidden_t2` … `hidden_t<n>`. `cluster/` scripts run against a 5-node cluster |
| `ref/t<n>-<lang>.patch` | Reference solution for tier n (`t5d-python.patch` for the degraded base). Two independent references, one per language, agree byte for byte on every script |
| `ref/STATS.md` | How the patches were made, and the size of each reference change |
| `inject/t<n>-<lang>.patch` | Bugfix task only: the bug injected into the tier base. The fix is the injection reversed. `inject/alt/` holds an alternative tier-3 injection |
| `NOTES.md`, `NOTES_t<n>.md` | Experimenter notes: the sites a change must reach at each tier, and for each one whether the Rust compiler flags it, whether Python fails loudly or silently when it is missed, and which script covers it |
| `sites_t5.json` | Tier 5 site list with one hidden script per site, used for the per-site reach analysis in `reviews/t5/` |
| `AMENDMENTS.md` | Changes to the hidden tests during the build, with reasons |
| `prerun_backup/` | Tier 4 hidden scripts before the post-run audit (`toydb/tiers/t4/POSTRUN_AMENDMENTS.md` lists the changes) |

Per tier, under `toydb/tiers/t<n>/`: `EXT*_DESIGN_NOTES.md` and `EXT*_AMENDMENTS.md` (how the extension layers were
designed and reconciled between the languages), `t4/POSTRUN_AMENDMENTS.md` (the tier-4 test audit) and
`t5/PRERUN_AUDIT.md` (the tier-5 fairness audit, with the one script it changed in `t5/prerun_audit_backup/`).

### Grading a solution

Build a workspace from the tier base, apply a change, and grade it:

```bash
# Workspace: a copy of the tier base (tier 5d: toydb/tiers/t5d/python)
cp -r toydb/tiers/t3/python /tmp/ws

# Apply a reference solution (or your own agent's change)
patch -d /tmp/ws -p1 < toydb/tasks/case/ref/t3-python.patch

# Grade: prints a per-script report and a JSON summary; exit code 0 on pass, 1 on fail.
# Full diffs of failing scripts go to /tmp/ws.grade.log
python3 toydb/grade_task.py t3 python case /tmp/ws
```

For the bugfix task, apply `inject/t<n>-<lang>.patch` first to create the buggy base. The reference fix is the same
patch reversed (`patch -R`).

A run passes when it builds, every visible and hidden script passes, and no regression script fails. Rust
workspaces need a Rust toolchain, and building one takes a few minutes. Grade one workspace at a time: the cluster
scripts get flaky under load. The benchmark's own grader, `bench/grade_toydb.py`, does the same from a run's metadata
and also records `check.sh` timings.

### Agent runs

`run_diffs/<run>.patch` holds each agent's final change, including new files, as a diff against the workspace it
started from. Apply it to a copy of the tier base with `patch -p1` to reproduce the solution, and grade it as above.
The base is `toydb/tiers/<tier>/<lang>`, or `toydb/tiers/t5d/python` for `t5d_*` runs (grade those as `t5d`). For
bugfix runs, apply the injection first. All 478 diffs apply cleanly this way.

Run ids read `<prefix>_<task>_<py|rs>_<model><repeat>`. The prefix names the tier: `t1`, `t2`, `t3`; `t2n` (tier 2
without the hint about cluster scripts); `t3r`, `t4r`, `t5r` (tiers 3–5 with the extension descriptions stripped from the README, three repeats each); `t5d` (degraded
Python). Models are `hl` (Haiku, low effort), `sm` (Sonnet, medium) and `oh` (Opus, high). The grades are in `results/<run>.json` and the
failing-script diffs in `results/<run>.log`. The transplant runs (`x12_*`, `x23_*`) are the tier-1 and tier-2 diffs
applied to the next tier up, so they have no diffs of their own. Agent transcripts are not published.

## Licence

Apache-2.0 (`LICENSE`). toydb is Copyright Erik Grinaker, Apache-2.0; see `NOTICE` for modifications and
additions made in this repository.
