# Tier-5 post-run review: shared brief

Context: Rust-vs-Python experiment on whether type systems help coding agents (toydb, tiers t1..t5). Tier 5 =
tier 4 + nine extension layers (users, audit, checks, policies, pgwire, backup, catalog, matviews, profile), built
to be "mechanical-content heavy": once an agent finds a site a task's change must reach, what goes there should follow
directly from that layer's documented rules. The question tier 5 tests is whether *finding the sites* gets hard again
at 20k+ lines. 108 agent runs (6 tasks x Rust/Python x Haiku/Sonnet/Opus x 3) have ALREADY run on it; grading is in
progress in the background. This review decides whether the build and the hidden tests are correct and fair
before we trust the grades.

Key files (all under /home/user/agentbench/toydb/):
- tiers/t5/LAYOUT.md (start here), EXT5_SPEC.md, EXT5_DOCS.md, EXT5_AMENDMENTS.md, EXT5_DESIGN_NOTES.md, PRERUN_AUDIT.md
- tiers/t5/rust, tiers/t5/python: the base workspaces (Rust has a warm target/)
- tiers/t5/ext5_scripts/: the 66 extension golden scripts
- tiers/t5/refs/<task>/{rust,python}: reference solutions; tasks/<task>/ref/t5-{rust,python}.patch
- tasks/<task>/: SPEC.md (+ SPEC_t2.md for distinct, SPEC_t5.md for date and release), NOTES_t5.md, visible/,
  hidden_t5/{sql,cluster}/ (+ hidden_t2..t4, which also apply at tier 5), sites_t5.json (the sites each task's change
  must reach and which language/compiler flags them)
- tiers/t5/grade.py <rust|python> <workspace> <scripts_dir>: the grader; bench/grade_toydb.py (in /home/user/agentbench)
  shows how hidden scripts of all tiers are combined
- What agents saw: one workspace per run, /home/user/agentbench/runs/t5r_<task>_<rs|py>_<model><rep>/ = the tier-5
  base + TASK.md (the task's SPEC files) + the TIER-2 README (no extension docs). Agents did NOT see EXT5_SPEC/DOCS,
  design notes or task notes. These run workspaces contain the agents' modified code; do not use them as the base.

Classify each problem:
- A  test fault: a hidden expected line contradicts the agent-visible material, or a reference is wrong
- B  underdetermined: a hidden line is fixed only by material agents could not see (EXT5_SPEC, design choice of the
     reference) and a reasonable implementation could differ
- C  base asymmetry: Rust and Python bases differ in behaviour, structure, docs or visible tests in a way that could
     make a task easier/harder in one language (the docs are supposed to be identical text; the structure parallel)
- D  fidelity: the build deviates from its spec, or from the tier-5 design goal (mechanical content; site-finding)
- E  other correctness bug in the base or harness
For each: severity (high/med/low), exact evidence (path:line, a command and its output), which tasks/languages it
affects, and whether it affected what AGENTS SAW (-> runs may need redoing) or only the hidden tests/grading (-> fix
test and regrade).

Rules:
- Read-only on everything under /home/user/agentbench and /home/user/refcode, except your own report and scratch
  dir. Never touch runs/, results/, the base workspaces or refs in place. Copy what you need to execute into
  /home/user/agentbench/reviews/t5/scratch_<your-name>/ and delete that scratch dir when done.
- Grading of the 108 runs is running at the same time: run builds/tests under `nice -n 10`, cargo with `-j 4`. Test
  clusters allocate ports via shared lock files, so concurrent cluster tests are fine. Do NOT run the full 108-run
  grade or anything in runs/.
- Do not delegate to subagents; do the work yourself. No network.
- Be concrete and adversarial: re-derive expected lines yourself, probe both bases, actually run the references
  against the hidden scripts with grade.py (both languages) and confirm they pass.

Write your report to /home/user/agentbench/reviews/t5/<your-name>.md: a findings table (id, class, severity,
tasks/langs, affects agents-saw?, one-line summary), then the details with evidence, then "checked and OK" (what
you verified and found fine, briefly). Final reply: <=15 lines summarising the findings that matter.
