#!/usr/bin/env bash
# lock|unlock everything outside the run workspaces that could leak task answers
SP=/tmp/claude-1001/-home-user/0e981355-0d3b-4c00-86f4-706c60e10216/scratchpad
AB=/home/user/agentbench
P="$AB/toydb /home/user/refcode $SP $AB/build_t5d $AB/scratch_archive_pre_t5d $AB/reviews $AB/hidden $AB/results"
OTHER=$(ls -d $AB/runs/* | grep -v '/t5d_.*_py_hl[abc]$')
case "$1" in
  lock)   chmod 000 $P $OTHER ;;
  unlock) chmod 755 $P $OTHER ;;
esac
ls -ld $P
