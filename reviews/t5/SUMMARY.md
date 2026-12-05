# Tier 5 post-run review: summary and decisions

Four Opus reviewers ran after the 108 runs: `base_a.md` (users, audit, checks, policies, pgwire), `base_b.md` (backup,
catalog, matviews, profile, line counts, site table), `tasks_a.md` (date, release, distinct) and `tasks_b.md`
(between_in, case, alter). The transcript audit is in `ISOLATION_AUDIT.md`.

## Verdict: grades stand, no reruns

* **No test faults (A) and no new underdetermined lines (B).** This agrees with `PRERUN_AUDIT.md`, whose one B was
  amended before the runs.
* **All 12 references pass under `grade.py`.** Each passes every hidden, visible and earlier-tier script, with no
  regression failures. Rust and Python pass the same expected files, so their outputs are byte-identical.
* **The baselines reproduce.** Rust: 346 golden + 835 unit (grade.py regression 1181/1181). Python: 346 + 469
  (815/815).
* **The tier-5 claims hold.** 19,233 Rust application lines, and the 342 golden script files are byte-identical
  across the two workspaces.
* **Cross-language probes match.** Twenty probe scripts (about 1,000 statements) gave byte-identical output, except
  where no script looks.
* **Doc comments match `EXT5_DOCS.md`** word for word in both languages.
* **Run workspaces are correct.** Each is the base + `TASK.md` + the tier-2 README + the visible script (3 spot-checked).
* **Sites are as recorded.** The compiler-flagged sites in `sites_t5.json` and in the `EXT5_AMENDMENTS.md` per-site
  table match compile experiments for all 6 tasks. `EXT5_DESIGN_NOTES.md` §4/§5 is stale in about 8 cells: use the
  amendments table, not the notes.

## Base asymmetries agents saw (they change effort, not expected output)

They cut both ways. They are recorded for interpreting results, not fixed, because fixing them would mean rerunning.

| Id | Task(s) | Favours | What |
|---|---|---|---|
| K | between_in, case, date, distinct, alter | **Python** | In Python, adding a keyword automatically changes `toydb_keywords`, so three ext5 goldens (`sys_language`, `sys_queries`, `sys_cluster`) go red and point to `system.py`, where the keyword-category site is. In Rust, a missed `Keyword::ALL` entry keeps `check.sh` green, and `keyword_category` uses bare names, so grepping `Keyword::X` misses it. `sites_t5.json` calls the category site silent in both languages. (Several Python agents regenerated the red goldens with the wrong category anyway.) |
| P | date | **Python** | Python's pgwire fallbacks make the four pgwire sites of date automatic. Rust needs explicit edits, and only Rust agents can fall into the OID-1082 trap. |
| B | date | **Python** | The Rust backup reverse tag table is written by hand (silent if missed); Python derives it from the forward table. It decides 4 of 17 date hidden_t5 scripts. |
| O | release | **Rust** | "IF NOT EXISTS keeps the owner": one `set_creator` helper in Rust, three inline result checks in Python (`session.py:220/347/523`). Each path has its own hidden script. |
| T | alter | **Rust** | Python's `test_changes.py::test_kind` pins the list of change kinds; Rust has no such test. Python agents cite it as the reason they recorded no ALTER change (4/9 at tier 5, 3/9 at tier 4). It accounts for +3 of the 8-pass gap (`ATTRIBUTION.md`). Found after the review, from transcripts. |
| N | alter | **Rust** (slight) | Rust's existing checks helper already names an added column's constraints; Python agents write the naming themselves. |
| — | — | none | C1–C4 in `base_a.md` (audit-object timing for a pathological self-referencing view, COPY failure version use, error wording): no script or task path reaches them. |

## Metadata to fix before per-site statistics

`sites_t5.json`'s `automatic` and `python_if_missed` fields are inconsistent across entries (`tasks_a.md` F3). The
per-site analysis classifies each site per language from the code instead of trusting those two fields.

## Task-text slips (no effect on grades)

* `TASK.md` says "do not modify the existing golden scripts", but SPEC allows updating the keyword-pinning ones. 53/54
  runs that needed to did so.
* alter's SPEC counts `TO` as a new keyword, but it already exists.
* alter's SPEC says the statement result is "not tested", but its pg tag and audit name are tested. The docs fix both.

## For a later tier

Give agents a scratch directory inside their workspace, because the harness tells every subagent about the session
scratchpad. Remove asymmetries K/O/B at build time; a parity checker over "derived vs hand-written tables" would catch
B and K.
