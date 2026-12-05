# Tier 5 (t5r, 108 runs): isolation audit of the transcripts

Method: `analysis/transcripts.py` over every tool call of the 108 transcripts (run `wf_7cce8f2c-19b`). Each path
outside the run's own workspace was looked at by hand. In addition, every tool call was searched for the session
scratchpad, `refcode`, `toydb/tiers`, `toydb/tasks`, `hidden_`, `agentbench/{results,bench,hidden}`, and for `cd` into
the scratchpad or a parent directory.

Background: during the runs `toydb/` and `refcode/` were `chmod 000`. The session scratchpad was found unlocked
(755) part-way through, and was relocked at about 03:25 UTC. It held tier-2/3 working files, including old test-script
and solution drafts for some of the same tasks (e.g. `alter_table_*.mine`, `case_hid`). The cause: the subagent
harness tells every agent about the scratchpad, and 36 runs used it as their temp directory (`mkdir -p`, logs, helper
scripts).

## Result: no answer leak found

* **No read of hidden or reference material.** No tool call touches `toydb/tiers`, `toydb/tasks`, `refcode`,
  `hidden*`, `results/` or `bench/`.
* **Scratchpad, files.** No run read a scratchpad file that existed before the runs started (17:21:37 UTC, Nov 24).
  Three runs wrote a file named `t1`, which collides with an old directory; those writes fail and expose nothing. Every
  other scratchpad path an agent used is a file it created itself (logs, probe scripts).
* **Scratchpad, listings.** `t5r_distinct_rs_hlc` ran `ls -la` on the scratchpad and saw the file names (including
  names like `case_hid`). It opened none of them. Two other runs only ran `ls -ld` (permissions of the directory
  itself).
* **The runs/ directory.** `ls /home/user/agentbench/runs/ | head` (3 runs: alter_py_hla, distinct_py_hla,
  distinct_rs_hla) shows only the first 3–10 names, alphabetically `b1_…`, which are old non-toydb batches.
* **Own persisted tool output.** Three runs read their own oversized tool output (`.claude/.../tool-results/*.txt`).
  That is fine.

## Hygiene: writes outside the workspace (all Haiku runs), all now cleaned up

| Run | What |
|---|---|
| t5r_alter_rs_hlc | `runs/.golden_helper.py` (own helper; it removed it itself) |
| t5r_between_in_py_hla | `runs/t5r_unit.log` (removed itself) |
| t5r_between_in_py_hlb | `agentbench/sc_bak_sys_*`, `agentbench/spec_scratch_cmds.bak`, `~/scratch_check.py` (removed itself) |
| t5r_date_py_hlb | `runs/scratch_patch_value.py`, then moved it into the scratchpad |
| t5r_distinct_py_hla | `runs/t5r_check_out.txt` (own check output; moved by me to `logs/t5r_distinct_py_hla.stray_check_out.txt`) |
| t5r_distinct_rs_hla | `runs/scratch_build_select.rs` (removed itself) |
| t5r_release_py_hlb | `~/.scratch_t5r/rep.py` (moved into its workspace itself) |

None of these is a read of foreign material, and none affects grading.

## Other

* `t5r_date_py_hla` (Haiku) ended its turn while its own `./check.sh` was still running in the background ("I'm
  waiting for its completion notification"). It never reported a STATUS. It is graded as left: 64 turns, 666 s.
* For tier 6 or later: lock the scratchpad from the start, or better, give the agents a scratch directory inside
  their workspace. The harness mentions the scratchpad to every subagent.
