# Tier 5d: the tier-5 Python base with degraded code quality

## Question

At tiers 3–5, strong agents in Python reached every site the Rust compiler names. They did it by searching for an
existing sibling of the new variant and visiting each hit. That works because the Python port mirrors toydb, a
well-structured codebase: every site that handles `Like` says `Like`, every dispatcher is a `match` with a loud
`case _: panic`, and names are consistent across modules.

Tier 5d asks: **if the Python code is realistically messy, does the sibling search stop working, and do strong agents
start missing the sites the compiler would have named?** Rust is not rebuilt; the comparison is degraded Python
against the existing clean Python and Rust tier-5 runs.

## What changes and what doesn't

The degraded base is the tier-5 Python workspace (`../t5/python`) refactored so that it **behaves identically** and
**reads like a real legacy Python codebase**: written by several people over time, in mixed styles, with naming
drift. Not obfuscated.

Held fixed (so the only variable is how navigable the code is):

* **Behaviour.** Every golden script and unit test passes, and every hidden script gives byte-identical output on
  the clean and degraded bases (pass or fail alike).
* **The work each task requires.** The set of places a task must change, and what goes there, stays the same. No
  degradation may add a site, remove a site, or turn an automatic site into a manual one (or the reverse). In
  particular, a catch-all that *does work* (a generic fallback that handles any value correctly, e.g. the typed JSON
  form of a value) keeps doing that work for new variants too.
* **Documentation.** Every module docstring, class/function docstring and comment stays verbatim (comments move
  with the code they describe). The rule text in `EXT5_DOCS.md` and the tier-3/4 docs is untouched. README files are
  untouched.
* **Layout and public names.** No existing file is moved or renamed. Classes of the core types (AST nodes,
  `Expression` variants, `Value`, `DataType`, plan nodes, statements, errors) keep their names. Functions and
  classes imported by another package keep their names and signatures. New private helper modules may be added
  (`_name.py`) inside an existing package.
* **Tests.** Test files change only where they import a private name that moved or was renamed. The test-suite
  asymmetry recorded at tier 5 (`test_changes.py::test_kind`) and the keyword-pinning goldens stay as they are.

Degraded (the variable):

**D1. Mixed dispatch styles.** Rewrite most of the dispatch over the core types (roughly 80% of the `match`
statements and `isinstance` chains whose cases are AST nodes, expression variants, values, data types, plan nodes or
statements), so that across the codebase all of these styles occur, and neighbouring modules differ:

  * a dict keyed by class, `{ast.Like: _like, ast.Between: _between, ...}`, built at the bottom of the module or in
    a private registry module;
  * a dict keyed by a *string* name of the class, in a casing or spelling local to that module (`"NotLike"`,
    `"not_like"`, `"notlike"`), looked up by `type(x).__name__` or a small `_kind(x)` helper;
  * a `getattr` visitor: `getattr(self, "_visit_" + _snake(type(node).__name__))(node)`, with handler methods named
    by that convention;
  * an `if`/`elif isinstance(...)` chain, sometimes over tuples of classes defined as module constants
    (`_COMPARISONS = (ast.Equal, ast.GreaterThan, ...)`);
  * the original `match`, left in place in the remaining ~20%.

**D2. Naming drift.** The same concept is named differently in different modules: import aliases
(`from toydb.sql.types import expression as E`, `X = expression.Expression`), handler names that differ in
convention (`_emit_like`, `fmt_Like`, `_likeop`, `visit_like`), abbreviations (`dt`, `ty`, `kind`, `typ` for a data
type), and string keys that don't match the class name exactly.

**D3. Less predictable defaults.** In about half of the dispatchers whose default *raises* (`case _: panic(...)`,
`raise TypeError`), the default becomes permissive instead: `.get(type(x), _default)` returning `None`, `""`,
`str(x)` or `repr(x)`, or a fall-through `return x`. Only defaults that are unreachable on the base may change, so
behaviour stays identical; a missed variant then fails *silently* there instead of crashing.

**Pass 2 (after the first audit).** The first pass left most sites findable: string keys spelled the class name
exactly (`"Like"`, `"CreateTable"`), and the new handlers were annotated with the variant class (`op: ast.Like`).
A whole-word grep for a sibling still found 55 of 63 compiler-flagged sites. Pass 2 applied three general rules to
every converted dispatcher, not to selected sites:

* string keys never equal the exact class name;
* new handlers are unannotated, or annotated with the base type;
* binary and wire formats keep raising for unknown variants, since a reviewer would flag a silent no-op there.

It also fixed the realism reviewer's two borderline modules, and one same-work violation the reference porter
found: CASE's `Expression.transform` site had become automatic.

Not used, because each would change the work a task requires rather than how findable it is: copy-pasting a
helper into several callers (adds sites), deleting or rewording docs, moving files, adding indirection through
`eval`/`exec`, computed imports, or metaclass magic.

## How it is checked

* **E1.** `./check.sh` is green on the degraded base (all golden scripts and unit tests).
* **E2.** Every hidden script of the six tasks (tiers 2–5) and every visible script gives byte-identical output on
  the clean and degraded bases.
* **E3.** The six Python references (`../../tasks/<task>/ref/t5-python.patch`) are re-ported to the degraded base
  (`t5d-python.patch`), touching the same sites with the same content, written in the local style. Each passes every
  hidden and visible script with no regression failures.
* **E4.** Docstrings and comments are unchanged: an AST-level comparison of all docstrings, and of all comment
  lines, between the two bases.
* **M1 (did it degrade what it was meant to?).** For each site the Rust compiler flags (from the tier-5 per-site
  files), test whether a sibling search finds it: grep the base for the class name of an existing sibling variant,
  and check whether a hit falls inside the site's handler. Reported for the clean and degraded bases.
* **Realism review.** An independent reviewer reads a sample of the degraded modules and rates whether each reads
  as plausible legacy code or as deliberate obfuscation, and checks the "same work" rule on the six references.

## Runs

The tier-5 experiment-1 condition (tier-2 README, `TASK.md` and visible scripts as at tier 5) on the degraded base:
6 tasks × Sonnet-medium and Opus-high × 3 repeats = 36 runs, graded with `../t5/grade.py` and the same hidden
scripts. Compared with the clean tier-5 Python and Rust runs of the same models (`t5r_*`).
