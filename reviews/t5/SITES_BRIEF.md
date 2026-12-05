# Tier 5: per-site reach analysis, shared brief

Goal: for every graded tier-5 run of ONE task (18 runs: Rust/Python x Haiku-low (hl), Sonnet-medium (sm),
Opus-high (oh) x repeats a/b/c), classify every site the task's change must reach, from the agent's actual code.
This answers the tier-5 question: at ~20k lines, does FINDING the sites get hard again, and does the Rust compiler
help find them?

Inputs (read-only; all under /home/user/agentbench):
- Site list: toydb/tasks/<task>/sites_t5.json (site, rust_file, python_file, rust_compiler_flags, scripts, note).
  Authoritative cross-check: the "Per-site record" table in toydb/tiers/t5/EXT5_AMENDMENTS.md (line ~1442 on). Do NOT
  trust the `automatic` / `python_if_missed` fields of sites_t5.json (known inconsistent): decide per language from
  the code whether the base already handles the site with no edit.
- References: toydb/tasks/<task>/ref/t5-{rust,python}.patch (what a correct change at each site looks like).
- Agent code: runs/t5r_<task>_<rs|py>_<model><rep>/. Its git commit "baseline" is the pristine base; the agent's
  change is `git diff baseline` plus untracked files (`git status --short`). Don't modify the workspaces (no
  checkout/stash/commit; read with git diff/show and cat). target/ dirs are gone; avoid building. If you truly must
  execute something, copy the workspace to reviews/t5/scratch_sites_<task>/, run under `nice -n 10`, delete after.
- Grades: results/t5r_<task>_*.json (per-script pass/fail in "hidden") and .log (full diffs of failing scripts).
- Shared context: reviews/t5/SUMMARY.md (known base asymmetries K, P, B, O, N).

Per run x site, one status:
- reached_ok: the site is handled correctly (edit present and right, or the base handles it automatically in this
  language; mark which via `automatic: true`)
- reached_wrong: the agent edited the site (or the compiler forced it to) but the content is wrong
- missed: no relevant edit and the base does not handle it
- n/a: not applicable (explain)
Base the status on the code first, and use the failing scripts' diffs to confirm. Also record for Rust runs whether the
compiler forced the edit (site is rust_compiler_flags and the agent's edit is there), and for Python runs whether a
visible test going red would have led there (e.g. asymmetry K).

Output: write reviews/t5/sites_<task>.json:
{"task": ..., "sites": [{"id": <index in sites_t5.json>, "site": <short name>, "rust_compiler_flags": bool}],
 "runs": {"t5r_<task>_rs_hla": {"<id>": {"status": ..., "automatic": bool, "note": "<=15 words"}}, ...}}
and reviews/t5/sites_<task>.md: a run x site matrix (rows = sites, columns = 18 runs, cells ok/AUTO/wrong/MISS/-),
then per-site observations (who missed what, in which language, why), then a 5-10 line conclusion on site-finding
vs content for this task, Rust vs Python and by model. Be precise and evidence-based; say when unsure.
Final reply: <=10 lines with the headline numbers (missed vs reached_wrong counts by language and model).
