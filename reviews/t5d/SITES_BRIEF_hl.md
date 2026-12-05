# Tier 5d: per-site reach analysis, shared brief (Haiku runs)

Tier 5d is the tier-5 experiment rerun on a **degraded-quality Python base** (`toydb/tiers/t5d/`, see
`DEGRADE_SPEC.md` and `BUILD_REPORT.md`). The code behaves identically and each task needs the same changes at the
same sites as on the clean base. What changed is how the code dispatches and names things:

* mixed dispatch styles, including string-keyed tables whose keys don't spell the class name, getattr visitors and
  isinstance chains;
* naming drift between modules;
* permissive defaults, so a missed variant often fails silently instead of crashing.

Goal: for the 3 graded tier-5d **Haiku-low** runs of ONE task (Python × Haiku-low (hl) × repeats a/b/c),
classify every site the task's change must reach, from the agent's actual code. Use exactly the site list and ids of
the tier-5 analysis, so results compare one to one with the clean-base runs.

Inputs (read-only; all under /home/user/agentbench):
- Site list and tier-5 classification: `reviews/t5/sites_<task>.json` (ids, short names, rust_compiler_flags, and
  the statuses of the clean-base runs, including `t5r_<task>_py_hl*` and `t5r_<task>_rs_hl*`). `reviews/t5/sites_<task>.md` holds
  the tier-5 matrix and observations. Long site descriptions are in `toydb/tasks/<task>/sites_t5.json`.
- Where each site lives in the degraded base: the reference port `toydb/tasks/<task>/ref/t5d-python.patch`. The
  porter's site map is in `build_t5d/phase3.json` (the entry for this task: `site_map` maps clean hunk → degraded
  location). The clean reference is `toydb/tasks/<task>/ref/t5-python.patch`.
- Findability and loudness per site in the degraded base: `build_t5d/m1_pass2.json` (`m1_rows`: task, site with its
  id, sibling, clean_found, degraded_found, clean_if_missed, degraded_if_missed).
- Agent code: `runs/t5d_<task>_py_hl<a|b|c>/`. Its git commit "baseline" is the pristine degraded base; the
  agent's change is `git diff baseline` plus untracked files (`git status --short`). Don't modify the workspaces (no
  checkout/stash/commit). If you truly must execute something, copy the workspace to
  `reviews/t5d/scratch_sites_<task>/`, run it under `nice -n 10`, and delete it afterwards.
- Grades: `results/t5d_<task>_*.json` (per-script pass/fail in "hidden") and `.log` (full diffs of failing
  scripts).

Per run × site, one status (same definitions as tier 5):
- **reached_ok:** handled correctly, either by a correct edit, or because the base handles it with no edit (then set
  `automatic: true`).
- **reached_wrong:** the agent edited the site, but the content is wrong.
- **missed:** no relevant edit, and the base does not handle it.
- **n/a:** not applicable (explain).

Base the status on the code first, and confirm with the failing scripts' diffs. For each missed site, add
`missed_how`:
- `silent`: nothing the agent ran would have shown it;
- `loud_unexercised`: it crashes when exercised, but the agent's tests never exercised it;
- `loud_seen`: the agent saw a failure there and still didn't fix it.

Where the transcript or code shows how the agent found a site, e.g. by grepping a sibling class name, by following
a traceback, or by reading a registry, note it briefly.

Output:
- `reviews/t5d/sites_<task>_hl.json` (do not touch `sites_<task>.json`, which holds the Sonnet/Opus analysis):
  `{"task": ..., "runs": {"t5d_<task>_py_hla": {"<id>": {"status": ..., "automatic": bool, "missed_how": ..., "note": "<=15 words"}}, ...}}`.
- `reviews/t5d/sites_<task>_hl.md`, containing:
  - a run × site matrix: rows are sites; columns are the 3 t5d Haiku runs next to the 3 clean-base t5r Python Haiku runs and the 3 t5r Rust Haiku runs,
    read from `reviews/t5/sites_<task>.json`; cells are ok/AUTO/wrong/MISS/-;
  - per-site observations: what was missed on the degraded base that wasn't on the clean one, and why;
  - a 5–10 line conclusion: did the degradation make Haiku miss more sites than on the clean base, and were those sites the unfindable
    or silent ones in `m1_pass2.json`?

Final reply: at most 10 lines with the headline numbers: missed and reached_wrong counts, t5d vs t5r Python, by
model.

For Haiku the comparison columns are t5d Haiku vs t5r Python Haiku vs t5r Rust Haiku. To see how an agent searched,
the run transcripts are under
`/home/user/.claude/projects/-home-user/0e981355-0d3b-4c00-86f4-706c60e10216/subagents/workflows/wf_d0bd4357-434/`
(find the agent file whose first prompt names the run's workspace). Read them only for that purpose.
