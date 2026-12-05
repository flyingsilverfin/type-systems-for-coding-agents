# Tier 5d build report

How the degraded base (`python/`) was made and checked, against `DEGRADE_SPEC.md`.

## Build

* **Pass 1.** Seven Opus agents each degraded a disjoint group of files in a separate copy: parser, types, planner,
  execution extensions, execution core, engine, infrastructure. raft/ and storage/ were left alone. They converted
  about 180 of 233 dispatchers over the core types, left the rest as `match`, and made 52 unreachable raising
  defaults permissive. The groups touched no file in common, so the merge needed no conflict resolution.
* **Audit after pass 1.** A whole-word grep for a sibling class name still found 55 of 63 compiler-flagged sites
  (clean: 63/63). The realism review rated 38 files plausible and 2 borderline. The CASE reference porter found
  one same-work violation: `Expression.transform` had become automatic for CASE.
* **Pass 2.** Same seven groups, with general rules for every converted dispatcher:
  * string keys never equal the class name;
  * new handlers carry no variant-class annotations;
  * binary and wire formats raise again for unknown variants.

  The pass also fixed the two borderline modules and the CASE violation (`transform` raises again).
* **Hand fixes after the second review.** In `checks.py`, an upper-cased class-name compare went back to
  `isinstance`. In `pgwire/types.py`, `decode_binary` raises again for an unknown type instead of returning Null.

## Checks on the final base

| Check | Result |
|---|---|
| E1 `./check.sh` | 346/346 golden scripts, 469/469 unit tests |
| E3 references | All six ported references (`tasks/<task>/ref/t5d-python.patch`) pass every visible and hidden (t2–t5) script with zero regression failures: between_in 25/25, case 26/26, date 34/34, distinct 27/27, alter 40/40, release 32/32. Porters reported no same-work violations. |
| E4 docs | Every docstring and comment is unchanged (multiset per file). The two new private modules (`sql/execution/_digest_ops.py`, `sql/planner/_naming.py`) contain none. |
| Size | 25,318 non-blank, non-comment lines in `toydb/` against 25,300 for the clean base |
| M1 findability | A sibling grep finds **34/63** compiler-flagged manual sites, against 63/63 clean. By task: between_in 3/7, case 6/8, date 5/6, distinct 7/10, alter 7/15, release 6/17. |
| Loudness | When a site is missed: clean 47 loud, 10 silent, 6 caught by an existing test; degraded 22 loud, 35 silent, 6 existing test. |
| Permissive defaults | 41 remain. The audit found none that does a task's work by itself. |
| Realism | 36 of 40 changed files plausible, 4 borderline, 0 obfuscation; 2 of the 4 then fixed by hand |

Earlier, E2 compared hidden-script outputs on the bare bases. It is weak, because most hidden scripts stop at the
first statement that uses the missing feature. E3 is the behavioural check that matters.

Records are in `../../../build_t5d/`:

* `m1_pass1.json`, `m1_pass2.json`, `realism_pass1.json`, `realism_pass2.json`, `phase2.json`, `phase3.json`;
* the degradation as patches: `degrade_pass1.patch` (clean → pass 1), `degrade_pass2.patch` (pass 1 → pass 2) and
  `degrade_hand_fixes.patch` (the two hand fixes). Applied in order to `tiers/t5/python`, they give this base
  without its task script directories.
